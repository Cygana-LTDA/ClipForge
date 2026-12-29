using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>What stays and what goes when a job ends, by what the program says of its kind (docs/index.html#fila-tipos). Only the work is of the test.</summary>
public sealed class JobEndingTests : IClassFixture<AnimationLintQueueTests.Started>, IDisposable
{
    private readonly AnimationSandbox sandbox = new();

    public void Dispose() => sandbox.Dispose();

    private async Task<Job> SavedAsync(Job job, params object[] rows)
    {
        await using var db = sandbox.Factory.CreateDbContext();
        db.AddRange([job, .. rows]);
        await db.SaveChangesAsync();
        return job;
    }

    private async Task<T?> ReadAsync<T>(Guid id) where T : class
    {
        await using var db = sandbox.Factory.CreateDbContext();
        return await db.FindAsync<T>(id);
    }

    [Fact]
    public async Task The_screen_still_reads_how_a_download_ended_and_the_others_leave_it()
    {
        var kinds = JobTestSupport.All.Select(job => job.Kind).Where(JobKinds.IsDownload).ToArray();
        Assert.Equal(3, kinds.Length);
        foreach (var kind in kinds.Append(JobKinds.SourcePieces))
        {
            Assert.Equal(kind == JobKinds.SourcePieces ? null : "completed", await StageAsync(kind, (_, _) => Task.CompletedTask));
            Assert.Equal(kind == JobKinds.SourcePieces ? null : "failed", await StageAsync(kind, (_, _) => throw new InvalidOperationException("sem rede")));
        }

        async Task<string?> StageAsync(string kind, Func<JobQueue, CancellationToken, Task> work)
        {
            var job = await SavedAsync(Job.Create(kind));
            await JobTestSupport.FinishAsync(sandbox, job, (queue, _, ct) =>
            {
                sandbox.Progress.Set(job.Id, new("downloading", 40, null, null, null, null));
                return work(queue, ct);
            });
            return sandbox.Progress.Get(job.Id)?.Stage;
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task A_cancelled_download_takes_what_it_made_and_leaves_a_video_that_was_already_there(bool running)
    {
        var (paths, videos) = (JobTestSupport.Service<AppPaths>(), JobTestSupport.Service<DownloadedVideoStorage>());
        foreach (var made in new[] { true, false })
        {
            var id = Guid.NewGuid();
            var video = videos.PathFor(id.ToString("N"));
            await File.WriteAllTextAsync(video, "vídeo");
            var folder = Directory.CreateDirectory(paths.Project(id)).FullName;
            await File.WriteAllTextAsync(Path.Combine(folder, "download-request.json"), "{}");
            if (made) await File.WriteAllTextAsync(Path.Combine(folder, "download-created-source"), video);
            var job = await SavedAsync(Job.Create(JobKinds.Download, id), new Project { Id = id, Name = "Baixado", SourcePath = video });
            await JobTestSupport.CancelAsync(sandbox, job, running);
            Assert.Null(await ReadAsync<Project>(id));
            Assert.False(Directory.Exists(folder));
            Assert.Equal(!made, File.Exists(video));
        }

        var audio = await SavedAsync(Job.Create(JobKinds.DownloadAudio));
        var sound = AudioDownloadPayload.OutputPath(paths, audio.Id);
        Directory.CreateDirectory(Path.GetDirectoryName(sound)!);
        await File.WriteAllTextAsync(sound, "metade");
        await JobTestSupport.CancelAsync(sandbox, audio, running);
        Assert.False(File.Exists(sound));
    }

    [Fact]
    public async Task A_failed_render_marks_its_cut_and_not_one_that_was_edited_again()
    {
        var (asked, newer) = (Guid.NewGuid(), Guid.NewGuid());
        foreach (var current in new[] { asked, newer })
        {
            var clip = new Clip { Id = Guid.NewGuid(), ProjectId = Guid.NewGuid(), Title = "Corte", Status = "rendering", CurrentEditRevisionId = current };
            var job = Job.Create(JobKinds.Render, null, clip.Id);
            job.EditRevisionId = asked;
            await SavedAsync(job, clip);
            await JobTestSupport.FinishAsync(sandbox, job, (_, _, _) => throw new InvalidOperationException("o disco encheu"));
            var kept = (await ReadAsync<Clip>(clip.Id))!;
            Assert.Equal(current == asked ? ("failed", "o disco encheu") : ("rendering", null), (kept.Status, kept.ErrorMessage));
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task A_cancelled_render_lets_its_cut_be_asked_again(bool running)
    {
        var (asked, newer) = (Guid.NewGuid(), Guid.NewGuid());
        // Edited after it was asked, the cut is a draft again, and stays one whatever happens to the render of the edit before.
        foreach (var (current, status, video, expected) in new[]
            { (asked, "queued", null, "cancelled"), (asked, "queued", "pronto.mp4", "completed"), (newer, "draft", null, "draft") })
        {
            var clip = new Clip { Id = Guid.NewGuid(), ProjectId = Guid.NewGuid(), Title = "Corte", Status = status, OutputPath = video, CurrentEditRevisionId = current };
            var job = Job.Create(JobKinds.Render, null, clip.Id);
            job.EditRevisionId = asked;
            await SavedAsync(job, clip);
            await JobTestSupport.CancelAsync(sandbox, job, running);
            Assert.Equal((expected, null), await StateAsync(clip.Id));
        }
    }

    [Theory]
    [InlineData(null)]
    [InlineData("antes.mp4")]
    public async Task A_cut_edited_while_its_old_render_ran_stays_a_draft_when_that_one_is_cancelled(string? video)
    {
        var (asked, newer) = (Guid.NewGuid(), Guid.NewGuid());
        var clip = new Clip { Id = Guid.NewGuid(), ProjectId = Guid.NewGuid(), Title = "Corte", Status = "queued", OutputPath = video, CurrentEditRevisionId = asked };
        var job = Job.Create(JobKinds.Render, null, clip.Id);
        job.EditRevisionId = asked;
        await SavedAsync(job, clip);
        await JobTestSupport.CancelAsync(sandbox, job, async db =>
        {
            (await db.Clips.FirstAsync(row => row.Id == clip.Id)).Status = "rendering";
            await db.SaveChangesAsync();
            await using var editor = sandbox.Factory.CreateDbContext();
            var edited = await editor.Clips.FirstAsync(row => row.Id == clip.Id);
            (edited.CurrentEditRevisionId, edited.OutputPath, edited.Status) = (newer, null, "draft");
            await editor.SaveChangesAsync();
        });
        var kept = (await ReadAsync<Clip>(clip.Id))!;
        Assert.Equal(("draft", null, newer), (kept.Status, kept.OutputPath, kept.CurrentEditRevisionId));
    }

    [Fact]
    public async Task A_cut_that_an_older_version_left_waiting_for_a_cancelled_render_is_released_at_the_start()
    {
        var cuts = new List<(Clip Clip, string Expected)>();
        foreach (var (clipStatus, video, jobStatus, expected) in new[]
        {
            ("queued", null, JobStatus.Cancelled, "cancelled"), ("rendering", null, JobStatus.Cancelled, "cancelled"),
            ("queued", "pronto.mp4", JobStatus.Cancelled, "completed"), ("queued", null, JobStatus.Queued, "queued"), ("draft", null, JobStatus.Cancelled, "draft"),
        })
        {
            var clip = new Clip { Id = Guid.NewGuid(), ProjectId = Guid.NewGuid(), Title = "Corte", Status = clipStatus, OutputPath = video };
            var render = Job.Create(JobKinds.Render, null, clip.Id);
            render.Status = jobStatus;
            await SavedAsync(render, clip);
            cuts.Add((clip, expected));
        }
        await JobTestSupport.StartAsync(sandbox, JobKinds.Render);
        foreach (var (clip, expected) in cuts) Assert.Equal((expected, null), await StateAsync(clip.Id));
    }

    private async Task<(string Status, string? Error)> StateAsync(Guid id) => await ReadAsync<Clip>(id) is { } clip ? (clip.Status, clip.ErrorMessage) : default;

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task The_bar_of_a_cut_walks_with_the_frames_that_were_drawn(bool edited)
    {
        var project = new Project { Id = Guid.NewGuid(), Name = "Gravação", SourcePath = "fonte.mp4", DurationSeconds = 10 };
        var clip = new Clip { Id = Guid.NewGuid(), ProjectId = project.Id, Title = "Corte", StartSeconds = 1.234, EndSeconds = 3.234, SubtitlesEnabled = false };
        var job = Job.Create(JobKinds.Render, project.Id, clip.Id);
        job.Progress = 5;       // where the queue puts a job that starts
        object[] rows = [project, clip];
        if (edited)
        {
            var edit = new EditDocument(1, 1.234, 3.234, new(), new(), new(false, []));
            var revision = new EditRevision { Id = Guid.NewGuid(), ClipId = clip.Id, DocumentJson = JsonSerializer.Serialize(edit, new JsonSerializerOptions(JsonSerializerDefaults.Web)) };
            job.EditRevisionId = revision.Id;
            rows = [.. rows, revision];
        }
        await SavedAsync(job, rows);
        var runner = new HalfDrawn(async () => (await ReadAsync<Job>(job.Id))!.Progress);
        var render = new ClipRenderJob(JobTestSupport.Service<AppPaths>(), new(runner), new(new(runner)), NullLogger<ClipRenderJob>.Instance);

        await using var db = sandbox.Factory.CreateDbContext();
        var mine = await db.Jobs.SingleAsync(one => one.Id == job.Id);
        await Assert.ThrowsAsync<IOException>(() => render.Definition.RunAsync!(db, mine, default));

        Assert.Equal([5, 47], runner.Seen);     // half of the way from 5 to 90, and the rest is of the check of the file
        // Three decimals of a second reach the cut as they were asked.
        Assert.Equal(("1.234", "2"), (runner.After("-ss"), runner.After("-t")));
    }

    /// <summary>Says that half of the 120 frames are ready, waits until the bar moved, and stops there.</summary>
    private sealed class HalfDrawn(Func<Task<int>> bar) : IExternalProcessRunner
    {
        private string[] asked = [];
        internal List<int> Seen { get; } = [];
        internal string After(string name) => asked[Array.IndexOf(asked, name) + 1];

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            executable == "ffprobe" ? Task.FromResult(new ProcessResult(0, "{}", "")) : throw new IOException("sem andamento");

        public async Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            asked = [.. arguments];
            Seen.Add(await bar());
            onStandardOutput!("frame=60");
            while (await bar() == Seen[0]) await Task.Delay(5, ct);
            Seen.Add(await bar());
            throw new IOException("parou no meio");
        }
    }

    [Fact]
    public async Task An_export_that_failed_keeps_its_pieces_and_one_that_was_cancelled_does_not()
    {
        foreach (var fails in new[] { true, false })
        {
            var project = Guid.NewGuid();
            var piece = Path.Combine(JobTestSupport.Service<AppPaths>().Project(project), "sequence-review", "pieces", "etiqueta", "v000.mov");
            Directory.CreateDirectory(Path.GetDirectoryName(piece)!);
            await File.WriteAllTextAsync(piece, "pronto");
            var job = Job.Create(JobKinds.SequenceReview, project);
            await SavedAsync(job, new SequenceReviewWork { JobId = job.Id, RevisionId = Guid.NewGuid(), RequestId = Guid.NewGuid(), Signature = "etiqueta" });
            if (fails) await JobTestSupport.FinishAsync(sandbox, job, (_, _, _) => throw new InvalidOperationException("parou"));
            else await JobTestSupport.CancelAsync(sandbox, job, running: true);
            Assert.Equal(fails ? JobStatus.Failed : JobStatus.Cancelled, (await ReadAsync<Job>(job.Id))!.Status);
            Assert.Equal(fails, File.Exists(piece));
        }
    }
}
