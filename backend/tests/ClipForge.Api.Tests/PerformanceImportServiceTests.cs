using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Core.Transcripts;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class PerformanceImportServiceTests : IAsyncLifetime
{
    private readonly string _database = Path.Combine(Path.GetTempPath(), $"clipforge-performance-{Guid.NewGuid():N}.db");
    private IDbContextFactory<AppDbContext> _factory = null!;
    private PerformanceImportService _service = null!;
    private SandboxPerformanceProviderService _sandbox = null!;
    private Guid _clipId;

    public async Task InitializeAsync()
    {
        var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={_database}").Options;
        _factory = new PerformanceDbFactory(options);
        _service = new(_factory);
        _sandbox = new(_service);
        await using var db = await _factory.CreateDbContextAsync();
        await db.Database.MigrateAsync();
        var projectId = Guid.NewGuid(); var revisionId = Guid.NewGuid(); var runId = Guid.NewGuid(); var candidateId = Guid.NewGuid();
        _clipId = Guid.NewGuid();
        db.Projects.Add(new Project { Id = projectId, Name = "performance" });
        db.TranscriptRevisions.Add(new TranscriptRevision { Id = revisionId, ProjectId = projectId, IsCurrent = true, ContentHash = new string('a', 64) });
        db.AnalysisRuns.Add(new AnalysisRun { Id = runId, ProjectId = projectId, TranscriptRevisionId = revisionId, PromptVersion = "1.1.0", AnalysisFingerprint = new string('b', 64) });
        db.Clips.Add(new Clip { Id = _clipId, ProjectId = projectId, Title = "clip" });
        db.ClipCandidates.Add(new ClipCandidate
        {
            Id = candidateId, AnalysisRunId = runId, TranscriptRevisionId = revisionId, SourceChunkIndex = 0,
            SourceCandidateIndex = 0, Title = "candidate", PromotedClipId = _clipId
        });
        await db.SaveChangesAsync();
    }

    [Fact]
    public async Task Import_is_atomic_idempotent_and_links_observation_to_candidate_skill_version()
    {
        var json = Document(_clipId);
        var first = await _service.ImportAsync(json, default);
        var repeated = await _service.ImportAsync(json, default);
        var history = await _service.GetClipHistoryAsync(_clipId, default);

        Assert.False(first.AlreadyImported);
        Assert.True(repeated.AlreadyImported);
        Assert.Equal(first.Batch.Id, repeated.Batch.Id);
        var observation = Assert.Single(history);
        Assert.Equal("1.1.0", observation.OriginSkillVersion);
        Assert.NotNull(observation.OriginCandidateId);
        await using var db = await _factory.CreateDbContextAsync();
        Assert.Single(await db.PerformanceImportBatches.ToListAsync());
        Assert.Single(await db.ClipPerformanceObservations.ToListAsync());
    }

    [Fact]
    public async Task Unknown_clip_rejects_whole_batch_without_partial_writes()
    {
        var error = await Assert.ThrowsAsync<PerformanceImportRejectedException>(() =>
            _service.ImportAsync(Document(Guid.NewGuid()), default));

        Assert.Contains(error.Errors, item => item.Code == "clip_not_found");
        await using var db = await _factory.CreateDbContextAsync();
        Assert.Empty(await db.PerformanceImportBatches.ToListAsync());
    }

    [Fact]
    public async Task Sandbox_provider_requires_explicit_test_confirmation()
    {
        var error = await Assert.ThrowsAsync<ArgumentException>(() => _sandbox.GenerateAsync(
            new CreateSandboxPerformanceRequest([_clipId], false, "baseline"), default));

        Assert.Contains("sintéticas", error.Message);
        await using var db = await _factory.CreateDbContextAsync();
        Assert.Empty(await db.PerformanceImportBatches.ToListAsync());
    }

    [Fact]
    public async Task Sandbox_provider_is_synthetic_deterministic_and_idempotent()
    {
        var request = new CreateSandboxPerformanceRequest([_clipId], true, "baseline");
        var first = await _sandbox.GenerateAsync(request, default);
        var repeated = await _sandbox.GenerateAsync(request, default);
        var history = await _service.GetClipHistoryAsync(_clipId, default);

        Assert.True(first.Synthetic);
        Assert.Equal("sandbox-test", first.Provider);
        Assert.False(first.AlreadyImported);
        Assert.True(repeated.AlreadyImported);
        Assert.Equal(first.BatchId, repeated.BatchId);
        var observation = Assert.Single(history);
        Assert.Equal("sandbox-test", observation.Provider);
        Assert.True(observation.Views > 0);
    }

    public Task DisposeAsync()
    {
        SqliteConnection.ClearAllPools();
        if (File.Exists(_database)) File.Delete(_database);
        return Task.CompletedTask;
    }

    private static string Document(Guid clipId) => JsonSerializer.Serialize(new
    {
        contract = PerformanceImportContract.Contract,
        schemaVersion = 1,
        source = new { provider = "manual", accountReference = "account", authorizationReference = "approved export" },
        observations = new[]
        {
            new
            {
                clipId, campaignId = "campaign", assetId = "asset", observedAt = DateTimeOffset.Parse("2026-11-13T12:00:00Z"),
                metrics = new { views = 100, impressions = 200, clicks = 5, likes = 4, comments = 1, shares = 1, watchTimeSeconds = 800d, spend = 10m, currency = "BRL" }
            }
        }
    });

    private sealed class PerformanceDbFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
        public Task<AppDbContext> CreateDbContextAsync(CancellationToken cancellationToken = default) => Task.FromResult(CreateDbContext());
    }
}
