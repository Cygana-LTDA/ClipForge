using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class EditorialQualityServiceTests : IAsyncLifetime
{
    private readonly string _database = Path.Combine(Path.GetTempPath(), $"clipforge-quality-{Guid.NewGuid():N}.db");
    private IDbContextFactory<AppDbContext> _factory = null!;
    private EditorialQualityService _service = null!;
    private Guid _firstCandidateId;
    private Guid _secondCandidateId;

    public async Task InitializeAsync()
    {
        var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={_database}").Options;
        _factory = new QualityDbFactory(options);
        _service = new(_factory);
        await using var db = await _factory.CreateDbContextAsync();
        await db.Database.MigrateAsync();

        var projectId = Guid.NewGuid();
        var revisionId = Guid.NewGuid();
        var firstRunId = Guid.NewGuid();
        var secondRunId = Guid.NewGuid();
        _firstCandidateId = Guid.NewGuid();
        _secondCandidateId = Guid.NewGuid();
        db.Projects.Add(new Project { Id = projectId, Name = "quality" });
        db.TranscriptRevisions.Add(new TranscriptRevision
        {
            Id = revisionId,
            ProjectId = projectId,
            ContentHash = new string('a', 64),
            SourceFingerprint = new string('b', 64),
            IsCurrent = true
        });
        db.AnalysisRuns.AddRange(
            Run(firstRunId, projectId, revisionId, "1.0.0", "1.0.0", 'c'),
            Run(secondRunId, projectId, revisionId, "1.1.0", "1.0.0", 'd'));
        db.ClipCandidates.AddRange(
            Candidate(_firstCandidateId, firstRunId, revisionId, CandidateReviewStates.Approved, 0),
            Candidate(_secondCandidateId, secondRunId, revisionId, CandidateReviewStates.Rejected, 1));
        db.CandidateReviewEvents.Add(new CandidateReviewEvent
        {
            Id = Guid.NewGuid(),
            ClipCandidateId = _firstCandidateId,
            PreviousState = CandidateReviewStates.Pending,
            NewState = CandidateReviewStates.Approved,
            PreviousStartSeconds = 10,
            PreviousEndSeconds = 30,
            NewStartSeconds = 11.5,
            NewEndSeconds = 29,
            PreviousStartWordIndex = 10,
            PreviousEndWordIndex = 30,
            NewStartWordIndex = 12,
            NewEndWordIndex = 29
        });
        await db.SaveChangesAsync();
    }

    [Fact]
    public async Task Report_compares_skill_versions_using_only_latest_human_evaluation()
    {
        await _service.SubmitAsync(_firstCandidateId, Evaluation(3, 4, 3, 2, EditorialRedundancyStates.Distinct), default);
        await _service.SubmitAsync(_firstCandidateId, Evaluation(5, 5, 4, 4, EditorialRedundancyStates.Distinct), default);
        await _service.SubmitAsync(_secondCandidateId, Evaluation(2, 2, 1, 3, EditorialRedundancyStates.Redundant, _firstCandidateId), default);

        var report = await _service.BuildReportAsync("p3-pilot-v1", default);

        Assert.Equal(2, report.EvaluationCount);
        Assert.Equal(2, report.CandidateCount);
        Assert.Equal(2, report.Versions.Count);
        Assert.True(report.IsPairedVersionComparison);
        Assert.Equal(1, report.SharedTranscriptRevisionCount);
        var first = Assert.Single(report.Versions, item => item.SkillVersion == "1.0.0");
        Assert.Equal(5, first.MeanCompleteness);
        Assert.Equal(1.5, first.MeanAbsoluteStartAdjustmentSeconds);
        Assert.Equal(1, first.MeanAbsoluteEndAdjustmentSeconds);
        var second = Assert.Single(report.Versions, item => item.SkillVersion == "1.1.0");
        Assert.Equal(1, second.RedundantCount);
        Assert.Equal(1, second.RedundancyRate);
        Assert.Equal(1, second.RejectedCount);
    }

    [Fact]
    public async Task Submission_rejects_fabricated_or_unscored_contract_values()
    {
        var invalid = Evaluation(0, 5, 5, 5, EditorialRedundancyStates.Distinct) with
        {
            ReasonCodes = ["invented-code"]
        };
        await Assert.ThrowsAsync<ArgumentException>(() => _service.SubmitAsync(_firstCandidateId, invalid, default));
        await using var db = await _factory.CreateDbContextAsync();
        Assert.Empty(await db.EditorialQualityEvaluations.ToListAsync());
    }

    public Task DisposeAsync()
    {
        SqliteConnection.ClearAllPools();
        if (File.Exists(_database)) File.Delete(_database);
        return Task.CompletedTask;
    }

    private static SubmitEditorialQualityEvaluationRequest Evaluation(
        int completeness,
        int hook,
        int payoff,
        int boundary,
        string redundancy,
        Guid? redundantWith = null) => new(
        EditorialQualityService.EvaluationSchemaVersion,
        "p3-pilot-v1",
        "reviewer-a",
        completeness,
        hook,
        payoff,
        boundary,
        redundancy,
        redundantWith,
        [],
        null);

    private static AnalysisRun Run(Guid id, Guid projectId, Guid revisionId, string skill, string rubric, char fingerprint) => new()
    {
        Id = id,
        ProjectId = projectId,
        TranscriptRevisionId = revisionId,
        Provider = "gpt-file-import",
        PromptVersion = skill,
        RubricVersion = rubric,
        AnalysisFingerprint = new string(fingerprint, 64)
    };

    private static ClipCandidate Candidate(Guid id, Guid runId, Guid revisionId, string reviewState, int sourceIndex) => new()
    {
        Id = id,
        AnalysisRunId = runId,
        TranscriptRevisionId = revisionId,
        SourceChunkIndex = 0,
        SourceCandidateIndex = sourceIndex,
        StartWordIndex = 10,
        EndWordIndex = 30,
        StartSeconds = 10,
        EndSeconds = 30,
        Title = "Candidate",
        ReviewState = reviewState
    };

    private sealed class QualityDbFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
        public Task<AppDbContext> CreateDbContextAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult(CreateDbContext());
    }
}
