using ClipForge.Api.Models;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Jobs;
using ClipForge.Core.Animation;
using ClipForge.Core.Audio;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

/// <summary>
/// Renders long enough to be interrupted (docs/index.html#animacao-retomada): the folder of finished chunks across jobs,
/// time and disk limits per format, and the cleanup. The renderer is simulated; which chunk is reused is its own decision,
/// tested in <c>animation/render/test/unit/resume.test.mjs</c>.
/// </summary>
public sealed class AnimationLongRenderTests(AnimationLongRenderTests.Saved saved) : IClassFixture<AnimationLongRenderTests.Saved>
{
    /// <summary>A database with a first project, made once for the file: creating it is not what the tests check. Each test saves its own revision:
    /// the runner times a slow test twice over the same fixture, and a revision the first pass rendered has nothing left to resume.</summary>
    public sealed class Saved : IDisposable
    {
        internal AnimationSandbox Sandbox { get; } = new();
        public Saved() => Sandbox.SavedAsync(400).GetAwaiter().GetResult();
        public void Dispose() => Sandbox.Dispose();
    }

    private const string Chunk = "chunk-0000.mp4";

    [Fact]
    public async Task Finished_chunks_survive_a_cancellation_and_the_next_job_gets_them_until_it_completes()
    {
        var sandbox = saved.Sandbox;
        var (project, revision) = await sandbox.SavedAsync(400);
        var first = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        var chunks = sandbox.Store.RenderChunksPath(revision.Id, "draft");
        var before = sandbox.Processes.Limits.Count;                // of another pass over the same fixture
        var started = new TaskCompletionSource();
        sandbox.Processes.Renderer = async (_, _, _, ct) =>
        {
            await File.WriteAllTextAsync(Path.Combine(chunks, Chunk), "pronto", CancellationToken.None);
            started.SetResult();
            await Task.Delay(Timeout.Infinite, ct);
            return 0;
        };
        using var cancellation = new CancellationTokenSource();
        var running = sandbox.Renderer.ProcessAsync(first.Id, cancellation.Token);
        await started.Task.WaitAsync(TimeSpan.FromSeconds(10));
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => running);
        Assert.False(Directory.Exists(sandbox.Renderer.WorkDirectory(first.Id)));
        Assert.True(File.Exists(Path.Combine(chunks, Chunk)));

        await sandbox.SetStatusAsync(first.Id, Models.JobStatus.Cancelled);
        sandbox.Processes.Renderer = async (input, stdout, stderr, ct) =>
        {
            Assert.True(File.Exists(Path.Combine(chunks, Chunk)));
            await FakeAnimationProcesses.CompleteAsync(input, line => stdout(line.Replace("\"elapsedMs\":42", "\"elapsedMs\":42,\"resumed\":{\"chunks\":1,\"frames\":300}")), stderr, ct);
            return 0;
        };
        var second = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        Assert.NotEqual(first.Id, second.Id);
        var meter = JobMemoryTests.Listen();
        await sandbox.Renderer.ProcessAsync(second.Id, default);
        Assert.True(meter.Reused);                                  // the reservation of a whole render is not lowered by its end
        await sandbox.SetStatusAsync(second.Id, Models.JobStatus.Completed);

