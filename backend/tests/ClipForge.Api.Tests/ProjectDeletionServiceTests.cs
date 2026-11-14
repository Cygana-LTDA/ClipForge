using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class ProjectDeletionServiceTests
{
    [Fact]
    public async Task Delete_removes_database_graph_and_only_the_project_owned_folders()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-delete-" + Guid.NewGuid());
        var paths = new AppPaths(root);
        var downloadedVideos = CreateDownloadedVideoStorage(paths, root);
        var downloadedVideo = downloadedVideos.PathFor("delete-video");
        var options = new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite($"Data Source={Path.Combine(root, "database", "delete.db")}").Options;
        var projectId = Guid.NewGuid();
        var clipId = Guid.NewGuid();
        var transcriptId = Guid.NewGuid();
        var runId = Guid.NewGuid();
        try
        {
            await using (var setup = new AppDbContext(options))
            {
                await setup.Database.MigrateAsync();
                setup.Projects.Add(new Project { Id = projectId, Name = "Excluir", SourcePath = downloadedVideo });
                setup.TranscriptRevisions.Add(new TranscriptRevision
                {
                    Id = transcriptId, ProjectId = projectId, ContentHash = "hash", SourceFingerprint = "source",
                    JsonPath = "transcript.json", SrtPath = "transcript.srt", IsCurrent = true
                });
                setup.AnalysisRuns.Add(new AnalysisRun
                {
                    Id = runId, ProjectId = projectId, TranscriptRevisionId = transcriptId,
                    AnalysisFingerprint = "delete-" + projectId.ToString("N")
                });
                setup.Clips.Add(new Clip { Id = clipId, ProjectId = projectId, Title = "Corte", EndSeconds = 1 });
                setup.Jobs.Add(Job.Create(JobKinds.Render, projectId, clipId, runId));
                await setup.SaveChangesAsync();

                var first = new EditRevision { Id = Guid.NewGuid(), ClipId = clipId, RevisionNumber = 1 };
                var second = new EditRevision { Id = Guid.NewGuid(), ClipId = clipId, ParentRevisionId = first.Id, RevisionNumber = 2 };
                setup.EditRevisions.AddRange(first, second);
                await setup.SaveChangesAsync();
                var clip = await setup.Clips.SingleAsync();
                clip.CurrentEditRevisionId = second.Id;
                var job = await setup.Jobs.SingleAsync();
                job.Status = JobStatus.Completed;
                await setup.SaveChangesAsync();
            }

            Directory.CreateDirectory(paths.Project(projectId));
            Directory.CreateDirectory(paths.Clip(clipId));
            await File.WriteAllTextAsync(Path.Combine(paths.Project(projectId), "download-request.json"), "owned");
            await File.WriteAllTextAsync(downloadedVideo, "owned");
            await File.WriteAllTextAsync(Path.Combine(paths.Clip(clipId), "clip.mp4"), "owned");
            var unrelated = Path.Combine(root, "unrelated.txt");
            await File.WriteAllTextAsync(unrelated, "keep");

            var service = new ProjectDeletionService(new TestFactory(options), paths, downloadedVideos, NullLogger<ProjectDeletionService>.Instance);
            var result = await service.DeleteAsync(projectId, default);

            Assert.Equal("Excluir", result.Name);
            Assert.Equal(1, result.RemovedClips);
            Assert.True(result.FilesRemoved);
            Assert.False(Directory.Exists(paths.Project(projectId)));
            Assert.False(Directory.Exists(paths.Clip(clipId)));
            Assert.False(File.Exists(downloadedVideo));
            Assert.True(File.Exists(unrelated));
            await using var verification = new AppDbContext(options);
            Assert.Empty(await verification.Projects.ToListAsync());
            Assert.Empty(await verification.Clips.ToListAsync());
            Assert.Empty(await verification.AnalysisRuns.ToListAsync());
            Assert.Empty(await verification.TranscriptRevisions.ToListAsync());
            Assert.Empty(await verification.Jobs.ToListAsync());
        }
        finally
        {
            SqliteConnection.ClearAllPools();
            if (Directory.Exists(root)) Directory.Delete(root, recursive: true);
        }
    }

    [Fact]
    public async Task Delete_is_blocked_while_project_has_active_work()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-delete-active-" + Guid.NewGuid());
        var paths = new AppPaths(root);
        var downloadedVideos = CreateDownloadedVideoStorage(paths, root);
        var options = new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite($"Data Source={Path.Combine(root, "database", "active.db")}").Options;
        var projectId = Guid.NewGuid();
        try
        {
            await using (var setup = new AppDbContext(options))
            {
                await setup.Database.MigrateAsync();
                setup.Projects.Add(new Project { Id = projectId, Name = "Em andamento" });
                setup.Jobs.Add(Job.Create(JobKinds.Transcribe, projectId));
                await setup.SaveChangesAsync();
            }
            var service = new ProjectDeletionService(new TestFactory(options), paths, downloadedVideos, NullLogger<ProjectDeletionService>.Instance);
            await Assert.ThrowsAsync<InvalidOperationException>(() => service.DeleteAsync(projectId, default));
            await using var verification = new AppDbContext(options);
            Assert.True(await verification.Projects.AnyAsync(item => item.Id == projectId));
        }
        finally
        {
            SqliteConnection.ClearAllPools();
            if (Directory.Exists(root)) Directory.Delete(root, recursive: true);
        }
    }

    private static DownloadedVideoStorage CreateDownloadedVideoStorage(AppPaths paths, string root)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Youtube:DownloadDirectory"] = Path.Combine(root, "videos")
        }).Build();
        return new(paths, configuration);
    }

    private sealed class TestFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
        public Task<AppDbContext> CreateDbContextAsync(CancellationToken cancellationToken = default) => Task.FromResult(CreateDbContext());
    }
}
