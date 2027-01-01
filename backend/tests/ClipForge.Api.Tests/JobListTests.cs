using System.Net;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Motion;
using ClipForge.Api.Services.Scheduling;
using ClipForge.Api.Services.VerticalAds;
using ClipForge.Core;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

/// <summary>What <c>GET /api/jobs</c> answers (docs/index.html#api-trabalhos), with the kinds as the program describes them.</summary>
public sealed class JobListTests : IAsyncLifetime
{
    private static readonly DateTimeOffset Start = new(2027, 1, 1, 9, 0, 0, TimeSpan.Zero);
    private readonly AnimationSandbox sandbox = new();
    private readonly SchedulerSandbox machine = new();
    private WebApplication app = null!;
    private HttpClient client = null!;

    public async Task InitializeAsync()
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = sandbox.Folder, EnvironmentName = "Testing" });
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Logging.ClearProviders();
        builder.Services.AddSingleton<IDbContextFactory<AppDbContext>>(sandbox.Factory).AddSingleton(sandbox.Progress).AddSingleton(machine.Create()).AddSingleton<JobList>().AddSingleton<JobQueue>();
        foreach (var kind in JobTestSupport.All) builder.Services.AddSingleton(kind);
        app = builder.Build();
        app.MapJobEndpoints();
        await app.StartAsync();
        client = new() { BaseAddress = new(app.Urls.Single()) };
    }

    public async Task DisposeAsync()
    {
        client.Dispose();
        await app.DisposeAsync();
        machine.Dispose();
        sandbox.Dispose();
    }

    private async Task SaveAsync(params object[] rows)
    {
        await using var db = sandbox.Factory.CreateDbContext();
        db.AddRange(rows);
        await db.SaveChangesAsync();
    }

    private static Job At(Job job, int minute, string status = JobStatus.Queued)
    {
        (job.Status, job.CreatedAt) = (status, Start.AddMinutes(minute));
        if (status != JobStatus.Queued) job.StartedAt = job.CreatedAt;
        if (status is JobStatus.Completed or JobStatus.Failed or JobStatus.Cancelled) job.CompletedAt = job.CreatedAt;
        return job;
    }

    private async Task<JobDto[]> ReadAsync(string query = "")
    {
        using var answer = await client.GetAsync("/api/jobs" + query);
        var text = await answer.Content.ReadAsStringAsync();
        Assert.True(answer.StatusCode == HttpStatusCode.OK, text);
        return JsonSerializer.Deserialize<JobDto[]>(text, JsonSerializerOptions.Web)!;
    }

    [Fact]
    public async Task Every_kind_that_is_queued_or_running_appears_with_the_project_it_is_of()
    {
        var recorded = new Project { Id = Guid.NewGuid(), Name = "Gravação" };
        var production = new ProductionProject { Id = Guid.NewGuid(), Status = "draft" };
        var animation = await JobTestSupport.Service<AnimationStore>().CreateAsync("Mapa", default);
        var carousel = (await JobTestSupport.Service<MotionStore>().CreateAsync("Cartões", new MotionDocument(MotionDocument.ContractName, 1, 60, "#111111", []), default)).Project;
        var ad = Path.Combine(JobTestSupport.Service<VerticalAdWorkspaceStore>().WorkspaceRoot, "anuncio-" + Guid.NewGuid().ToString("N")[..8]);
        Directory.CreateDirectory(ad);
        await SaveAsync(recorded, production, Brief(1, "Antes"), Brief(2, "Como funciona"));

        JobProject ofRecorded = new("recorded", recorded.Id.ToString(), "Gravação"), ofProduction = new("production", production.Id.ToString(), "Como funciona");
        // How each module keeps the link of its jobs: who adds a kind says here which project its jobs are of.
        var links = new Dictionary<string, (JobProject? Project, Func<Job, Task> LinkAsync)>
        {
            [JobKinds.Transcribe] = (ofRecorded, OfRow), [JobKinds.Download] = (ofRecorded, OfRow), [JobKinds.SequenceReview] = (ofRecorded, OfRow), [JobKinds.SourcePieces] = (ofRecorded, OfRow),
            // The cuts of old databases name only the cut.
            [JobKinds.Render] = (ofRecorded, async job =>
            {
                job.ClipId = Guid.NewGuid();
                await SaveAsync(new Clip { Id = job.ClipId.Value, ProjectId = recorded.Id, Title = "Corte", SequenceNumber = job.CreatedAt.Minute });
            }),
            [JobKinds.Narrate] = (ofProduction, job => SaveAsync(new NarrationWork { JobId = job.Id, ProductionProjectId = production.Id, RegenerateParagraphIdsJson = "[]" })),
            [JobKinds.NarrationTranscribe] = (ofProduction, job => SaveAsync(new NarrationTranscriptionWork { JobId = job.Id, ProductionProjectId = production.Id })),
            [JobKinds.NarrativeRender] = (ofProduction, async job =>
            {
                var revision = new TimelineRevision { Id = Guid.NewGuid(), ProductionProjectId = production.Id, Number = job.CreatedAt.Minute, DocumentJson = "{}", DocumentSha256 = new('a', 64) };
                await SaveAsync(revision, new TimelineWork { JobId = job.Id, RevisionId = revision.Id, Mode = "final" });
            }),
            [JobKinds.AnimationRender] = (new("animation", animation.Id.ToString(), "Mapa"), OfAnimation), [JobKinds.AnimationLint] = (new("animation", animation.Id.ToString(), "Mapa"), OfAnimation),
            [JobKinds.MotionRender] = (new("carousel", carousel.Id.ToString(), "Cartões"), job => MotionStore.WriteAsync(
                Path.Combine(JobTestSupport.Service<MotionStore>().RenderPath(job.Id), "request.json"), new MotionRenderRequest(carousel.Id, carousel.RevisionId), default)),
            [JobKinds.VerticalAdMusic] = (new("vertical_ad", Path.GetFileName(ad), Path.GetFileName(ad)), job => SaveAsync(new VerticalAdMusicWork
            {
                JobId = job.Id, Slug = Path.GetFileName(ad), EditRelativePath = "e", WorkRelativePath = "w", TrackId = "t", OutputName = "o", OutputRelativePath = "o", IdempotencyKey = job.Id.ToString(), Fingerprint = "f",
            })),
            [JobKinds.DownloadAudio] = (null, _ => Task.CompletedTask), [JobKinds.DownloadReference] = (null, _ => Task.CompletedTask),
            [JobKinds.NarrationTest] = (null, _ => Task.CompletedTask), [JobKinds.NarrationTestTranscribe] = (null, _ => Task.CompletedTask),
        };
        var expected = new List<(Guid, string, string, JobProject?)>();
        var minute = 0;
        foreach (var status in new[] { JobStatus.Running, JobStatus.Queued })
            foreach (var kind in JobTestSupport.All.Where(kind => kind.Retired is null).Select(kind => kind.Kind))
            {
                Assert.True(links.TryGetValue(kind, out var link), $"{kind} não está em «links»: diga de que projeto são os trabalhos dele");
                var job = At(Job.Create(kind), ++minute, status);
                await link.LinkAsync(job);
                await SaveAsync(job);
                expected.Add((job.Id, kind, status, link.Project));
            }
        // One whose link is gone, one that cannot be read and one of another version of the program are in the list too.
        var broken = At(Job.Create(JobKinds.MotionRender), ++minute);
        await MotionStore.WriteAsync(Path.Combine(JobTestSupport.Service<MotionStore>().RenderPath(broken.Id), "request.json"), "não é um pedido", default);
        foreach (var job in new[] { broken, At(Job.Create(JobKinds.AnimationRender), ++minute), At(Job.Create(JobKinds.Transcribe, Guid.NewGuid()), ++minute), At(Job.Create("de outra versão"), ++minute) })
        {
            await SaveAsync(job);
            expected.Add((job.Id, job.Kind, job.Status, null));
        }

        Assert.Equal(expected, (await ReadAsync()).Select(job => (job.Id, job.Kind, job.Status, job.Project)));
        Assert.Equal(expected.Where(job => job.Item4 == ofProduction), (await ReadAsync($"?projectId={production.Id}")).Select(job => (job.Id, job.Kind, job.Status, job.Project)));
        // The same that who reads one job gets.
        using var one = await client.GetAsync($"/api/jobs/{expected[0].Item1}");
        Assert.Equal(expected[0].Item4, JsonSerializer.Deserialize<JobDto>(await one.Content.ReadAsStringAsync(), JsonSerializerOptions.Web)!.Project);

        ProductionRevision Brief(int number, string title) => new() { Id = Guid.NewGuid(), ProductionProjectId = production.Id, Number = number, Title = title, Language = "pt-BR", Audience = "a", Format = "16:9", ArtifactSha256 = new('a', 64) };
        Task OfRow(Job job) { job.ProjectId = recorded.Id; return Task.CompletedTask; }
        Task OfAnimation(Job job) => AnimationStore.WriteAsync(Path.Combine(JobTestSupport.Service<AnimationStore>().RenderPath(job.Id), "request.json"),
            new AnimationRenderRequest(animation.Id, Guid.NewGuid(), "draft", Start), default);
    }

    /// <summary>The order of the machine is not the order of arrival, and a job that has no place there yet waits for one of ClipForge itself.</summary>
    [Fact]
    public async Task The_queue_is_told_in_the_order_it_runs_each_with_why_it_waits()
    {
        Job running = At(Job.Create(JobKinds.Render), 5, JobStatus.Running), inside = At(Job.Create(JobKinds.Render), 1), last = At(Job.Create(JobKinds.Render), 2),
            longer = At(Job.Create(JobKinds.SequenceReview), 3), sooner = At(Job.Create(JobKinds.SequenceReview), 4);
        await SaveAsync(last, sooner, running, longer, inside);
        Ticket(longer, 600, "na fila atrás de 1 trabalho(s)");
        Ticket(sooner, 5, null);
        const string other = "Esperando outro trabalho do ClipForge terminar.";
        Assert.Equal([(running.Id, null), (sooner.Id, "Esperando a vez no computador."), (longer.Id, "Esperando a vez no computador: há 1 trabalho na frente."), (inside.Id, other), (last.Id, other)],
            (await ReadAsync()).Select(job => (job.Id, job.WaitReason)));

        void Ticket(Job job, double seconds, string? waits)
        {
            Directory.CreateDirectory(machine.Queue);
            var moment = job.CreatedAt.ToUnixTimeMilliseconds() * 1_000_000;
            File.WriteAllText(Path.Combine(machine.Queue, $"{moment:D20}-1-long-{moment:D20}-1.job.json"), JsonSerializer.Serialize(new
            {
                schema = SidecarInfo.Schema, version = SidecarInfo.Version, state = MachineJob.Waiting, source = MachineScheduler.Source, estimateS = seconds,
                description = JobWaitReasons.Describe(job.Kind, job.Id), waitReason = waits,
            }));
        }
    }

    [Fact]
    public async Task What_ended_comes_only_when_asked_and_a_filter_that_does_not_exist_is_refused()
    {
        Guid mine = Guid.NewGuid(), others = Guid.NewGuid();
        await SaveAsync(new Project { Id = mine, Name = "Meu" }, new Project { Id = others, Name = "Outro" });
        var queued = At(Job.Create(JobKinds.Transcribe, mine), 0);
        var ended = Enumerable.Range(1, 6).Select(at => At(Job.Create(at % 2 == 0 ? JobKinds.Render : JobKinds.Transcribe, at > 3 ? others : mine), at, at == 6 ? JobStatus.Failed : JobStatus.Completed)).ToArray();
        await SaveAsync([queued, .. ended]);

        await AssertAsync("", queued);
        await AssertAsync("?status=completed", ended[4], ended[3], ended[2], ended[1], ended[0]);
        await AssertAsync("?status=queued&status=completed&status=failed&limit=2", queued, ended[5], ended[4]);
        await AssertAsync("?status=completed&kind=render", ended[3], ended[1]);
        // The limit counts the jobs of the project, also when the newest are of another.
        await AssertAsync($"?status=completed&projectId={mine}&limit=2", ended[2], ended[1]);
        await AssertAsync($"?projectId={Guid.NewGuid()}");

        await RefusedAsync("?status=parado", "«parado»", JobList.Statuses);
        await RefusedAsync("?kind=render&kind=filme", "«filme»", [.. JobTestSupport.All.Select(job => job.Kind).Order(StringComparer.Ordinal)]);
        await RefusedAsync("?projectId=", "projectId", null);
        await RefusedAsync("?limit=0", "1 a 200", null);

        async Task AssertAsync(string query, params Job[] jobs) => Assert.Equal(jobs.Select(job => job.Id), (await ReadAsync(query)).Select(job => job.Id));
        async Task RefusedAsync(string query, string says, string[]? accepted)
        {
            using var answer = await client.GetAsync("/api/jobs" + query);
            using var body = JsonDocument.Parse(await answer.Content.ReadAsStringAsync());
            Assert.Equal((HttpStatusCode.BadRequest, "invalid_job_filter"), (answer.StatusCode, body.RootElement.GetProperty("code").GetString()));
            Assert.Contains(says, body.RootElement.GetProperty("error").GetString());
            Assert.Equal(accepted, body.RootElement.TryGetProperty("accepted", out var list) ? list.EnumerateArray().Select(name => name.GetString()!).ToArray() : null);
        }
    }
}
