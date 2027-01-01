using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Radar;
using ClipForge.Api.Services.Scheduling;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Tests;

public sealed class DownloadBatchServiceTests
{
    private const string YoutubeUrl = "https://www.youtube.com/watch?v=ABCDEFGHIJK";
    private const string InstagramUrl = "https://www.instagram.com/reel/ABCDEF/";
    private static readonly NullLogger<DownloadBatchService> Logger = NullLogger<DownloadBatchService>.Instance;

    [Fact]
    public async Task Queues_both_formats_and_rejects_individual_invalid_or_unauthorized_links()
    {
        await using var fixture = Fixture.Create();
        var id = Guid.NewGuid();
        var input = new DownloadBatchRequest(id,
        [
            new(YoutubeUrl, "video", "720p", true, "Licença aberta", null),
            new(InstagramUrl, "audio", null, true, "Uso próprio", null),
            new(YoutubeUrl, "audio", null, false, "Uso próprio", null),
            new("https://example.com/example", "video", "best", true, "Uso próprio", null),
        ]);

        using var batches = fixture.Batches();
        var saved = await batches.CreateAsync(input, default);
        Assert.Equal(["pending", "pending", "rejected", "rejected"], saved.Items.Select(item => item.Status));
        Assert.Equal("720p", saved.Items[0].Quality);
        Assert.Equal(id, Assert.Single(await batches.ListAsync(default)).Id);
        Assert.Empty(fixture.Runner.Urls);

        await batches.StartAsync(default);
        var submitted = await EventuallyAsync(batches, id, batch => batch.Items.Count(item => item.Job is not null) == 2);
        Assert.Equal(["queued", "queued", "rejected", "rejected"], submitted.Items.Select(item => item.Status));
        Assert.NotNull(submitted.Items[0].ProjectId);
        Assert.Equal(JobKinds.Download, submitted.Items[0].Job?.Kind);
        Assert.Null(submitted.Items[1].ProjectId);
        Assert.Equal(JobKinds.DownloadAudio, submitted.Items[1].Job?.Kind);
        Assert.Equal([YoutubeUrl, InstagramUrl], fixture.Runner.Urls);

        await batches.CreateAsync(input, default);
        await Assert.ThrowsAsync<DownloadBatchConflictException>(() => batches.CreateAsync(input with { Items = [input.Items![0]] }, default));
        await batches.StopAsync(default);

        using var reopened = fixture.Batches();
        var recovered = await reopened.GetAsync(id, default);
        Assert.Equal(submitted.Items.Select(item => item.Job?.Id), recovered!.Items.Select(item => item.Job?.Id));
        Assert.NotNull(recovered.Items[2].Error);
    }

    [Fact]
    public async Task Restarts_pending_batches_and_retries_only_failed_rows()
    {
        await using var fixture = Fixture.Create();
        var id = Guid.NewGuid();
        using (var offline = fixture.Batches())
            await offline.CreateAsync(new(id,
            [
                new(YoutubeUrl, "video", "best", true, "Licença aberta", null),
                new(InstagramUrl, "audio", null, true, "Uso próprio", null),
            ]), default);

        fixture.Runner.FailureUrl = InstagramUrl;
        using var worker = fixture.Batches();
        await worker.StartAsync(default);
        var failed = await EventuallyAsync(worker, id, batch => batch.Items[1].CanRetry);
        Assert.Equal(JobStatus.Queued, failed.Items[0].Status);
        Assert.Equal(JobStatus.Failed, failed.Items[1].Status);
        Assert.NotNull(failed.Items[1].Error);
        await Assert.ThrowsAsync<DownloadBatchConflictException>(() => worker.RetryAsync(id, 0, default));
        Assert.False(await worker.RetryAsync(id, 2, default));

        fixture.Runner.FailureUrl = null;
        Assert.True(await worker.RetryAsync(id, 1, default));
        var recovered = await EventuallyAsync(worker, id, batch => batch.Items[1].Job is not null);
        Assert.Equal(failed.Items[0].Job!.Id, recovered.Items[0].Job?.Id);
        Assert.Equal(JobStatus.Queued, recovered.Items[1].Status);
        Assert.Equal([YoutubeUrl, InstagramUrl, InstagramUrl], fixture.Runner.Urls);
        await worker.StopAsync(default);
    }

