using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>
/// The resolved composition: the <c>clipforge.animation-document</c> (v1 or v2) after validation,
/// in the same order and with the same ids, plus the resolution (absolute scene frames, word
/// frames, curve and prop defaults). It is the typed model of a valid document; the stored revision
/// keeps the bytes as written. The Studio Player and the renderer consume this same object, so
/// <see cref="AnimationCanonicalJson"/> writes it with a fixed shape (see
/// <c>docs/index.html#animacao-runtime</c> and <c>animation/fixtures/render-input/</c>).
/// </summary>
/// <remarks>
/// <para><see cref="Version"/> is the version of the document as written. A v1 document keeps the v1
/// composition shape byte for byte (no <c>music</c>/<c>sonify</c> keys), so revisions saved before
/// v2 resolve, hash and render exactly as before; a v2 composition always carries both keys
/// (<c>null</c> when absent).</para>
/// <para><see cref="RevisionId"/>, <see cref="DocumentSha256"/> and <see cref="ManifestSha256"/> come from
/// the validation context; without them the hashes are the SHA-256 of the exact bytes validated and
/// the revision id is null (set it with <see cref="WithRevisionId"/> before serializing).</para>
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
    IReadOnlyList<AnimationCompositionScene> Scenes,
    AnimationCompositionMusic? Music = null,
    AnimationCompositionSonify? Sonify = null,
    string? Destination = null)
{
    public const string ContractName = "clipforge.animation-document";
    /// <summary>The version new documents use (v2 adds <c>audio.music</c> and <c>audio.sonify</c>).</summary>
    public const int CurrentVersion = 2;
    /// <summary>The first version; still read, validated and rendered unchanged.</summary>
    public const int FirstVersion = 1;

    /// <summary>
    /// Where the piece runs (v2, optional). It only picks the ruler of the layout lint: in <see cref="Ad"/>, the area no
    /// interface covers in an ad (<c>animation/src/lint/math.ts</c>). Null when the document does not say it.
    /// </summary>
    public const string Organic = "organic";
    public const string Ad = "ad";
    public static readonly IReadOnlyList<string> Destinations = [Organic, Ad];

    public static bool IsSupportedVersion(double version) => version is FirstVersion or CurrentVersion;

    /// <summary>
    /// The formats a document version accepts: v1 is only vertical. A document says its format by <c>width</c> and
    /// <c>height</c>; there is no other field. Same rule as <c>documentFormats</c> in animation/src/composition/types.ts.
    /// </summary>
    public static IReadOnlyList<FrameFormat> FormatsOf(int version) =>
        version == FirstVersion ? [FrameFormat.Vertical] : FrameFormat.All;

    /// <summary>
    /// Scenes of a document in <paramref name="format"/>. The horizontal keeps the rhythm of the vertical at its longest,
    /// one scene each 1.5 s. Same numbers as <c>MAX_SCENES</c> in animation/src/composition/types.ts.
    /// </summary>
    public static int MaxScenes(FrameFormat format) => format == FrameFormat.Horizontal ? 800 : 120;

    /// <summary>The format of this composition; validated, so its size is always one of them. A method, not a property: it stays out of the JSON.</summary>
    public FrameFormat GetFormat() => FrameFormat.ForSize(Width, Height)
        ?? throw new InvalidOperationException($"A composição de {Width} × {Height} não está em nenhum formato de vídeo.");

    /// <summary>The vertical, which is every v1 document and the default of a new one.</summary>
    public const int RequiredWidth = 1080;
    public const int RequiredHeight = 1920;
    public const int RequiredFps = 30;
    /// <summary>180 s, the YouTube Shorts limit; the horizontal has its own (<see cref="FrameFormat.MaxFrames"/>).</summary>
    public const int MaxDurationFrames = 5400;
    /// <summary>90 s, the Facebook Reels limit; above it validation warns, in the vertical.</summary>
    public const int ReelsDurationFrames = 2700;

    public AnimationComposition WithRevisionId(Guid revisionId) => this with { RevisionId = revisionId };
}

/// <summary>
/// <c>audio.music</c> of a v2 document with defaults applied: a track of the track catalog
/// (<c>clipforge.track-catalog</c>), its relative <see cref="Volume"/> in the mix, whether it ducks
/// under the narration words and the offset into the track where the document's frame 0 starts.
/// </summary>
public sealed record AnimationCompositionMusic(string TrackId, double Volume, bool DuckUnderSpeech, double StartSeconds)
{
    public const double DefaultVolume = 0.2;
    public const bool DefaultDuckUnderSpeech = true;
    public const double DefaultStartSeconds = 0;
    public const double MaxStartSeconds = 3600;
    public const int MaxTrackIdLength = 200;
}

