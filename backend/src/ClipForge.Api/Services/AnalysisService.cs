using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record AnalysisEnqueueResult(AnalysisRun Run, Job Job, bool AlreadyExisted, bool ShouldEnqueue);

public sealed record AnalysisRunDto(
    Guid Id,
    Guid ProjectId,
    Guid TranscriptRevisionId,
    string Status,
    string Provider,
    string Model,
    string PromptVersion,
    string RubricVersion,
    int CandidateSchemaVersion,
    string ContentType,
    string EffectiveContentType,
    string ContentTypeSource,
    string RankingPolicyVersion,
    string RankingRubricVersion,
    string ObjectiveSignalVersion,
    string RankingPolicyFingerprint,
    string AudioSignalStatus,
    string? AudioSignalError,
    int RequestedCandidateCount,
    string AnalysisFingerprint,
    string RawResponsePolicy,
    string? ErrorMessage,
    DateTimeOffset CreatedAt,
    DateTimeOffset? StartedAt,
    DateTimeOffset? CompletedAt,
    int TotalChunks,
    int CompletedChunks,
    int FailedChunks,
    int CandidateCount)
{
    public static AnalysisRunDto From(AnalysisRun run) => new(
        run.Id, run.ProjectId, run.TranscriptRevisionId, run.Status, run.Provider, run.Model,
        run.PromptVersion, run.RubricVersion, run.CandidateSchemaVersion, run.ContentType,
        run.EffectiveContentType, run.ContentTypeSource, run.RankingPolicyVersion,
        run.RankingRubricVersion, run.ObjectiveSignalVersion, run.RankingPolicyFingerprint,
        run.AudioSignalStatus, run.AudioSignalError,
        run.RequestedCandidateCount, run.AnalysisFingerprint, run.RawResponsePolicy, run.ErrorMessage,
        run.CreatedAt, run.StartedAt, run.CompletedAt, run.Chunks.Count,
        run.Chunks.Count(chunk => chunk.Status == AnalysisChunkStatuses.Completed),
        run.Chunks.Count(chunk => chunk.Status == AnalysisChunkStatuses.Failed), run.Candidates.Count);
}

public sealed record ClipCandidateDto(
    Guid Id,
    Guid AnalysisRunId,
    Guid TranscriptRevisionId,
    int StartWordIndex,
    int EndWordIndex,
    double StartSeconds,
    double EndSeconds,
    string Title,
    string Hook,
    string Justification,
    string NarrativeRecipe,
    string NarrativeElementsJson,
    string EvidenceJson,
    double? EditorialScore,
    int? RankingPosition,
    string RankingState,
    string RankingExplanationJson,
    string RankingPolicyVersion,
    string RankingPolicyFingerprint,
    double HookStrengthScore,
    double SelfContainmentScore,
    double PayoffScore,
    double ClarityScore,
    double ValueScore,
    double PacingScore,
    double ContentFitScore,
    string ObjectiveSignalsJson,
    Guid? DeduplicationGroupId,
    string DeduplicationState,
    string? DeduplicationReason,
    string ReviewState,
    Guid? PromotedClipId,
    bool IsFromCurrentTranscript)
{
    public static ClipCandidateDto From(ClipCandidate candidate, Guid? currentRevisionId) => new(
        candidate.Id, candidate.AnalysisRunId, candidate.TranscriptRevisionId,
        candidate.StartWordIndex, candidate.EndWordIndex, candidate.StartSeconds, candidate.EndSeconds,
        candidate.Title, candidate.Hook, candidate.Justification, candidate.NarrativeRecipe,
        candidate.NarrativeElementsJson, candidate.EvidenceJson, candidate.EditorialScore,
        candidate.RankingPosition, candidate.RankingState, candidate.RankingExplanationJson,
        candidate.RankingPolicyVersion, candidate.RankingPolicyFingerprint,
        candidate.HookStrengthScore, candidate.SelfContainmentScore, candidate.PayoffScore,
        candidate.ClarityScore, candidate.ValueScore, candidate.PacingScore, candidate.ContentFitScore,
        candidate.ObjectiveSignalsJson, candidate.DeduplicationGroupId, candidate.DeduplicationState,
        candidate.DeduplicationReason, candidate.ReviewState, candidate.PromotedClipId,
        candidate.TranscriptRevisionId == currentRevisionId);
}