        Assert.Equal([chunks, chunks], sandbox.Processes.Limits.Skip(before).Select(call => call.ResumeDir));
        Assert.False(Directory.Exists(chunks));
        Assert.Equal(300, (await sandbox.Renderer.GetStatusAsync(second.Id, default))!.Output!.ResumedFrames);
    }

    [Fact]
    public async Task The_estimate_of_a_render_follows_its_length_and_leaves_out_the_chunks_already_done()
    {
        Assert.InRange(AnimationRendering.RenderEstimate(18_710, 0), 330, 360);
        Assert.InRange(AnimationRendering.RenderEstimate(18_710, 30), 160, 200);        // measured: 180 s for the other 33
        Assert.True(AnimationRendering.RenderEstimate(400, 9) > 0);

        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(400);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        Assert.Equal(AnimationRendering.RenderEstimate(400, 0), await sandbox.Renderer.RenderEstimateAsync(job.Id, default));
        var chunks = sandbox.Store.RenderChunksPath(revision.Id, "draft");
        Directory.CreateDirectory(chunks);
        await File.WriteAllTextAsync(Path.Combine(chunks, "chunk-0000.json"), "{}");
        await File.WriteAllTextAsync(Path.Combine(chunks, "chunk-0001.mp4"), "sem recibo");
        Assert.Equal(AnimationRendering.RenderEstimate(400, 1), await sandbox.Renderer.RenderEstimateAsync(job.Id, default));
        Assert.Null(await sandbox.Renderer.RenderEstimateAsync(Guid.NewGuid(), default));
    }

    [Fact]
    public async Task A_failed_renderer_keeps_the_chunks_a_refused_video_does_not_and_a_single_chunk_is_never_resumed()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(400);
        var chunks = sandbox.Store.RenderChunksPath(revision.Id, "draft");
        sandbox.Processes.Renderer = async (_, _, _, ct) =>
        {
            await File.WriteAllTextAsync(Path.Combine(chunks, Chunk), "pronto", ct);
            return 1;
        };
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.ProcessAsync(job.Id, default));
        Assert.True(File.Exists(Path.Combine(chunks, Chunk)));

        sandbox.Processes.Renderer = FakeAnimationProcesses.CompleteAsync;
        sandbox.Processes.Probe = input => FakeAnimationProcesses.ProbeJson(input, frames: 399);
        var error = await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.ProcessAsync(job.Id, default));
        Assert.Equal("render.probe_mismatch", error.Failure.Code);
        Assert.False(Directory.Exists(chunks));

        sandbox.Processes.Probe = input => FakeAnimationProcesses.ProbeJson(input);
        var (other, small) = await sandbox.SavedAsync(300);
        var one = await sandbox.Renderer.CreateAsync(other.Id, small.Id, "draft", default);
        await sandbox.Renderer.ProcessAsync(one.Id, default);
        Assert.Null(sandbox.Processes.Limits[^1].ResumeDir);
        var result = await File.ReadAllTextAsync(Path.Combine(sandbox.Store.RenderPath(one.Id), "result.json"));
        Assert.DoesNotContain("resumedFrames", result);
    }

    [Fact]
    public async Task Leftovers_are_pruned_by_age_and_count_and_unknown_folders_stay()
    {
        using var sandbox = new AnimationSandbox();
        string Left(string folder, double days)
        {
            Directory.CreateDirectory(folder);
            File.WriteAllText(Path.Combine(folder, "x"), "x");
            Directory.SetLastWriteTimeUtc(folder, DateTime.UtcNow.AddDays(-days));
            return folder;
        }
        string Chunks(double days) => Left(sandbox.Store.RenderChunksPath(Guid.NewGuid(), "delivery"), days);
        var kept = new[]
        {
            Chunks(1), Chunks(2), Left(Path.Combine(sandbox.Store.RenderChunksRoot, "nota"), 90),
            Left(Path.Combine(sandbox.Store.ScratchRoot, "agora"), 0.1), Left(Path.Combine(sandbox.Store.RenderPath(Guid.NewGuid()), "work"), 0.1),
        };
        var gone = new[]
        {
            Chunks(3), Chunks(8), Left(Path.Combine(sandbox.Store.ScratchRoot, "velho"), 2),
            Left(Path.Combine(sandbox.Store.RenderPath(Guid.NewGuid()), "work"), 2), Left(Path.Combine(sandbox.Store.RenderPath(Guid.NewGuid()), "audio"), 2),
        };
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        await sandbox.Renderer.ProcessAsync(job.Id, default);
        Assert.All(kept, folder => Assert.True(Directory.Exists(folder), folder));
        Assert.All(gone, folder => Assert.False(Directory.Exists(folder), folder));
    }

    [Fact]
    public async Task A_long_horizontal_gets_time_in_proportion_and_is_refused_when_the_disk_is_short()
    {
        using var sandbox = AnimationHorizontalTests.Sandbox();
        var frames = Enumerable.Repeat(900, 8).ToArray();
        var (project, revision) = await AnimationHorizontalTests.SavedAsync(sandbox, frames);
        sandbox.Renderer.FreeBytes = _ => 1_500_000_000;
        var refused = await Assert.ThrowsAsync<AnimationEnvironmentException>(() =>
            sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default));
        Assert.Equal("environment.disk_space", refused.Code);
        // 7 200 frames × 70 KB, twice (chunks and video, no audio), plus the reserve.
        Assert.Contains("até 2,1 GB", refused.Message);
        Assert.Contains("há 1,5 GB livres", refused.Message);
        Assert.Contains("Libere pelo menos 0,6 GB", refused.Hint);
        Assert.Equal(0, sandbox.Processes.RendererCalls); // before the lint, which takes minutes

        sandbox.Renderer.FreeBytes = _ => 3_000_000_000;
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        // The disk filled up while the job waited in the queue. Who asks again gets this job, but not while it is being cancelled: that one is refused as at first.
        sandbox.Renderer.FreeBytes = _ => 0;
        Assert.Equal(job.Id, (await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default)).Id);
        await SetAsync(JobStatus.Running, JobQueue.CancelRequestedMessage);
        Assert.Equal("environment.disk_space", (await Assert.ThrowsAsync<AnimationEnvironmentException>(() =>
            sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default))).Code);
        await SetAsync(JobStatus.Queued, null);
        var late = await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.ProcessAsync(job.Id, default));
        Assert.Equal("environment.disk_space", late.Failure.Code);
        sandbox.Renderer.FreeBytes = _ => 3_000_000_000;
        await sandbox.Renderer.ProcessAsync(job.Id, default);
        Assert.Equal([TimeSpan.FromMinutes(20 * 4 / 3d), TimeSpan.FromMinutes(40)], sandbox.Processes.Limits.Select(call => call.Timeout));

        async Task SetAsync(string status, string? message)
        {
            await using var db = sandbox.Factory.CreateDbContext();
            await db.Jobs.Where(item => item.Id == job.Id).ExecuteUpdateAsync(set => set.SetProperty(item => item.Status, status).SetProperty(item => item.ErrorMessage, message));
        }
    }

    [Fact]
    public async Task The_vertical_keeps_its_limits_and_never_measures_the_disk()
    {
        using var sandbox = new AnimationSandbox();
        sandbox.Renderer.FreeBytes = _ => throw new InvalidOperationException("O vertical não mede o disco.");
        var (project, revision) = await sandbox.SavedAsync(Enumerable.Repeat(900, 6).ToArray());
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        await sandbox.Renderer.ProcessAsync(job.Id, default);
        Assert.Equal([TimeSpan.FromMinutes(20), TimeSpan.FromMinutes(30)], sandbox.Processes.Limits.Select(call => call.Timeout));
    }

    [Fact]
    public void The_budget_of_twenty_minutes_counts_what_is_already_on_the_disk()
    {
        const int Frames = 36_000;
        Assert.Equal(36_000L * 70_000 * 3 + 1200L * 480_000, AnimationDiskBudget.Render(Frames, true, 0, 0));
        Assert.Equal(36_000L * 70_000 * 2 + 1_000L * 600_000 - 5_000, AnimationDiskBudget.Render(Frames, false, 1_000, 5_000));
        Assert.Equal(TimeSpan.FromMinutes(200), AnimationRendering.LongLimit(AnimationRendering.VideoTimeout, Frames));
    }

    [Fact]
    public async Task The_ducking_curve_written_in_blocks_is_the_whole_curve()
    {
        // Speech across the borders of the blocks: 4096 samples in the curve, one second in the file.
        AnimationSpeechRegion[] regions = [new(0.05, 0.9), new(1.4, 1.99), new(2.5, 2.6)];
        const int Samples = 150_000;
        var expected = Enumerable.Range(0, Samples).Select(i => (float)AnimationDucking.GainAt(i / 48000d, regions)).ToArray();
        Assert.Equal(expected, AnimationDucking.Envelope(regions, Samples, 48000));
        var part = new float[60_000];
        AnimationDucking.Fill(part, 70_001, regions, 48000);
        Assert.Equal(expected.AsSpan(70_001, 60_000).ToArray(), part);

        var file = Path.Combine(Directory.CreateTempSubdirectory("clipforge-curve-").FullName, "duck.wav");
        try
        {
            await WavFile.WriteFloatWavAsync(file, expected, default);
            var bytes = await File.ReadAllBytesAsync(file);
            Assert.Equal(44 + Samples * 4, bytes.Length);
            Assert.Equal(expected, System.Runtime.InteropServices.MemoryMarshal.Cast<byte, float>(bytes.AsSpan(44)).ToArray());
        }
        finally { Directory.Delete(Path.GetDirectoryName(file)!, true); }
    }
}
