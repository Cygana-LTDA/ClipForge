using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Production;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class ProductionProjectServiceTests
{
    private static readonly ProductionBrief Brief = new("The science of tides", "en", "Curious adults", "16:9", 600);
    private static readonly ProductionActor Agent = new("request-1", "agent-run-1", "clipforge-production-manager", "1.0.0");

    [Fact]
    public async Task Pt_br_briefs_are_stored_as_production_brief_v2_and_english_ones_stay_v1()
    {
        using var store = new TestStore();
        var ct = CancellationToken.None;
        await store.MigrateAsync(ct);
        async Task<JsonElement> ArtifactAsync(ProductionDetail detail) =>
            JsonDocument.Parse(await File.ReadAllBytesAsync(Path.Combine(store.Paths.Root, detail.Revisions[0].Artifact.Path), ct)).RootElement;

        var portuguese = (await store.OpenService().CreateAsync(new(Brief with { Language = "pt-BR" }, null), "pt", ct)).Detail;
        Assert.Equal("pt-BR", portuguese.Brief.Language);
        var stored = await ArtifactAsync(portuguese);
        Assert.Equal((2, "pt-BR"), (stored.GetProperty("version").GetInt32(), stored.GetProperty("brief").GetProperty("language").GetString()));
        Assert.Equal(1, (await ArtifactAsync((await store.OpenService().CreateAsync(new(Brief, null), "en", ct)).Detail))
            .GetProperty("version").GetInt32());
        foreach (var language in new[] { "pt", "pt-br", "es", "" })
        {
            var error = await Assert.ThrowsAsync<ProductionRequestException>(() =>
                store.OpenService().CreateAsync(new(Brief with { Language = language }, null), $"bad-{language}", ct));
            Assert.Equal("invalid_brief", error.Code);
        }
    }

    [Fact]
    public async Task Production_resumes_and_preserves_approved_brief_after_new_revision_and_cancellation()
    {
        using var store = new TestStore();
        var ct = CancellationToken.None;
        await store.MigrateAsync(ct);
        var created = await store.OpenService().CreateAsync(new(Brief, Agent), "create", ct);
        var id = created.Detail.Id;
        var firstId = created.Detail.CurrentRevisionId;
        Assert.False(created.Replayed);
        Assert.Equal("brief_review", created.Detail.PendingHumanGate?.Kind);
        Assert.Equal(firstId, created.Detail.PendingHumanGate?.RevisionId);
        var first = Assert.Single(created.Detail.Revisions);
        var firstPath = Path.Combine(store.Paths.Root, first.Artifact.Path);
        var firstBytes = await File.ReadAllBytesAsync(firstPath, ct);
        Assert.StartsWith("production/brief-artifacts/", first.Artifact.Path);
        Assert.Equal(Convert.ToHexStringLower(SHA256.HashData(firstBytes)), first.Artifact.Sha256);
        using (var artifact = JsonDocument.Parse(firstBytes))
        {
            Assert.Equal("clipforge.production-brief", artifact.RootElement.GetProperty("contract").GetString());
            Assert.Equal(1, artifact.RootElement.GetProperty("version").GetInt32());
            Assert.Equal(Brief.Title, artifact.RootElement.GetProperty("brief").GetProperty("title").GetString());
        }

        var service = store.OpenService();
        var resumed = await service.GetAsync(id, ct);
        Assert.Equal(first, Assert.Single(resumed.Revisions));
        Assert.Equal(Agent.AgentRunId, Assert.Single(resumed.Audit).AgentRunId);
        Assert.Equal(Agent.Skill, resumed.Audit[0].Skill);
        Assert.Equal(Agent.SkillVersion, resumed.Audit[0].SkillVersion);
        Assert.Equal(Agent.RequestId, resumed.Audit[0].RequestId);
        Assert.Equal(id, Assert.Single(await service.ListAsync(ct)).Id);

        var agentReview = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(id, firstId, new("approved", true, null, Agent), "agent-review", ct));
        Assert.Equal(403, agentReview.StatusCode);
        var approved = await service.ReviewAsync(id, firstId, new("approved", true, "Reviewed", null), "approve", ct);
        Assert.Equal(firstId, approved.Detail.ApprovedRevisionId);
        Assert.Null(approved.Detail.PendingHumanGate);

        var attemptedOverwrite = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(id, firstId, new("rejected", true, null, null), "override", ct));
        Assert.Equal("revision_reviewed", attemptedOverwrite.Code);
        var next = await service.CreateRevisionAsync(id, new(Brief with { Title = "Tides and the Moon" }, firstId, Agent),
            "new-revision", ct);
        var nextId = next.Detail.CurrentRevisionId;
        Assert.NotEqual(firstId, nextId);
        Assert.Equal(firstId, next.Detail.ApprovedRevisionId);
        Assert.Equal("approved", next.Detail.Revisions[0].Status);
        Assert.Equal("pending_review", next.Detail.Revisions[1].Status);

        var replay = await service.ReviewAsync(id, firstId, new("approved", true, "Reviewed", new("request-2", null, null, null)),
            "approve", ct);
        Assert.True(replay.Replayed);
        Assert.Equal(nextId, replay.Detail.CurrentRevisionId);
        Assert.Equal("approve", replay.Detail.Audit.Single(action => action.Action == "approve_revision").RequestId);

        var unconfirmedCancel = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CancelAsync(id, new(false, null, null), "cancel", ct));
        Assert.Equal("confirmation_required", unconfirmedCancel.Code);
        await service.CancelAsync(id, new(true, "Paused indefinitely", null), "cancel", ct);
        var restarted = store.OpenService();
        var state = await restarted.GetStateAsync(id, ct);
        Assert.Equal("cancelled", state.Status);
        Assert.Equal(firstId, state.ApprovedRevisionId);
        Assert.Null(state.PendingHumanGate);
        Assert.Equal(new ProductionCapabilities(false, false, false), state.Capabilities);
        Assert.Equal(firstBytes, await File.ReadAllBytesAsync(firstPath, ct));

        var blocked = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            restarted.CreateRevisionAsync(id, new(Brief, nextId, null), "blocked", ct));
        Assert.Equal("project_cancelled", blocked.Code);
        var final = await restarted.GetAsync(id, ct);
        Assert.Equal(4, final.Audit.Count);
        Assert.Equal("cancel_project", final.Audit[^1].Action);
    }

    [Fact]
    public async Task Pending_revisions_can_be_superseded_and_decisions_target_only_the_current_revision()
    {
        using var store = new TestStore();
        var ct = CancellationToken.None;
        await store.MigrateAsync(ct);
        var service = store.OpenService();
        var initial = (await service.CreateAsync(new(Brief, null), "create", ct)).Detail;
        var next = (await service.CreateRevisionAsync(initial.Id, new(Brief, initial.CurrentRevisionId, null), "revise", ct)).Detail;

        Assert.Equal("superseded", next.Revisions[0].Status);
        Assert.Equal(next.Revisions[0].Artifact.Sha256, next.Revisions[1].Artifact.Sha256);
        Assert.Single(Directory.GetFiles(Path.Combine(store.Paths.Root, "production", "brief-artifacts")));
        var stale = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(initial.Id, initial.CurrentRevisionId, new("approved", true, null, null), "stale-review", ct));
        Assert.Equal("stale_revision", stale.Code);
        var staleWrite = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CreateRevisionAsync(initial.Id, new(Brief, initial.CurrentRevisionId, null), "stale-write", ct));
        Assert.Equal("stale_revision", staleWrite.Code);

        var rejected = await service.ReviewAsync(initial.Id, next.CurrentRevisionId, new("rejected", true, "Revise", null),
            "reject-current", ct);
        Assert.Equal("rejected", rejected.Detail.StageStatus);
        Assert.Null(rejected.Detail.ApprovedRevisionId);
        Assert.Null(rejected.Detail.PendingHumanGate);
        Assert.True(rejected.Detail.Capabilities.CreateRevision);
        Assert.False(rejected.Detail.Capabilities.ReviewRevision);
        Assert.Equal("reject_revision", rejected.Detail.Audit[^1].Action);
    }

    [Fact]
    public async Task Concurrent_retries_have_one_effect_and_key_conflicts_do_not_mutate_state()
    {
        using var store = new TestStore();
        var ct = CancellationToken.None;
        await store.MigrateAsync(ct);
        var results = await Task.WhenAll(
            Task.Run(() => store.OpenService().CreateAsync(new(Brief, Agent), "shared", ct), ct),
            Task.Run(() => store.OpenService().CreateAsync(new(Brief, Agent), "shared", ct), ct));

        Assert.Single(results, result => result.Replayed);
        Assert.Equal(results[0].Detail.Id, results[1].Detail.Id);
        Assert.Equal(results[0].Detail.CurrentRevisionId, results[1].Detail.CurrentRevisionId);
        var service = store.OpenService();
        var conflict = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CreateAsync(new(Brief with { TargetDurationSeconds = 901 }, Agent), "shared", ct));
        Assert.Equal("idempotency_conflict", conflict.Code);
        var incomplete = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CreateAsync(new(Brief, Agent with { SkillVersion = null }), "partial", ct));
        Assert.Equal("invalid_actor", incomplete.Code);
        var state = Assert.Single(await service.ListAsync(ct));
        var detail = await service.GetAsync(state.Id, ct);
        Assert.Single(detail.Revisions);
        Assert.Single(detail.Audit);
    }

    [Fact]
    public async Task Additive_migration_preserves_historical_media_data_in_a_database_copy()
    {
        using var store = new TestStore();
        var ct = CancellationToken.None;
        var source = Path.Combine(store.Paths.Root, "database", "historical.db");
        var projectId = Guid.NewGuid();
        var revisionId = Guid.NewGuid();
        var clipId = Guid.NewGuid();
        await using (var historical = new AppDbContext(TestStore.Options(source)))
        {
            await historical.Database.MigrateAsync("20261115220052_AddResourceAwarePipeline", ct);
            // Today's model writes columns this schema did not have yet, so these rows are written as the application of then did.
            await historical.Database.ExecuteSqlAsync($"""
                INSERT INTO Projects (Id, Name, OriginalFileName, SourcePath, DurationSeconds, Width, Height, Fps, VideoCodec, HasAudio, FileSizeBytes,
                    OriginalCreator, SourceReference, AuthorizationType, AuthorizationNotes, CreatedAt)
                VALUES ({projectId}, 'Historical', '', 'source.mp4', 0.0, 0, 0, 0.0, '', 0, 0, '', '', '', '', {DateTimeOffset.UtcNow})
                """, ct);
            historical.TranscriptRevisions.Add(new TranscriptRevision
            {
                Id = revisionId, ProjectId = projectId, JsonPath = "old-transcript.json", IsCurrent = true,
                ContentHash = "historical-content-hash",
            });
            await historical.SaveChangesAsync(ct);
            await historical.Database.ExecuteSqlAsync($"""
                INSERT INTO Clips (Id, ProjectId, SequenceNumber, Title, Description, CaptionStyle, CaptionStyleOptionsJson,
                    StartSeconds, EndSeconds, SubtitlesEnabled, Status, CreatedAt)
                VALUES ({clipId}, {projectId}, 1, 'Existing clip', '', 'karaoke', {"{}"}, 0, 1, 0, 'completed', {DateTimeOffset.UtcNow})
                """, ct);
            await historical.Database.ExecuteSqlAsync($"""
                INSERT INTO Jobs (Id, Kind, Status, ProjectId, ClipId, Progress, StageTimingsJson, CreatedAt)
                VALUES ({Guid.NewGuid()}, 'render', 'completed', {projectId}, {clipId}, 0, {"{}"}, {DateTimeOffset.UtcNow})
                """, ct);
        }
        var sourceHash = SHA256.HashData(await File.ReadAllBytesAsync(source, ct));
        File.Copy(source, store.DatabasePath);

        await store.MigrateAsync(ct);
        await store.OpenService().CreateAsync(new(Brief, null), "create-in-copy", ct);

        await using var migrated = new AppDbContext(TestStore.Options(store.DatabasePath));
        var project = await migrated.Projects.SingleAsync(ct);
        Assert.Equal(("source.mp4", null), (project.SourcePath, project.TranscriptNamesJson));
        var clip = await migrated.Clips.SingleAsync(ct);
        Assert.Equal((clipId, "Existing clip", null), (clip.Id, clip.Title, clip.AppearanceJson));
        var transcript = await migrated.TranscriptRevisions.SingleAsync(ct);
        Assert.True(transcript.IsCurrent);
        Assert.Equal("historical-content-hash", transcript.ContentHash);
        var job = await migrated.Jobs.SingleAsync(ct);
        Assert.Equal((JobStatus.Completed, null), (job.Status, job.RequestJson));
        Assert.Single(await migrated.ProductionProjects.ToListAsync(ct));
        Assert.Equal(sourceHash, SHA256.HashData(await File.ReadAllBytesAsync(source, ct)));
    }

    private sealed class TestStore : IDisposable
    {
        private readonly string root = Path.Combine(Path.GetTempPath(), $"clipforge-production-{Guid.NewGuid():N}");

        public TestStore() => Paths = new AppPaths(Path.Combine(root, "data"));

        public AppPaths Paths { get; }
        public string DatabasePath => Path.Combine(Paths.Root, "database", "clipforge.db");
        public ProductionProjectService OpenService() =>
            new(new TestFactory(Options(DatabasePath)), new ProductionArtifactStore(Paths), TimeProvider.System);

        public async Task MigrateAsync(CancellationToken ct)
        {
            await using var db = new AppDbContext(Options(DatabasePath));
            await db.Database.MigrateAsync(ct);
        }

        public static DbContextOptions<AppDbContext> Options(string path) => new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString()).Options;

        public void Dispose() => Directory.Delete(root, recursive: true);
    }

    private sealed class TestFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }
}
