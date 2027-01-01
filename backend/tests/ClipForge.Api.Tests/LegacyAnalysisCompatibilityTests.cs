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
        var factory = TestDatabase.New(Path.Combine(root, "clipforge.db"));
        var projectId = Guid.NewGuid();
        var revisionId = Guid.NewGuid();
        var runId = Guid.NewGuid();
        var jobId = Guid.NewGuid();

        try
        {
            await using (var setup = factory.CreateDbContext())
            {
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

            var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Youtube:DownloadDirectory"] = Path.Combine(root, "videos")
            }).Build();
            var queue = new JobQueue(factory, JobTestSupport.All, new DownloadProgressStore(), configuration, NullLogger<JobQueue>.Instance);

            await queue.StartAsync(default);
            await queue.StopAsync(default);

            await using var verification = factory.CreateDbContext();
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
            Directory.Delete(root, true);
        }
    }
}
