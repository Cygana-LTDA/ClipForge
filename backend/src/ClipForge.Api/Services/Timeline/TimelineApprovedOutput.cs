using ClipForge.Api.Data;
using ClipForge.Core.Timeline;

namespace ClipForge.Api.Services.Timeline;

public interface IApprovedTimelineOutput
{
    Task<TimelineApprovedOutput> RequireCurrentApprovedOutputAsync(AppDbContext db, Guid id, Guid? expectedOutputId, CancellationToken ct);
    Task<TimelineApprovedOutput> ReadApprovedOutputAsync(Guid id, Guid outputId, CancellationToken ct);
}

/// <summary>Immutable local render and its editorial sources for downstream export.</summary>
public sealed record TimelineApprovedOutput(Guid Id, Guid ProductionProjectId, Guid TimelineRevisionId, Guid NarrationRevisionId,
    Guid ScriptRevisionId, string DocumentSha256, string VideoSha256, string AbsolutePath, int DurationFrames,
    int FramesPerSecond, int Width, int Height, DateTimeOffset ReviewedAt, TimelineDocument Document, TimelineLicensedMusic? Music,
    IReadOnlyList<TimelineSceneSpan> SceneSpans);

public sealed record TimelineLicensedMusic(Guid AssetId, string Title, string Creator, string License, string Sha256,
    string Authorization, string? SourceUrl);