    /// <summary>The MP3 has a folder of its own. The video and the reference would write the same file as the one that stops.</summary>
    [Theory, AsksAgain(JobKinds.Download, JobKinds.DownloadAudio, JobKinds.DownloadReference)]
    public async Task A_download_that_was_given_up_can_be_asked_again(string kind)
    {
        await using var fixture = Fixture.Create();
        var imports = fixture.Imports();
        var references = fixture.References(fixture.Radar());
        var request = new RadarReferenceRequest(Guid.NewGuid(), [new("direct", "audio", true, "Licença aberta")]);
        var run = kind == JobKinds.DownloadReference ? await ImportReferenceAsync(fixture) : Guid.Empty;
        var asked = false;
        await JobTestSupport.AskAgainAsync(kind, fixture.Factory, async () =>
        {
            if (kind == JobKinds.Download) return (await imports.CreateAsync(YoutubeUrl, "best", "Licença aberta", null, default)).Job.Id;
            if (kind == JobKinds.DownloadAudio) return (await imports.CreateAudioAsync(YoutubeUrl, "Licença aberta", null, default)).Id;
            var batch = asked ? await references.RetryAsync(run, request.Id, 0, default) : await references.CreateAsync(run, request, default);
            asked = true;
            return batch!.Items[0].Job!.Id;
        }, stopping: kind == JobKinds.DownloadAudio ? null : "ainda está parando");
    }

    /// <summary>Each service has its own turns, as each ClipForge open on the same data does.</summary>
    [Fact]
    public async Task Two_programs_make_one_batch_and_none_forgets_what_the_other_wrote()
    {
        await using var fixture = Fixture.Create();
        fixture.Runner.FailureUrl = InstagramUrl;
        var ids = Enumerable.Range(0, 4).Select(_ => Guid.NewGuid()).ToArray();
        var item = new DownloadBatchItemRequest(InstagramUrl, "audio", null, true, "Uso próprio", null);
        using var one = fixture.Batches();
        using var other = fixture.Batches();
        foreach (var id in ids)
        {
            var made = await Task.WhenAll(new[] { one, other }.Select(program => Task.Run(() => program.CreateAsync(new(id, [item, item]), default))));
            Assert.Equal(made[0].CreatedAt, made[1].CreatedAt);
        }
        await one.StartAsync(default);
        foreach (var id in ids) await EventuallyAsync(other, id, batch => batch.Items.All(row => row.CanRetry));
        await one.StopAsync(default);
        foreach (var id in ids)
        {
            await Task.WhenAll(Task.Run(() => one.RetryAsync(id, 0, default)), Task.Run(() => other.RetryAsync(id, 1, default)));
            Assert.Equal(["pending", "pending"], (await other.GetAsync(id, default))!.Items.Select(row => row.Status));
        }
    }

    /// <summary>The other program takes the turn when the link was just looked up, and keeps it for longer than a person would wait.</summary>
    [Fact]
    public async Task What_was_asked_in_the_background_is_written_when_the_other_program_leaves()
    {
        await using var fixture = Fixture.Create();
        var clock = new ManualClock();
        FileStream? other = null;
        fixture.Runner.LookedUp = () => other ??= fixture.Hold("download-batches");
        var id = Guid.NewGuid();
        using var batches = fixture.Batches(clock);
        await batches.CreateAsync(new(id, [new(InstagramUrl, "audio", null, true, "Uso próprio", null)]), default);
        await batches.StartAsync(default);
        await using (var db = fixture.Database())
            while (!await db.Jobs.AnyAsync()) await Task.Delay(5);
        for (var pass = 0; pass < 10; pass++)
        {
            clock.Advance(FolderTurn.Usual * 2);
            await Task.Delay(5);        // only for a defect to show: who waits as it should is not in a hurry
        }
        Assert.NotNull(other);
        FileLocks.Unlock(other);
        await other.DisposeAsync();
        using var screen = fixture.Batches();
        Assert.Equal(JobStatus.Queued, (await EventuallyAsync(screen, id, batch => batch.Items[0].Job is not null)).Items[0].Status);
        await batches.StopAsync(default);
    }

