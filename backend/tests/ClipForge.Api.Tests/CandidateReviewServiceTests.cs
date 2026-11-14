using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Core.Transcripts;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class CandidateReviewServiceTests
{
    [Fact]
    public async Task Review_adjustment_snaps_to_real_words_and_persists_the_decision()
    {
        using var fixture = await CandidateFixture.CreateAsync();

        var result = await fixture.Service.UpdateAsync(fixture.CandidateId,
            new(CandidateReviewStates.Approved, 1.2, 4.2), default);

        Assert.Equal(CandidateReviewStates.Approved, result.Candidate.ReviewState);
        Assert.Equal(1, result.Candidate.StartWordIndex);
        Assert.Equal(4, result.Candidate.EndWordIndex);
        Assert.Equal(1, result.Candidate.StartSeconds);
        Assert.Equal(4.8, result.Candidate.EndSeconds);
        Assert.Equal(fixture.RevisionId, result.CurrentRevisionId);
        await using var db = fixture.CreateDb();
        var audit = await db.CandidateReviewEvents.SingleAsync();
        Assert.Equal(CandidateReviewStates.Pending, audit.PreviousState);
        Assert.Equal(CandidateReviewStates.Approved, audit.NewState);
        Assert.Equal(1, audit.PreviousStartWordIndex);
        Assert.Equal(3, audit.PreviousEndWordIndex);
        Assert.Equal(1, audit.NewStartWordIndex);
        Assert.Equal(4, audit.NewEndWordIndex);
    }

    [Fact]
    public async Task Concurrent_repeated_promotion_creates_exactly_one_draft_clip_and_no_render_job()
    {
        using var fixture = await CandidateFixture.CreateAsync();
        await fixture.Service.UpdateAsync(fixture.CandidateId,
            new(CandidateReviewStates.Approved, 1, 3.8), default);

        var promotions = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ =>
            fixture.Service.PromoteAsync(fixture.CandidateId, new(true), default)));

        Assert.Single(promotions.Select(item => item.Clip.Id).Distinct());
        Assert.Single(promotions, item => !item.AlreadyPromoted);
        await using var db = fixture.CreateDb();
        var clip = await db.Clips.SingleAsync();
        var candidate = await db.ClipCandidates.SingleAsync();
        Assert.Equal("draft", clip.Status);
        Assert.True(clip.SubtitlesEnabled);
        Assert.Equal(candidate.StartSeconds, clip.StartSeconds);
        Assert.Equal(candidate.EndSeconds, clip.EndSeconds);
        Assert.Equal(clip.Id, candidate.PromotedClipId);
        Assert.Empty(await db.Jobs.Where(item => item.Kind == JobKinds.Render).ToListAsync());
    }

    [Fact]
    public async Task Promotion_requires_explicit_approval_and_the_current_transcript_revision()
    {
        using var fixture = await CandidateFixture.CreateAsync();
        var approvalError = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            fixture.Service.PromoteAsync(fixture.CandidateId, new(true), default));
        Assert.Contains("Aprove", approvalError.Message);

        await fixture.Service.UpdateAsync(fixture.CandidateId,
            new(CandidateReviewStates.Approved, 1, 3.8), default);
        await fixture.MakeRevisionStaleAsync();

        var staleError = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            fixture.Service.PromoteAsync(fixture.CandidateId, new(true), default));
        Assert.Contains("revisão antiga", staleError.Message);
        await using var db = fixture.CreateDb();
        Assert.Empty(await db.Clips.ToListAsync());
    }

    [Fact]
    public async Task Promoted_candidate_cannot_diverge_from_its_clip()
    {
        using var fixture = await CandidateFixture.CreateAsync();
        await fixture.Service.UpdateAsync(fixture.CandidateId,
            new(CandidateReviewStates.Approved, 1, 3.8), default);
        await fixture.Service.PromoteAsync(fixture.CandidateId, new(false), default);

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => fixture.Service.UpdateAsync(
            fixture.CandidateId, new(CandidateReviewStates.Rejected, 1, 3.8), default));

        Assert.Contains("já promovido", error.Message);
    }

    private sealed class CandidateFixture : IDisposable
    {
        private readonly string _root;
        private readonly DbContextOptions<AppDbContext> _options;

        private CandidateFixture(string root, DbContextOptions<AppDbContext> options,
            CandidateReviewService service, Guid candidateId, Guid revisionId)
        {
            _root = root;
            _options = options;
            Service = service;
            CandidateId = candidateId;
            RevisionId = revisionId;
        }

        public CandidateReviewService Service { get; }
        public Guid CandidateId { get; }
        public Guid RevisionId { get; }
        public AppDbContext CreateDb() => new(_options);

        public static async Task<CandidateFixture> CreateAsync()
        {
            var root = Path.Combine(Path.GetTempPath(), $"clipforge-review-{Guid.NewGuid():N}");
            Directory.CreateDirectory(root);
            var transcriptPath = Path.Combine(root, "transcript.json");
            var words = Enumerable.Range(0, 6).Select(index => new
            {
                start = (double)index,
                end = index + 0.8,
                text = $"word{index}",
                probability = 0.99
            }).ToArray();
            await File.WriteAllTextAsync(transcriptPath, JsonSerializer.Serialize(new
            {
                language = "en",
                duration = 6d,
                wordTimestamps = true,
                segments = new[] { new { start = 0d, end = 6d, text = "fixture", words } }
            }));
            var hash = Convert.ToHexString(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath))).ToLowerInvariant();
            var options = new DbContextOptionsBuilder<AppDbContext>()
                .UseSqlite($"Data Source={Path.Combine(root, "review.db")}").Options;
            var projectId = Guid.NewGuid();
            var revisionId = Guid.NewGuid();
            var runId = Guid.NewGuid();
            var candidateId = Guid.NewGuid();
            await using (var db = new AppDbContext(options))
            {
                await db.Database.MigrateAsync();
                db.Projects.Add(new Project { Id = projectId, Name = "review", DurationSeconds = 6 });
                db.TranscriptRevisions.Add(new TranscriptRevision
                {
                    Id = revisionId,
                    ProjectId = projectId,
                    JsonPath = transcriptPath,
                    SrtPath = Path.Combine(root, "transcript.srt"),
                    ContentHash = hash,
                    DurationSeconds = 6,
                    WordCount = 6,
                    IsCurrent = true,
                    IsWordAnalysisCompatible = true
                });
                db.AnalysisRuns.Add(new AnalysisRun
                {
                    Id = runId,
                    ProjectId = projectId,
                    TranscriptRevisionId = revisionId,
                    AnalysisFingerprint = new string('a', 64)
                });
                db.ClipCandidates.Add(new ClipCandidate
                {
                    Id = candidateId,
                    AnalysisRunId = runId,
                    TranscriptRevisionId = revisionId,
                    StartWordIndex = 1,
                    EndWordIndex = 3,
                    StartSeconds = 1,
                    EndSeconds = 3.8,
                    Title = "Candidate",
                    SourceChunkIndex = 0,
                    SourceCandidateIndex = 0
                });
                await db.SaveChangesAsync();
            }

            var factory = new ReviewDbContextFactory(options);
            return new(root, options, new CandidateReviewService(factory, new TranscriptSnapshotReader()),
                candidateId, revisionId);
        }

        public async Task MakeRevisionStaleAsync()
        {
            await using var db = CreateDb();
            var revision = await db.TranscriptRevisions.SingleAsync(item => item.Id == RevisionId);
            revision.IsCurrent = false;
            db.TranscriptRevisions.Add(new TranscriptRevision
            {
                Id = Guid.NewGuid(),
                ProjectId = revision.ProjectId,
                JsonPath = revision.JsonPath,
                SrtPath = revision.SrtPath,
                ContentHash = revision.ContentHash,
                DurationSeconds = revision.DurationSeconds,
                WordCount = revision.WordCount,
                IsCurrent = true,
                IsWordAnalysisCompatible = true
            });
            await db.SaveChangesAsync();
        }

        public void Dispose()
        {
            SqliteConnection.ClearAllPools();
            if (Directory.Exists(_root)) Directory.Delete(_root, true);
        }
    }

    private sealed class ReviewDbContextFactory(DbContextOptions<AppDbContext> options)
        : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }
}
