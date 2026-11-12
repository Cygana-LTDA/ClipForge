using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Core.Transcripts;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class AnalysisPipelineTests
{
    [Fact]
    public async Task Analysis_persists_harness_checkpoints_candidates_and_is_idempotent()
    {
        var fixture = await AnalysisFixture.CreateAsync();
        try
        {
            var first = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            var repeated = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);

            Assert.False(first.AlreadyExisted);
            Assert.True(first.ShouldEnqueue);
            Assert.True(repeated.AlreadyExisted);
            Assert.False(repeated.ShouldEnqueue);
            Assert.Equal(first.Run.Id, repeated.Run.Id);
            Assert.Equal(first.Job.Id, repeated.Job.Id);

            await fixture.Service.ProcessAsync(first.Run.Id, first.Job.Id, default);
            var callsAfterFirstPass = fixture.Provider.Calls;
            await fixture.Service.ProcessAsync(first.Run.Id, first.Job.Id, default);

            await using var db = fixture.CreateDb();
            var run = await db.AnalysisRuns.Include(item => item.Chunks).ThenInclude(chunk => chunk.InferenceAttempts)
                .Include(item => item.Candidates)
                .SingleAsync(item => item.Id == first.Run.Id);
            Assert.Equal(AnalysisStatuses.Completed, run.Status);
            Assert.Equal(AnalysisRetentionPolicies.DiscardRawResponses, run.RawResponsePolicy);
            Assert.Equal("highlight-v2", run.PromptVersion);
            Assert.Equal("narrative-rubric-v1", run.RubricVersion);
            Assert.Equal(EditorialRankingOptions.CurrentPolicyVersion, run.RankingPolicyVersion);
            Assert.Equal(EditorialRankingOptions.CurrentRubricVersion, run.RankingRubricVersion);
            Assert.Equal(EditorialContentTypes.Vlog, run.EffectiveContentType);
            Assert.Equal("automatic_suggestion", run.ContentTypeSource);
            Assert.Equal(AudioSignalStatuses.Unavailable, run.AudioSignalStatus);
            Assert.Equal(CandidateJsonContract.SchemaVersion, run.CandidateSchemaVersion);
            Assert.Equal(run.Chunks.Count, callsAfterFirstPass);
            Assert.Equal(callsAfterFirstPass, fixture.Provider.Calls);
            Assert.All(run.Chunks, chunk =>
            {
                Assert.Equal(AnalysisChunkStatuses.Completed, chunk.Status);
                Assert.Equal(64, chunk.Checksum.Length);
                Assert.Equal(1, chunk.Attempts);
                Assert.True(chunk.PromptTokens > 0);
                var attempt = Assert.Single(chunk.InferenceAttempts);
                Assert.Equal(50, attempt.PromptEvalDurationNanoseconds);
                Assert.Equal(30, attempt.EvalDurationNanoseconds);
                Assert.Equal(2_000_000_000, attempt.DecodeTokensPerSecond);
                Assert.Equal(10, attempt.OverheadDurationNanoseconds);
            });
            Assert.Equal(run.Chunks.Count, run.Candidates.Count);
            Assert.All(run.Candidates, candidate =>
            {
                Assert.Equal("storytelling", candidate.NarrativeRecipe);
                Assert.Contains("selfContainment", candidate.NarrativeElementsJson);
                Assert.Contains("word", candidate.EvidenceJson);
                Assert.NotNull(candidate.EditorialScore);
                Assert.Equal(CandidateRankingStates.Selected, candidate.RankingState);
                Assert.NotNull(candidate.RankingPosition);
                Assert.Contains("policyVersion", candidate.RankingExplanationJson);
                Assert.Contains("meanWordConfidence", candidate.ObjectiveSignalsJson);
                Assert.Equal(CandidateReviewStates.Pending, candidate.ReviewState);
                Assert.Equal(fixture.RevisionId, candidate.TranscriptRevisionId);
                Assert.InRange(candidate.StartSeconds, 0, fixture.Duration);
                Assert.InRange(candidate.EndSeconds, candidate.StartSeconds, fixture.Duration);
                Assert.Equal(candidate.StartWordIndex, candidate.StartSeconds, 6);
                Assert.Equal(candidate.EndWordIndex + 0.8, candidate.EndSeconds, 6);
            });

            var onlyJob = Assert.Single(await db.Jobs.ToListAsync());
            Assert.Equal(JobKinds.Analyze, onlyJob.Kind);
            Assert.Empty(await db.Clips.ToListAsync());
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Fact]
    public async Task Valid_revision_is_analyzed_without_whisper_or_rendering_side_effects()
    {
        var fixture = await AnalysisFixture.CreateAsync();
        try
        {
            await using var beforeDb = fixture.CreateDb();
            var revision = await beforeDb.TranscriptRevisions.AsNoTracking().SingleAsync();
            var transcriptBytes = await File.ReadAllBytesAsync(revision.JsonPath);
            var transcriptWriteTime = File.GetLastWriteTimeUtc(revision.JsonPath);

            var prepared = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            await fixture.Service.ProcessAsync(prepared.Run.Id, prepared.Job.Id, default);

            await using var afterDb = fixture.CreateDb();
            Assert.Equal(transcriptBytes, await File.ReadAllBytesAsync(revision.JsonPath));
            Assert.Equal(transcriptWriteTime, File.GetLastWriteTimeUtc(revision.JsonPath));
            Assert.Single(await afterDb.TranscriptRevisions.ToListAsync());
            Assert.All(await afterDb.Jobs.ToListAsync(), job => Assert.Equal(JobKinds.Analyze, job.Kind));
            Assert.Empty(await afterDb.Clips.ToListAsync());
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Fact]
    public async Task Invalid_model_response_fails_only_its_chunk()
    {
        var fixture = await AnalysisFixture.CreateAsync(failChunk: 0);
        try
        {
            var prepared = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            await fixture.Service.ProcessAsync(prepared.Run.Id, prepared.Job.Id, default);

            await using var db = fixture.CreateDb();
            var run = await db.AnalysisRuns.Include(item => item.Chunks).Include(item => item.Candidates)
                .SingleAsync(item => item.Id == prepared.Run.Id);
            Assert.Equal(AnalysisStatuses.CompletedWithErrors, run.Status);
            var failed = Assert.Single(run.Chunks, item => item.Status == AnalysisChunkStatuses.Failed);
            Assert.Equal(2, failed.Attempts);
            Assert.Equal(200, failed.PromptTokens);
            Assert.Equal(30, failed.OutputTokens);
            Assert.Equal(200, failed.TotalDurationNanoseconds);
            Assert.Equal(run.Chunks.Count - 1, run.Candidates.Count);
            Assert.All(run.Chunks.Where(item => item.WindowIndex != 0), item =>
                Assert.Equal(AnalysisChunkStatuses.Completed, item.Status));
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Fact]
    public async Task Manual_content_type_overrides_the_automatic_suggestion_and_top_n_is_enforced()
    {
        var fixture = await AnalysisFixture.CreateAsync();
        try
        {
            var prepared = await fixture.Service.PrepareAsync(fixture.ProjectId, new(EditorialContentTypes.Sport, 1), default);
            await fixture.Service.ProcessAsync(prepared.Run.Id, prepared.Job.Id, default);

            await using var db = fixture.CreateDb();
            var run = await db.AnalysisRuns.Include(item => item.Candidates)
                .SingleAsync(item => item.Id == prepared.Run.Id);
            Assert.Equal(EditorialContentTypes.Sport, run.EffectiveContentType);
            Assert.Equal("manual", run.ContentTypeSource);
            Assert.Single(run.Candidates, candidate => candidate.RankingState == CandidateRankingStates.Selected);
            Assert.All(run.Candidates.Where(candidate => candidate.RankingState == CandidateRankingStates.Selected),
                candidate => Assert.Equal(1, candidate.RankingPosition));
            Assert.All(run.Candidates.Where(candidate => candidate.RankingState == CandidateRankingStates.NotSelected),
                candidate => Assert.Null(candidate.RankingPosition));
            Assert.All(run.Candidates, candidate => Assert.Equal(CandidateReviewStates.Pending, candidate.ReviewState));
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Fact]
    public async Task Audio_analysis_failure_is_optional_and_does_not_fail_the_run()
    {
        var fixture = await AnalysisFixture.CreateAsync(audioSignalAnalyzer: new ThrowingAudioSignalAnalyzer());
        try
        {
            var prepared = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            await fixture.Service.ProcessAsync(prepared.Run.Id, prepared.Job.Id, default);

            await using var db = fixture.CreateDb();
            var run = await db.AnalysisRuns.Include(item => item.Candidates)
                .SingleAsync(item => item.Id == prepared.Run.Id);
            Assert.Equal(AnalysisStatuses.Completed, run.Status);
            Assert.Equal(AudioSignalStatuses.Failed, run.AudioSignalStatus);
            Assert.Contains("fixture audio failure", run.AudioSignalError);
            Assert.All(run.Candidates, candidate => Assert.NotNull(candidate.EditorialScore));
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Fact]
    public async Task Analysis_migration_preserves_existing_projects_and_adds_phase_2c_tables()
    {
        var path = Path.Combine(Path.GetTempPath(), $"clipforge-analysis-migration-{Guid.NewGuid():N}.db");
        try
        {
            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={path}").Options;
            await using (var db = new AppDbContext(options))
            {
                await db.Database.MigrateAsync();
                db.Projects.Add(new Project { Id = Guid.NewGuid(), Name = "preserved" });
                await db.SaveChangesAsync();
            }
            await using (var db = new AppDbContext(options))
            {
                Assert.Equal("preserved", (await db.Projects.SingleAsync()).Name);
                var tables = await db.Database.SqlQueryRaw<string>(
                    "SELECT name AS Value FROM sqlite_master WHERE type = 'table'").ToListAsync();
                Assert.Contains("AnalysisRuns", tables);
                Assert.Contains("AnalysisChunks", tables);
                Assert.Contains("ClipCandidates", tables);
            }
        }
        finally
        {
            SqliteConnection.ClearAllPools();
            if (File.Exists(path)) File.Delete(path);
        }
    }

    [Fact]
    public async Task Retry_resumes_pending_chunks_without_executing_completed_checkpoints_again()
    {
        var fixture = await AnalysisFixture.CreateAsync(hardFailChunk: 1);
        try
        {
            var prepared = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            await Assert.ThrowsAsync<HighlightProviderException>(() =>
                fixture.Service.ProcessAsync(prepared.Run.Id, prepared.Job.Id, default));
            Assert.Equal(2, fixture.Provider.Calls);

            await using (var db = fixture.CreateDb())
            {
                var run = await db.AnalysisRuns.SingleAsync(item => item.Id == prepared.Run.Id);
                var job = await db.Jobs.SingleAsync(item => item.Id == prepared.Job.Id);
                run.Status = AnalysisStatuses.Failed;
                job.Status = JobStatus.Failed;
                await db.SaveChangesAsync();
            }
            fixture.Provider.HardFailChunk = null;
            var retried = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            Assert.True(retried.ShouldEnqueue);
            await fixture.Service.ProcessAsync(retried.Run.Id, retried.Job.Id, default);

            Assert.Equal(3, fixture.Provider.Calls);
            await using var verification = fixture.CreateDb();
            var completed = await verification.AnalysisRuns.Include(item => item.Chunks)
                .ThenInclude(chunk => chunk.InferenceAttempts)
                .SingleAsync(item => item.Id == prepared.Run.Id);
            Assert.Equal(AnalysisStatuses.Completed, completed.Status);
            Assert.All(completed.Chunks, item => Assert.Equal(AnalysisChunkStatuses.Completed, item.Status));
            Assert.Equal(completed.Chunks.Count + 1, completed.Chunks.Sum(item => item.InferenceAttempts.Count));
            Assert.Equal(2, completed.Chunks.Single(item => item.WindowIndex == 1).InferenceAttempts.Count);
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Fact]
    public async Task Cancellation_reaches_provider_without_changing_existing_media_state()
    {
        var fixture = await AnalysisFixture.CreateAsync(blockChunk: 0);
        try
        {
            var prepared = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            using var cancellation = new CancellationTokenSource(TimeSpan.FromMilliseconds(50));
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                fixture.Service.ProcessAsync(prepared.Run.Id, prepared.Job.Id, cancellation.Token));

            await using var db = fixture.CreateDb();
            var project = await db.Projects.Include(item => item.Clips).SingleAsync(item => item.Id == fixture.ProjectId);
            var revision = await db.TranscriptRevisions.SingleAsync(item => item.Id == fixture.RevisionId);
            Assert.Empty(project.Clips);
            Assert.True(revision.IsCurrent);
            Assert.Equal(fixture.RevisionId, (await db.AnalysisRuns.SingleAsync()).TranscriptRevisionId);
            Assert.Empty(await db.ClipCandidates.ToListAsync());
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Fact]
    public async Task Cancellation_between_chunks_preserves_completed_checkpoint_and_stops_before_next_call()
    {
        var fixture = await AnalysisFixture.CreateAsync();
        try
        {
            var prepared = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            using var cancellation = new CancellationTokenSource();
            fixture.Provider.AfterSuccessfulChunk = index =>
            {
                if (index == 0) cancellation.Cancel();
            };

            await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                fixture.Service.ProcessAsync(prepared.Run.Id, prepared.Job.Id, cancellation.Token));

            await using var db = fixture.CreateDb();
            var run = await db.AnalysisRuns.Include(item => item.Chunks).Include(item => item.Candidates)
                .SingleAsync(item => item.Id == prepared.Run.Id);
            Assert.Equal(1, fixture.Provider.Calls);
            Assert.Equal(AnalysisChunkStatuses.Completed, run.Chunks.Single(item => item.WindowIndex == 0).Status);
            Assert.Single(run.Candidates, item => item.SourceChunkIndex == 0);
            Assert.All(run.Chunks.Where(item => item.WindowIndex > 0),
                item => Assert.Equal(AnalysisChunkStatuses.Pending, item.Status));
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Theory]
    [InlineData("model")]
    [InlineData("prompt")]
    [InlineData("configuration")]
    public async Task Model_prompt_or_configuration_change_creates_a_new_analysis_fingerprint(string dimension)
    {
        var fixture = await AnalysisFixture.CreateAsync();
        try
        {
            var first = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            fixture.Provider.Descriptor = dimension switch
            {
                "model" => fixture.Provider.Descriptor with
                {
                    Model = "fixture-model-v2",
                    ConfigurationJson = "{\"model\":\"fixture-model-v2\",\"temperature\":0}",
                    ConfigurationFingerprint = new string('c', 64)
                },
                "prompt" => fixture.Provider.Descriptor with { PromptFingerprint = new string('d', 64) },
                "configuration" => fixture.Provider.Descriptor with
                {
                    ConfigurationJson = "{\"temperature\":0.1}",
                    ConfigurationFingerprint = new string('e', 64)
                },
                _ => throw new ArgumentOutOfRangeException(nameof(dimension))
            };

            var changed = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);

            Assert.False(changed.AlreadyExisted);
            Assert.NotEqual(first.Run.Id, changed.Run.Id);
            Assert.NotEqual(first.Run.AnalysisFingerprint, changed.Run.AnalysisFingerprint);
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Fact]
    public async Task New_transcript_revision_creates_a_new_analysis_fingerprint()
    {
        var fixture = await AnalysisFixture.CreateAsync();
        try
        {
            var first = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            var newRevisionId = await fixture.CreateNewCurrentRevisionAsync();

            var changed = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);

            Assert.False(changed.AlreadyExisted);
            Assert.Equal(newRevisionId, changed.Run.TranscriptRevisionId);
            Assert.NotEqual(first.Run.AnalysisFingerprint, changed.Run.AnalysisFingerprint);
        }
        finally
        {
            fixture.Dispose();
        }
    }

    [Fact]
    public async Task A_promoted_clip_cannot_be_linked_to_two_candidates()
    {
        var fixture = await AnalysisFixture.CreateAsync();
        try
        {
            var prepared = await fixture.Service.PrepareAsync(fixture.ProjectId, new("auto", 5), default);
            await fixture.Service.ProcessAsync(prepared.Run.Id, prepared.Job.Id, default);

            await using var db = fixture.CreateDb();
            var candidates = await db.ClipCandidates.OrderBy(item => item.StartSeconds).Take(2).ToListAsync();
            Assert.Equal(2, candidates.Count);
            var clip = new Clip
            {
                Id = Guid.NewGuid(),
                ProjectId = fixture.ProjectId,
                Title = "promotion uniqueness",
                StartSeconds = candidates[0].StartSeconds,
                EndSeconds = candidates[0].EndSeconds
            };
            db.Clips.Add(clip);
            candidates[0].PromotedClipId = clip.Id;
            candidates[1].PromotedClipId = clip.Id;

            await Assert.ThrowsAsync<DbUpdateException>(() => db.SaveChangesAsync());
        }
        finally
        {
            fixture.Dispose();
        }
    }

    private sealed class AnalysisFixture : IDisposable
    {
        private readonly string _root;
        private readonly DbContextOptions<AppDbContext> _options;

        private AnalysisFixture(
            string root,
            DbContextOptions<AppDbContext> options,
            Guid projectId,
            Guid revisionId,
            FakeHighlightProvider provider,
            AnalysisService service,
            double duration)
        {
            _root = root;
            _options = options;
            ProjectId = projectId;
            RevisionId = revisionId;
            Provider = provider;
            Service = service;
            Duration = duration;
        }

        public Guid ProjectId { get; }
        public Guid RevisionId { get; }
        public FakeHighlightProvider Provider { get; }
        public AnalysisService Service { get; }
        public double Duration { get; }

        public AppDbContext CreateDb() => new(_options);

        public async Task<Guid> CreateNewCurrentRevisionAsync()
        {
            var transcriptPath = Path.Combine(_root, "transcript-v2.json");
            const int wordCount = 150;
            var words = Enumerable.Range(0, wordCount).Select(index => new
            {
                start = (double)index,
                end = index + 0.8,
                text = index == 0 ? "updated" : $"word{index}",
                probability = 0.99
            }).ToArray();
            await File.WriteAllTextAsync(transcriptPath, JsonSerializer.Serialize(new
            {
                language = "en",
                duration = Duration,
                wordTimestamps = true,
                segments = new[] { new { start = 0d, end = Duration, text = "fixture updated", words } }
            }));
            var hash = Convert.ToHexString(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath))).ToLowerInvariant();
            var revisionId = Guid.NewGuid();
            await using var db = CreateDb();
            var current = await db.TranscriptRevisions.SingleAsync(item => item.IsCurrent);
            current.IsCurrent = false;
            db.TranscriptRevisions.Add(new TranscriptRevision
            {
                Id = revisionId,
                ProjectId = ProjectId,
                SchemaVersion = 1,
                ContentHash = hash,
                JsonPath = transcriptPath,
                SrtPath = Path.Combine(_root, "transcript-v2.srt"),
                DurationSeconds = Duration,
                WordCount = wordCount,
                IsCurrent = true,
                IsWordAnalysisCompatible = true
            });
            var project = await db.Projects.SingleAsync(item => item.Id == ProjectId);
            project.TranscriptJsonPath = transcriptPath;
            project.TranscriptSrtPath = Path.Combine(_root, "transcript-v2.srt");
            await db.SaveChangesAsync();
            return revisionId;
        }

        public static async Task<AnalysisFixture> CreateAsync(
            int? failChunk = null,
            int? hardFailChunk = null,
            int? blockChunk = null,
            IAudioSignalAnalyzer? audioSignalAnalyzer = null)
        {
            var root = Path.Combine(Path.GetTempPath(), $"clipforge-analysis-{Guid.NewGuid():N}");
            Directory.CreateDirectory(root);
            var transcriptPath = Path.Combine(root, "transcript.json");
            const int wordCount = 150;
            const double duration = 150;
            var words = Enumerable.Range(0, wordCount).Select(index => new
            {
                start = (double)index,
                end = index + 0.8,
                text = $"word{index}",
                probability = 0.99
            }).ToArray();
            var document = new
            {
                language = "en",
                duration,
                wordTimestamps = true,
                segments = new[] { new { start = 0d, end = duration, text = "fixture", words } }
            };
            await File.WriteAllTextAsync(transcriptPath, JsonSerializer.Serialize(document));
            var hash = Convert.ToHexString(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath))).ToLowerInvariant();
            var projectId = Guid.NewGuid();
            var revisionId = Guid.NewGuid();
            var databasePath = Path.Combine(root, "test.db");
            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={databasePath}").Options;
            await using (var db = new AppDbContext(options))
            {
                await db.Database.MigrateAsync();
                db.Projects.Add(new Project
                {
                    Id = projectId,
                    Name = "fixture",
                    DurationSeconds = duration,
                    TranscriptJsonPath = transcriptPath,
                    TranscriptSrtPath = Path.Combine(root, "transcript.srt")
                });
                db.TranscriptRevisions.Add(new TranscriptRevision
                {
                    Id = revisionId,
                    ProjectId = projectId,
                    SchemaVersion = 1,
                    ContentHash = hash,
                    JsonPath = transcriptPath,
                    SrtPath = Path.Combine(root, "transcript.srt"),
                    DurationSeconds = duration,
                    WordCount = wordCount,
                    IsCurrent = true,
                    IsWordAnalysisCompatible = true
                });
                await db.SaveChangesAsync();
            }

            var factory = new TestDbContextFactory(options);
            var provider = new FakeHighlightProvider(failChunk, hardFailChunk, blockChunk);
            var service = new AnalysisService(factory, new TranscriptSnapshotReader(), new TranscriptChunker(),
                new BoundaryRefiner(), new CandidateDeduplicator(), new EditorialRankingPolicy(),
                audioSignalAnalyzer ?? new UnavailableAudioSignalAnalyzer(), provider,
                NullLogger<AnalysisService>.Instance);
            return new(root, options, projectId, revisionId, provider, service, duration);
        }

        public void Dispose()
        {
            SqliteConnection.ClearAllPools();
            if (Directory.Exists(_root)) Directory.Delete(_root, true);
        }
    }

    private sealed class ThrowingAudioSignalAnalyzer : IAudioSignalAnalyzer
    {
        public Task<AudioSignalTimeline?> AnalyzeAsync(Project project, CancellationToken ct) =>
            Task.FromException<AudioSignalTimeline?>(new InvalidOperationException("fixture audio failure"));
    }

    private sealed class FakeHighlightProvider(int? failChunk, int? hardFailChunk, int? blockChunk) : IHighlightProvider
    {
        public int Calls { get; private set; }
        public int? HardFailChunk { get; set; } = hardFailChunk;
        public string Name => "fake";
        public HighlightProviderDescriptor Descriptor { get; set; } = new(
            "fake", "fixture-model", "highlight-v2", "narrative-rubric-v1", new string('a', 64),
            CandidateJsonContract.SchemaVersion, "{\"temperature\":0}", new string('b', 64));
        public Action<int>? AfterSuccessfulChunk { get; set; }

        public Task<HighlightProviderStatus> CheckHealthAsync(CancellationToken cancellationToken) =>
            Task.FromResult(new HighlightProviderStatus(Name, true, true, Descriptor.Model, [Descriptor.Model], "ok"));

        public async Task<HighlightProviderResult> AnalyzeChunkAsync(
            TranscriptSnapshot snapshot,
            TranscriptChunk chunk,
            CandidateValidationOptions? validationOptions,
            CancellationToken cancellationToken)
        {
            Calls++;
            cancellationToken.ThrowIfCancellationRequested();
            if (chunk.Index == blockChunk)
                await Task.Delay(Timeout.InfiniteTimeSpan, cancellationToken);
            if (chunk.Index == failChunk)
                throw new HighlightProviderException(HighlightProviderFailure.InvalidResponse, "invalid fixture response",
                    attempts: 2, usage: HighlightProviderUsage.Add(
                        Usage(1, "initial", 100, 10, 50, 30, 100, 10, 15),
                        Usage(2, "repair", 100, 10, 50, 30, 100, 10, 15)));
            if (chunk.Index == HardFailChunk)
                throw new HighlightProviderException(HighlightProviderFailure.ServerUnavailable,
                    "fixture server unavailable", attempts: 1,
                    usage: Usage(1, "initial", 100, 10, 50, 30, 200, 20, 60));
            var end = Math.Min(chunk.StartWordIndex + 19, chunk.EndWordIndex);
            var range = new WordRange(chunk.StartWordIndex, end);
            var time = WordTimestampMapper.Map(snapshot, range, chunk);
            var candidate = new ValidatedCandidate(0, range, time,
                $"Candidate {chunk.Index}",
                $"word{chunk.StartWordIndex} word{chunk.StartWordIndex + 1}",
                CandidateNarrativeRecipe.Storytelling,
                new(CandidateNarrativeElementStatus.Present, CandidateNarrativeElementStatus.Present,
                    CandidateNarrativeElementStatus.Present, CandidateNarrativeElementStatus.Present,
                    CandidateNarrativeElementStatus.Present, CandidateNarrativeElementStatus.Present),
                [new(new(chunk.StartWordIndex, chunk.StartWordIndex + 1),
                    $"word{chunk.StartWordIndex} word{chunk.StartWordIndex + 1}")],
                "Complete narrative fixture.", new(8, 9, 8, 9, 7, 8, 9), range.Length, 0.8);
            AfterSuccessfulChunk?.Invoke(chunk.Index);
            return new HighlightProviderResult([candidate], Descriptor.Provider, Descriptor.Model,
                Descriptor.PromptVersion, Descriptor.RubricVersion, Descriptor.PromptFingerprint, 1, [],
                Usage(1, "initial", 100, 10, 50, 30, 200, 20, 60));
        }

        private static HighlightProviderUsage Usage(
            int attempt, string kind, long total, long load, long promptDuration, long evalDuration,
            int promptTokens, int cachedTokens, int outputTokens) => HighlightProviderUsage.FromCall(new(
                attempt, kind, total, load, promptDuration, evalDuration,
                promptTokens, cachedTokens, outputTokens, "stop"));
    }

    private sealed class TestDbContextFactory(DbContextOptions<AppDbContext> options)
        : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }
}
