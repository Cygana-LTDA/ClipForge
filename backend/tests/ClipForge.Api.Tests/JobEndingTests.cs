using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.EntityFrameworkCore;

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
            await JobTestSupport.FinishAsync(sandbox, job, (queue, ct) =>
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
            await JobTestSupport.FinishAsync(sandbox, job, (_, _) => throw new InvalidOperationException("o disco encheu"));
            var kept = (await ReadAsync<Clip>(clip.Id))!;
            Assert.Equal(current == asked ? ("failed", "o disco encheu") : ("rendering", null), (kept.Status, kept.ErrorMessage));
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
            if (fails) await JobTestSupport.FinishAsync(sandbox, job, (_, _) => throw new InvalidOperationException("parou"));
            else await JobTestSupport.CancelAsync(sandbox, job, running: true);
            Assert.Equal(fails ? JobStatus.Failed : JobStatus.Cancelled, (await ReadAsync<Job>(job.Id))!.Status);
            Assert.Equal(fails, File.Exists(piece));
        }
    }
}