public sealed class AnalysisService(
    IDbContextFactory<AppDbContext> factory,
    ITranscriptSnapshotReader snapshotReader,
    ITranscriptChunker chunker,
    IBoundaryRefiner boundaryRefiner,
    ICandidateDeduplicator deduplicator,
    IRankingPolicy rankingPolicy,
    IAudioSignalAnalyzer audioSignalAnalyzer,
    IHighlightProvider provider,
    ILogger<AnalysisService> logger)
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.SnakeCaseLower) }
    };
    private static readonly TranscriptChunkingOptions DefaultChunking = new();
    private static readonly CandidateValidationOptions DefaultValidation = new(MaximumCandidates: 5);
    private static readonly HashSet<string> LegacyContentTypes =
        ["storytelling", "humor_stream", "informative", "other"];

    public async Task<AnalysisEnqueueResult> PrepareAsync(
        Guid projectId,
        CreateAnalysisRequest request,
        CancellationToken ct)
    {
        var requestedContentType = string.IsNullOrWhiteSpace(request.ContentType)
            ? "auto"
            : request.ContentType.Trim().ToLowerInvariant();
        if (!EditorialContentTypes.Supported.Contains(requestedContentType) && !LegacyContentTypes.Contains(requestedContentType))
            throw new ArgumentException("Tipo de conteúdo inválido.", nameof(request));
        var contentType = NormalizeContentType(requestedContentType);
        if (request.RequestedCandidateCount is <= 0 or > 100)
            throw new ArgumentException("A quantidade solicitada deve ficar entre 1 e 100.", nameof(request));

        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.AsNoTracking().FirstOrDefaultAsync(item => item.Id == projectId, ct)
            ?? throw new KeyNotFoundException("Projeto não encontrado.");
        var revision = await db.TranscriptRevisions.AsNoTracking()
            .FirstOrDefaultAsync(item => item.ProjectId == projectId && item.IsCurrent, ct)
            ?? throw new InvalidOperationException("Transcreva o projeto antes de iniciar a análise.");
        if (!revision.IsWordAnalysisCompatible)
            throw new InvalidOperationException(revision.IncompatibilityReason ??
                "A revisão atual não é compatível com análise por palavra.");

        var snapshot = await ReadSnapshotAsync(revision, ct);
        snapshot.EnsureWordAnalysisCompatible();
        var chunks = chunker.Chunk(snapshot, DefaultChunking);
        if (chunks.Count == 0)
            throw new InvalidOperationException("A revisão atual não contém palavras para análise.");

        var descriptor = provider.Descriptor;
        var validation = DefaultValidation with
        {
            MaximumCandidates = Math.Min(request.RequestedCandidateCount, CandidateJsonContract.MaximumCandidates)
        };
        var execution = new AnalysisExecutionConfiguration(
            contentType, request.RequestedCandidateCount, DefaultChunking, validation,
            descriptor.ConfigurationJson, rankingPolicy.PolicyVersion, rankingPolicy.RubricVersion,
            rankingPolicy.ObjectiveSignalVersion, rankingPolicy.Fingerprint);
        var configurationJson = JsonSerializer.Serialize(execution, JsonOptions);
        var modelFingerprint = Hash($"{descriptor.Provider}\n{descriptor.Model}\n{descriptor.ConfigurationFingerprint}");
        var configurationFingerprint = Hash(configurationJson);
        var analysisFingerprint = Hash(string.Join('\n',
            revision.Id.ToString("N"),
            snapshot.ContentHash,
            descriptor.PromptFingerprint,
            descriptor.PromptVersion,
            descriptor.RubricVersion,
            descriptor.CandidateSchemaVersion.ToString(),
            modelFingerprint,
            DefaultChunking.Fingerprint(),
            rankingPolicy.Fingerprint,
            configurationFingerprint));

        var existing = await db.AnalysisRuns.AsSplitQuery().Include(run => run.Chunks).Include(run => run.Candidates)
            .FirstOrDefaultAsync(run => run.AnalysisFingerprint == analysisFingerprint, ct);
        if (existing is not null)
            return await RequeueIfNeededAsync(db, existing, ct);

        var run = new AnalysisRun
        {
            Id = Guid.NewGuid(),
            ProjectId = project.Id,
            TranscriptRevisionId = revision.Id,
            Provider = descriptor.Provider,
            Model = descriptor.Model,
            PromptVersion = descriptor.PromptVersion,
            RubricVersion = descriptor.RubricVersion,
            CandidateSchemaVersion = descriptor.CandidateSchemaVersion,
            ContentType = contentType,
            EffectiveContentType = contentType == EditorialContentTypes.Auto ? EditorialContentTypes.Generic : contentType,
            ContentTypeSource = contentType == EditorialContentTypes.Auto ? "automatic_suggestion" : "manual",
            RankingPolicyVersion = rankingPolicy.PolicyVersion,
            RankingRubricVersion = rankingPolicy.RubricVersion,
            ObjectiveSignalVersion = rankingPolicy.ObjectiveSignalVersion,
            RankingPolicyFingerprint = rankingPolicy.Fingerprint,
            ConfigurationJson = configurationJson,
            RequestedCandidateCount = request.RequestedCandidateCount,
            TranscriptFingerprint = snapshot.ContentHash,
            PromptFingerprint = descriptor.PromptFingerprint,
            ModelFingerprint = modelFingerprint,
            ChunkingFingerprint = DefaultChunking.Fingerprint(),
            ConfigurationFingerprint = configurationFingerprint,
            AnalysisFingerprint = analysisFingerprint,
            RawResponsePolicy = AnalysisRetentionPolicies.DiscardRawResponses
        };
        foreach (var chunk in chunks)
            run.Chunks.Add(CreateChunk(run.Id, chunk, analysisFingerprint));
        var job = Job.Create(JobKinds.Analyze, project.Id, analysisRunId: run.Id);
        db.AnalysisRuns.Add(run);
        db.Jobs.Add(job);
        try
        {
            await db.SaveChangesAsync(ct);
            return new(run, job, false, true);
        }
        catch (DbUpdateException)
        {
            await using var concurrentDb = await factory.CreateDbContextAsync(ct);
            var concurrent = await concurrentDb.AnalysisRuns.AsSplitQuery().Include(item => item.Chunks)
                .Include(item => item.Candidates)
                .FirstOrDefaultAsync(item => item.AnalysisFingerprint == analysisFingerprint, ct);
            if (concurrent is null) throw;
            return await RequeueIfNeededAsync(concurrentDb, concurrent, ct);
        }
    }

    public async Task ProcessAsync(Guid analysisRunId, Guid jobId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var run = await db.AnalysisRuns.AsSplitQuery().Include(item => item.Project).Include(item => item.TranscriptRevision)
            .Include(item => item.Chunks).Include(item => item.Candidates)
            .FirstOrDefaultAsync(item => item.Id == analysisRunId, ct)
            ?? throw new InvalidOperationException("Execução de análise não encontrada.");
        var execution = JsonSerializer.Deserialize<AnalysisExecutionConfiguration>(run.ConfigurationJson, JsonOptions)
            ?? throw new InvalidOperationException("A configuração persistida da análise é inválida.");
        EnsureProviderCompatibility(run, provider.Descriptor, execution);
        EnsureRankingCompatibility(run, execution);
        var snapshot = await ReadSnapshotAsync(run.TranscriptRevision, ct);
        if (!string.Equals(snapshot.ContentHash, run.TranscriptFingerprint, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("A transcrição mudou desde a criação da análise.");
        var chunks = chunker.Chunk(snapshot, execution.Chunking);
        EnsureChunkCheckpoints(run, chunks);

        run.Status = AnalysisStatuses.Running;
        run.StartedAt ??= DateTimeOffset.UtcNow;
        run.CompletedAt = null;
        run.ErrorMessage = null;
        run.UpdatedAt = DateTimeOffset.UtcNow;
        foreach (var interrupted in run.Chunks.Where(item => item.Status == AnalysisChunkStatuses.Running))
            interrupted.Status = AnalysisChunkStatuses.Pending;
        await db.SaveChangesAsync(ct);

        for (var index = 0; index < chunks.Count; index++)
        {
            ct.ThrowIfCancellationRequested();
            var chunk = chunks[index];
            var checkpoint = run.Chunks.Single(item => item.WindowIndex == chunk.Index);
            if (checkpoint.Status is AnalysisChunkStatuses.Completed or AnalysisChunkStatuses.Failed)
            {
                await UpdateJobProgressAsync(db, jobId, run.Chunks, ct);
                continue;
            }

            checkpoint.Status = AnalysisChunkStatuses.Running;
            checkpoint.StartedAt = DateTimeOffset.UtcNow;
            checkpoint.ErrorMessage = null;
            await db.SaveChangesAsync(ct);
            try
            {
                var result = await provider.AnalyzeChunkAsync(snapshot, chunk, execution.Validation, ct);
                EnsureResultCompatibility(run, result);
                var previous = run.Candidates.Where(item => item.SourceChunkIndex == chunk.Index).ToArray();
                if (previous.Length > 0)
                {
                    db.ClipCandidates.RemoveRange(previous);
                    foreach (var item in previous) run.Candidates.Remove(item);
                }
                foreach (var candidate in result.Candidates)
                {
                    var entity = MaterializeCandidate(run, snapshot, chunk, candidate, execution.Validation);
                    db.ClipCandidates.Add(entity);
                }
                checkpoint.Status = AnalysisChunkStatuses.Completed;
                checkpoint.Attempts += result.Attempts;
                checkpoint.CandidateCount = result.Candidates.Count;
                checkpoint.ValidationErrorsJson = result.FirstAttemptErrors.Count == 0
                    ? null
                    : JsonSerializer.Serialize(result.FirstAttemptErrors, JsonOptions);
                checkpoint.TotalDurationNanoseconds += result.Usage.TotalDurationNanoseconds;
                checkpoint.LoadDurationNanoseconds += result.Usage.LoadDurationNanoseconds;
                checkpoint.PromptEvalDurationNanoseconds += result.Usage.PromptEvalDurationNanoseconds;
                checkpoint.EvalDurationNanoseconds += result.Usage.EvalDurationNanoseconds;
                checkpoint.PromptTokens += result.Usage.PromptTokens;
                checkpoint.CachedPromptTokens += result.Usage.CachedPromptTokens;
                checkpoint.OutputTokens += result.Usage.OutputTokens;
                PersistInferenceAttempts(db, checkpoint, result.Usage);
                checkpoint.CompletedAt = DateTimeOffset.UtcNow;
                // A valid provider result and its checkpoint are one atomic unit.
                // If cancellation arrives after generation, finish this local
                // commit and honor it before the next chunk instead of losing
                // completed work and calling the model again on resume.
                await UpdateJobProgressAsync(db, jobId, run.Chunks, CancellationToken.None);
            }
            catch (HighlightProviderException exception) when (
                exception.Failure == HighlightProviderFailure.InvalidResponse)
            {
                logger.LogWarning(exception, "Chunk {ChunkIndex} da análise {AnalysisRunId} foi rejeitado", chunk.Index, run.Id);
                checkpoint.Status = AnalysisChunkStatuses.Failed;
                checkpoint.Attempts += exception.Attempts > 0 ? exception.Attempts : 2;
                if (exception.Usage is { } usage)
                {
                    checkpoint.TotalDurationNanoseconds += usage.TotalDurationNanoseconds;
                    checkpoint.LoadDurationNanoseconds += usage.LoadDurationNanoseconds;
                    checkpoint.PromptEvalDurationNanoseconds += usage.PromptEvalDurationNanoseconds;
                    checkpoint.EvalDurationNanoseconds += usage.EvalDurationNanoseconds;
                    checkpoint.PromptTokens += usage.PromptTokens;
                    checkpoint.CachedPromptTokens += usage.CachedPromptTokens;
                    checkpoint.OutputTokens += usage.OutputTokens;
                    PersistInferenceAttempts(db, checkpoint, usage);
                }
                checkpoint.ErrorMessage = Limit(exception.Message, 2000);
                checkpoint.CompletedAt = DateTimeOffset.UtcNow;
                await UpdateJobProgressAsync(db, jobId, run.Chunks, ct);
            }
            catch (HighlightProviderException exception)
            {
                checkpoint.Status = AnalysisChunkStatuses.Failed;
                checkpoint.Attempts += exception.Attempts;
                if (exception.Usage is { } usage)
                {
                    checkpoint.TotalDurationNanoseconds += usage.TotalDurationNanoseconds;
                    checkpoint.LoadDurationNanoseconds += usage.LoadDurationNanoseconds;
                    checkpoint.PromptEvalDurationNanoseconds += usage.PromptEvalDurationNanoseconds;
                    checkpoint.EvalDurationNanoseconds += usage.EvalDurationNanoseconds;
                    checkpoint.PromptTokens += usage.PromptTokens;
                    checkpoint.CachedPromptTokens += usage.CachedPromptTokens;
                    checkpoint.OutputTokens += usage.OutputTokens;
                    PersistInferenceAttempts(db, checkpoint, usage);
                }
                checkpoint.ErrorMessage = Limit(exception.Message, 2000);
                checkpoint.CompletedAt = DateTimeOffset.UtcNow;
                await db.SaveChangesAsync(CancellationToken.None);
                throw;
            }
            catch
            {
                checkpoint.Status = AnalysisChunkStatuses.Failed;
                checkpoint.ErrorMessage = "A chamada ao provedor não foi concluída; este chunk poderá ser retomado.";
                checkpoint.CompletedAt = DateTimeOffset.UtcNow;
                await db.SaveChangesAsync(CancellationToken.None);
                throw;
            }
        }

        ApplyDeduplication(run, snapshot);
        var audio = await AnalyzeAudioOptionalAsync(run, ct);
        ApplyRanking(run, snapshot, audio);
        var failed = run.Chunks.Count(item => item.Status == AnalysisChunkStatuses.Failed);
        run.Status = failed == 0 ? AnalysisStatuses.Completed : AnalysisStatuses.CompletedWithErrors;
        run.ErrorMessage = failed == 0 ? null : $"{failed} de {run.Chunks.Count} chunks falharam após a tentativa de reparo.";
        run.CompletedAt = DateTimeOffset.UtcNow;
        run.UpdatedAt = DateTimeOffset.UtcNow;
        await db.SaveChangesAsync(ct);
    }

    private static void PersistInferenceAttempts(
        AppDbContext db,
        AnalysisChunk checkpoint,
        HighlightProviderUsage usage)
    {
        foreach (var call in usage.Calls)
        {
            var entity = new AnalysisInferenceAttempt
            {
                Id = Guid.NewGuid(),
                AnalysisChunkId = checkpoint.Id,
                Attempt = checkpoint.Attempts - usage.Calls.Count + call.Attempt,
                Kind = call.Kind,
                DoneReason = call.DoneReason,
                TotalDurationNanoseconds = call.TotalDurationNanoseconds,
                LoadDurationNanoseconds = call.LoadDurationNanoseconds,
                PromptEvalDurationNanoseconds = call.PromptEvalDurationNanoseconds,
                EvalDurationNanoseconds = call.EvalDurationNanoseconds,
                OverheadDurationNanoseconds = call.OverheadDurationNanoseconds,
                PromptTokens = call.PromptTokens,
                CachedPromptTokens = call.CachedPromptTokens,
                UncachedPromptTokens = call.UncachedPromptTokens,
                OutputTokens = call.OutputTokens,
                CacheHitRatio = call.CacheHitRatio,
                PrefillTokensPerSecond = call.PrefillTokensPerSecond,
                DecodeTokensPerSecond = call.DecodeTokensPerSecond,
                DecodeMillisecondsPerToken = call.DecodeMillisecondsPerToken
            };
            checkpoint.InferenceAttempts.Add(entity);
            db.AnalysisInferenceAttempts.Add(entity);
        }
    }

    private static AnalysisChunk CreateChunk(Guid runId, TranscriptChunk chunk, string analysisFingerprint) => new()
    {
        Id = Guid.NewGuid(),
        AnalysisRunId = runId,
        WindowIndex = chunk.Index,
        StartWordIndex = chunk.StartWordIndex,
        EndWordIndex = chunk.EndWordIndex,
        Checksum = ChunkChecksum(analysisFingerprint, chunk)
    };

    private async Task<AnalysisEnqueueResult> RequeueIfNeededAsync(
        AppDbContext db,
        AnalysisRun run,
        CancellationToken ct)
    {
        var job = await db.Jobs.FirstOrDefaultAsync(item => item.AnalysisRunId == run.Id, ct);
        if (job is null)
        {
            job = Job.Create(JobKinds.Analyze, run.ProjectId, analysisRunId: run.Id);
            db.Jobs.Add(job);
        }
        var terminal = run.Status is AnalysisStatuses.Completed or AnalysisStatuses.CompletedWithErrors;
        if (terminal) return new(run, job, true, false);
        var active = job.Status is JobStatus.Queued or JobStatus.Running;
        if (active) return new(run, job, true, false);

        run.Status = AnalysisStatuses.Queued;
        run.ErrorMessage = null;
        run.CompletedAt = null;
        run.UpdatedAt = DateTimeOffset.UtcNow;
        foreach (var chunk in run.Chunks.Where(item => item.Status != AnalysisChunkStatuses.Completed))
        {
            chunk.Status = AnalysisChunkStatuses.Pending;
            chunk.ErrorMessage = null;
            chunk.CompletedAt = null;
        }
        job.Status = JobStatus.Queued;
        job.Progress = 0;
        job.ErrorMessage = null;
        job.StartedAt = null;
        job.CompletedAt = null;
        await db.SaveChangesAsync(ct);
        return new(run, job, true, true);
    }

    private ClipCandidate MaterializeCandidate(
        AnalysisRun run,
        TranscriptSnapshot snapshot,
        TranscriptChunk chunk,
        ValidatedCandidate candidate,
        CandidateValidationOptions validation)
    {
        var refined = boundaryRefiner.Refine(snapshot, candidate.WordRange);
        var refinedTime = WordTimestampMapper.Map(snapshot, refined);
        if (refinedTime.DurationSeconds < validation.MinimumDurationSeconds ||
            refinedTime.DurationSeconds > validation.MaximumDurationSeconds)
        {
            refined = candidate.WordRange;
            refinedTime = candidate.TimeRange;
        }
        return new()
        {
            Id = Guid.NewGuid(),
            AnalysisRunId = run.Id,
            TranscriptRevisionId = run.TranscriptRevisionId,
            SourceChunkIndex = chunk.Index,
            SourceCandidateIndex = candidate.SourceIndex,
            StartWordIndex = refined.StartWordIndex,
            EndWordIndex = refined.EndWordIndex,
            StartSeconds = refinedTime.StartSeconds,
            EndSeconds = refinedTime.EndSeconds,
            Title = candidate.Title,
            Hook = candidate.Hook,
            Justification = candidate.Justification,
            NarrativeRecipe = Snake(candidate.NarrativeRecipe),
            NarrativeElementsJson = JsonSerializer.Serialize(candidate.NarrativeElements, JsonOptions),
            EvidenceJson = JsonSerializer.Serialize(candidate.Evidence, JsonOptions),
            HookStrengthScore = candidate.Scores.HookStrength,
            SelfContainmentScore = candidate.Scores.SelfContainment,
            PayoffScore = candidate.Scores.Payoff,
            ClarityScore = candidate.Scores.Clarity,
            ValueScore = candidate.Scores.Value,
            PacingScore = candidate.Scores.Pacing,
            ContentFitScore = candidate.Scores.ContentFit,
            SpokenWordCount = candidate.SpokenWordCount,
            SpeechCoverageRatio = candidate.SpeechCoverageRatio,
            ObjectiveSignalsJson = JsonSerializer.Serialize(new
            {
                spokenWordCount = candidate.SpokenWordCount,
                speechCoverageRatio = candidate.SpeechCoverageRatio
            }, JsonOptions)
        };
    }

    private async Task<AudioSignalTimeline?> AnalyzeAudioOptionalAsync(AnalysisRun run, CancellationToken ct)
    {
        try
        {
            var timeline = await audioSignalAnalyzer.AnalyzeAsync(run.Project, ct);
            run.AudioSignalStatus = timeline is null ? AudioSignalStatuses.Unavailable : AudioSignalStatuses.Completed;
            run.AudioSignalError = null;
            return timeline;
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception exception)
        {
            logger.LogWarning(exception, "O sinal de áudio opcional da análise {AnalysisRunId} não pôde ser calculado", run.Id);
            run.AudioSignalStatus = AudioSignalStatuses.Failed;
            run.AudioSignalError = Limit(exception.Message, 1000);
            return null;
        }
    }

    private void ApplyRanking(AnalysisRun run, TranscriptSnapshot snapshot, AudioSignalTimeline? audio)
    {
        var effectiveContentType = run.ContentType == EditorialContentTypes.Auto
            ? SuggestContentType(run.Candidates.Where(candidate => candidate.DeduplicationState == CandidateDeduplicationStates.Kept))
            : run.ContentType;
        run.EffectiveContentType = effectiveContentType;
        run.ContentTypeSource = run.ContentType == EditorialContentTypes.Auto ? "automatic_suggestion" : "manual";

        foreach (var candidate in run.Candidates)
        {
            var range = new WordRange(candidate.StartWordIndex, candidate.EndWordIndex);
            var timeRange = new TimestampRange(candidate.StartSeconds, candidate.EndSeconds);
            var audioSignals = audio?.Measure(timeRange);
            var objective = ObjectiveSignalCalculator.Calculate(snapshot, range, timeRange,
                audioSignals?.EnergyPercentile, audioSignals?.PeakPercentile, audioSignals?.BoundarySilenceRatio);
            var elements = JsonSerializer.Deserialize<CandidateNarrativeElements>(candidate.NarrativeElementsJson, JsonOptions)
                ?? throw new InvalidOperationException("Os elementos narrativos persistidos são inválidos.");
            var evidence = JsonSerializer.Deserialize<CandidateEvidence[]>(candidate.EvidenceJson, JsonOptions) ?? [];
            var result = rankingPolicy.Evaluate(effectiveContentType, new(
                new(candidate.HookStrengthScore, candidate.SelfContainmentScore, candidate.PayoffScore,
                    candidate.ClarityScore, candidate.ValueScore, candidate.PacingScore, candidate.ContentFitScore),
                elements, evidence.Length, objective));
            candidate.EditorialScore = result.Score;
            candidate.RankingPosition = null;
            candidate.RankingState = candidate.DeduplicationState == CandidateDeduplicationStates.Suppressed
                ? CandidateRankingStates.Suppressed
                : result.MeetsMinimumQuality ? CandidateRankingStates.Pending : CandidateRankingStates.Rejected;
            candidate.RankingExplanationJson = JsonSerializer.Serialize(result, JsonOptions);
            candidate.RankingPolicyVersion = result.PolicyVersion;
            candidate.RankingPolicyFingerprint = result.PolicyFingerprint;
            candidate.SpokenWordCount = objective.SpokenWordCount;
            candidate.SpeechCoverageRatio = objective.SpeechCoverageRatio;
            candidate.ObjectiveSignalsJson = JsonSerializer.Serialize(objective, JsonOptions);
        }

        var eligible = run.Candidates
            .Where(candidate => candidate.RankingState == CandidateRankingStates.Pending)
            .OrderByDescending(candidate => candidate.EditorialScore)
            .ThenBy(candidate => candidate.StartSeconds)
            .ThenBy(candidate => candidate.Id)
            .ToArray();
        for (var index = 0; index < eligible.Length; index++)
        {
            var selected = index < run.RequestedCandidateCount;
            eligible[index].RankingState = selected ? CandidateRankingStates.Selected : CandidateRankingStates.NotSelected;
            eligible[index].RankingPosition = selected ? index + 1 : null;
        }
    }

    private void ApplyDeduplication(AnalysisRun run, TranscriptSnapshot snapshot)
    {
        foreach (var candidate in run.Candidates)
        {
            candidate.DeduplicationState = CandidateDeduplicationStates.Kept;
            candidate.DeduplicationGroupId = null;
            candidate.DeduplicationReason = null;
        }
        var inputs = run.Candidates.Select(candidate => new CandidateForDeduplication(
            candidate.Id.ToString("N"),
            new(candidate.StartWordIndex, candidate.EndWordIndex),
            new(candidate.StartSeconds, candidate.EndSeconds),
            string.Join(' ', snapshot.Words.Skip(candidate.StartWordIndex)
                .Take(candidate.EndWordIndex - candidate.StartWordIndex + 1).Select(word => word.Text)),
            MeanScore(candidate))).ToArray();
        var result = deduplicator.Deduplicate(inputs);
        var byId = run.Candidates.ToDictionary(item => item.Id.ToString("N"), StringComparer.Ordinal);
        foreach (var group in result.Groups)
        {
            var groupId = DeterministicGuid($"{run.Id:N}:{group.Winner.Id}");
            byId[group.Winner.Id].DeduplicationGroupId = groupId;
            foreach (var suppressed in group.Suppressed)
            {
                var candidate = byId[suppressed.Candidate.Id];
                candidate.DeduplicationGroupId = groupId;
                candidate.DeduplicationState = CandidateDeduplicationStates.Suppressed;
                candidate.DeduplicationReason = suppressed.Reason.ToString();
            }
        }
    }

    private static async Task UpdateJobProgressAsync(
        AppDbContext db,
        Guid jobId,
        IReadOnlyCollection<AnalysisChunk> chunks,
        CancellationToken ct)
    {
        var finished = chunks.Count(item => item.Status is AnalysisChunkStatuses.Completed or AnalysisChunkStatuses.Failed);
        var job = await db.Jobs.FirstOrDefaultAsync(item => item.Id == jobId, ct);
        if (job is not null) job.Progress = 5 + (int)Math.Floor(90d * finished / Math.Max(1, chunks.Count));
        await db.SaveChangesAsync(ct);
    }

    private static void EnsureProviderCompatibility(
        AnalysisRun run,
        HighlightProviderDescriptor descriptor,
        AnalysisExecutionConfiguration execution)
    {
        var modelFingerprint = Hash($"{descriptor.Provider}\n{descriptor.Model}\n{descriptor.ConfigurationFingerprint}");
        if (!string.Equals(run.Provider, descriptor.Provider, StringComparison.Ordinal) ||
            !string.Equals(run.Model, descriptor.Model, StringComparison.Ordinal) ||
            !string.Equals(run.PromptVersion, descriptor.PromptVersion, StringComparison.Ordinal) ||
            !string.Equals(run.RubricVersion, descriptor.RubricVersion, StringComparison.Ordinal) ||
            run.CandidateSchemaVersion != descriptor.CandidateSchemaVersion ||
            !string.Equals(run.PromptFingerprint, descriptor.PromptFingerprint, StringComparison.Ordinal) ||
            !string.Equals(run.ModelFingerprint, modelFingerprint, StringComparison.Ordinal) ||
            !string.Equals(execution.ProviderConfigurationJson, descriptor.ConfigurationJson, StringComparison.Ordinal))
            throw new InvalidOperationException("O provedor, modelo, prompt, rubrica, schema ou configuração mudou desde a criação da análise.");
    }

    private void EnsureRankingCompatibility(AnalysisRun run, AnalysisExecutionConfiguration execution)
    {
        if (!string.Equals(run.RankingPolicyVersion, rankingPolicy.PolicyVersion, StringComparison.Ordinal) ||
            !string.Equals(run.RankingRubricVersion, rankingPolicy.RubricVersion, StringComparison.Ordinal) ||
            !string.Equals(run.ObjectiveSignalVersion, rankingPolicy.ObjectiveSignalVersion, StringComparison.Ordinal) ||
            !string.Equals(run.RankingPolicyFingerprint, rankingPolicy.Fingerprint, StringComparison.Ordinal) ||
            !string.Equals(execution.RankingPolicyVersion, rankingPolicy.PolicyVersion, StringComparison.Ordinal) ||
            !string.Equals(execution.RankingRubricVersion, rankingPolicy.RubricVersion, StringComparison.Ordinal) ||
            !string.Equals(execution.ObjectiveSignalVersion, rankingPolicy.ObjectiveSignalVersion, StringComparison.Ordinal) ||
            !string.Equals(execution.RankingPolicyFingerprint, rankingPolicy.Fingerprint, StringComparison.Ordinal))
            throw new InvalidOperationException("A política, rubrica, sinais objetivos ou pesos de ranking mudaram desde a criação da análise.");
    }

    private static void EnsureResultCompatibility(AnalysisRun run, HighlightProviderResult result)
    {
        if (!string.Equals(run.Provider, result.Provider, StringComparison.Ordinal) ||
            !string.Equals(run.Model, result.Model, StringComparison.Ordinal) ||
            !string.Equals(run.PromptVersion, result.PromptVersion, StringComparison.Ordinal) ||
            !string.Equals(run.RubricVersion, result.RubricVersion, StringComparison.Ordinal) ||
            !string.Equals(run.PromptFingerprint, result.PromptFingerprint, StringComparison.Ordinal))
            throw new InvalidOperationException("O resultado do provedor não corresponde ao fingerprint da análise.");
    }

    private static void EnsureChunkCheckpoints(AnalysisRun run, IReadOnlyList<TranscriptChunk> chunks)
    {
        if (run.Chunks.Count != chunks.Count)
            throw new InvalidOperationException("A quantidade de chunks não corresponde ao checkpoint persistido.");
        foreach (var chunk in chunks)
        {
            var checkpoint = run.Chunks.SingleOrDefault(item => item.WindowIndex == chunk.Index)
                ?? throw new InvalidOperationException("Um checkpoint de chunk está ausente.");
            var checksum = ChunkChecksum(run.AnalysisFingerprint, chunk);
            if (checkpoint.StartWordIndex != chunk.StartWordIndex || checkpoint.EndWordIndex != chunk.EndWordIndex ||
                !string.Equals(checkpoint.Checksum, checksum, StringComparison.Ordinal))
                throw new InvalidOperationException("O chunk persistido não é compatível com o fingerprint atual.");
        }
    }

    private Task<TranscriptSnapshot> ReadSnapshotAsync(TranscriptRevision revision, CancellationToken ct) =>
        snapshotReader.ReadAsync(new(revision.SchemaVersion, revision.JsonPath, revision.DurationSeconds,
            revision.WordCount, revision.IsWordAnalysisCompatible, revision.IncompatibilityReason,
            revision.ContentHash), ct);

    private static string ChunkChecksum(string analysisFingerprint, TranscriptChunk chunk) =>
        Hash($"{analysisFingerprint}\n{chunk.Index}\n{chunk.StartWordIndex}\n{chunk.EndWordIndex}\n{chunk.StartSeconds:R}\n{chunk.EndSeconds:R}");

    private static string Hash(string value) => Convert.ToHexString(
        SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

    private static Guid DeterministicGuid(string value)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(value));
        return new Guid(bytes.AsSpan(0, 16));
    }

    private static double MeanScore(ClipCandidate candidate) =>
        (candidate.HookStrengthScore + candidate.SelfContainmentScore + candidate.PayoffScore +
         candidate.ClarityScore + candidate.ValueScore + candidate.PacingScore + candidate.ContentFitScore) / 7d;

    private static string Snake<T>(T value) where T : Enum =>
        JsonNamingPolicy.SnakeCaseLower.ConvertName(value.ToString());

    private static string Limit(string value, int length) => value.Length <= length ? value : value[..length];

    private static string NormalizeContentType(string value) => value switch
    {
        "storytelling" => EditorialContentTypes.Vlog,
        "humor_stream" => EditorialContentTypes.Stream,
        "informative" => EditorialContentTypes.PodcastInterview,
        "other" => EditorialContentTypes.Generic,
        _ => value
    };

    private static string SuggestContentType(IEnumerable<ClipCandidate> candidates)
    {
        var suggestion = candidates
            .GroupBy(candidate => candidate.NarrativeRecipe switch
            {
                "tutorial" => EditorialContentTypes.Tutorial,
                "humor_stream" => EditorialContentTypes.Stream,
                "storytelling" => EditorialContentTypes.Vlog,
                "informative" => EditorialContentTypes.PodcastInterview,
                _ => EditorialContentTypes.Generic
            })
            .OrderByDescending(group => group.Count())
            .ThenBy(group => group.Key, StringComparer.Ordinal)
            .Select(group => group.Key)
            .FirstOrDefault();
        return suggestion ?? EditorialContentTypes.Generic;
    }

    private sealed record AnalysisExecutionConfiguration(
        string ContentType,
        int RequestedCandidateCount,
        TranscriptChunkingOptions Chunking,
        CandidateValidationOptions Validation,
        string ProviderConfigurationJson,
        string RankingPolicyVersion,
        string RankingRubricVersion,
        string ObjectiveSignalVersion,
        string RankingPolicyFingerprint);
}
