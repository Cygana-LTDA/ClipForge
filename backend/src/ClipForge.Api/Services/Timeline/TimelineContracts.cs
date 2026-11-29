using System.Text.Json.Serialization;
using ClipForge.Api.Services.Production;
using ClipForge.Core.Timeline;

namespace ClipForge.Api.Services.Timeline;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record CreateTimelineRevisionRequest([property: JsonRequired] Guid? ExpectedRevisionId, TimelineDocument? Document, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EnqueueTimelineJobRequest(Guid RevisionId, string? Mode, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ReviewTimelineOutputRequest(string? Decision, bool Confirmed, string? Reason = null, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ImportTimelineMusicRequest(string? Title, string? Creator, string? License, string? Authorization, bool Authorized,
    string? SourceUrl = null, ProductionActor? Actor = null);

public sealed record TimelineSceneSpan(Guid ParagraphId, int StartFrame, int FrameCount, string Text, string VisualTitle, string VisualKind, int SpeechFrameCount);
public sealed record TimelineTemplate(TimelineDocument Document, IReadOnlyList<TimelineSceneSpan> SceneSpans);
public record TimelineRevisionSummary(Guid Id, int Number, Guid NarrationRevisionId, Guid ScriptRevisionId,
    string DocumentSha256, DateTimeOffset CreatedAt);
public sealed record TimelineRevisionDetail(Guid Id, int Number, Guid NarrationRevisionId, Guid ScriptRevisionId, string DocumentSha256,
    DateTimeOffset CreatedAt, TimelineDocument Document, IReadOnlyList<TimelineSceneSpan> SceneSpans)
    : TimelineRevisionSummary(Id, Number, NarrationRevisionId, ScriptRevisionId, DocumentSha256, CreatedAt);
public sealed record TimelineJobDetail(Guid Id, Guid RevisionId, string Mode, string Status, int Progress, string? ErrorMessage,
    Guid? OutputId, DateTimeOffset CreatedAt, DateTimeOffset? CompletedAt);
public sealed record TimelineJobPreview(Guid RevisionId, string Mode, int SceneCount, int DurationFrames, int FramesPerSecond);
public sealed record TimelineOutputDecision(string Decision, string? Reason, DateTimeOffset ReviewedAt);
public sealed record TimelineOutputDetail(Guid Id, Guid RevisionId, string Mode, string VideoSha256, int DurationFrames, int FramesPerSecond,
    int Width, int Height, int ReusedScenes, DateTimeOffset CreatedAt, TimelineOutputDecision? Review);
public sealed record TimelineMusicAssetDetail(Guid Id, string Title, string Creator, string License, string Authorization,
    string? SourceUrl, string Sha256, DateTimeOffset CreatedAt);
public sealed record TimelineAudit(string Action, string RequestId, string? AgentRunId, string? Skill, string? SkillVersion,
    DateTimeOffset CreatedAt, Guid? RevisionId, Guid? JobId, Guid? OutputId, Guid? MusicId, bool? Confirmed, string? Reason);
public sealed record TimelineState(Guid ProductionProjectId, Guid? CurrentNarrationRevisionId, Guid? CurrentScriptRevisionId,
    Guid? CurrentRevisionId, TimelineRevisionDetail? CurrentRevision, IReadOnlyList<TimelineRevisionSummary> Revisions,
    IReadOnlyList<TimelineJobDetail> Jobs, IReadOnlyList<TimelineOutputDetail> Outputs, Guid? EffectiveApprovedOutputId,
    IReadOnlyList<TimelineMusicAssetDetail> MusicAssets, bool CanCreateRevision, IReadOnlyList<string> Blockers, IReadOnlyList<TimelineAudit> Audit);
public sealed record TimelineVideoFile(string AbsolutePath, string Sha256);
