using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;
using System.Text.Json;

namespace ClipForge.Api.Services;

// Read-only contracts retained so analyses and candidates created by older
// versions remain inspectable, reviewable and promotable.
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
    int CandidateCount,
    IReadOnlyList<CandidateValidationError> ValidationErrors,
    IReadOnlyDictionary<string, PipelineStageTiming> Timings)
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public static AnalysisRunDto From(AnalysisRun run) => new(
        run.Id, run.ProjectId, run.TranscriptRevisionId, run.Status, run.Provider, run.Model,
        run.PromptVersion, run.RubricVersion, run.CandidateSchemaVersion, run.ContentType,
        run.EffectiveContentType, run.ContentTypeSource, run.RankingPolicyVersion,
        run.RankingRubricVersion, run.ObjectiveSignalVersion, run.RankingPolicyFingerprint,
        run.AudioSignalStatus, run.AudioSignalError,
        run.RequestedCandidateCount, run.AnalysisFingerprint, run.RawResponsePolicy, run.ErrorMessage,
        run.CreatedAt, run.StartedAt, run.CompletedAt, run.Chunks.Count,
        run.Chunks.Count(chunk => chunk.Status == AnalysisChunkStatuses.Completed),
        run.Chunks.Count(chunk => chunk.Status == AnalysisChunkStatuses.Failed), run.Candidates.Count,
        ReadValidationErrors(run), PipelineTimings.Read(run.StageTimingsJson));

    private static IReadOnlyList<CandidateValidationError> ReadValidationErrors(AnalysisRun run)
    {
        var errors = new List<CandidateValidationError>();
        foreach (var json in run.Chunks.Select(chunk => chunk.ValidationErrorsJson).Where(json => !string.IsNullOrWhiteSpace(json)))
        {
            try
            {
                errors.AddRange(JsonSerializer.Deserialize<CandidateValidationError[]>(json!, JsonOptions) ?? []);
            }
            catch (JsonException)
            {
                // Historical diagnostics may predate the structured contract.
            }
        }
        return errors;
    }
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