    [Fact]
    public async Task The_api_waits_once_to_open_whatever_the_number_of_batches_of_the_radar()
    {
        await using var fixture = Fixture.Create();
        var run = await ImportReferenceAsync(fixture);
        for (var at = 0; at < 3; at++) await fixture.References(fixture.Radar()).CreateAsync(run, new(Guid.NewGuid(), [new("direct", "audio", true, "Licença aberta")]), default);
        var clock = new ManualClock();
        await using var other = fixture.Hold(Path.Combine("radar", "referencias"));
        var opening = fixture.References(fixture.Radar(), clock).StartAsync(default);
        Assert.False(opening.IsCompleted);
        clock.Advance(FolderTurn.Usual);
        await opening.WaitAsync(TimeSpan.FromSeconds(3));
    }

    [Fact]
    public async Task Two_programs_make_one_download_of_each_reference()
    {
        await using var fixture = Fixture.Create();
        var run = await ImportReferenceAsync(fixture);
        RadarReferenceService Program() => fixture.References(fixture.Radar());
        var (one, other) = (Program(), Program());
        using var done = new CancellationTokenSource();
        var screen = Task.Run(async () => { while (!done.IsCancellationRequested) await Program().GetAsync(run, default); });
        try { for (var round = 0; round < 3; round++) await RoundAsync(round); }
        finally { await done.CancelAsync(); }
        await screen;

        async Task RoundAsync(int round)
        {
            var request = new RadarReferenceRequest(Guid.NewGuid(), [new("direct", "audio", true, "Licença aberta")]);
            var made = await Task.WhenAll(new[] { one, other }.Select(program => Task.Run(() => program.CreateAsync(run, request, default))));
            Assert.Equal(made[0].Items[0].Job!.Id, made[1].Items[0].Job!.Id);
            // Given up, and asked again in both windows: one new download, and not one of each.
            await using var db = fixture.Database();
            await db.Jobs.ExecuteUpdateAsync(set => set.SetProperty(job => job.Status, JobStatus.Cancelled));
            await Task.WhenAll(new[] { one, other }.Select(program => Task.Run(() => program.RetryAsync(run, request.Id, 0, default))));
            Assert.Equal(1, await db.Jobs.CountAsync(job => job.Status == JobStatus.Queued));
            Assert.Equal((round + 1) * 2, await db.Jobs.CountAsync());
        }
    }

    [Fact]
    public async Task An_interval_is_its_own_source_and_asks_only_for_that_part()
    {
        await using var fixture = Fixture.Create();
        var youtube = fixture.Imports();
        Task<DownloadImportResult> Create(double? start, double? end) => youtube.CreateAsync(YoutubeUrl, "best", "Licença aberta", null, default, start, end);
        var part = await Create(4, 9.5);
        Assert.Equal(part.Job.Id, (await Create(4, 9.5)).Job.Id);
        Assert.NotEqual(part.Job.Id, (await Create(10, 15)).Job.Id);
        Assert.NotEqual(part.Job.Id, (await Create(null, null)).Job.Id);
        await Assert.ThrowsAsync<ArgumentException>(() => Create(4, null));
        await Assert.ThrowsAsync<ArgumentException>(() => Create(4, 4.5));
        await Assert.ThrowsAsync<ArgumentException>(() => Create(10, 21));
        await using var db = fixture.Database();
        var project = await db.Projects.SingleAsync(row => row.Id == part.Job.ProjectId);
        Assert.Equal(("ABCDEFGHIJK@4-9.5s", YoutubeUrl + "#t=4,9.5"), (project.ExternalMediaId, project.SourceReference));

        // The fake yt-dlp records the request and writes nothing, so the download fails after the arguments are known.
        await Assert.ThrowsAnyAsync<Exception>(() => fixture.Youtube().DownloadToFileAsync(YoutubeUrl, "best", fixture.File("source.mp4"),
            _ => { }, default, section: new(4, 9.5)));
        var arguments = fixture.Runner.Commands.Last(command => command.Contains("--download-sections"));
        Assert.Equal("*4-9.5", arguments[Array.IndexOf(arguments, "--download-sections") + 1]);
    }