/// <summary>
/// <c>audio.sonify</c> of a v2 document, present only when <c>enabled</c> is true, with defaults
/// applied. The mapping is explicit on purpose: that the pitch follows the value is inferred from the
/// name of the format, not verified by listening (docs/index.html#animacao-catalogo), so every parameter can
/// change per document without a new version. Synthesis: <see cref="AnimationSonify"/>.
/// </summary>
public sealed record AnimationCompositionSonify(string Mode, string Scale, string Waveform, double MinHz, double MaxHz, double Volume)
{
    /// <summary>The value at the head of the line sets the pitch, mapped to [minHz, maxHz] by <see cref="Scale"/>.</summary>
    public const string PitchMode = "pitch";
    public static readonly IReadOnlyList<string> Modes = [PitchMode];
    /// <summary>
    /// Level = head value on the series' final Y scale (the domain of the metric's last frame), so the pitch rises
    /// when the data rises. The default.
    /// </summary>
    public const string SeriesScale = "series";
    /// <summary>
    /// Level = head height on the rescaled Y axis as drawn at each frame. The rescale keeps a new peak at the top, so
    /// a series that only rises stays at maxHz; kept as an option to compare by listening.
    /// </summary>
    public const string ScreenScale = "screen";
    /// <summary>
    /// Level = head value between the lowest and the highest value of the series, without the zero of the chart: a short
    /// fall far from zero takes more of the pitch range, and the pitch no longer follows the height as drawn.
    /// </summary>
    public const string RangeScale = "range";
    public static readonly IReadOnlyList<string> Scales = [SeriesScale, ScreenScale, RangeScale];
    public static readonly IReadOnlyList<string> Waveforms = ["sine", "triangle", "square", "sawtooth"];
    public const string DefaultWaveform = "sine";
    public const double DefaultMinHz = 220;
    public const double DefaultMaxHz = 880;
    public const double DefaultVolume = 0.5;
    public const double LowestHz = 40;
    public const double HighestHz = 4000;

    /// <summary>Scenes with a sound of their own, complete (what an item leaves out came from the document's). Null when none.</summary>
    public IReadOnlyList<AnimationSceneSonify>? Scenes { get; init; }

    /// <summary>The sound of a scene: its own, or the one of the document.</summary>
    public AnimationCompositionSonify For(string sceneId) =>
        Scenes?.FirstOrDefault(item => string.Equals(item.Scene, sceneId, StringComparison.OrdinalIgnoreCase))?.Sound ?? this;
}

/// <summary>One item of <c>audio.sonify.scenes</c>.</summary>
public sealed record AnimationSceneSonify(string Scene, AnimationCompositionSonify Sound);

/// <summary>The narration as written in <c>audio.narration</c>; it starts at frame 0 of the document.</summary>
public sealed record AnimationNarrationReference(
    string NarrationRevisionId,
    string TranscriptRevisionId,
    string TranscriptContentHash);

/// <summary>
/// One word of the transcript revision on the frame grid: <c>startFrame</c> is the floor of its
/// start and <c>endFrame</c> (exclusive) the maximum of the ceiling of its end and start + 1.
/// <see cref="Text"/> is what the captions write: the word as heard, or the one of <c>captionFixes</c> (<see cref="AnimationCaptionFix"/>),
/// empty when the document hides it. Index and frames are always the transcript's.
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

/// <summary>Where a number came from: a web page (<see cref="Url"/>) or, with <see cref="Origin"/> (v2), something that has no
/// address, told in <see cref="Note"/>. Never both.</summary>
public sealed record AnimationDataSource(string Publisher, string? Title, string? Url, string AccessedAt, string? Origin = null, string? Note = null)
{
    /// <summary>A document that is not on the internet: a contract, the minutes of a company, a book.</summary>
    public const string DocumentOrigin = "document";
    /// <summary>The author's own arithmetic; the note shows it.</summary>
    public const string CalculationOrigin = "calculation";
    public static readonly IReadOnlyList<string> Origins = [DocumentOrigin, CalculationOrigin];
}

/// <summary><c>{ id, version }</c> of a template or an element.</summary>
public sealed record AnimationEntryReference(string Id, int Version);

/// <summary>
/// Scene timing as written: exactly one of <see cref="DurationFrames"/> or the inclusive word
/// range <see cref="WordStart"/>..<see cref="WordEnd"/>, which <see cref="TailFrames"/> (v2) may hold for
/// some frames after the last word.
/// </summary>
public sealed record AnimationSceneTiming(int? DurationFrames, int? WordStart, int? WordEnd, int? TailFrames = null)
{
    public bool IsWordTimed => WordStart is not null;
}

/// <summary>
/// A scene with absolute <see cref="StartFrame"/> (inclusive) and <see cref="EndFrame"/>
/// (exclusive). A template scene has <see cref="Template"/> and <see cref="Props"/> (defaults
/// applied), and since v2 may have <see cref="Layers"/> drawn over it; a layers scene has only those.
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

/// <summary>
/// Entrance of a scene, over its own first <see cref="DurationFrames"/>, while the previous scene stays on its last
/// frame: no scene start, word or audio moves because of it. <c>cut</c> is the default and the only one of v1; it has
/// the other fields null. <see cref="Direction"/> only exists on the kinds of <see cref="DirectedKinds"/>.
/// Twin of <c>Transition</c> in animation/src/composition/types.ts.
/// </summary>
public sealed record AnimationTransition(string Kind, int? DurationFrames = null, string? Curve = null, string? Direction = null)
{
    public const string Cut = "cut";
    public const int MinFrames = 4;
    public const int MaxFrames = 45;
    public const string DefaultCurve = "ease-in-out";
    public const string DefaultDirection = "left";
    public static readonly IReadOnlyList<string> Kinds = [Cut, "fade", "wipe", "slide", "push", "zoom"];
    public static readonly IReadOnlyList<string> DirectedKinds = ["wipe", "slide", "push"];
    public static readonly IReadOnlyList<string> Curves = ["linear", "ease-in", "ease-out", "ease-in-out"];
    public static readonly IReadOnlyList<string> Directions = ["left", "right", "up", "down"];
}

/// <summary>A layer with frames relative to the scene start (end exclusive) and props with defaults.</summary>
public sealed record AnimationCompositionLayer(
    string Id,
    AnimationEntryReference Element,
    int StartFrame,
    int EndFrame,
    int Z,
    JsonObject Props);
