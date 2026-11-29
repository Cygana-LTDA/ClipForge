using System.Text.Json.Serialization;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Narration;

/// <summary>Local, immutable model identity and worker output contract shared with the isolated TTS provider.</summary>
public interface INarrationWorker
{
    Task<IReadOnlyList<NarrationModel>> GetCatalogAsync(CancellationToken ct);
    Task<NarrationAudioMeasurement> RenderAsync(NarrationVoiceProfileDocument profile, string text, string outputPath, CancellationToken ct);
    Task<NarrationAudioMeasurement> AssembleAsync(IReadOnlyList<NarrationAssemblyPart> segments, string outputPath, CancellationToken ct);
}

public sealed record NarrationModel(
    string Id, string Version, string Provider, string ModelSha256, string VoicesSha256, IReadOnlyList<string> Voices);
public sealed record NarrationVoiceProfileDocument(
    string ModelId, string ModelVersion, string ModelSha256, string VoicesSha256, string Voice, decimal Speed, string Language);
public sealed record NarrationAssemblyPart(string Path, int PauseAfterMilliseconds);
public sealed record NarrationAudioMeasurement(long Frames, int SampleRate, decimal? LoudnessLufs, decimal? TruePeakDb);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record CreateNarrationProfileRequest(
    Guid ExpectedScriptRevisionId, string? ModelId, string? Voice, decimal Speed, string? Language = null, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EnqueueNarrationRequest(
    Guid ScriptRevisionId, Guid ProfileId, [property: JsonRequired] Guid? ExpectedRevisionId,
    IReadOnlyList<Guid>? RegenerateParagraphIds = null, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ReviewNarrationRequest(string? Decision, bool Confirmed, string? Reason = null, ProductionActor? Actor = null);

public sealed record NarrationVoiceProfile(Guid Id, int Number, DateTimeOffset CreatedAt, NarrationVoiceProfileDocument Document);
public sealed record NarrationReview(string Decision, string? Reason, DateTimeOffset ReviewedAt, Guid? InheritedFromSegmentId = null);
public sealed record NarrationSegmentDetail(
    Guid Id, Guid ParagraphId, int Number, string Text, int PauseAfterMilliseconds, string InputSha256, string AudioSha256,
    int DurationMilliseconds, bool Reused, NarrationReview? Review);
public record NarrationRevisionSummary(
    Guid Id, int Number, Guid ScriptRevisionId, Guid ProfileId, DateTimeOffset CreatedAt,
    int DurationMilliseconds, decimal LoudnessLufs, decimal TruePeakDb, string AudioSha256, NarrationReview? Review);
public sealed record NarrationRevisionDetail : NarrationRevisionSummary
{
    public IReadOnlyList<NarrationSegmentDetail> Segments { get; }
    internal NarrationRevisionDetail(NarrationRevisionSummary summary, IReadOnlyList<NarrationSegmentDetail> segments) : base(summary)
        => Segments = segments;
}

public sealed record NarrationJobDetail(
    Guid Id, string Status, int Progress, string? ErrorMessage, DateTimeOffset CreatedAt, DateTimeOffset? CompletedAt,
    Guid ScriptRevisionId, Guid ProfileId, Guid? ResultRevisionId);
public sealed record NarrationCapabilities(bool CanCreateProfile, bool CanGenerate, bool CanReviewSegments, bool CanReview, bool CanReject);
public sealed record NarrationAudit(
    string Action, string RequestId, Guid? RevisionId, Guid? SegmentId, Guid? JobId, Guid? ProfileId, DateTimeOffset CreatedAt,
    string? AgentRunId, string? Skill, string? SkillVersion, bool? Confirmed, string? Reason);
public sealed record NarrationState(
    Guid ProductionProjectId, Guid? ScriptRevisionId, Guid? CurrentRevisionId, Guid? ApprovedRevisionId, Guid? EffectiveApprovedRevisionId,
    NarrationRevisionDetail? CurrentRevision, IReadOnlyList<NarrationRevisionSummary> Revisions, IReadOnlyList<NarrationVoiceProfile> Profiles,
    IReadOnlyList<NarrationJobDetail> Jobs, NarrationCapabilities Capabilities, IReadOnlyList<string> Blockers, IReadOnlyList<NarrationAudit> Audit);
public sealed record NarrationJobPreview(
    Guid ScriptRevisionId, Guid ProfileId, Guid? ExpectedRevisionId, int ParagraphCount, int RequestedRegenerationCount,
    int EstimatedReusedCount, int EstimatedRenderCount);
public sealed record NarrationAudioFile(string Path, string Sha256);