    [Fact]
    public async Task Radar_reference_lists_direct_observed_links_and_keeps_original_and_projects_unchanged()
    {
        await using var fixture = Fixture.Create();
        var radar = fixture.Radar();
        var (run, original) = Research();
        await radar.ImportAsync(original, false, default);
        var service = fixture.References(radar);
        var before = await service.GetAsync(run.Id, default);
        Assert.Equal("direct", Assert.Single(before!.Sources).Id);
        Assert.Empty(before.Batches);
        var requestId = Guid.NewGuid();
        await Assert.ThrowsAsync<InvalidDataException>(() => service.CreateAsync(run.Id,
            new(requestId, [new("search", "audio", true, "Licença aberta")]), default));
        await Assert.ThrowsAsync<InvalidDataException>(() => service.CreateAsync(run.Id,
            new(requestId, [new("direct", "audio", false, "Licença aberta")]), default));
        Assert.Empty((await service.GetAsync(run.Id, default))!.Batches);

        var request = new RadarReferenceRequest(requestId, [new("direct", "audio", true, "Licença aberta")]);
        var result = await service.CreateAsync(run.Id, request, default);
        var job = Assert.Single(result.Items).Job!;
        Assert.Equal(JobKinds.DownloadReference, job.Kind);
        Assert.Equal(JobStatus.Queued, job.Status);
        Assert.Null(job.ProjectId);
        Assert.Equal(job.Id, Assert.Single((await service.CreateAsync(run.Id, request, default)).Items).Job!.Id);
        Assert.Contains("Ideia de corte", await File.ReadAllTextAsync(service.BriefingPath(run.Id, result.Id)));
        Assert.Equal(original, await File.ReadAllBytesAsync(radar.PackagePath(run.Id)));
        Assert.Null(await service.MediaAsync(run.Id, result.Id, 0, default));

        // Simulates a stop after the manifest was written and before the SQLite transaction committed.
        await using var db = fixture.Database();
        Assert.Empty(await db.Projects.ToListAsync());
        await db.Jobs.Where(item => item.Id == job.Id).ExecuteDeleteAsync();
        var reopened = fixture.References(radar);
        await reopened.StartAsync(default);
        result = Assert.Single((await reopened.GetAsync(run.Id, default))!.Batches);
        Assert.Equal(job.Id, Assert.Single(result.Items).Job!.Id);
    }

    private static async Task<Guid> ImportReferenceAsync(Fixture fixture)
    {
        var (run, bytes) = Research();
        await fixture.Radar().ImportAsync(bytes, false, default);
        return run.Id;
    }

    /// <summary>A research with one direct link of a video, one search and one link that could not be seen.</summary>
    private static (RadarResearch Run, byte[] Bytes) Research()
    {
        var now = DateTimeOffset.UtcNow;
        var observed = new RadarEvidence("direct", "youtube", YoutubeUrl, "7d", now.AddMinutes(-1), "Vídeo de referência",
            "observed", "Abertura com pergunta nos primeiros segundos.");
        var run = new RadarResearch("clipforge.radar-research", 1, Guid.NewGuid(), "clipes", now, "BR", "pt-BR", "Aberturas de vídeos",
            "Amostra editorial", [observed, observed with { Id = "search", Url = "https://www.youtube.com/results?search_query=video" },
            observed with { Id = "blocked", Url = "https://www.youtube.com/watch?v=BBBBBBBBBBB", Status = "blocked", Observed = null, Limitation = "Indisponível" }],
            [new RadarIdea("ideia", "Perguntas", ["direct"], "Público", "Teste", "Ideia de corte", "Gancho", "Reels",
                "low", "today", new RadarScore(25, 20, 15, 10, 5), "Exemplo editorial")], []);
        return (run, JsonSerializer.SerializeToUtf8Bytes(run, RadarContract.Json));
    }

