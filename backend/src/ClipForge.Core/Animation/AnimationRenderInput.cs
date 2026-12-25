namespace ClipForge.Core.Animation;

/// <summary>
/// <c>clipforge.animation-render-input</c> v2: the file the API writes before it starts
/// <c>node animation/render/&lt;entry&gt; &lt;render-input.json&gt;</c>. Every path is absolute and
/// the renderer only writes inside <see cref="WorkDir"/>. Serialize it with
/// <see cref="AnimationCanonicalJson.Serialize(AnimationRenderInput, bool)"/>; the shape is
/// normative in <c>docs/index.html#animacao-render-input</c>.
/// </summary>
/// <remarks>
/// v2 differs from v1 only in <see cref="Audio"/>: v1 carried the narration WAV
/// (<c>audio.narration</c>) and the renderer muxed it as is; v2 carries the final mix the API built
/// (<c>audio.mix</c>: narration, music and Sonify, loudness-normalized). The API writes only v2; the
/// renderer still reads v1 inputs. The composition inside may be a v1 or a v2 document composition.
/// <para>v3 adds the <c>overlay</c> profile and its <see cref="Overlay"/> frame range (F5 overlay mode). The API writes
/// v3 only for an overlay render, so every other input keeps the v2 bytes; the renderer reads v1, v2 and v3.</para>
/// </remarks>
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
    public const int CurrentVersion = 2;
    /// <summary>The version written when <see cref="Overlay"/> is set (profile <c>overlay</c>).</summary>
    public const int OverlayVersion = 3;

    /// <summary>
    /// The animation frames <c>[StartFrame, EndFrame)</c> of an <c>overlay</c> render; null for every other profile.
    /// An init property so the v2 constructor and the v2 bytes stay unchanged.
    /// </summary>
    public AnimationRenderOverlay? Overlay { get; init; }

    /// <summary>The contract version this input serializes as: 3 with an overlay range, 2 otherwise.</summary>
    public int ContractVersion => Overlay is null ? CurrentVersion : OverlayVersion;
}

/// <summary>
/// The frame range of an overlay render, in the animation's own frames (end exclusive). The overlay file holds exactly
/// <c>EndFrame − StartFrame</c> frames, the first one being animation frame <see cref="StartFrame"/>.
/// </summary>
public sealed record AnimationRenderOverlay(int StartFrame, int EndFrame)
{
    [System.Text.Json.Serialization.JsonIgnore] public int Frames => EndFrame - StartFrame;
}

/// <summary>
/// Render profiles: <c>draft</c> (2/3 of the frame), <c>delivery</c> (the whole frame), one-off <c>frame</c> PNGs, the
/// layout <c>lint</c> (no video: sampled frames are measured and a lint file is written; <see cref="AnimationLintPlan"/>)
/// and <c>overlay</c> (render-input v3: a frame range captured as RGBA PNG with a transparent page, packed without
/// re-encoding in a MOV, no audio; composed over a sequence by FFmpeg).
/// </summary>
public static class AnimationRenderProfiles
{
    public const string Draft = "draft";
    public const string Delivery = "delivery";
    public const string Frame = "frame";
    public const string Lint = "lint";
    public const string Overlay = "overlay";

    /// <summary>Profiles without video: no job, no chunk plan, no encoder and no audio.</summary>
    public static bool IsStill(string profile) => profile is Frame or Lint;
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
    /// of being downscaled later; delivery is always rendered again from the same document. The output is the frame of the
    /// document (<paramref name="format"/>; null is the vertical) at that scale.
    /// </summary>
    public static AnimationRenderCapture ForProfile(string profile, FrameFormat? format = null)
    {
        var (width, height) = format is null ? (FrameFormat.Default.Width, FrameFormat.Default.Height) : (format.Width, format.Height);
        return profile switch
        {
            AnimationRenderProfiles.Draft => new("beginFrame", "captureScreenshot", "jpeg", 92, 0.6666667, width * 2 / 3, height * 2 / 3),
            AnimationRenderProfiles.Delivery => new("beginFrame", "captureScreenshot", "jpeg", 92, 1, width, height),
            AnimationRenderProfiles.Frame => new("beginFrame", "captureScreenshot", "png", null, 1, width, height),
            // The lint's layout pass; its motion pass runs at a fixed 0.25 scale chosen by the renderer (docs, #animacao-lint).
            AnimationRenderProfiles.Lint => new("beginFrame", "captureScreenshot", "png", null, 1, width, height),
            // Alpha needs PNG (F0 decision: PNG only with alpha); the page and the default background are transparent.
            AnimationRenderProfiles.Overlay => new("beginFrame", "captureScreenshot", "png", null, 1, width, height),
            _ => throw new ArgumentOutOfRangeException(nameof(profile), profile, "Perfil de render desconhecido."),
        };
    }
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
    /// Frames where a new page must start: each scene in perspective after the first one of the piece
    /// (<see cref="PerspectiveCuts(AnimationComposition, AnimationManifest, int, int)"/>). Null when there is none, and then
    /// the input does not carry the field.
    /// </summary>
    public IReadOnlyList<int>? Cuts { get; init; }

