using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class HeavyWorkGateTests
{
    [Fact]
    public async Task Waiting_transcription_gets_released_slot_before_another_render()
    {
        var gate = new HeavyWorkGate(2);
        using var renderOne = await gate.AcquireAsync("render", default);
        var renderTwo = await gate.AcquireAsync("render", default);
        var transcriptionTask = gate.AcquireAsync("transcribe", default);
        var laterRenderTask = gate.AcquireAsync("render", default);

        Assert.False(transcriptionTask.IsCompleted);
        Assert.False(laterRenderTask.IsCompleted);
        renderTwo.Dispose();
        using var transcription = await transcriptionTask.WaitAsync(TimeSpan.FromSeconds(1));
        Assert.False(laterRenderTask.IsCompleted);
        Assert.Equal((1, 1, 1), gate.Snapshot());

        transcription.Dispose();
        using var laterRender = await laterRenderTask.WaitAsync(TimeSpan.FromSeconds(1));
        Assert.Equal((2, 0, 0), gate.Snapshot());
    }

    [Fact]
    public async Task Narration_and_transcription_share_one_speech_reservation()
    {
        var gate = new HeavyWorkGate(2);
        var transcription = await gate.AcquireAsync(JobKinds.Transcribe, default);
        using var simultaneousRender = await gate.AcquireAsync(JobKinds.Render, default);
        var waitingNarration = gate.AcquireAsync(JobKinds.Narrate, default);
        Assert.False(waitingNarration.IsCompleted);
        transcription.Dispose();
        using var narration = await waitingNarration.WaitAsync(TimeSpan.FromSeconds(1));
        Assert.Equal((1, 1, 0), gate.Snapshot());
    }

    [Fact]
    public async Task Cancelled_waiter_never_consumes_a_slot()
    {
        var gate = new HeavyWorkGate(1);
        using var render = await gate.AcquireAsync("render", default);
        using var cancellation = new CancellationTokenSource();
        var waiting = gate.AcquireAsync("transcribe", cancellation.Token);
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => waiting);
        Assert.Equal((1, 0, 0), gate.Snapshot());
    }
}

public sealed class DownloadedVideoStorageCompatibilityTests
{
    [Fact]
    public void Defaults_to_clips_originais_and_still_recognizes_legacy_videos()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-storage-" + Guid.NewGuid());
        try
        {
            var paths = new AppPaths(Path.Combine(root, "data"));
            var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
            var storage = new DownloadedVideoStorage(paths, configuration);

            Assert.Equal(Path.Combine(root, "Clips", "Originais"), storage.Root);
            Assert.True(storage.Contains(Path.Combine(root, "videos", "legacy.mp4")));
            Assert.StartsWith(storage.Root, storage.PathFor("new-source"), StringComparison.OrdinalIgnoreCase);
        }
        finally { if (Directory.Exists(root)) Directory.Delete(root, true); }
    }
}

public sealed class TranscriptionAudioCacheIntegrationTests
{
    [Fact]
    public async Task Reuses_exact_audio_and_invalidates_when_source_content_changes()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-audio-cache-" + Guid.NewGuid());
        Directory.CreateDirectory(root);
        try
        {
            var runner = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
            var media = new MediaService(runner);
            var paths = new AppPaths(Path.Combine(root, "data"));
            var source = Path.Combine(root, "source.mp4");
            await runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i", "color=size=160x90:duration=1",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:v", "libx264", "-c:a", "aac", "-shortest", source], default);
            var project = new ClipForge.Api.Models.Project { Id = Guid.NewGuid(), SourcePath = source };
            var cache = new TranscriptionAudioCache(media, paths, NullLogger<TranscriptionAudioCache>.Instance);

            var first = await cache.GetOrCreateAsync(project, default);
            var second = await cache.GetOrCreateAsync(project, default);
            Assert.False(first.Reused);
            Assert.True(second.Reused);
            Assert.Equal(first.SourceFingerprint, second.SourceFingerprint);
            Assert.Equal(first.AudioPath, second.AudioPath);

            await runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i", "color=size=160x90:duration=1",
                "-f", "lavfi", "-i", "sine=frequency=880:duration=1", "-c:v", "libx264", "-c:a", "aac", "-shortest", source], default);
            var changed = await cache.GetOrCreateAsync(project, default);
            Assert.False(changed.Reused);
            Assert.NotEqual(first.SourceFingerprint, changed.SourceFingerprint);
            Assert.False(File.Exists(first.AudioPath));
        }
        finally { if (Directory.Exists(root)) Directory.Delete(root, true); }
    }
}

public sealed class ClipProductionPipelineTests
{
    [Fact]
    public async Task Persists_successes_reports_partial_failures_and_reuses_request_id()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-production-pipeline-" + Guid.NewGuid());
        Directory.CreateDirectory(root);
        try
        {
            var options = new DbContextOptionsBuilder<AppDbContext>()
                .UseSqlite($"Data Source={Path.Combine(root, "pipeline.db")}").Options;
            await using (var setup = new AppDbContext(options))
            {
                await setup.Database.EnsureCreatedAsync();
                setup.Projects.Add(new Project
                {
                    Id = Guid.Parse("ec40428e-5df3-46ea-8809-68602b9ff089"),
                    Name = "Pipeline",
                    OriginalFileName = "source.mp4",
                    SourcePath = Path.Combine(root, "source.mp4"),
                    DurationSeconds = 120,
                    HasAudio = true
                });
                await setup.SaveChangesAsync();
            }
            var factory = new PipelineDbFactory(options);
            var paths = new AppPaths(Path.Combine(root, "data"));
            var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
            var runner = new FailingProcessRunner();
            var media = new MediaService(runner);
            var queue = new JobQueue(factory, paths, media, new TranscriptService(runner, paths, configuration),
                new TranscriptRevisionService(factory, configuration, NullLogger<TranscriptRevisionService>.Instance),
                new YoutubeDownloadService(runner, paths, configuration), new DownloadedVideoStorage(paths, configuration),
                new TranscriptionAudioCache(media, paths, NullLogger<TranscriptionAudioCache>.Instance),
                new RenderValidationService(media), new DownloadProgressStore(), configuration, NullLogger<JobQueue>.Instance);
            var service = new ClipProductionService(factory, queue);
            var requests = new CreateClipRequest[]
            {
                new("First", 2, 20),
                new("Invalid", 50, 40)
            };

            var first = await service.CreatePipelineAsync(Guid.Parse("ec40428e-5df3-46ea-8809-68602b9ff089"), requests, "same-request", false, default);
            var retry = await service.CreatePipelineAsync(Guid.Parse("ec40428e-5df3-46ea-8809-68602b9ff089"), requests, "same-request", false, default);

            Assert.Single(first.Created);
            Assert.Single(first.Failures);
            Assert.Equal(first.Created[0].Clip.Id, retry.Created[0].Clip.Id);
            await using var verification = new AppDbContext(options);
            Assert.Equal(1, await verification.Clips.CountAsync());
            Assert.Equal(1, await verification.Jobs.CountAsync());
            Assert.Contains("preparation", PipelineTimings.Read((await verification.Jobs.SingleAsync()).StageTimingsJson));
        }
        finally
        {
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            if (Directory.Exists(root)) Directory.Delete(root, true);
        }
    }

    private sealed class PipelineDbFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
        public Task<AppDbContext> CreateDbContextAsync(CancellationToken cancellationToken = default) => Task.FromResult(CreateDbContext());
    }

    private sealed class FailingProcessRunner : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => throw new InvalidOperationException("Unexpected process call.");
        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments,
            Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => throw new InvalidOperationException("Unexpected process call.");
    }
}
