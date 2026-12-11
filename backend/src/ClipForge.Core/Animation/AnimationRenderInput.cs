namespace ClipForge.Core.Animation;

/// <summary>
/// <c>clipforge.animation-render-input</c> v1: the file the API writes before it starts
/// <c>node animation/render/&lt;entry&gt; &lt;render-input.json&gt;</c>. Every path is absolute and
/// the renderer only writes inside <see cref="WorkDir"/>. Serialize it with
/// <see cref="AnimationCanonicalJson.Serialize(AnimationRenderInput, bool)"/>; the shape is
/// normative in <c>docs/index.html#animacao-render-input</c>.
/// </summary>
public sealed record AnimationRenderInput(
    Guid? JobId,
    Guid ProjectId,
    Guid RevisionId,
    string Profile,
    AnimationComposition Composition,
    AnimationRenderRuntime Runtime,
    AnimationRenderBrowser Browser,
    AnimationRenderFfmpeg Ffmpeg,
    IReadOnlyList<AnimationRenderFont> Fonts,
    IReadOnlyList<AnimationRenderAsset> Assets,
    IReadOnlyList<string> AllowedRoots,
    string WorkDir,
    AnimationRenderCapture Capture,
    AnimationRenderPlan Plan,
    IReadOnlyList<int>? Frames,
    AnimationRenderEncoder? Encoder,
    AnimationRenderAudio? Audio,
    AnimationRenderOutput Output)
{
    public const string ContractName = "clipforge.animation-render-input";
    public const int CurrentVersion = 1;
}

/// <summary>Render profiles: <c>draft</c> (720 × 1280 scale), <c>delivery</c> (1080 × 1920) and one-off <c>frame</c> PNGs.</summary>
public static class AnimationRenderProfiles
{
    public const string Draft = "draft";
    public const string Delivery = "delivery";
    public const string Frame = "frame";
}

public sealed record AnimationRenderRuntime(int ContractVersion, string Entry, string BundleSha256);

public sealed record AnimationRenderBrowser(string ExecutablePath, string Version, string Sha256, AnimationRenderGpu Gpu);

/// <summary>
/// <see cref="AdapterLuid"/> is <c>"High,Low"</c> in decimal, read from DXGI on every render:
/// in hexadecimal Chromium silently disables the GPU (F0 decision log).
/// </summary>
public sealed record AnimationRenderGpu(string Mode, string? AdapterLuid, string? ExpectedAdapter);

public sealed record AnimationRenderFfmpeg(string ExecutablePath);

public sealed record AnimationRenderFont(string Token, string Family, string Path, string Sha256, AnimationFontWeight Weight, string Style);

public sealed record AnimationRenderAsset(string AssetId, string Kind, string Path, string Sha256);

/// <summary>Frame capture settings; <see cref="ForProfile"/> returns the normative values.</summary>
public sealed record AnimationRenderCapture(
    string Method,
    string? Fallback,
    string Format,
    int? Quality,
    double DeviceScaleFactor,
    int OutputWidth,
    int OutputHeight)
{
    /// <summary>
    /// JPEG q92 for video profiles (F0: same cost as q80 and SSIM 0.987/0.971 on the worst text
    /// crop) and PNG for one-off frames. The draft is captured at device scale 0.6666667 instead
    /// of being downscaled later; delivery is always rendered again from the same document.
    /// </summary>
    public static AnimationRenderCapture ForProfile(string profile) => profile switch
    {
        AnimationRenderProfiles.Draft => new("beginFrame", "captureScreenshot", "jpeg", 92, 0.6666667, 720, 1280),
        AnimationRenderProfiles.Delivery => new("beginFrame", "captureScreenshot", "jpeg", 92, 1, 1080, 1920),
        AnimationRenderProfiles.Frame => new("beginFrame", "captureScreenshot", "png", null, 1, 1080, 1920),
        _ => throw new ArgumentOutOfRangeException(nameof(profile), profile, "Perfil de render desconhecido."),
    };
}

/// <summary>
/// The static render plan. A static plan with a new page per chunk and frames in ascending
/// order makes the history behind each captured frame a function of the plan, which is what
/// lets two renders of the same revision produce identical frame hashes.
/// </summary>
public sealed record AnimationRenderPlan(int Workers, int? ChunkFrames, IReadOnlyList<AnimationRenderChunk> Chunks)
{
    public const int DefaultChunkFrames = 300;
    public const int MaxWorkers = 5;

    /// <summary>
    /// Chunks <c>[300k, min(300(k+1), durationFrames))</c>, <c>workers = min(5, chunks)</c> and
    /// chunk <c>k</c> on worker <c>k mod workers</c>.
    /// </summary>
    public static AnimationRenderPlan ForVideo(int durationFrames)
    {
        ArgumentOutOfRangeException.ThrowIfLessThan(durationFrames, 1);
        var count = (durationFrames + DefaultChunkFrames - 1) / DefaultChunkFrames;
        var workers = Math.Min(MaxWorkers, count);
        var chunks = Enumerable.Range(0, count)
            .Select(index => new AnimationRenderChunk(
                index,
                index * DefaultChunkFrames,
                Math.Min((index + 1) * DefaultChunkFrames, durationFrames),
                index % workers))
            .ToArray();
        return new(workers, DefaultChunkFrames, chunks);
    }

    /// <summary>The <c>frame</c> profile: one worker, no chunk size and no chunks.</summary>
    public static AnimationRenderPlan ForFrames() => new(1, null, []);
}

public sealed record AnimationRenderChunk(int Index, int StartFrame, int EndFrame, int Worker);

/// <summary>Encoder preference, chosen once per render: <c>["h264_amf", "libx264"]</c> or <c>["libx264"]</c>.</summary>
public sealed record AnimationRenderEncoder(IReadOnlyList<string> Preference);

public sealed record AnimationRenderAudio(AnimationRenderNarration Narration);

public sealed record AnimationRenderNarration(string Path, string Sha256, double DurationSeconds);

/// <summary>
/// Video profiles set <see cref="PartialPath"/>, <see cref="FinalPath"/> and
/// <see cref="FrameHashesPath"/>; the frame profile sets <see cref="FramesDir"/> and
/// <see cref="FrameHashesPath"/>. Null paths are not written.
/// </summary>
public sealed record AnimationRenderOutput(string? PartialPath, string? FinalPath, string? FramesDir, string FrameHashesPath);