    /// <summary>
    /// Chunks <c>[300k, min(300(k+1), durationFrames))</c>, <c>workers = min(5, chunks)</c> and
    /// chunk <c>k</c> on worker <c>k mod workers</c>. With <paramref name="cuts"/>, the same geometry inside each part
    /// between cuts, with <c>k</c> counted over the whole plan.
    /// </summary>
    public static AnimationRenderPlan ForVideo(int durationFrames, IReadOnlyList<int>? cuts = null)
    {
        ArgumentOutOfRangeException.ThrowIfLessThan(durationFrames, 1);
        return ForRange(0, durationFrames, cuts);
    }

    /// <summary>
    /// The overlay plan: the same geometry shifted to the range, chunks <c>[s + 300k, min(s + 300(k+1), e))</c>,
    /// <c>workers = min(5, chunks)</c> and chunk <c>k</c> on worker <c>k mod workers</c>. Every chunk starts on a fresh
    /// page, so the frames of a range are a function of the range and not of the rest of the document.
    /// </summary>
    public static AnimationRenderPlan ForRange(int startFrame, int endFrame, IReadOnlyList<int>? cuts = null)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(startFrame);
        ArgumentOutOfRangeException.ThrowIfLessThanOrEqual(endFrame, startFrame);
        int[] bounds = [startFrame, .. cuts ?? [], endFrame];
        var ranges = new List<(int Start, int End)>();
        for (var part = 0; part + 1 < bounds.Length; part++)
        {
            if (bounds[part + 1] <= bounds[part])
                throw new ArgumentException("Os cortes precisam ser crescentes e ficar dentro do trecho.", nameof(cuts));
            for (var start = bounds[part]; start < bounds[part + 1]; start += DefaultChunkFrames)
                ranges.Add((start, Math.Min(start + DefaultChunkFrames, bounds[part + 1])));
        }

        var workers = Math.Min(MaxWorkers, ranges.Count);
        return new(workers, DefaultChunkFrames,
            ranges.Select((range, index) => new AnimationRenderChunk(index, range.Start, range.End, index % workers)).ToArray())
        {
            Cuts = cuts is { Count: > 0 } ? cuts : null,
        };
    }

    /// <summary>
    /// The cuts of [<paramref name="startFrame"/>, <paramref name="endFrame"/>): on the GPU a page that draws a second
    /// scene in perspective does not repeat its captures (docs/index.html#animacao-determinismo), so each one after the
    /// first opens a page. Twin of <c>perspectiveCuts</c> in animation/render/lib/plan.mjs, tested by
    /// animation/fixtures/render-plan/cases.json.
    /// </summary>
    public static IReadOnlyList<int> PerspectiveCuts(IEnumerable<(int StartFrame, int EndFrame, bool Perspective)> scenes,
        int startFrame, int endFrame) =>
        scenes.Where(scene => scene.Perspective && scene.StartFrame < endFrame && scene.EndFrame > startFrame)
            .Skip(1).Select(scene => scene.StartFrame).ToArray();

    /// <summary>A scene is in perspective when its template or one of its layers declares <c>constraints.perspective</c>.</summary>
    public static IReadOnlyList<int> PerspectiveCuts(AnimationComposition composition, AnimationManifest manifest, int startFrame, int endFrame)
    {
        static bool Declares(IReadOnlyList<AnimationCatalogEntry> entries, AnimationEntryReference reference) =>
            entries.Any(entry => entry.Id == reference.Id && entry.Version == reference.Version && entry.Constraints.Perspective);
        return PerspectiveCuts(composition.Scenes.Select(scene => (scene.StartFrame, scene.EndFrame,
            (scene.Template is { } template && Declares(manifest.Templates, template)) ||
            (scene.Layers ?? []).Any(layer => Declares(manifest.Elements, layer.Element)))), startFrame, endFrame);
    }

    /// <summary>The <c>frame</c> profile: one worker, no chunk size and no chunks.</summary>
    public static AnimationRenderPlan ForFrames() => new(1, null, []);
}

public sealed record AnimationRenderChunk(int Index, int StartFrame, int EndFrame, int Worker);

/// <summary>Encoder preference, chosen once per render: <c>["h264_amf", "libx264"]</c> or <c>["libx264"]</c>.</summary>
public sealed record AnimationRenderEncoder(IReadOnlyList<string> Preference);

/// <summary><c>audio</c> of a video profile; null when the document has no audio source (and always in the frame profile).</summary>
public sealed record AnimationRenderAudio(AnimationRenderMix Mix);

/// <summary>
/// The final audio track built by the API before the renderer starts: a 48 kHz stereo PCM WAV exactly
/// <see cref="DurationSeconds"/> long (the document length), already at the loudness target. The renderer
/// only encodes it (AAC per profile) and muxes it; it never mixes or normalizes.
/// </summary>
public sealed record AnimationRenderMix(string Path, string Sha256, double DurationSeconds);

/// <summary>
/// Video profiles set <see cref="PartialPath"/>, <see cref="FinalPath"/> and
/// <see cref="FrameHashesPath"/> (<c>.mp4</c>; <c>.mov</c> in the overlay profile); the frame profile sets <see cref="FramesDir"/> and
/// <see cref="FrameHashesPath"/>; the lint profile sets <see cref="LintPath"/> and
/// <see cref="FrameHashesPath"/>. Null paths are not written.
/// </summary>
public sealed record AnimationRenderOutput(string? PartialPath, string? FinalPath, string? FramesDir, string FrameHashesPath)
{
    /// <summary>Lint result file of the <c>lint</c> profile (an init property: the profile was added without changing the constructor).</summary>
    public string? LintPath { get; init; }
}