    private static async Task<DownloadBatchDto> EventuallyAsync(DownloadBatchService service, Guid id, Func<DownloadBatchDto, bool> condition)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        while (true)
        {
            var batch = await service.GetAsync(id, timeout.Token);
            if (batch is not null && condition(batch)) return batch;
            await Task.Delay(20, timeout.Token);
        }
    }

    private sealed class Fixture(string root) : IAsyncDisposable
    {
        private readonly IConfiguration configuration = new ConfigurationBuilder().Build();
        public StubRunner Runner { get; } = new();

        private readonly TestDatabase database = TestDatabase.New(Path.Combine(root, "test.db"));

        public static Fixture Create() => new(Directory.CreateTempSubdirectory("clipforge-batch-tests-").FullName);

        public IDbContextFactory<AppDbContext> Factory => database;
        public AppDbContext Database() => database.CreateDbContext();

        public RadarStore Radar() => new(new AppPaths(Path.Combine(root, "data")), TimeProvider.System);

        /// <summary>The turn of a folder of the data, in the hand of another program.</summary>
        public FileStream Hold(string folder)
        {
            var held = FileLocks.OpenForLock(Path.Combine(root, "data", folder, "writing.lock"));
            Assert.True(FileLocks.TryLockExclusive(held));
            return held;
        }

        public RadarReferenceService References(RadarStore radar, TimeProvider? clock = null)
        {
            var (paths, factory, progress, _, _, queue) = Dependencies();
            return new(radar, paths, factory, queue, progress, Options.Create(new StorageOptions { MinimumFreeSpaceBytes = 0 }),
                NullLogger<RadarReferenceService>.Instance, clock);
        }

        public DownloadBatchService Batches(TimeProvider? clock = null)
        {
            var (paths, factory, progress, _, _, _) = Dependencies();
            return new(Imports(), paths, factory, progress, Logger, clock);
        }

        public DownloadImportCoordinator Imports()
        {
            var (paths, factory, _, youtube, videos, queue) = Dependencies();
            return new(youtube, videos, new DownloadCoordinator(), paths, factory, queue, Options.Create(new StorageOptions { MinimumFreeSpaceBytes = 0 }));
        }

        public YoutubeDownloadService Youtube() => Dependencies().Item4;
        public string File(string name) => Path.Combine(root, name);

        private (AppPaths, TestDatabase, DownloadProgressStore, YoutubeDownloadService, DownloadedVideoStorage, JobQueue) Dependencies()
        {
            var paths = new AppPaths(Path.Combine(root, "data"));
            var progress = new DownloadProgressStore();
            var youtube = new YoutubeDownloadService(Runner, paths, configuration);
            var videos = new DownloadedVideoStorage(paths, configuration);
            // Never started: what is asked here is what enters the queue.
            var queue = new JobQueue(database, [], progress, configuration, NullLogger<JobQueue>.Instance);
            return (paths, database, progress, youtube, videos, queue);
        }

        public ValueTask DisposeAsync()
        {
            Directory.Delete(root, recursive: true);
            return ValueTask.CompletedTask;
        }
    }

    private sealed class StubRunner : IExternalProcessRunner
    {
        public List<string> Urls { get; } = [];
        public List<string[]> Commands { get; } = [];
        public string? FailureUrl { get; set; }
        public Action? LookedUp { get; set; }

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> args, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var arguments = args.ToArray();
            Commands.Add(arguments);
            if (!arguments.Contains("--dump-single-json")) return Task.FromResult(new ProcessResult(0, "runtime", ""));
            var url = arguments[^1];
            Urls.Add(url);
            LookedUp?.Invoke();
            if (url == FailureUrl) throw new InvalidOperationException("Falha simulada de metadados.");
            return Task.FromResult(new ProcessResult(0, JsonSerializer.Serialize(new
            {
                id = url == YoutubeUrl ? "ABCDEFGHIJK" : "ABCDEF",
                title = "Mídia de teste",
                duration = 20,
                webpage_url = url,
            }), ""));
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> args, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            Commands.Add(args.ToArray());
            throw new NotSupportedException("Os testes de lote não fazem downloads externos.");
        }
    }
}
