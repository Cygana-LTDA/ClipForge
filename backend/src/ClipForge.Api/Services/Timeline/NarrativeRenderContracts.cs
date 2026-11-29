using ClipForge.Core.Timeline;

namespace ClipForge.Api.Services.Timeline;

public interface INarrativeRenderer
{
    Task<NarrativeRenderResult> RenderAsync(NarrativeRenderRequest request,
        Func<int, CancellationToken, Task> progress, CancellationToken ct);
}

/// <summary>Media and timings resolved from the approved sources of one immutable timeline revision.</summary>
public sealed record NarrativeRenderRequest(Guid RevisionId, string DocumentSha256, string Mode,
    IReadOnlyList<TimelineRenderScene> Scenes, TimelineRenderMusic? Music = null);

public sealed record TimelineRenderScene(TimelineScene Settings, TimelineRenderInput Visual, string VisualKind,
    TimelineRenderInput Narration, int FrameCount, long NarrationFrames, int PauseAfterMilliseconds, string Text);

public sealed record TimelineRenderInput(string AbsolutePath, string Sha256);
public sealed record TimelineRenderMusic(TimelineRenderInput Media, decimal Volume);

public sealed record NarrativeRenderResult(string AbsolutePath, string Sha256, int DurationFrames,
    int ReusedScenes, int Width, int Height);
