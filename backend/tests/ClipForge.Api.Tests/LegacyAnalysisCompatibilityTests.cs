using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class LegacyAnalysisCompatibilityTests
{
    [Fact]
    public async Task Startup_cancels_legacy_analysis_jobs_without_deleting_the_run()
    {
        var root = Path.Combine(Path.GetTempPath(), $"clipforge-legacy-analysis-{Guid.NewGuid():N}");
        Directory.CreateDirectory(root);
        var database = Path.Combine(root, "clipforge.db");
        var options = new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite($"Data Source={database}").Options;
        var factory = new TestFactory(options);
        var projectId = Guid.NewGuid();
        var revisionId = Guid.NewGuid();
        var runId = Guid.NewGuid();
        var jobId = Guid.NewGuid();

        try
        {
            await using (var setup = new AppDbContext(options))
            {
                await setup.Database.MigrateAsync();
                setup.Projects.Add(new Project
                {
                    Id = projectId,
                    Name = "legacy",
                    SourcePath = "source.mp4",
                    OriginalFileName = "source.mp4"
                });
                setup.TranscriptRevisions.Add(new TranscriptRevision
                {
                    Id = revisionId,
                    ProjectId = projectId,
                    JsonPath = "transcript.json",
                    SrtPath = "transcript.srt",
                    ContentHash = "hash",
                    IsCurrent = true,
                    IsWordAnalysisCompatible = true
                });
                setup.AnalysisRuns.Add(new AnalysisRun
                {
                    Id = runId,
                    ProjectId = projectId,
                    TranscriptRevisionId = revisionId,
                    Status = AnalysisStatuses.Running,
                    AnalysisFingerprint = "legacy-fingerprint"
                });
                setup.Jobs.Add(new Job
                {
                    Id = jobId,
                    Kind = JobKinds.Analyze,
                    Status = JobStatus.Running,
                    AnalysisRunId = runId
                });
                await setup.SaveChangesAsync();
            }

            var paths = new AppPaths(root);
            var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Youtube:DownloadDirectory"] = Path.Combine(root, "videos")
            }).Build();
            var runner = new UnexpectedProcessRunner();
            var media = new MediaService(runner);
            var queue = new JobQueue(
                factory,
                paths,
                media,
                new TranscriptService(runner, paths, configuration),
                new TranscriptRevisionService(factory, configuration,
                    NullLogger<TranscriptRevisionService>.Instance),
                new YoutubeDownloadService(runner, paths, configuration),
                new DownloadedVideoStorage(paths, configuration),
                new TranscriptionAudioCache(media, paths, NullLogger<TranscriptionAudioCache>.Instance),
                new RenderValidationService(media),
                new DownloadProgressStore(),
                configuration,
                NullLogger<JobQueue>.Instance);

            await queue.StartAsync(default);
            await queue.StopAsync(default);

            await using var verification = new AppDbContext(options);
            var job = await verification.Jobs.SingleAsync(item => item.Id == jobId);
            var run = await verification.AnalysisRuns.SingleAsync(item => item.Id == runId);
            Assert.Equal(JobStatus.Cancelled, job.Status);
            Assert.Equal(AnalysisStatuses.Cancelled, run.Status);
            Assert.Contains("removida", job.ErrorMessage, StringComparison.OrdinalIgnoreCase);
            Assert.NotNull(job.CompletedAt);
            Assert.NotNull(run.CompletedAt);
            Assert.Equal(1, await verification.AnalysisRuns.CountAsync());
        }
        finally
        {
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            Directory.Delete(root, true);
        }
    }

    private sealed class TestFactory(DbContextOptions<AppDbContext> options)
        : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
        public Task<AppDbContext> CreateDbContextAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult(CreateDbContext());
    }

    private sealed class UnexpectedProcessRunner : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            throw new InvalidOperationException("Legacy analysis recovery must not start a process.");

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments,
            Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) =>
            throw new InvalidOperationException("Legacy analysis recovery must not start a process.");
    }
}
