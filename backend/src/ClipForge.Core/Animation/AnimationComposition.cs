using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>
/// The resolved composition: the <c>clipforge.animation-document</c> v1 after validation, in the
/// same order and with the same ids, plus the resolution (absolute scene frames, word frames,
/// curve and prop defaults). It is the typed model of a valid document; the stored revision keeps
/// the bytes as written. The Studio Player and the renderer consume this same object, so
/// <see cref="AnimationCanonicalJson"/> writes it with a fixed shape (see
/// <c>docs/index.html#animacao-runtime</c> and <c>animation/fixtures/render-input/</c>).
/// </summary>
/// <remarks>
/// <see cref="RevisionId"/>, <see cref="DocumentSha256"/> and <see cref="ManifestSha256"/> come from
/// the validation context; without them the hashes are the SHA-256 of the exact bytes validated and
/// the revision id is null (set it with <see cref="WithRevisionId"/> before serializing).
/// </remarks>
public sealed record AnimationComposition(
    string Contract,
    int Version,
    Guid? RevisionId,
    string DocumentSha256,
    string ManifestSha256,
    int Width,
    int Height,
    int Fps,
    int DurationFrames,
    string Brand,
    AnimationNarrationReference? Narration,
    IReadOnlyList<AnimationCompositionWord>? Words,
    IReadOnlyList<AnimationDataSeries> Data,
    IReadOnlyList<AnimationCompositionScene> Scenes)
{
    public const string ContractName = "clipforge.animation-document";
    public const int CurrentVersion = 1;
    public const int RequiredWidth = 1080;
    public const int RequiredHeight = 1920;
    public const int RequiredFps = 30;
    /// <summary>180 s, the YouTube Shorts limit.</summary>
    public const int MaxDurationFrames = 5400;
    /// <summary>90 s, the Facebook Reels limit; above it validation warns.</summary>
    public const int ReelsDurationFrames = 2700;

    public AnimationComposition WithRevisionId(Guid revisionId) => this with { RevisionId = revisionId };
}

/// <summary>The narration as written in <c>audio.narration</c>; it starts at frame 0 of the document.</summary>
public sealed record AnimationNarrationReference(
    string NarrationRevisionId,
    string TranscriptRevisionId,
    string TranscriptContentHash);

/// <summary>
/// One word of the transcript revision on the frame grid: <c>startFrame</c> is the floor of its
/// start and <c>endFrame</c> (exclusive) the maximum of the ceiling of its end and start + 1.
/// </summary>
public sealed record AnimationCompositionWord(int Index, string Text, int StartFrame, int EndFrame);

/// <summary>A data series with its curve resolved (<c>linear</c> when omitted).</summary>
public sealed record AnimationDataSeries(
    string Id,
    string Label,
    string? Unit,
    string Curve,
    IReadOnlyList<AnimationDataPoint> Points,
    AnimationDataSource Source);

public sealed record AnimationDataPoint(double X, double Y);

public sealed record AnimationDataSource(string Publisher, string? Title, string Url, string AccessedAt);

/// <summary><c>{ id, version }</c> of a template or an element.</summary>
public sealed record AnimationEntryReference(string Id, int Version);

/// <summary>
/// Scene timing as written: exactly one of <see cref="DurationFrames"/> or the inclusive word
/// range <see cref="WordStart"/>..<see cref="WordEnd"/>.
/// </summary>
public sealed record AnimationSceneTiming(int? DurationFrames, int? WordStart, int? WordEnd)
{
    public bool IsWordTimed => WordStart is not null;
}

/// <summary>
/// A scene with absolute <see cref="StartFrame"/> (inclusive) and <see cref="EndFrame"/>
/// (exclusive). A template scene has <see cref="Template"/> and <see cref="Props"/> (defaults
/// applied); a layers scene has <see cref="Layers"/>.
/// </summary>
public sealed record AnimationCompositionScene(
    string Id,
    string Name,
    string Kind,
    int StartFrame,
    int EndFrame,
    int DurationFrames,
    AnimationSceneTiming Timing,
    AnimationTransition Transition,
    AnimationEntryReference? Template,
    JsonObject? Props,
    IReadOnlyList<AnimationCompositionLayer>? Layers)
{
    public const string TemplateKind = "template";
    public const string LayersKind = "layers";
}

/// <summary>The scene entry transition; v1 only has <c>cut</c>, which is also the default.</summary>
public sealed record AnimationTransition(string Kind)
{
    public const string Cut = "cut";
}

/// <summary>A layer with frames relative to the scene start (end exclusive) and props with defaults.</summary>
public sealed record AnimationCompositionLayer(
    string Id,
    AnimationEntryReference Element,
    int StartFrame,
    int EndFrame,
    int Z,
    JsonObject Props);
