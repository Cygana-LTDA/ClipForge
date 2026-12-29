using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Core.VerticalAds;

/// <summary>Reframe applied to a decoded source before the per-take zoom (<c>frame</c> in the edit).</summary>
public sealed record VerticalAdFrame(double Scale, int CropX, int CropY, double FaceX, double FaceY)
{
    // adlib.FRAME_DEFAULTS (historically base_stage.stage_base's fr.get("scale", 1.2), ...). They apply when `frame` or
    // one of its fields is absent, in v1 and v2; documented behavior, not a repair.
    public static readonly VerticalAdFrame BuildDefaults = new(1.2, 0, 220, 648, 690);
    // adlib.NEUTRAL_FRAME: the same for an edit with `"defaults": "neutral"` (2026-12-23).
    public static readonly VerticalAdFrame NeutralDefaults = new(1, 0, 0, 648, 690);

    public VerticalAdFrame Apply(VerticalAdFrameOverride? overrides) => overrides is null
        ? this
        : new(overrides.Scale ?? Scale, overrides.CropX ?? CropX, overrides.CropY ?? CropY,
            overrides.FaceX ?? FaceX, overrides.FaceY ?? FaceY);
}

/// <summary>Per-take frame (v2 only). Each field present replaces the global one; absent fields inherit it.</summary>
public sealed record VerticalAdFrameOverride(double? Scale, int? CropX, int? CropY, double? FaceX, double? FaceY);

/// <summary>One decoded source. A v1 edit exposes its single <c>source</c> as the id <see cref="VerticalAdEditContract.MainSourceId"/>.
/// <paramref name="Kind"/> is <c>sources.&lt;id&gt;.kind</c> as written (null when absent: a camera source). A site
/// (<c>"kind": "site"</c>, 2026-12-10) is a page build.py records scrolling with <c>renderer/site.cjs</c>: <see cref="File"/>
/// is its url as written and <see cref="Site"/> holds the recording spec; the video lives in the Skill's media cache.
/// A Cenário 3D room (<c>"kind": "scene3d"</c>, docs/index.html#cenario-3d-anuncio) is rendered by build.py with
/// <c>python -m scene3d.render</c>: <see cref="File"/> is the scene document as written and <see cref="Scene3d"/> holds
/// the document and the render profile; the video lives in the Skill's media cache too.</summary>
public sealed record VerticalAdSource(string Id, string File, string? Tonemap, string? Kind = null, VerticalAdSiteSource? Site = null,
    VerticalAdScene3dSource? Scene3d = null);

/// <summary><c>sources.&lt;id&gt;</c> with <c>"kind": "scene3d"</c> (adlib.validate_scene3d_source): the
/// <c>clipforge.scene3d-document</c> (a .json path relative to the edit) and the render profile (N2, N6 or N7). The scene
/// itself is validated by the Cenário 3D when the Skill renders it; this contract checks only the shape.</summary>
public sealed record VerticalAdScene3dSource(string Document, string Profile);

/// <summary><c>sources.&lt;id&gt;</c> with <c>"kind": "site"</c> (adlib.validate_site_source).</summary>
public sealed record VerticalAdSiteSource(string Url, string Viewport, IReadOnlyList<VerticalAdSiteKey> Scroll,
    IReadOnlyList<VerticalAdSiteTarget> Targets, bool Still);

/// <summary>A scroll key: at <see cref="T"/> s the page is at <see cref="Y"/> (px, "top", "bottom" or a CSS selector) or at
/// <see cref="Text"/> (<see cref="Offset"/> px from the top).</summary>
public sealed record VerticalAdSiteKey(double T, JsonElement? Y, string? Text, double? Offset);

public sealed record VerticalAdSiteTarget(string Name, string? Selector, string? Text);

public sealed record VerticalAdTake(
    string Id,
    string Source,
    double Start,
    double End,
    double Zoom,
    string? Text,
    IReadOnlyList<string> Keywords,
    VerticalAdFrameOverride? FrameOverride,
    VerticalAdFrame Frame,
    string Audio = "voice",
    VerticalAdPicture? Picture = null,
    VerticalAdCaptionStyle? Caption = null,
    IReadOnlyList<VerticalAdRedaction>? Redact = null,
    IReadOnlyList<VerticalAdLayer>? Layers = null,
    GradeDocument? Grade = null);

/// <summary>
/// One <c>takes[].layers</c> entry (adlib.validate_layers, v2 only): another source composed over the take's image in
/// the plate, before the take's grade and zoom. <see cref="Start"/> is resolved like adlib: the take's own start when
/// the layer comes from the take's source, else the written value (required). <see cref="Matte"/> is <c>"auto"</c>
/// (the build cuts the layer out with matte.py), the folder of a <c>matte.py --out</c>, or null (no cutout).
/// <see cref="Warmup"/> only with <c>"auto"</c> (default 1 s). The feather is either a number of pixels applied to the
/// edges that fall inside the output frame (<see cref="Feather"/>) or per edge (<see cref="FeatherEdges"/>).
/// <see cref="AlphaLo"/>/<see cref="AlphaHi"/> are the levels of the matte (alpha &lt;= lo hidden, &gt;= hi opaque).
/// </summary>
public sealed record VerticalAdLayer(string Source, double Start, string? Matte, double? Warmup, double Scale, int X, int Y,
    int Feather, VerticalAdLayerFeather? FeatherEdges, int? AlphaLo, int? AlphaHi);

/// <summary><c>feather</c> as an object: pixels of the layer's source frame per edge (absent edges are 0).</summary>
public sealed record VerticalAdLayerFeather(int Left, int Right, int Top, int Bottom);

/// <summary>
/// One <c>takes[].redact</c> region (adlib.validate_redact, v1 and v2): a blur or a solid fill over part of the
/// take's plate, under the UI layer. <see cref="Color"/> only for <c>fill</c> (null: the kit's <c>bg</c>, else black).
/// Keys are strictly increasing in output seconds from the take start; the box is linear between keys and holds
/// the first and the last key outside them.
/// </summary>
public sealed record VerticalAdRedaction(string Mode, string? Color, IReadOnlyList<VerticalAdRedactionKey> Keys);

/// <summary>A keyframe of a redact region: box <c>[x, y, w, h]</c> in pixels of the 1080x1920 output frame.</summary>
public sealed record VerticalAdRedactionKey(double At, double X, double Y, double W, double H);

/// <summary>
/// Caption placement and style (<c>captions.style</c> default and <c>takes[].caption</c> per take; capstyle.py),
/// v1 and v2. <see cref="Y"/> is the output row of the caption line's vertical centre (template: 1180). Absent
/// fields are null and keep the template or scene.css value; a take's field replaces the default's.
/// <para><see cref="Hide"/> (<c>takes[].caption.hide</c>, only per take; capstyle.split_take_caption): no caption in the
/// take, for speech read from a screen or a chat bubble. The overlay drops the take's caption groups and the voice
/// review still compares the take text; with <c>true</c>, no other field may be set.</para>
/// <para><see cref="Box"/> (<c>box</c>, 2026-12-10): a translucent box behind each caption word (capstyle.box_css).</para>
/// <para><see cref="Look"/> (2026-12-23): colour, weight, capitals, alignment, entrance and keyword, null when none is set.</para>
/// </summary>
public sealed record VerticalAdCaptionStyle(double? Y, double? Size, VerticalAdCaptionOutline? Outline, VerticalAdCaptionShadow? Shadow,
    VerticalAdFaceCheck? FaceChecked = null, bool Hide = false, VerticalAdCaptionBox? Box = null, VerticalAdCaptionLook? Look = null);

/// <summary>The caption fields of 2026-12-23 (capstyle.py), each null when absent: the template's white, bold, centred
/// words that pop one by one. <see cref="X"/> is the output column of the aligned edge (or centre).</summary>
public sealed record VerticalAdCaptionLook(string? Color, int? Weight, string? Case, string? Align, double? X, string? Enter,
    VerticalAdCaptionKeyword? Keyword);

/// <summary><c>keyword</c>: <c>{look: "pill", color?, ink?, radius?}</c> or <c>{look: "text", color}</c>.</summary>
public sealed record VerticalAdCaptionKeyword(string Look, string? Color, string? Ink, double? Radius);

/// <summary>
/// <c>box</c> of a caption style (capstyle.validate_style): <see cref="None"/> for <c>"none"</c> (a take turns the
/// default's box off), else <c>{color "#RRGGBB", opacity &gt; 0 and &lt;= 1, padding and radius 0-1080 px}</c>, all
/// optional (null keeps capstyle.BOX_DEFAULTS: black, 0.55, 8 px, 12 px). engine.js sets it inline on each plain word
/// span; keyword pills keep their own background.
/// </summary>
public sealed record VerticalAdCaptionBox(bool None, string? Color, double? Opacity, double? Padding, double? Radius);

/// <summary>
/// <c>takes[].caption.faceChecked</c> (only per take; capstyle.validate_face_checked): who looked at the take's frames
/// and found the caption clear of the face (<see cref="By"/>) and when (<see cref="At"/>, <c>YYYY-MM-DD</c>). Review
/// metadata, not a style: capface.py reports the take as checked instead of warning, and the overlay is unchanged.
/// </summary>
public sealed record VerticalAdFaceCheck(string By, string At, string? Note);

/// <summary><c>outline</c>: <see cref="None"/> for <c>"none"</c>, else a stroke of <see cref="Width"/> px.</summary>
public sealed record VerticalAdCaptionOutline(bool None, double Width, string? Color);

/// <summary><c>shadow</c>: a preset name (<see cref="VerticalAdEditContract.CaptionShadowPresets"/>) or a custom
/// <c>{x, y, blur, color}</c> (<see cref="Preset"/> null).</summary>
public sealed record VerticalAdCaptionShadow(string? Preset, double? X, double? Y, double? Blur, string? Color);

/// <summary>v2 cutaway (<c>takes[].picture</c>): the take's image comes from <paramref name="Source"/> at
/// <paramref name="Start"/> seconds while its audio, words and captions stay its own. A speed ramp has
/// <paramref name="SpeedFrom"/> != <paramref name="SpeedTo"/>; the constant form (<c>"speed": 8</c>) is read as
/// <paramref name="SpeedFrom"/> == <paramref name="SpeedTo"/>, like adlib.validate_constant_speed.</summary>
public sealed record VerticalAdPicture(string Source, double Start, bool Freeze = false, double? End = null,
    double? SpeedFrom = null, double? SpeedTo = null);

/// <summary>
/// <c>music</c>. <see cref="File"/> is a path relative to edit.json or a catalog id of Clips/_trilhas/catalogo.json
/// (ad_sound.music_track). <see cref="EndingMode"/>: "splice" (ending object), "outro" (a generated track's outro placed so
/// its final hit lands on the last frame) or null.
/// </summary>
public sealed record VerticalAdMusic(string File, string License, double? Bpm, double? DropAt, VerticalAdAnchor? DropOn, bool HasEnding,
    string? EndingMode = null, double? OutroAt = null);

/// <summary>
/// <c>overlay</c>: the video's timeline.js and optional scene files. <see cref="Data"/> (<c>overlay.data</c>, 2026-12-10) maps
/// names to JSON files the overlay stage hands to the page as <c>window.DATA</c>; an entry named after a source id holding a
/// <c>renderer/site.cjs</c> scroll.json is the page that source shows (<c>adlib.validate_overlay_data</c>). Null without the field.
/// <see cref="Browser"/> (<c>overlay.browser</c>, 2026-12-22): how the browser paints the interface frames, <c>gpu</c> or
/// <c>software</c>. Null without the field, which means gpu forever, so an approved video never changes mode by itself.
/// <see cref="Color"/> (<c>overlay.color</c>, 2026-12-23): <c>bt709</c> converts the interface colours with the matrix the file
/// declares. Null without the field, which keeps the conversion of every video made before it.
/// </summary>
public sealed record VerticalAdOverlay(string Timeline, string? Html, string? Css, IReadOnlyDictionary<string, string>? Data = null,
    string? Browser = null, string? Color = null);

public sealed record VerticalAdCover(VerticalAdAnchor At, string Output);

/// <summary>
/// <c>grade</c>: a preset name, or an object <c>{preset, exposure, temperature, tint, contrast, saturation, vignette}</c>
/// whose adjustments are applied after the preset (<c>ad_grade.grade_filter</c>). Absent adjustments are null.
/// <c>Preset</c> is <c>lotus-dark</c>, <c>neutral</c>, <c>kit:&lt;name&gt;</c> (a starting point of the brand kit) or
/// <c>custom</c>, for one written in the video itself. It is also <c>clipforge.grade</c>, when the field holds a whole adjustment of the
/// Edição (docs/index.html#cor-anuncio): then <paramref name="Document"/> is it, and of the ad's own fields only the vignette may come beside.
/// </summary>
public sealed record VerticalAdGrade(string Preset, double? Exposure, double? Temperature, double? Tint, double? Contrast,
    double? Saturation, double? Vignette, GradeDocument? Document = null);

/// <summary>
/// One alternative opening (<c>hooks[]</c>): the main edit with its opening takes, intro and cover replaced and the
/// delivery suffixed with the id (<c>adlib.hook_data</c>). <see cref="Takes"/> holds only the replaced opening takes.
/// </summary>
public sealed record VerticalAdHook(
    string Id,
    IReadOnlyList<IReadOnlyList<string>>? Title,
    IReadOnlyList<VerticalAdTake> Takes,
    double? IntroSeconds,
    double? VideoLead,
    VerticalAdCover? Cover,
    string Output);

/// <summary>
/// Validated <c>clipforge.vertical-ad-edit</c> v1 or v2. Paths keep the exact text of the document: <c>sources</c>,
/// <c>music.file</c>, <c>overlay.*</c>, <c>output</c> and <c>cover.output</c> are relative to the edit.json folder
/// (the last two were relative to the repository root until 24/12/2026).
/// </summary>
public sealed record VerticalAdEdit(
    int Version,
    string Title,
    string Brand,
    string Language,
    string? Hotwords,
    int Fps,
    VerticalAdFrame Frame,
    string Tonemap,
    string Grade,
    double IntroSeconds,
    double VideoLead,
    IReadOnlyList<VerticalAdSource> Sources,
    IReadOnlyList<VerticalAdTake> Takes,
    double EndCardSeconds,
    VerticalAdMusic? Music,
    IReadOnlyDictionary<string, string> Colors,
    VerticalAdOverlay Overlay,
    VerticalAdCover? Cover,
    string Output,
    string Variant,
    string EndCardMode,
    IReadOnlyList<string> Destinations,
    VerticalAdGrade GradeSettings,
    IReadOnlyList<VerticalAdHook> Hooks,
    bool CaptionsFitSafe = false,
    VerticalAdCaptionStyle? CaptionStyle = null,
    string? Logo = null,
    bool ScenesFitSafe = false,
    bool CaptionsDropBackground = false,
    bool CaptionsJoinShort = false)
{
    public VerticalAdSource SourceOf(VerticalAdTake take) => Sources.First(source => source.Id == take.Source);

    /// <summary>Effective tonemap of a source: its own value in v2, else the top-level one ("padrão = topo").</summary>
    public string TonemapOf(VerticalAdSource source) => source.Tonemap ?? Tonemap;

    /// <summary>Effective kind of a source (adlib.Source.kind): its own value, else "camera".</summary>
    public static string KindOf(VerticalAdSource source) => source.Kind ?? VerticalAdEditContract.DefaultSourceKind;

    /// <summary>True when the source shows a screen (adlib.SCREEN_KINDS): review.py leaves its takes out of the colour median.</summary>
    public static bool IsScreen(VerticalAdSource source) => VerticalAdEditContract.ScreenSourceKinds.Contains(KindOf(source));
}

/// <summary>Output-time layout of the edit, frame-exact like <c>adlib.load_edit</c>.</summary>
public sealed record VerticalAdTimeline(int Fps, double Intro, double EndCard, double Total, int TotalFrames, IReadOnlyList<VerticalAdTakeSpan> Takes);

public sealed record VerticalAdTakeSpan(string Id, double Out, double OutEnd, int Frames);

public static class VerticalAdEditContract
{
    public const string Schema = "clipforge.vertical-ad-edit";
    public const string MainSourceId = "main";
    public const int MaximumCharacters = 4 * 1024 * 1024;
    private static readonly int[] Versions = [1, 2];
    private static readonly string[] Tonemaps = ["auto", "on", "off"];
    /// <summary><c>sources.&lt;id&gt;.kind</c> (adlib.SOURCE_KINDS); <see cref="ScreenSourceKinds"/> mirrors adlib.SCREEN_KINDS.</summary>
    public static readonly string[] SourceKinds = ["camera", "screen", "site", "scene3d"];
    public static readonly string[] ScreenSourceKinds = ["screen", "site", "scene3d"];
    /// <summary><c>sources.&lt;id&gt;.profile</c> of a scene3d source (adlib.SCENE3D_PROFILES): the range profiles that
    /// give a whole room as video; N5 is a segment of at most 60 frames.</summary>
    public static readonly string[] Scene3dProfiles = ["N2", "N6", "N7"];
    public const string DefaultSourceKind = "camera";
    private static readonly string[] Grades = ["lotus-dark", "neutral"];
    public static readonly string[] Variants = ["ad", "organic"];
    /// <summary><c>takes[].audio</c> (adlib.TAKE_AUDIO): voice (default), ambient or mute B-roll without speech.</summary>
    public static readonly string[] TakeAudio = ["voice", "ambient", "mute"];
    /// <summary>capstyle.SHADOW_PRESETS.</summary>
    public static readonly string[] CaptionShadowPresets = ["default", "soft", "strong", "none"];
    /// <summary><c>takes[].redact[].mode</c> (adlib.REDACT_MODES).</summary>
    public static readonly string[] RedactModes = ["blur", "fill"];
    // zones.DEFAULT_DESTINATIONS: the safe zones review.py checks when `destinations` is absent.
    public static readonly string[] DefaultDestinations = ["reels", "meta-ads", "tiktok", "shorts"];
    // adlib.ORGANIC_END_CARD: endCard.seconds of the variant organic when the edit has no endCard.
    public const double OrganicEndCardDefault = 2.0;
    /// <summary><c>defaults</c> (adlib.DEFAULTS): what an absent grade or frame field means.</summary>
    public static readonly string[] Defaults = ["historical", "neutral"];
    // adlib.RAMP_MAX_SPEED / RAMP_MAX_NATIVE_SPEED: takes[].picture.speed ceiling with a part below 1x (motion
    // interpolated) and when the speed never goes below 1x (native frames, constant speed included).
    public const double RampMaxSpeed = 4, RampMaxNativeSpeed = 30;
    // ad_grade.GRADE_ADJUST ranges.
    private static readonly (string Key, double Min, double Max)[] GradeAdjust =
        [("exposure", -2, 2), ("temperature", -100, 100), ("tint", -100, 100), ("contrast", 0.5, 2), ("saturation", 0, 2), ("vignette", 0, 1)];
    // ad_grade.GRADE_START: the adjustments, plus the parts of an own starting point. Brightness has the range of the Edição area.
    private const string GradeKit = "kit:";
    // ad_grade.COLOR_DOCUMENT_KEYS: any of them says that the object is a clipforge.grade.
    private static readonly string[] ColorDocumentKeys = ["version", "mathVersion", "layers"];
    // ad_grade.COLOR_DOCUMENT_EFFECTS: part of a clipforge.grade, and accepted here only when switched off.
    private static readonly string[] ColorDocumentEffects = ["halation", "grain"];
    private static readonly (string Key, double Min, double Max)[] GradeStart =
        [.. GradeAdjust, ("brightness", SequenceFinishing.Video["brightness"].Min, SequenceFinishing.Video["brightness"].Max), ("gamma", 0.1, 10)];
    private static readonly string[] GradeBalance = ["shadows", "midtones", "highlights"];
    private static readonly string[] HookKeys = ["id", "title", "takes", "intro", "cover", "output"];
    // adlib.FRAME_KEYS and the keys accepted by adlib._load_sources (v2 rejects anything else).
    private static readonly string[] FrameKeys = ["scale", "cropX", "cropY", "face"];
    private const int RedactMaxRegions = 8;   // adlib.REDACT_MAX_REGIONS
    private const int RedactMaxKeys = 120;    // adlib.REDACT_MAX_KEYS
    private const int LayerMax = 4;           // adlib.LAYER_MAX
    private const double LayerMaxScale = 4;   // adlib.LAYER_MAX_SCALE
    private const double LayerMaxWarmup = 5;  // adlib.LAYER_MAX_WARMUP
    private static readonly string[] LayerKeys = ["source", "start", "matte", "warmup", "scale", "x", "y", "feather", "alpha"];
    private static readonly string[] LayerFeatherEdges = ["left", "right", "top", "bottom"];
    private static readonly string[] CaptionStyleKeys =
        ["y", "size", "outline", "shadow", "box", "color", "weight", "case", "align", "x", "enter", "keyword"];
    // The frame is the limit of a caption (capstyle.py): 1920 px of letter, 1080 px of stroke, shadow or box. What only
    // makes it hard to read is a warning of the build.
    private const double CaptionPixels = 1080;
    private static readonly string[] CaptionCases = ["upper", "lower", "none"];
    private static readonly string[] CaptionAligns = ["center", "left", "right"];
    private static readonly string[] CaptionEnters = ["pop", "fade", "cut", "group"];
    private static readonly string[] ReviewKeys = ["rhythm", "glitchMax", "musicUnderVoiceDb"];
    private static readonly string[] CaptionBoxKeys = ["color", "opacity", "padding", "radius"];
    // takes[].caption also takes faceChecked and hide; captions.style does not (it would silence or hide takes nobody
    // looked at)
    private static readonly string[] TakeCaptionKeys = [.. CaptionStyleKeys, "faceChecked", "hide"];
    private static readonly string[] FaceCheckKeys = ["by", "at", "note"];
    private static readonly Regex FaceCheckDate = new("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", RegexOptions.CultureInvariant);
    private static readonly Regex CaptionColor = new("^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$", RegexOptions.CultureInvariant);
    private static readonly string[] SourceKeys = ["file", "tonemap", "kind"];
    private static readonly string[] SiteSourceKeys = ["kind", "url", "viewport", "scroll", "targets", "still"];
    private static readonly string[] SiteKeyKeys = ["t", "y", "text", "offset"];
    private static readonly string[] SiteTargetKeys = ["name", "selector", "text"];
    private static readonly string[] Scene3dSourceKeys = ["kind", "document", "profile"];
    public const int SiteMaxKeys = 50;
    public const int SiteMaxTargets = 50;
    private static readonly Regex BrandRegex = new("^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$", RegexOptions.CultureInvariant);
    private static readonly Regex ColorKeyRegex = new("^[A-Za-z][A-Za-z0-9_-]{0,63}\\z", RegexOptions.CultureInvariant);
    private static readonly Regex ColorValueRegex = new("^#[0-9A-Fa-f]{6}$", RegexOptions.CultureInvariant);
    private static readonly Regex LogoKeyRegex = new("^[A-Za-z][A-Za-z0-9_-]{0,63}$", RegexOptions.CultureInvariant);

    public static VerticalAdParseResult<VerticalAdEdit> Parse(string json)
    {
        using var document = ContractReader.Parse(json, MaximumCharacters, out var parseError);
        if (document is null) return new(null, [parseError!]);
        var reader = new ContractReader();
        var edit = Read(document.RootElement, reader);
        return new(edit, reader.Errors);
    }

    /// <summary>
    /// <c>logo</c> must name a logo of the brand kit (a key of <c>brands/&lt;brand&gt;/brand.json</c> <c>logos</c> other
    /// than <c>onDark</c>), the same rule as <c>overlay_folder.overlay_logo_key</c>.
    /// </summary>
    public static IReadOnlyList<VerticalAdContractError> ValidateLogo(VerticalAdEdit edit, IReadOnlyCollection<string> kitLogos) =>
        edit.Logo is null || kitLogos.Contains(edit.Logo)
            ? []
            : [new VerticalAdContractError("unknown_logo", "$.logo",
                $"O kit \"{edit.Brand}\" não tem o logotipo \"{edit.Logo}\" (logotipos do kit: {string.Join(", ", kitLogos.Order(StringComparer.Ordinal))}).")];

    /// <summary>
    /// A <c>grade</c> that starts from the kit must name one of <c>grades</c> of its brand.json, and that one must be valid
    /// (<c>ad_grade.kit_grade</c>). <paramref name="grades"/> is null when the kit has none.
    /// </summary>
    public static IReadOnlyList<VerticalAdContractError> ValidateKitGrade(VerticalAdEdit edit, JsonElement? grades)
    {
        if (!edit.Grade.StartsWith(GradeKit, StringComparison.Ordinal)) return [];
        var name = edit.Grade[GradeKit.Length..];
        if (grades is not { ValueKind: JsonValueKind.Object } known || !known.TryGetProperty(name, out var start))
            return [new VerticalAdContractError("unknown_grade", "$.grade", $"O kit \"{edit.Brand}\" não tem o ponto de partida de cor \"{name}\".")];
        var reader = new ContractReader();
        ReadGradeStart(reader, start, $"brand.json grades.{name}");
        return reader.Errors;
    }

    /// <summary>Frame-exact output positions: each take is rounded to whole frames and the end is re-derived from them.</summary>
    public static VerticalAdTimeline ComputeTimeline(VerticalAdEdit edit)
    {
        var fps = edit.Fps;
        var introFrames = (int)Math.Round(edit.IntroSeconds * fps, MidpointRounding.ToEven);
        var position = (double)introFrames / fps;
        var spans = new List<VerticalAdTakeSpan>();
        var takeFrames = 0;
        foreach (var take in edit.Takes)
        {
            // Python's round() is banker's rounding; MidpointRounding.ToEven keeps the same frame counts.
            var frames = (int)Math.Round((take.End - take.Start) * fps, MidpointRounding.ToEven);
            var end = position + (double)frames / fps;
            spans.Add(new(take.Id, position, end, frames));
            position = end;
            takeFrames += frames;
        }
        var endFrames = (int)Math.Round(edit.EndCardSeconds * fps, MidpointRounding.ToEven);
        var totalFrames = introFrames + takeFrames + endFrames;
        return new(fps, (double)introFrames / fps, position, (double)totalFrames / fps, totalFrames, spans);
    }

    /// <summary>
    /// Earliest output second an anchor can resolve to without word timings: a word anchor never resolves before the
    /// start of its take, so the take start (plus offset) is a safe lower bound. Exact word times live in the build's
    /// timing.js, which Core does not read.
    /// </summary>
    public static double EarliestTime(VerticalAdAnchor anchor, VerticalAdTimeline timeline)
    {
        var baseTime = anchor.Kind switch
        {
            VerticalAdAnchorKind.Seconds => anchor.Seconds ?? 0,
            VerticalAdAnchorKind.EndCard => timeline.EndCard,
            VerticalAdAnchorKind.Total => timeline.Total,
            _ => timeline.Takes.First(span => span.Id == anchor.TakeId).Out,
        };
        return baseTime + anchor.Offset;
    }

    private static VerticalAdEdit? Read(JsonElement root, ContractReader reader)
    {
        reader.RequireContract(root, Schema, Versions, out var version);
        if (version == 0) return null;

        var title = reader.RequiredString(root, "title", "$.title", 300);
        var brand = reader.RequiredString(root, "brand", "$.brand", 64);
        if (brand is not null && !BrandRegex.IsMatch(brand))
            reader.Error("invalid_brand", "$.brand", "brand deve ser o nome de uma pasta de brands/ (letras, dígitos, _ ou -).");
        var language = reader.OptionalString(root, "language", "$.language", 20) ?? "pt";
        var hotwords = reader.OptionalLooseString(root, "hotwords", "$.hotwords", 2000);
        var fps = reader.OptionalInteger(root, "fps", "$.fps", 1, 120) ?? 30;
        var tonemap = ReadEnum(reader, root, "tonemap", "$.tonemap", Tonemaps) ?? "auto";
        // adlib.apply_defaults: an explicit null is an error there, not «absent»
        if (root.TryGetProperty("defaults", out var defaultsValue) && defaultsValue.ValueKind == JsonValueKind.Null)
            reader.Error("invalid_value", "$.defaults", $"Use um destes valores: {string.Join(", ", Defaults)}.");
        var neutral = ReadEnum(reader, root, "defaults", "$.defaults", Defaults) == "neutral";
        ReadReview(reader, root);
        var gradeSettings = ReadGrade(reader, root, neutral ? "neutral" : "lotus-dark");
        var grade = gradeSettings.Preset;
        var variant = ReadEnum(reader, root, "variant", "$.variant", Variants) ?? "ad";
        var destinations = ReadDestinations(reader, root);
        var logo = ReadLogo(reader, root);
        var scenesFitSafe = ReadScenesFitSafe(reader, root);

        var frame = ReadGlobalFrame(reader, root, version, neutral ? VerticalAdFrame.NeutralDefaults : VerticalAdFrame.BuildDefaults);

        var sources = ReadSources(reader, root, version);
        var sourceIds = sources.Select(source => source.Id).ToHashSet(StringComparer.Ordinal);
        var siteIds = sources.Where(source => source.Kind == "site").Select(source => source.Id).ToHashSet(StringComparer.Ordinal);
        var scene3dIds = sources.Where(source => source.Kind == "scene3d").Select(source => source.Id).ToHashSet(StringComparer.Ordinal);

        double intro = 0, lead = 0;
        if (reader.RequiredObject(root, "intro", "$.intro") is { } introElement)
        {
            intro = reader.RequiredNumber(introElement, "seconds", "$.intro.seconds", 0, 60) ?? 0;
            lead = reader.OptionalNumber(introElement, "videoLead", "$.intro.videoLead", 0, 60) ?? 0;
        }
        var (endCard, endCardMode) = ReadEndCard(reader, root, variant);

        var takes = ReadTakes(reader, root, version, frame, sourceIds, siteIds, scene3dIds);
        var takesById = takes.GroupBy(take => take.Id, StringComparer.Ordinal).ToDictionary(group => group.Key, group => group.First(), StringComparer.Ordinal);

        var captionsFitSafe = false;
        var captionsDropBackground = false;
        var captionsJoinShort = false;
        VerticalAdCaptionStyle? captionStyle = null;
        if (reader.OptionalObject(root, "captions", "$.captions") is { } captions)
        {
            if (captions.TryGetProperty("style", out var styleElement))
                captionStyle = ReadCaptionStyle(reader, styleElement, "$.captions.style");
            reader.OptionalInteger(captions, "maxWords", "$.captions.maxWords", 1, 12);
            ReadAnchor(reader, captions, "problemUntil", "$.captions.problemUntil", takesById, required: false);
            // captions.fitSafe (opt-in, 2026-12-07): build.py splits caption groups that enter a covered zone of a
            // destination. Strictly true/false, like adlib.validate_optional_fields (null is not accepted).
            if (captions.TryGetProperty("fitSafe", out var fitSafe))
            {
                if (fitSafe.ValueKind is JsonValueKind.True or JsonValueKind.False) captionsFitSafe = fitSafe.GetBoolean();
                else reader.Error("invalid_type", "$.captions.fitSafe", "captions.fitSafe deve ser true ou false.");
            }
            // captions.dropBackground (opt-in, 2026-12-10): the words stage leaves background voice (25 dB or more under
            // the take's median word level, audio/analisar/voz_de_fundo.py) out of captions.js. Strictly true/false like adlib.
            if (captions.TryGetProperty("dropBackground", out var dropBackground))
            {
                if (dropBackground.ValueKind is JsonValueKind.True or JsonValueKind.False) captionsDropBackground = dropBackground.GetBoolean();
                else reader.Error("invalid_type", "$.captions.dropBackground", "captions.dropBackground deve ser true ou false.");
            }
            // captions.joinShort (opt-in, 2026-12-21): the words stage never closes a group with a short connective nor
            // leaves one alone (capgroups.py). Strictly true/false like adlib.
            if (captions.TryGetProperty("joinShort", out var joinShort))
            {
                if (joinShort.ValueKind is JsonValueKind.True or JsonValueKind.False) captionsJoinShort = joinShort.GetBoolean();
                else reader.Error("invalid_type", "$.captions.joinShort", "captions.joinShort deve ser true ou false.");
            }
        }
        if (reader.OptionalArray(root, "glitch", "$.glitch") is { } glitches)
        {
            var index = 0;
            foreach (var glitch in glitches.EnumerateArray())
            {
                var path = $"$.glitch[{index++}]";
                if (glitch.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada glitch deve ser um objeto.");
                    continue;
                }
                ReadAnchor(reader, glitch, "at", path + ".at", takesById, required: true);
                reader.OptionalNumber(glitch, "before", path + ".before", 0, 10);
                reader.OptionalNumber(glitch, "after", path + ".after", 0, 10);
            }
        }
        var music = ReadMusic(reader, root, takesById);
        if (reader.OptionalObject(root, "mix", "$.mix") is { } mix)
        {
            foreach (var key in new[] { "lufs", "truePeak", "musicDb", "sfxDb" })
                reader.OptionalNumber(mix, key, $"$.mix.{key}", -60, 20);
            reader.OptionalNumber(mix, "duckThreshold", "$.mix.duckThreshold", 0, 1, exclusiveMinimum: true);
            reader.OptionalNumber(mix, "duckRatio", "$.mix.duckRatio", 1, 20);
            // ad_sound.voice_chain: true gives back the 30 ms the voice filters hold; absent, the voice of the videos already made.
            if (mix.TryGetProperty("voiceSync", out var sync) && sync.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                reader.Error("invalid_type", "$.mix.voiceSync", "mix.voiceSync deve ser true ou false.");
        }
        if (reader.OptionalArray(root, "sfx", "$.sfx") is { } effects)
        {
            var index = 0;
            foreach (var effect in effects.EnumerateArray())
            {
                var path = $"$.sfx[{index++}]";
                if (effect.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada efeito deve ser um objeto.");
                    continue;
                }
                // Synthesis parameters belong to audio/compor/efeitos_simples.py; the contract only pins the type and the anchors.
                // The exception is a recording, which only enters with a safe path, an owner and a licence.
                if (reader.RequiredString(effect, "type", path + ".type", 40) == "file") ReadSfxFile(reader, effect, path);
                ReadAnchor(reader, effect, "at", path + ".at", takesById, required: true);
                ReadAnchor(reader, effect, "until", path + ".until", takesById, required: false);
            }
        }
        var colors = ReadColors(reader, root);
        var overlay = ReadOverlay(reader, root);
        VerticalAdCover? cover = null;
        if (reader.OptionalObject(root, "cover", "$.cover") is { } coverElement)
        {
            var at = ReadAnchor(reader, coverElement, "at", "$.cover.at", takesById, required: true);
            var coverOutput = reader.RequiredString(coverElement, "output", "$.cover.output", 1000);
            if (at is not null && coverOutput is not null) cover = new(at, coverOutput);
        }
        var output = reader.RequiredString(root, "output", "$.output", 1000);
        if (output is not null && !output.EndsWith(".mp4", StringComparison.OrdinalIgnoreCase))
            reader.Error("invalid_output", "$.output", "output deve apontar para um arquivo .mp4.");
        var hooks = ReadHooks(reader, root, version, frame, sourceIds, takes, cover, output, siteIds, scene3dIds);

        if (reader.Errors.Count > 0 || title is null || brand is null || output is null || overlay is null) return null;
        return new(version, title, brand, language, hotwords, fps, frame, tonemap, grade, intro, lead, sources, takes, endCard,
            music, colors, overlay, cover, output, variant, endCardMode, destinations, gradeSettings, hooks, captionsFitSafe, captionStyle,
            logo, scenesFitSafe, captionsDropBackground, captionsJoinShort);
    }

    /// <summary>
    /// An ad says what it wants: <c>endCard.seconds</c> or <c>"endCard": "none"</c>, where the last take is the last frame.
    /// Organic videos default to a short card (2.0 s) and take any length up to 60 s, or <c>"none"</c> (<c>adlib.end_card_seconds</c>).
    /// </summary>
    private static (double Seconds, string Mode) ReadEndCard(ContractReader reader, JsonElement root, string variant)
    {
        var organic = variant == "organic";
        if (!root.TryGetProperty("endCard", out var value))
        {
            if (organic) return (OrganicEndCardDefault, "card");
            reader.Error("missing_property", "$.endCard", "Campo obrigatório ausente.");
            return (0, "card");
        }
        if (value.ValueKind == JsonValueKind.String && value.GetString() == "none") return (0, "none");
        if (value.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", "$.endCard", "endCard deve ser {\"seconds\": ...} ou \"none\".");
            return (0, "card");
        }
        var seconds = reader.RequiredNumber(value, "seconds", "$.endCard.seconds", 0, 60) ?? 0;
        if (organic && seconds == 0 && !reader.Errors.Any(error => error.Path == "$.endCard.seconds"))
            reader.Error("organic_end_card_range", "$.endCard.seconds",
                "Na variante orgânica a tela final dura mais de 0 e até 60 s; sem tela final, use \"none\".");
        return (seconds, "card");
    }

    /// <summary>
    /// adlib.validate_logo (2026-12-09, v1 and v2): <c>logo</c> names a key of the kit's <c>logos</c> the template shows
    /// instead of the kit default (<c>logos.onDark</c>, else <c>vertical</c>). Only the shape is checked here; the kit
    /// itself is checked by <see cref="ValidateLogo"/>, like <c>colors</c>.
    /// </summary>
    private static string? ReadLogo(ContractReader reader, JsonElement root)
    {
        if (!root.TryGetProperty("logo", out var element)) return null;
        var logo = reader.ReadString(element, "$.logo", 64, allowNull: false);
        if (logo is not null && (!LogoKeyRegex.IsMatch(logo) || logo == "onDark"))
        {
            reader.Error("invalid_logo", "$.logo", "logo deve ser o nome de um logotipo do kit da marca (ex.: \"red\").");
            return null;
        }
        return logo;
    }

    /// <summary>
    /// <c>scenes</c> (2026-12-10, v1 and v2): <c>{"fitSafe": true|false}</c>. With fitSafe the overlay stage loads
    /// renderer/fitsafe.js, which keeps the Scenes cards inside the safe area of the destinations. Strict like
    /// <c>adlib.validate_scenes</c>: the object itself, unknown keys and a non-boolean fitSafe (null included) are errors.
    /// </summary>
    private static bool ReadScenesFitSafe(ContractReader reader, JsonElement root)
    {
        if (!root.TryGetProperty("scenes", out var scenes)) return false;
        if (scenes.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", "$.scenes", "scenes deve ser um objeto {\"fitSafe\": true}.");
            return false;
        }
        var fitSafe = false;
        foreach (var property in scenes.EnumerateObject())
        {
            if (property.Name == "shape")
                ReadScenesShape(reader, property.Value);
            else if (property.Name != "fitSafe")
                reader.Error("unknown_field", "$.scenes." + property.Name, "scenes aceita apenas fitSafe e shape.");
            else if (property.Value.ValueKind is JsonValueKind.True or JsonValueKind.False)
                fitSafe = property.Value.GetBoolean();
            else
                reader.Error("invalid_type", "$.scenes.fitSafe", "scenes.fitSafe deve ser true ou false.");
        }
        return fitSafe;
    }

    /// <summary>
    /// <c>scenes.shape</c> (<c>adlib.SCENE_SHAPE</c>): multipliers of the letters, corners, lines and shadows of every scene,
    /// where 1 is the look without the field, and the form of the round pieces.
    /// </summary>
    private static void ReadScenesShape(ContractReader reader, JsonElement shape)
    {
        const string path = "$.scenes.shape";
        if (shape.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", path, "scenes.shape deve ser um objeto {text, corners, lines, shadow, discs}.");
            return;
        }
        foreach (var property in shape.EnumerateObject())
        {
            var field = $"{path}.{property.Name}";
            if (property.Name is "text" or "corners" or "lines" or "shadow")
                reader.ReadNumber(property.Value, field, property.Name == "text" ? 0.1 : 0, 10, false, allowNull: false);
            else if (property.Name != "discs")
                reader.Error("unknown_field", field, "scenes.shape aceita text, corners, lines, shadow e discs.");
            else if (reader.ReadString(property.Value, field, 20, allowNull: false) is not (null or "round" or "square"))
                reader.Error("invalid_value", field, "discs deve ser \"round\" ou \"square\".");
        }
    }

    private static IReadOnlyList<string> ReadDestinations(ContractReader reader, JsonElement root)
    {
        if (reader.OptionalArray(root, "destinations", "$.destinations") is not { } items) return DefaultDestinations;
        var list = new List<string>();
        var index = 0;
        foreach (var item in items.EnumerateArray())
        {
            var path = $"$.destinations[{index++}]";
            var value = reader.ReadString(item, path, 20, allowNull: false);
            if (value is null) continue;
            if (!DefaultDestinations.Contains(value))
                reader.Error("invalid_value", path, $"Use um destes destinos: {string.Join(", ", DefaultDestinations)}.");
            else if (list.Contains(value))
                reader.Error("duplicate_destination", path, $"O destino \"{value}\" se repete.");
            else list.Add(value);
        }
        if (items.GetArrayLength() == 0)
            reader.Error("missing_destinations", "$.destinations", "Declare ao menos um destino ou omita o campo.");
        return list;
    }

    /// <summary>adlib.validate_review: only checked here; the numbers are read by review.py.</summary>
    private static void ReadReview(ContractReader reader, JsonElement root)
    {
        if (!root.TryGetProperty("review", out var review)) return;
        if (review.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", "$.review", "review deve ser um objeto {rhythm, glitchMax, musicUnderVoiceDb}.");
            return;
        }
        RejectUnknownProperties(reader, review, "$.review", ReviewKeys);
        static bool Off(JsonElement value) => value.ValueKind == JsonValueKind.String && value.GetString() == "off";
        if (review.TryGetProperty("rhythm", out var rhythm) && !Off(rhythm))
        {
            if (rhythm.ValueKind != JsonValueKind.Object || !rhythm.EnumerateObject().Any())
                reader.Error("invalid_type", "$.review.rhythm", "rhythm deve ser \"off\" ou {minGap, maxGap} em segundos.");
            else
            {
                RejectUnknownProperties(reader, rhythm, "$.review.rhythm", ["minGap", "maxGap"]);
                if (rhythm.TryGetProperty("minGap", out var minGap)) reader.ReadNumber(minGap, "$.review.rhythm.minGap", 0, 60, false, allowNull: false);
                if (rhythm.TryGetProperty("maxGap", out var maxGap)) reader.ReadNumber(maxGap, "$.review.rhythm.maxGap", 0, 600, false, allowNull: false);
            }
        }
        if (review.TryGetProperty("glitchMax", out var glitch) && !Off(glitch)) reader.ReadInteger(glitch, "$.review.glitchMax", 0, 100, allowNull: false);
        if (review.TryGetProperty("musicUnderVoiceDb", out var music))
            reader.ReadNumber(music, "$.review.musicUnderVoiceDb", 6, 60, false, allowNull: false);
    }

    private static VerticalAdGrade ReadGrade(ContractReader reader, JsonElement root, string absent)
    {
        if (!root.TryGetProperty("grade", out var value) || value.ValueKind == JsonValueKind.Null)
            return new(absent, null, null, null, null, null, null);
        if (value.ValueKind == JsonValueKind.String)
            return new(ReadGradePreset(reader, root, "grade", "$.grade") ?? absent, null, null, null, null, null, null);
        if (value.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", "$.grade", "grade deve ser o nome de um preset ou um objeto {preset, exposure, ...}.");
            return new(absent, null, null, null, null, null, null);
        }
        if (ColorDocumentKeys.Any(key => value.TryGetProperty(key, out _)))
        {
            var document = ReadColorDocument(reader, value, "$.grade");
            return new(Grading.Contract, null, null, null, null, null, reader.OptionalNumber(value, "vignette", "$.grade.vignette", 0, 1), document);
        }
        RejectUnknownProperties(reader, value, "$.grade", ["preset", .. GradeAdjust.Select(item => item.Key)]);
        var preset = ReadGradePreset(reader, value, "preset", "$.grade.preset") ?? absent;
        var values = GradeAdjust.Select(item => reader.OptionalNumber(value, item.Key, $"$.grade.{item.Key}", item.Min, item.Max)).ToArray();
        return new(preset, values[0], values[1], values[2], values[3], values[4], values[5]);
    }

    /// <summary><c>ad_grade.validate_color_document</c>, plus the layers, which only the Core knows.</summary>
    private static GradeDocument? ReadColorDocument(ContractReader reader, JsonElement value, string path)
    {
        const string vignette = "vignette";
        var mixed = value.EnumerateObject().Select(field => field.Name).Where(name => name == "preset" || name != vignette && GradeAdjust.Any(item => item.Key == name)).ToArray();
        if (mixed.Length > 0)
            reader.Error("mixed_grade", path, $"grade mistura os campos do anúncio ({string.Join(", ", mixed)}) com um clipforge.grade. Deixe um dos dois: "
                + "exposure, temperature, tint, contrast e saturation existem numa camada adjust.");
        RejectUnknownProperties(reader, value, path, [.. ColorDocumentKeys, .. ColorDocumentEffects, "preset", .. GradeAdjust.Select(item => item.Key)]);
        GradeDocument? document = null;
        try
        {
            var alone = value.EnumerateObject().Where(field => ColorDocumentKeys.Contains(field.Name) || ColorDocumentEffects.Contains(field.Name)).Select(field => $"\"{field.Name}\":{field.Value.GetRawText()}");
            document = Grading.Read($"{{{string.Join(',', alone)}}}");
            Grading.Validate(document);
            GradeEffects.RequireColoursOnly(document);
        }
        catch (ArgumentException problem) { reader.Error("invalid_grade", path, problem.Message); }
        return document;
    }

    /// <summary><c>takes[].grade</c> (<c>ad_grade.validate_take_grade</c>): a <c>clipforge.grade</c> for this take alone, before the look of the ad. What turns a recording
    /// into ordinary colour, what moves with the ad and the vignette belong to the <c>grade</c> of the whole ad.</summary>
    private static GradeDocument? ReadTakeGrade(ContractReader reader, JsonElement value, string path)
    {
        if (value.ValueKind != JsonValueKind.Object || !ColorDocumentKeys.Any(key => value.TryGetProperty(key, out _)))
        {
            reader.Error("invalid_take_grade", path, $"O ajuste de um trecho é um clipforge.grade, com {string.Join(", ", ColorDocumentKeys)}. Os pontos de partida do anúncio e os campos deles valem só no grade do vídeo inteiro.");
            return null;
        }
        if (value.TryGetProperty("vignette", out _))
            reader.Error("take_grade_vignette", path + ".vignette", "A vinheta é do vídeo inteiro. Ponha-a no grade do anúncio.");
        if (ReadColorDocument(reader, value, path) is not { } document) return null;
        if (GradeConversion.In(document).FirstOrDefault() is { } conversion)
            reader.Error("take_grade_converts", path, $"A camada {conversion.LayerId} converte a gravação, e a conversão vale para a fonte inteira. Ponha-a no grade do anúncio.");
        if (document.Layers.FirstOrDefault(layer => layer.Enabled && layer.Keys is { Count: > 0 }) is { } moving)
            reader.Error("take_grade_moves", path, $"A camada {moving.Name ?? moving.Id} tem keys, e o ajuste de um trecho fica parado. Para uma cor que muda, use o grade do anúncio.");
        return document;
    }

    private static string? ReadGradePreset(ContractReader reader, JsonElement obj, string name, string path)
    {
        if (!obj.TryGetProperty(name, out var value)) return null;
        // only `preset` may hold one: `grade` as an object is the list of adjustments
        if (value.ValueKind == JsonValueKind.Object)
        {
            ReadGradeStart(reader, value, path);
            return "custom";
        }
        if (value.ValueKind == JsonValueKind.String && value.GetString() is { } kit && kit.StartsWith(GradeKit, StringComparison.Ordinal))
        {
            if (LogoKeyRegex.IsMatch(kit[GradeKit.Length..])) return kit;
            reader.Error("invalid_value", path, "Depois de kit: vem o nome de um ponto de partida do kit (letras, números, _ e -).");
            return null;
        }
        return ReadEnum(reader, obj, name, path, Grades);
    }

    /// <summary><c>ad_grade.validate_grade_start</c>: an own starting point, as numbers and never as text of a filter.</summary>
    private static void ReadGradeStart(ContractReader reader, JsonElement start, string path)
    {
        if (start.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", path, "O ponto de partida deve ser um objeto.");
            return;
        }
        RejectUnknownProperties(reader, start, path, [.. GradeStart.Select(item => item.Key), .. GradeBalance, "curve"]);
        foreach (var (key, min, max) in GradeStart)
            if (start.TryGetProperty(key, out var number))
                reader.ReadNumber(number, $"{path}.{key}", min, max, exclusiveMinimum: false, allowNull: false);
        foreach (var key in GradeBalance)
        {
            if (!start.TryGetProperty(key, out var balance)) continue;
            if (balance.ValueKind != JsonValueKind.Array || balance.GetArrayLength() != 3)
                reader.Error("invalid_value", $"{path}.{key}", $"{key} deve ser [vermelho, verde, azul], de -1 a 1.");
            else
                foreach (var channel in balance.EnumerateArray()) reader.ReadNumber(channel, $"{path}.{key}", -1, 1, false, allowNull: false);
        }
        if (!start.TryGetProperty("curve", out var curve)) return;
        if (curve.ValueKind != JsonValueKind.Array || curve.GetArrayLength() is < 2 or > 16
            || curve.EnumerateArray().Any(point => point.ValueKind != JsonValueKind.Array || point.GetArrayLength() != 2))
        {
            reader.Error("invalid_value", path + ".curve", "curve deve ter de 2 a 16 pontos [entrada, saída], de 0 a 1.");
            return;
        }
        double? last = null;
        foreach (var point in curve.EnumerateArray())
        {
            var input = reader.ReadNumber(point[0], path + ".curve", 0, 1, false, allowNull: false);
            reader.ReadNumber(point[1], path + ".curve", 0, 1, false, allowNull: false);
            if (input <= last) reader.Error("invalid_value", path + ".curve", "Os pontos de curve vêm em ordem de entrada, sem repetir.");
            last = input;
        }
    }

    /// <summary>
    /// <c>hooks[]</c> (<c>adlib.validate_hooks</c> + the derived edits): each hook replaces the opening takes with takes of
    /// the same ids, in order, and must leave at least one body take; it changes the title, takes or intro.
    /// </summary>
    private static IReadOnlyList<VerticalAdHook> ReadHooks(ContractReader reader, JsonElement root, int version, VerticalAdFrame frame,
        IReadOnlySet<string> sourceIds, IReadOnlyList<VerticalAdTake> mainTakes, VerticalAdCover? mainCover, string? output,
        IReadOnlySet<string>? siteIds = null, IReadOnlySet<string>? scene3dIds = null)
    {
        var hooks = new List<VerticalAdHook>();
        if (reader.OptionalArray(root, "hooks", "$.hooks") is not { } items) return hooks;
        if (items.GetArrayLength() is 0 or > 10)
        {
            reader.Error("invalid_hooks", "$.hooks", "hooks deve ter de 1 a 10 ganchos.");
            return hooks;
        }
        var ids = new HashSet<string>(StringComparer.Ordinal);
        var index = 0;
        foreach (var item in items.EnumerateArray())
        {
            var path = $"$.hooks[{index++}]";
            if (item.ValueKind != JsonValueKind.Object)
            {
                reader.Error("invalid_type", path, "Cada gancho deve ser um objeto.");
                continue;
            }
            RejectUnknownProperties(reader, item, path, HookKeys);
            var id = reader.RequiredString(item, "id", path + ".id", 32);
            if (id is not null && (!VerticalAdNames.IsIdentifier(id) || id == "main"))
            {
                reader.Error("invalid_hook_id", path + ".id", "O id do gancho deve seguir ^[A-Za-z0-9_-]{1,32}$ e não pode ser \"main\".");
                id = null;
            }
            if (id is not null && !ids.Add(id))
                reader.Error("duplicate_hook_id", path + ".id", $"O gancho \"{id}\" se repete.");
            if (!ContractReader.Has(item, "title") && !ContractReader.Has(item, "takes") && !ContractReader.Has(item, "intro"))
                reader.Error("empty_hook", path, "O gancho não muda nada: dê a ele title, takes ou intro.");
            var title = ReadTitle(reader, item, path + ".title");

            var takes = new List<VerticalAdTake>();
            if (reader.OptionalArray(item, "takes", path + ".takes") is { } hookTakes)
            {
                // Same validation as the main takes, at the hook's own path.
                var errors = reader.Errors.Count;
                // fps travels with the takes: takes[].redact checks `at` against the frame-exact take length
                var fpsField = root.TryGetProperty("fps", out var fpsElement) ? $"\"fps\": {fpsElement.GetRawText()}, " : "";
                var holder = $"{{{fpsField}\"takes\": {hookTakes.GetRawText()}}}";
                using var document = JsonDocument.Parse(holder);
                var inner = new ContractReader();
                takes = ReadTakes(inner, document.RootElement, version, frame, sourceIds, siteIds, scene3dIds);
                foreach (var error in inner.Errors)
                    reader.Error(error.Code, path + error.Path[1..], error.Message);
                var expected = mainTakes.Take(takes.Count).Select(take => take.Id).ToArray();
                if (reader.Errors.Count == errors && (takes.Count >= mainTakes.Count || !takes.Select(take => take.Id).SequenceEqual(expected)))
                    reader.Error("hook_takes_not_opening", path + ".takes",
                        "Os trechos do gancho substituem os trechos de abertura, na ordem e com os mesmos ids, e deixam ao menos um trecho do miolo.");
            }
            double? introSeconds = null, videoLead = null;
            if (reader.OptionalObject(item, "intro", path + ".intro") is { } intro)
            {
                RejectUnknownProperties(reader, intro, path + ".intro", ["seconds", "videoLead"]);
                introSeconds = reader.OptionalNumber(intro, "seconds", path + ".intro.seconds", 0, 60);
                videoLead = reader.OptionalNumber(intro, "videoLead", path + ".intro.videoLead", 0, 60);
            }
            VerticalAdCover? cover = null;
            var hookTakesById = mainTakes.Skip(takes.Count).Concat(takes).GroupBy(take => take.Id, StringComparer.Ordinal)
                .ToDictionary(group => group.Key, group => group.First(), StringComparer.Ordinal);
            if (reader.OptionalObject(item, "cover", path + ".cover") is { } coverElement)
            {
                var at = ReadAnchor(reader, coverElement, "at", path + ".cover.at", hookTakesById, required: true);
                var coverOutput = reader.RequiredString(coverElement, "output", path + ".cover.output", 1000);
                if (at is not null && coverOutput is not null) cover = new(at, coverOutput);
            }
            else if (mainCover is not null && id is not null)
                cover = mainCover with { Output = Suffixed(mainCover.Output, id) };
            var hookOutput = reader.OptionalString(item, "output", path + ".output", 1000);
            if (hookOutput is not null && !hookOutput.EndsWith(".mp4", StringComparison.OrdinalIgnoreCase))
                reader.Error("invalid_output", path + ".output", "output deve apontar para um arquivo .mp4.");
            if (id is not null && (hookOutput ?? output) is { } delivered)
                hooks.Add(new(id, title, takes, introSeconds, videoLead, cover, hookOutput ?? Suffixed(delivered, id)));
        }
        return hooks;
    }

    /// <summary>'Clips/X/003 - T.mp4' -> 'Clips/X/003 - T - B.mp4' (<c>adlib.suffixed</c>).</summary>
    public static string Suffixed(string path, string hookId)
    {
        var cut = Math.Max(path.LastIndexOf('/'), path.LastIndexOf('\\')) + 1;
        var folder = path[..cut];
        var name = path[cut..];
        var dot = name.LastIndexOf('.');
        return dot < 0 ? $"{folder}{name} - {hookId}" : $"{folder}{name[..dot]} - {hookId}{name[dot..]}";
    }

    private static IReadOnlyList<IReadOnlyList<string>>? ReadTitle(ContractReader reader, JsonElement obj, string path)
    {
        if (!obj.TryGetProperty("title", out var value)) return null;
        var lines = new List<IReadOnlyList<string>>();
        var valid = value.ValueKind == JsonValueKind.Array && value.GetArrayLength() > 0;
        if (valid)
            foreach (var line in value.EnumerateArray())
            {
                if (line.ValueKind != JsonValueKind.Array || line.GetArrayLength() == 0) { valid = false; break; }
                var words = new List<string>();
                foreach (var word in line.EnumerateArray())
                {
                    if (word.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(word.GetString())) { valid = false; break; }
                    words.Add(word.GetString()!);
                }
                if (!valid) break;
                lines.Add(words);
            }
        if (!valid)
        {
            reader.Error("invalid_title", path, "title é uma lista de linhas, cada uma com palavras, por exemplo [[\"Quem\", \"responde\"], [\"no\", \"*sábado?\"]].");
            return null;
        }
        return lines;
    }

    // adlib.validate_site_source: the same fields and rules as a renderer/site.cjs spec, minus out and duration (the build
    // computes them). Returns null on any error.
    private static VerticalAdSiteSource? ReadSiteSource(ContractReader reader, JsonElement source, string path)
    {
        var errors = reader.Errors.Count;
        RejectUnknownProperties(reader, source, path, SiteSourceKeys);
        var url = reader.RequiredString(source, "url", path + ".url", 2000);
        if (url is not null && !IsSiteUrl(url.Trim()))
            reader.Error("invalid_site_url", path + ".url", "Use uma URL http(s):// ou file://, ou o caminho de um arquivo .html relativo ao edit.json.");
        var viewport = "mobile";
        if (source.TryGetProperty("viewport", out var viewportValue))
        {
            viewport = reader.ReadString(viewportValue, path + ".viewport", 40, allowNull: false) ?? viewport;
            if (viewportValue.ValueKind == JsonValueKind.String && viewport != "mobile")
                reader.Error("invalid_value", path + ".viewport", "Use um destes valores: mobile.");
        }
        var keys = new List<VerticalAdSiteKey>();
        if (reader.RequiredArray(source, "scroll", path + ".scroll") is { } scroll)
        {
            var count = scroll.GetArrayLength();
            if (count == 0 || count > SiteMaxKeys)
                reader.Error("invalid_site_scroll", path + ".scroll", $"scroll precisa de 1 a {SiteMaxKeys} chaves {{t, y}} ou {{t, text}}.");
            var last = -1.0;
            var index = 0;
            foreach (var key in scroll.EnumerateArray())
            {
                var keyPath = $"{path}.scroll[{index++}]";
                if (key.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", keyPath, "Cada chave deve ser um objeto {t, y}.");
                    continue;
                }
                RejectUnknownProperties(reader, key, keyPath, SiteKeyKeys);
                var t = reader.RequiredNumber(key, "t", keyPath + ".t", 0);
                if (t is not null && t <= last)
                    reader.Error("invalid_site_scroll", keyPath + ".t", "Cada chave vem depois da anterior.");
                if (t is not null) last = t.Value;
                var hasY = ContractReader.Has(key, "y");
                if (hasY == ContractReader.Has(key, "text"))
                {
                    reader.Error("invalid_site_scroll", keyPath, "Cada chave tem y (px, \"top\", \"bottom\" ou seletor CSS) ou text, nunca os dois.");
                    continue;
                }
                JsonElement? y = null;
                string? text = null;
                if (hasY)
                {
                    var value = key.GetProperty("y");
                    var valid = value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out var px) && double.IsFinite(px)
                        || value.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(value.GetString());
                    if (!valid) reader.Error("invalid_site_scroll", keyPath + ".y", "y deve ser px, \"top\", \"bottom\" ou um seletor CSS.");
                    else y = value.Clone();
                }
                else text = reader.RequiredString(key, "text", keyPath + ".text", 500);
                double? offset = null;
                if (key.TryGetProperty("offset", out var offsetValue))
                    offset = reader.ReadNumber(offsetValue, keyPath + ".offset", double.MinValue, double.MaxValue, false, allowNull: false);
                if (t is not null) keys.Add(new(t.Value, y, text, offset));
            }
        }
        var targets = new List<VerticalAdSiteTarget>();
        if (source.TryGetProperty("targets", out var targetsValue))
        {
            if (targetsValue.ValueKind != JsonValueKind.Array || targetsValue.GetArrayLength() > SiteMaxTargets)
                reader.Error("invalid_site_target", path + ".targets", $"targets é uma lista de até {SiteMaxTargets} {{name, selector | text}}.");
            else
            {
                var names = new HashSet<string>(StringComparer.Ordinal);
                var index = 0;
                foreach (var target in targetsValue.EnumerateArray())
                {
                    var targetPath = $"{path}.targets[{index++}]";
                    if (target.ValueKind != JsonValueKind.Object)
                    {
                        reader.Error("invalid_site_target", targetPath, "Cada alvo é um objeto {name, selector | text}.");
                        continue;
                    }
                    RejectUnknownProperties(reader, target, targetPath, SiteTargetKeys);
                    var name = reader.RequiredString(target, "name", targetPath + ".name", 32);
                    if (name is not null && !VerticalAdNames.IsIdentifier(name))
                        reader.Error("invalid_site_target", targetPath + ".name", "O nome deve seguir ^[A-Za-z0-9_-]{1,32}$.");
                    else if (name is not null && !names.Add(name))
                        reader.Error("invalid_site_target", targetPath + ".name", $"O alvo \"{name}\" está repetido.");
                    if (ContractReader.Has(target, "selector") == ContractReader.Has(target, "text"))
                    {
                        reader.Error("invalid_site_target", targetPath, "Cada alvo tem selector ou text, nunca os dois.");
                        continue;
                    }
                    var selector = reader.OptionalString(target, "selector", targetPath + ".selector", 500);
                    var text = reader.OptionalString(target, "text", targetPath + ".text", 500);
                    if (selector is null && text is null && reader.Errors.All(e => !e.Path.StartsWith(targetPath + ".", StringComparison.Ordinal)))
                        reader.Error("invalid_site_target", targetPath, "selector ou text não pode ser null.");
                    if (name is not null) targets.Add(new(name, selector, text));
                }
            }
        }
        var still = false;
        if (source.TryGetProperty("still", out var stillValue))
        {
            if (stillValue.ValueKind is JsonValueKind.True or JsonValueKind.False) still = stillValue.GetBoolean();
            else reader.Error("invalid_type", path + ".still", "Deve ser booleano.");
        }
        return reader.Errors.Count == errors && url is not null ? new(url, viewport, keys, targets, still) : null;
    }

    // adlib.validate_scene3d_source: the document path and the profile, nothing else (the build computes the range and
    // the scene3d render validates the document). Returns null on any error.
    private static VerticalAdScene3dSource? ReadScene3dSource(ContractReader reader, JsonElement source, string path)
    {
        var errors = reader.Errors.Count;
        RejectUnknownProperties(reader, source, path, Scene3dSourceKeys);
        var document = reader.RequiredString(source, "document", path + ".document", 1000);
        if (document is not null && (document.Contains("://", StringComparison.Ordinal)
                                     || !document.Trim().EndsWith(".json", StringComparison.OrdinalIgnoreCase)))
            reader.Error("invalid_scene3d_document", path + ".document", "Use o caminho de um documento de cena .json relativo ao edit.json.");
        var profile = reader.RequiredString(source, "profile", path + ".profile", 8);
        if (profile is not null && !Scene3dProfiles.Contains(profile))
            reader.Error("invalid_value", path + ".profile", $"Use um destes valores: {string.Join(", ", Scene3dProfiles)}.");
        return reader.Errors.Count == errors && document is not null && profile is not null ? new(document.Trim(), profile) : null;
    }

    private static bool IsSiteUrl(string url)
    {
        if (Regex.IsMatch(url, "^(https?|file)://", RegexOptions.IgnoreCase)) return true;
        return !url.Contains("://", StringComparison.Ordinal) && Regex.IsMatch(url, @"\.html?$", RegexOptions.IgnoreCase);
    }

    private static List<VerticalAdSource> ReadSources(ContractReader reader, JsonElement root, int version)
    {
        var sources = new List<VerticalAdSource>();
        if (version == 1)
        {
            // v1 is read exactly as the Skill always did: one top-level source. A `sources` map in a v1 file would be
            // ignored by build.py v1, so it is an error instead of a silent no-op.
            if (ContractReader.Has(root, "sources"))
                reader.Error("sources_requires_v2", "$.sources", "sources só existe na versão 2; em v1 use source.");
            var file = reader.RequiredString(root, "source", "$.source", 1000);
            if (file is not null) sources.Add(new(MainSourceId, file, null));
            return sources;
        }
        if (ContractReader.Has(root, "source"))
            reader.Error("top_level_source_forbidden", "$.source", "Em v2 o campo source do topo é proibido; declare as fontes em sources.");
        if (reader.RequiredObject(root, "sources", "$.sources") is not { } map) return sources;
        foreach (var property in map.EnumerateObject())
        {
            var path = $"$.sources.{property.Name}";
            if (!VerticalAdNames.IsIdentifier(property.Name))
            {
                reader.Error("invalid_source_id", path, "O id da fonte deve seguir ^[A-Za-z0-9_-]{1,32}$.");
                continue;
            }
            if (property.Value.ValueKind != JsonValueKind.Object)
            {
                reader.Error("invalid_type", path, "Cada fonte deve ser um objeto com file.");
                continue;
            }
            // kind (2026-12-10): camera (default), screen or site; null and unknown values are errors, like tonemap.
            string? kind = null;
            if (property.Value.TryGetProperty("kind", out var kindValue))
            {
                kind = reader.ReadString(kindValue, path + ".kind", 40, allowNull: false);
                if (kind is not null && !SourceKinds.Contains(kind))
                {
                    reader.Error("invalid_value", path + ".kind", $"Use um destes valores: {string.Join(", ", SourceKinds)}.");
                    kind = null;
                }
            }
            if (kind == "scene3d")
            {
                if (ReadScene3dSource(reader, property.Value, path) is { } scene)
                    sources.Add(new(property.Name, scene.Document, "off", "scene3d", null, scene));
                continue;
            }
            if (kind == "site")
            {
                if (ReadSiteSource(reader, property.Value, path) is { } site)
                    sources.Add(new(property.Name, site.Url, "off", "site", site));
                continue;
            }
            // adlib._load_sources: only file, tonemap and kind; a typo would otherwise be ignored by the render.
            RejectUnknownProperties(reader, property.Value, path, SourceKeys);
            var file = reader.RequiredString(property.Value, "file", path + ".file", 1000);
            // Absent tonemap inherits the top-level one; an explicit null is not "absent" for the Skill (it is
            // rejected as not one of auto/on/off), so it is an error here too.
            string? tonemap = null;
            if (property.Value.TryGetProperty("tonemap", out var tonemapValue))
            {
                tonemap = reader.ReadString(tonemapValue, path + ".tonemap", 40, allowNull: false);
                if (tonemap is not null && !Tonemaps.Contains(tonemap))
                {
                    reader.Error("invalid_value", path + ".tonemap", $"Use um destes valores: {string.Join(", ", Tonemaps)}.");
                    tonemap = null;
                }
            }
            if (file is not null) sources.Add(new(property.Name, file, tonemap, kind));
        }
        if (sources.Count == 0 && reader.Errors.All(error => !error.Path.StartsWith("$.sources", StringComparison.Ordinal)))
            reader.Error("missing_sources", "$.sources", "Declare ao menos uma fonte.");
        return sources;
    }

    private static List<VerticalAdTake> ReadTakes(ContractReader reader, JsonElement root, int version, VerticalAdFrame globalFrame,
        IReadOnlySet<string> sourceIds, IReadOnlySet<string>? siteIds = null, IReadOnlySet<string>? scene3dIds = null)
    {
        siteIds ??= new HashSet<string>();
        scene3dIds ??= new HashSet<string>();
        var takes = new List<VerticalAdTake>();
        if (reader.RequiredArray(root, "takes", "$.takes") is not { } items) return takes;
        if (items.GetArrayLength() == 0)
        {
            reader.Error("missing_takes", "$.takes", "Declare ao menos um trecho.");
            return takes;
        }
        var ids = new HashSet<string>(StringComparer.Ordinal);
        var index = 0;
        var fps = RootFps(root);
        foreach (var item in items.EnumerateArray())
        {
            var path = $"$.takes[{index++}]";
            if (item.ValueKind != JsonValueKind.Object)
            {
                reader.Error("invalid_type", path, "Cada trecho deve ser um objeto.");
                continue;
            }
            var id = reader.RequiredString(item, "id", path + ".id", 32);
            if (id is not null && !VerticalAdNames.IsIdentifier(id))
            {
                reader.Error("invalid_take_id", path + ".id", "O id do trecho deve seguir ^[A-Za-z0-9_-]{1,32}$.");
                id = null;
            }
            if (id is not null && !ids.Add(id))
                reader.Error("duplicate_take_id", path + ".id", $"O id de trecho \"{id}\" se repete.");
            var start = reader.RequiredNumber(item, "start", path + ".start", 0, 86_400);
            var end = reader.RequiredNumber(item, "end", path + ".end", 0, 86_400);
            if (start is not null && end is not null && end <= start)
                reader.Error("end_before_start", path + ".end", "end deve ser maior que start.");
            var zoom = reader.OptionalNumber(item, "zoom", path + ".zoom", 0, 4, exclusiveMinimum: true) ?? 1.0;
            // adlib: a blank text is a take without words, and that is how takes without speech are often written.
            var text = item.TryGetProperty("text", out var said) && said.ValueKind == JsonValueKind.String && string.IsNullOrWhiteSpace(said.GetString())
                ? null : reader.OptionalString(item, "text", path + ".text", 2000);
            var keywords = new List<string>();
            if (reader.OptionalArray(item, "keywords", path + ".keywords") is { } words)
            {
                var keywordIndex = 0;
                foreach (var word in words.EnumerateArray())
                {
                    var value = reader.ReadString(word, $"{path}.keywords[{keywordIndex++}]", 100, allowNull: false);
                    if (value is not null) keywords.Add(value);
                }
            }

            // adlib: B-roll takes have no speech, so a caption text or keywords would never be shown
            var audio = reader.OptionalString(item, "audio", path + ".audio", 16) ?? "voice";
            if (!VerticalAdEditContract.TakeAudio.Contains(audio))
                reader.Error("invalid_value", path + ".audio", $"Use um destes valores: {string.Join(", ", VerticalAdEditContract.TakeAudio)}.");
            else if (audio != "voice" && (!string.IsNullOrWhiteSpace(text) || keywords.Count > 0))
                reader.Error("broll_take_has_text", path + ".text", "Trecho sem fala (audio ambient ou mute) não tem text nem keywords.");

            // capstyle: v1 and v2; a take without speech has no caption to place
            VerticalAdCaptionStyle? caption = null;
            if (item.TryGetProperty("caption", out var captionElement))
            {
                if (audio != "voice")
                    reader.Error("broll_take_has_caption", path + ".caption", "Trecho sem fala (audio ambient ou mute) não tem legenda para posicionar.");
                else caption = ReadCaptionStyle(reader, captionElement, path + ".caption", perTake: true);
            }

            // takes[].redact: v1 and v2 (both plates are built by build_plates)
            IReadOnlyList<VerticalAdRedaction>? redact = null;
            if (item.TryGetProperty("redact", out var redactElement))
                redact = ReadRedact(reader, redactElement, path + ".redact", TakeDuration(start, end, fps));

            string source = VerticalAdEditContract.MainSourceId;
            VerticalAdFrameOverride? overrides = null;
            VerticalAdPicture? picture = null;
            IReadOnlyList<VerticalAdLayer>? layers = null;
            GradeDocument? grade = null;
            if (version == 1)
            {
                if (ContractReader.Has(item, "grade"))
                    reader.Error("take_grade_requires_v2", path + ".grade", "takes[].grade só existe na versão 2.");
                if (ContractReader.Has(item, "layers"))
                    reader.Error("take_layers_requires_v2", path + ".layers", "takes[].layers só existe na versão 2.");
                // build.py v1 ignores these fields; accepting them would let a v1 file look multi-source while
                // rendering everything from the single source with the global frame.
                if (ContractReader.Has(item, "source"))
                    reader.Error("take_source_requires_v2", path + ".source", "takes[].source só existe na versão 2.");
                if (ContractReader.Has(item, "frame"))
                    reader.Error("take_frame_requires_v2", path + ".frame", "takes[].frame só existe na versão 2.");
                if (ContractReader.Has(item, "picture"))
                    reader.Error("take_picture_requires_v2", path + ".picture", "takes[].picture só existe na versão 2.");
            }
            else
            {
                var declared = reader.RequiredString(item, "source", path + ".source", 32);
                if (declared is not null && !sourceIds.Contains(declared))
                    reader.Error("unknown_source", path + ".source", $"A fonte \"{declared}\" não existe em sources.");
                else if (declared is not null && siteIds.Contains(declared))
                    reader.Error("site_take_source", path + ".source",
                        $"A fonte \"{declared}\" é um site (sem som nem fala); mostre o site com takes[].picture e mantenha o trecho na fonte de quem fala.");
                else if (declared is not null && scene3dIds.Contains(declared))
                    reader.Error("scene3d_take_source", path + ".source",
                        $"A fonte \"{declared}\" é uma sala do Cenário 3D (sem som nem fala); mostre a sala com takes[].picture e mantenha o trecho na fonte de quem fala.");
                source = declared ?? source;
                if (item.TryGetProperty("frame", out var frameElement))
                {
                    // adlib: `"frame" in t` → validate_frame, so an explicit null is an error, not "no override".
                    if (frameElement.ValueKind == JsonValueKind.Object) overrides = ReadFrame(reader, frameElement, path + ".frame", strict: true);
                    else reader.Error("invalid_type", path + ".frame", "frame deve ser um objeto {scale, cropX, cropY, face}.");
                }
                if (item.TryGetProperty("picture", out var pictureElement))
                {
                    picture = ReadPicture(reader, pictureElement, path + ".picture", sourceIds);
                    if (picture is not null && TakeDuration(start, end, fps) is { } duration)
                        CheckSpeedCoversTake(reader, picture, duration, fps, path + ".picture");
                }
                if (item.TryGetProperty("grade", out var gradeElement))
                    grade = ReadTakeGrade(reader, gradeElement, path + ".grade");
                if (item.TryGetProperty("layers", out var layersElement))
                {
                    // adlib: a ramp picture is assembled from picked frames (ramp_plate), where no layer is composed
                    if (picture?.SpeedFrom is not null)
                        reader.Error("layers_with_ramp", path + ".layers", "layers com picture.speed (rampa) ainda não são suportadas.");
                    else layers = ReadLayers(reader, layersElement, path + ".layers", sourceIds, declared, start);
                }
            }
            if (id is not null && start is not null && end is not null)
                takes.Add(new(id, source, start.Value, end.Value, zoom, text, keywords, overrides, globalFrame.Apply(overrides), audio, picture, caption, redact, layers, grade));
        }
        return takes;
    }

    /// <summary>
    /// Top-level <c>frame</c> is optional in v1 and v2: absent fields (or the whole object) take
    /// <see cref="VerticalAdFrame.BuildDefaults"/>, exactly like <c>adlib.load_edit</c>
    /// (<c>{**FRAME_DEFAULTS, **global_frame, ...}</c>). v1 keeps its historical reading (<c>d.get("frame") or {}</c>:
    /// null means absent, unknown keys are ignored); v2 is validated like <c>adlib.validate_frame</c>.
    /// </summary>
    /// <summary>adlib.validate_picture: {source: declared id, start: seconds &gt;= 0}, no other field.</summary>
    private static VerticalAdPicture? ReadPicture(ContractReader reader, JsonElement element, string path, IReadOnlySet<string> sourceIds)
    {
        if (element.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", path, "picture deve ser um objeto {source, start}.");
            return null;
        }
        foreach (var property in element.EnumerateObject())
            if (property.Name is not ("source" or "start" or "freeze" or "end" or "speed"))
                reader.Error("unknown_field", path + "." + property.Name, "picture aceita apenas source, start, freeze, end e speed.");
        var freeze = false;
        if (element.TryGetProperty("freeze", out var freezeElement))
        {
            if (freezeElement.ValueKind is JsonValueKind.True or JsonValueKind.False) freeze = freezeElement.GetBoolean();
            else reader.Error("invalid_type", path + ".freeze", "freeze deve ser true ou false.");
        }
        var source = reader.RequiredString(element, "source", path + ".source", 32);
        if (source is not null && !sourceIds.Contains(source))
        {
            reader.Error("unknown_source", path + ".source", $"A fonte \"{source}\" não existe em sources.");
            source = null;
        }
        var start = reader.RequiredNumber(element, "start", path + ".start", 0, 86_400);
        // adlib.validate_picture: speed {from, to = 1} and end go together, not with freeze. from < to is
        // the slow motion easing in, from > to the fast run slowing down to `to` on the cut (Cygana
        // 08/12); from == to is not a ramp, a constant speed is the number form (Shiva 09/12).
        double? end = null, speedFrom = null, speedTo = null;
        var hasSpeed = ContractReader.Has(element, "speed");
        if (hasSpeed != ContractReader.Has(element, "end"))
            reader.Error("picture_ramp_incomplete", path, "picture.speed e picture.end andam juntos.");
        if (hasSpeed)
        {
            if (freeze) reader.Error("picture_freeze_and_speed", path, "picture.freeze e picture.speed são exclusivos.");
            end = reader.OptionalNumber(element, "end", path + ".end", 0, 86_400);
            if (end is not null && start is not null && end <= start)
                reader.Error("end_before_start", path + ".end", "picture.end deve ser maior que picture.start.");
            if (element.TryGetProperty("speed", out var speed) && speed.ValueKind == JsonValueKind.Number)
            {
                // adlib.validate_constant_speed: "speed": 8 is a constant speed, read as from == to. Below 1x it
                // is interpolated and stays within RampMaxSpeed, which (0, RampMaxNativeSpeed] already implies.
                speedFrom = speedTo = reader.ReadNumber(speed, path + ".speed", 0, RampMaxNativeSpeed, exclusiveMinimum: true, allowNull: false);
            }
            else if (speed.ValueKind == JsonValueKind.Object)
            {
                foreach (var property in speed.EnumerateObject())
                    if (property.Name is not ("from" or "to"))
                        reader.Error("unknown_field", path + ".speed." + property.Name, "speed aceita apenas from e to.");
                speedFrom = reader.RequiredNumber(speed, "from", path + ".speed.from", 0, RampMaxNativeSpeed, exclusiveMinimum: true);
                speedTo = reader.OptionalNumber(speed, "to", path + ".speed.to", 0, RampMaxNativeSpeed, exclusiveMinimum: true) ?? 1.0;
                if (speedFrom is not null && speedFrom == speedTo)
                    reader.Error("invalid_value", path + ".speed", "A rampa muda de velocidade: from deve ser diferente de to (velocidade constante é um número, \"speed\": 8).");
                // adlib.validate_picture: a ramp that never goes below 1x picks native frames and may reach
                // RampMaxNativeSpeed; a ramp with a slow part is interpolated and keeps the RampMaxSpeed ceiling.
                if (speedFrom is not null && Math.Min(speedFrom.Value, speedTo.Value) < 1)
                {
                    if (speedFrom > RampMaxSpeed)
                        reader.Error("out_of_range", path + ".speed.from", $"Rampa que passa abaixo de 1x vai até {RampMaxSpeed}x.");
                    if (speedTo > RampMaxSpeed)
                        reader.Error("out_of_range", path + ".speed.to", $"Rampa que passa abaixo de 1x vai até {RampMaxSpeed}x.");
                }
            }
            else reader.Error("invalid_type", path + ".speed", "speed deve ser um número (velocidade constante) ou um objeto {from, to}.");
        }
        return source is not null && start is not null ? new(source, start.Value, freeze, end, speedFrom, speedTo) : null;
    }

    /// <summary>
    /// adlib.check_ramp: the stretch of source (<c>end - start</c>) has to fit the take at the speeds asked. The numbers and the order of the
    /// operations are the ones of the program, so a value on the edge gets one answer on both sides.
    /// </summary>
    private static void CheckSpeedCoversTake(ContractReader reader, VerticalAdPicture picture, double duration, int fps, string path)
    {
        if (picture is not { End: { } end, SpeedFrom: { } from, SpeedTo: { } to }) return;
        var span = end - picture.Start;
        var average = span / duration;
        var (least, most) = from == to ? (from * duration, from * duration) : from < to
            ? (from * duration, (from + to) / 2 * duration)              // ease-in: from `from`, always arriving at `to`
            : ((from + to) / 2 * duration, from * duration);             // fast, slowing down to `to` on the cut
        var covers = duration > 0 && (from == to ? Math.Abs(span - from * duration) <= from / fps + 1e-9
            : from < to ? from < average && average <= (from + to) / 2
            : (from + to) / 2 - 1e-9 <= average && average < from);
        if (covers) return;
        var said = System.Globalization.CultureInfo.GetCultureInfo("pt-BR");
        var takes = from == to ? least.ToString("0.###", said) : $"de {least.ToString("0.##", said)} a {most.ToString("0.##", said)}";
        reader.Error("picture_speed_does_not_cover", path + ".speed", $"Nesta velocidade o trecho de {duration.ToString("0.###", said)} s mostra {takes} s "
            + $"da fonte, e picture.start até picture.end tem {span.ToString("0.###", said)} s. Mude picture.end ou a velocidade.");
    }

    /// <summary>The edit's fps when valid, else the default 30 (an invalid fps is reported by <c>Read</c>).</summary>
    private static int RootFps(JsonElement root) =>
        root.TryGetProperty("fps", out var value) && value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out var fps)
            && Math.Floor(fps) == fps && fps is >= 1 and <= 120 ? (int)fps : 30;

    /// <summary>Frame-exact take length (adlib: frames = round((end - start) * fps), banker's rounding), or null.</summary>
    private static double? TakeDuration(double? start, double? end, int fps) => start is not null && end is not null && end > start
        ? Math.Round((end.Value - start.Value) * fps, MidpointRounding.ToEven) / fps
        : null;

    /// <summary>
    /// adlib.validate_redact: 1 to <see cref="RedactMaxRegions"/> regions <c>{mode, color?, keys}</c>; keys
    /// <c>{at, box}</c> with <c>at</c> &gt;= 0, strictly increasing and within the take, and boxes inside the
    /// 1080x1920 output frame. Out-of-frame boxes are errors, never clamped: a clamped box would leave on screen part
    /// of what had to be hidden.
    /// </summary>
    private static IReadOnlyList<VerticalAdRedaction>? ReadRedact(ContractReader reader, JsonElement element, string path, double? duration)
    {
        if (element.ValueKind != JsonValueKind.Array || element.GetArrayLength() is 0 or > RedactMaxRegions)
        {
            reader.Error("invalid_redact", path,
                $"redact deve ser uma lista de 1 a {RedactMaxRegions} regiões {{\"mode\": \"blur\" | \"fill\", \"keys\": [{{\"at\": s, \"box\": [x, y, w, h]}}]}}.");
            return null;
        }
        var regions = new List<VerticalAdRedaction>();
        var regionIndex = 0;
        foreach (var region in element.EnumerateArray())
        {
            var regionPath = $"{path}[{regionIndex++}]";
            if (region.ValueKind != JsonValueKind.Object)
            {
                reader.Error("invalid_type", regionPath, "Cada região deve ser um objeto {mode, keys}.");
                continue;
            }
            RejectUnknownProperties(reader, region, regionPath, ["mode", "color", "keys"]);
            var mode = reader.RequiredString(region, "mode", regionPath + ".mode", 16);
            if (mode is not null && !VerticalAdEditContract.RedactModes.Contains(mode))
            {
                reader.Error("invalid_redact_mode", regionPath + ".mode", $"Modo desconhecido; use {string.Join(" ou ", VerticalAdEditContract.RedactModes)}.");
                mode = null;
            }
            string? color = null;
            if (region.TryGetProperty("color", out var colorElement))
            {
                if (mode is not null && mode != "fill")
                    reader.Error("redact_color_requires_fill", regionPath + ".color", "color só vale com mode \"fill\" (o desfoque não tem cor).");
                else if (colorElement.ValueKind == JsonValueKind.String && ColorValueRegex.IsMatch(colorElement.GetString()!))
                    color = colorElement.GetString();
                else reader.Error("invalid_color", regionPath + ".color", "A cor deve ser \"#RRGGBB\".");
            }
            var keys = new List<VerticalAdRedactionKey>();
            if (reader.RequiredArray(region, "keys", regionPath + ".keys") is { } keyItems)
            {
                if (keyItems.GetArrayLength() is 0 or > RedactMaxKeys)
                    reader.Error("invalid_redact_keys", regionPath + ".keys", $"keys deve ter de 1 a {RedactMaxKeys} chaves {{\"at\": s, \"box\": [x, y, w, h]}}.");
                double? previous = null;
                var keyIndex = 0;
                foreach (var key in keyItems.EnumerateArray())
                {
                    var keyPath = $"{regionPath}.keys[{keyIndex++}]";
                    if (key.ValueKind != JsonValueKind.Object)
                    {
                        reader.Error("invalid_type", keyPath, "Cada chave deve ser um objeto {at, box}.");
                        continue;
                    }
                    RejectUnknownProperties(reader, key, keyPath, ["at", "box"]);
                    var at = reader.RequiredNumber(key, "at", keyPath + ".at", 0, 86_400);
                    if (at is not null && previous is not null && at <= previous)
                        reader.Error("redact_keys_out_of_order", keyPath + ".at",
                            "As chaves vão em ordem de tempo, sem repetir: at deve ser maior que o da chave anterior.");
                    if (at is not null && duration is not null && at > duration + 1e-6)
                        reader.Error("redact_after_take_end", keyPath + ".at",
                            $"at passa da duração do trecho ({duration.Value.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture)} s); conta em segundos da saída a partir do início do trecho.");
                    previous = at ?? previous;
                    var box = ReadRedactBox(reader, key, keyPath + ".box");
                    if (at is not null && box is { } b) keys.Add(new(at.Value, b.X, b.Y, b.W, b.H));
                }
            }
            if (mode is not null) regions.Add(new(mode, color, keys));
        }
        return regions;
    }

    /// <summary>
    /// adlib.validate_layers: 1 to <see cref="LayerMax"/> layers <c>{source, start?, matte?, warmup?, scale?, x?, y?,
    /// feather?, alpha?}</c>. Invalid values are errors, never repaired; whether the layer intersects the frame depends on
    /// the source size and is checked by build.py.
    /// </summary>
    private static IReadOnlyList<VerticalAdLayer>? ReadLayers(ContractReader reader, JsonElement element, string path,
        IReadOnlySet<string> sourceIds, string? takeSource, double? takeStart)
    {
        if (element.ValueKind != JsonValueKind.Array || element.GetArrayLength() is 0 or > LayerMax)
        {
            reader.Error("invalid_layers", path, $"layers deve ser uma lista de 1 a {LayerMax} camadas {{source, matte?, scale?, x?, y?, feather?, alpha?}}.");
            return null;
        }
        var layers = new List<VerticalAdLayer>();
        var index = 0;
        foreach (var layer in element.EnumerateArray())
        {
            var layerPath = $"{path}[{index++}]";
            if (layer.ValueKind != JsonValueKind.Object)
            {
                reader.Error("invalid_type", layerPath, "Cada camada deve ser um objeto {source, matte?, scale?, x?, y?, ...}.");
                continue;
            }
            RejectUnknownProperties(reader, layer, layerPath, LayerKeys);
            var source = reader.RequiredString(layer, "source", layerPath + ".source", 32);
            if (source is not null && !sourceIds.Contains(source))
            {
                reader.Error("unknown_source", layerPath + ".source", $"A fonte \"{source}\" não existe em sources.");
                source = null;
            }
            double? start = null;
            if (ContractReader.Has(layer, "start"))
                start = reader.OptionalNumber(layer, "start", layerPath + ".start", 0, 86_400) ?? NullNumber(reader, layerPath + ".start");
            else if (source is not null && source == takeSource)
                start = takeStart;   // the take's own file: in sync with its audio
            else if (source is not null)
                reader.Error("layer_start_required", layerPath + ".start",
                    "start é obrigatório quando a camada vem de outra fonte que a do trecho (use sync.py para achar o deslocamento).");
            string? matte = null;
            if (layer.TryGetProperty("matte", out var matteElement))
                matte = reader.ReadString(matteElement, layerPath + ".matte", 1024, allowNull: false);
            double? warmup = null;
            if (ContractReader.Has(layer, "warmup"))
            {
                if (matte != "auto")
                    reader.Error("layer_warmup_requires_auto", layerPath + ".warmup", "warmup só vale com \"matte\": \"auto\".");
                else warmup = reader.OptionalNumber(layer, "warmup", layerPath + ".warmup", 0, LayerMaxWarmup) ?? NullNumber(reader, layerPath + ".warmup");
            }
            else if (matte == "auto") warmup = 1.0;
            var scale = 1.0;
            if (ContractReader.Has(layer, "scale"))
                scale = reader.OptionalNumber(layer, "scale", layerPath + ".scale", 0, LayerMaxScale, exclusiveMinimum: true)
                    ?? NullNumber(reader, layerPath + ".scale") ?? 1.0;
            // adlib: -size * LAYER_MAX_SCALE < x < size (a layer starting past the frame is never seen)
            var x = ContractReader.Has(layer, "x") ? reader.OptionalInteger(layer, "x", layerPath + ".x", -4319, 1079) ?? NullInteger(reader, layerPath + ".x") : 0;
            var y = ContractReader.Has(layer, "y") ? reader.OptionalInteger(layer, "y", layerPath + ".y", -7679, 1919) ?? NullInteger(reader, layerPath + ".y") : 0;
            var feather = 0;
            VerticalAdLayerFeather? edges = null;
            if (layer.TryGetProperty("feather", out var featherElement))
            {
                if (featherElement.ValueKind == JsonValueKind.Number)
                    feather = reader.ReadInteger(featherElement, layerPath + ".feather", 0, 1920, allowNull: false) ?? 0;
                else if (featherElement.ValueKind == JsonValueKind.Object && featherElement.EnumerateObject().Any())
                {
                    RejectUnknownProperties(reader, featherElement, layerPath + ".feather", LayerFeatherEdges);
                    int Edge(string name) => reader.OptionalInteger(featherElement, name, $"{layerPath}.feather.{name}", 0, 1920) ?? 0;
                    edges = new(Edge("left"), Edge("right"), Edge("top"), Edge("bottom"));
                }
                else reader.Error("invalid_layer_feather", layerPath + ".feather",
                    "feather deve ser um número inteiro de px (bordas dentro do quadro) ou {left, right, top, bottom}.");
            }
            int? alphaLo = null, alphaHi = null;
            if (layer.TryGetProperty("alpha", out var alphaElement))
            {
                var values = alphaElement.ValueKind == JsonValueKind.Array && alphaElement.GetArrayLength() == 2
                    ? alphaElement.EnumerateArray().Select(v => v.ValueKind == JsonValueKind.Number && v.TryGetDouble(out var d) && Math.Floor(d) == d ? d : (double?)null).ToArray()
                    : null;
                if (matte is null)
                    reader.Error("layer_alpha_requires_matte", layerPath + ".alpha", "alpha ajusta os níveis da máscara e só vale com matte.");
                else if (values is null || values.Any(v => v is null) || !(0 <= values[0] && values[0] < values[1] && values[1] <= 255))
                    reader.Error("invalid_layer_alpha", layerPath + ".alpha", "alpha deve ser [lo, hi] inteiros com 0 <= lo < hi <= 255.");
                else (alphaLo, alphaHi) = ((int)values[0]!.Value, (int)values[1]!.Value);
            }
            if (source is not null && start is not null && x is not null && y is not null)
                layers.Add(new(source, start.Value, matte, warmup, scale, x.Value, y.Value, feather, edges, alphaLo, alphaHi));
        }
        return layers;
    }

    // OptionalNumber/OptionalInteger accept null; in a layer an explicit null is an error (adlib: not a number)
    private static double? NullNumber(ContractReader reader, string path)
    {
        if (!reader.Errors.Any(e => e.Path == path)) reader.Error("invalid_type", path, "Deve ser número.");
        return null;
    }

    private static int? NullInteger(ContractReader reader, string path)
    {
        if (!reader.Errors.Any(e => e.Path == path)) reader.Error("invalid_type", path, "Deve ser um número inteiro.");
        return null;
    }

    private static (double X, double Y, double W, double H)? ReadRedactBox(ContractReader reader, JsonElement key, string path)
    {
        if (!key.TryGetProperty("box", out var box))
        {
            reader.Error("missing_property", path, "Campo obrigatório ausente.");
            return null;
        }
        var values = box.ValueKind == JsonValueKind.Array && box.GetArrayLength() == 4
            ? box.EnumerateArray().Select(v => v.ValueKind == JsonValueKind.Number && v.TryGetDouble(out var d) && double.IsFinite(d) ? d : (double?)null).ToArray()
            : null;
        if (values is null || values.Any(v => v is null))
        {
            reader.Error("invalid_redact_box", path, "box deve ser [x, y, w, h] em pixels do quadro de saída 1080x1920.");
            return null;
        }
        double x = values[0]!.Value, y = values[1]!.Value, w = values[2]!.Value, h = values[3]!.Value;
        if (w <= 0 || h <= 0)
        {
            reader.Error("invalid_redact_box", path, "Largura e altura da caixa devem ser > 0.");
            return null;
        }
        if (x < 0 || y < 0 || x + w > 1080 || y + h > 1920)
        {
            reader.Error("redact_box_outside_frame", path,
                "A caixa sai do quadro 1080x1920; as caixas são em pixels da saída, depois do corte e da escala.");
            return null;
        }
        return (x, y, w, h);
    }

    private static VerticalAdFrame ReadGlobalFrame(ContractReader reader, JsonElement root, int version, VerticalAdFrame defaults)
    {
        if (!root.TryGetProperty("frame", out var value)) return defaults;
        if (value.ValueKind == JsonValueKind.Object)
            return defaults.Apply(ReadFrame(reader, value, "$.frame", strict: version >= 2));
        if (value.ValueKind == JsonValueKind.Null && version == 1) return defaults;
        reader.Error("invalid_type", "$.frame", "frame deve ser um objeto {scale, cropX, cropY, face}.");
        return defaults;
    }

    /// <summary>
    /// Reads a frame object. <paramref name="strict"/> (v2) mirrors <c>adlib.validate_frame</c>: an unknown key such
    /// as <c>cropx</c> would otherwise be ignored and the take rendered with the inherited crop, and a null field is
    /// not a number, so both are errors instead of silent fallbacks.
    /// </summary>
    private static VerticalAdFrameOverride ReadFrame(ContractReader reader, JsonElement frame, string path, bool strict)
    {
        if (strict) RejectUnknownProperties(reader, frame, path, FrameKeys);
        var scale = frame.TryGetProperty("scale", out var scaleValue)
            ? reader.ReadNumber(scaleValue, path + ".scale", 0, 10, exclusiveMinimum: true, allowNull: !strict) : null;
        var cropX = frame.TryGetProperty("cropX", out var cropXValue)
            ? reader.ReadInteger(cropXValue, path + ".cropX", 0, 20_000, allowNull: !strict) : null;
        var cropY = frame.TryGetProperty("cropY", out var cropYValue)
            ? reader.ReadInteger(cropYValue, path + ".cropY", 0, 20_000, allowNull: !strict) : null;
        double? faceX = null, faceY = null;
        if (frame.TryGetProperty("face", out var face) && (strict || face.ValueKind != JsonValueKind.Null))
        {
            if (face.ValueKind != JsonValueKind.Array || face.GetArrayLength() != 2)
                reader.Error("invalid_face", path + ".face", "face deve ser [x, y] no quadro de saída.");
            else
            {
                faceX = reader.ReadNumber(face[0], path + ".face[0]", 0, 4000, false, allowNull: false);
                faceY = reader.ReadNumber(face[1], path + ".face[1]", 0, 4000, false, allowNull: false);
            }
        }
        return new(scale, cropX, cropY, faceX, faceY);
    }

    // adlib.SFX_FILE_EXT, SFX_FILE_KEYS, SFX_FILE_RANGES and SFX_LIBRARY_ID.
    private static readonly string[] SfxFileExtensions = [".wav", ".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac"];
    private static readonly string[] SfxFileKeys = ["type", "at", "until", "file", "library", "owner", "license", "gain", "pan", "start", "dur"];
    private static readonly (string Key, double Min, double Max)[] SfxFileRanges =
        [("gain", 0, 1), ("pan", -1, 1), ("start", 0, 600), ("dur", 0.001, 600)];
    private static readonly Regex SfxLibraryId = new(@"^[a-z0-9-]+/(sound|track)/[A-Za-z0-9][A-Za-z0-9._:@-]*\z", RegexOptions.CultureInvariant);

    /// <summary>
    /// An effect that is a recording (<c>"type": "file"</c>, <c>adlib.validate_sfx_file</c>): a path inside the folder of
    /// edit.json with <c>owner</c> and <c>license</c>, or the id of a library sound, whose card already says both.
    /// </summary>
    private static void ReadSfxFile(ContractReader reader, JsonElement effect, string path)
    {
        foreach (var property in effect.EnumerateObject().Where(property => !SfxFileKeys.Contains(property.Name)))
            reader.Error("unknown_field", $"{path}.{property.Name}", $"O efeito de arquivo aceita {string.Join(", ", SfxFileKeys)}.");
        if (ContractReader.Has(effect, "file") == ContractReader.Has(effect, "library"))
            reader.Error("invalid_value", path, "O efeito de arquivo precisa de file (dentro da pasta do edit.json) ou de library (um id), um dos dois.");
        else if (ContractReader.Has(effect, "library"))
        {
            if (reader.RequiredString(effect, "library", path + ".library", 300) is { } id && !SfxLibraryId.IsMatch(id))
                reader.Error("invalid_value", path + ".library", "library deve ser o id de um som da biblioteca, como pixelstudio/sound/trovao.");
            foreach (var key in new[] { "owner", "license" })
                if (ContractReader.Has(effect, key))
                    reader.Error("invalid_value", $"{path}.{key}", "Dono e licença de um som da biblioteca vêm dela.");
        }
        else
        {
            if (reader.RequiredString(effect, "file", path + ".file", 1000) is { } file)
            {
                var parts = file.Split('/', '\\');
                if (parts[0].Length == 0 || file.Contains(':') || parts.Contains(".."))
                    reader.Error("invalid_path", path + ".file", "file deve ficar dentro da pasta do edit.json, sem unidade de disco nem \"..\".");
                else if (!SfxFileExtensions.Any(extension => file.EndsWith(extension, StringComparison.OrdinalIgnoreCase)))
                    reader.Error("invalid_value", path + ".file", $"file deve terminar em {string.Join(", ", SfxFileExtensions)}.");
            }
            reader.RequiredString(effect, "owner", path + ".owner", 1000);
            reader.RequiredString(effect, "license", path + ".license", 1000);
        }
        foreach (var (key, min, max) in SfxFileRanges)
            if (effect.TryGetProperty(key, out var value))
                reader.ReadNumber(value, $"{path}.{key}", min, max, exclusiveMinimum: false, allowNull: false);
    }

    private static VerticalAdMusic? ReadMusic(ContractReader reader, JsonElement root, IReadOnlyDictionary<string, VerticalAdTake> takes)
    {
        // Optional: without music the build mixes voice and effects only and the track is added later.
        if (reader.OptionalObject(root, "music", "$.music") is not { } music) return null;
        var file = reader.RequiredString(music, "file", "$.music.file", 1000);
        var license = reader.RequiredString(music, "license", "$.music.license", 1000);
        var bpm = reader.OptionalNumber(music, "bpm", "$.music.bpm", 0, 400, exclusiveMinimum: true);
        var dropAt = reader.OptionalNumber(music, "dropAt", "$.music.dropAt", 0, 86_400);
        var dropOn = ReadAnchor(reader, music, "dropOn", "$.music.dropOn", takes, required: false);
        var outroAt = reader.OptionalNumber(music, "outroAt", "$.music.outroAt", 0, 86_400);
        if (music.TryGetProperty("ending", out var endingText) && endingText.ValueKind == JsonValueKind.String)
        {
            if (endingText.GetString() != "outro")
                reader.Error("invalid_value", "$.music.ending", "ending deve ser um objeto {start, at, ...} ou \"outro\".");
            return file is null || license is null ? null : new(file, license, bpm, dropAt, dropOn, true, "outro", outroAt);
        }
        var ending = reader.OptionalObject(music, "ending", "$.music.ending");
        if (ending is { } endingValue)
        {
            reader.OptionalNumber(endingValue, "start", "$.music.ending.start", 0, 86_400);
            ReadAnchor(reader, endingValue, "at", "$.music.ending.at", takes, required: false);
            reader.OptionalNumber(endingValue, "gainDb", "$.music.ending.gainDb", -60, 24);
            reader.OptionalNumber(endingValue, "fadeOutAfter", "$.music.ending.fadeOutAfter", 0, 600);
            reader.OptionalNumber(endingValue, "fadeDur", "$.music.ending.fadeDur", 0, 60);
        }
        return file is null || license is null ? null
            : new(file, license, bpm, dropAt, dropOn, ending is not null, ending is not null ? "splice" : null, outroAt);
    }

    private static IReadOnlyDictionary<string, string> ReadColors(ContractReader reader, JsonElement root)
    {
        var colors = new SortedDictionary<string, string>(StringComparer.Ordinal);
        if (reader.OptionalObject(root, "colors", "$.colors") is not { } map) return colors;
        foreach (var property in map.EnumerateObject())
        {
            var path = $"$.colors.{property.Name}";
            // adlib.COLOR_KEY: brand.css writes --<key> and --<key>Rgb next to --font. A key the kit lacks is a colour of this video.
            if (!ColorKeyRegex.IsMatch(property.Name) || property.Name == "font" || property.Name.EndsWith("Rgb", StringComparison.Ordinal))
            {
                reader.Error("invalid_color_key", path, "A chave de cor deve ter só letras, números, _ e -, começar por letra e não ser \"font\" nem terminar em Rgb.");
                continue;
            }
            var value = reader.ReadString(property.Value, path, 7, allowNull: false);
            if (value is null) continue;
            if (!ColorValueRegex.IsMatch(value))
                reader.Error("invalid_color", path, "A cor deve estar no formato #RRGGBB.");
            else colors[property.Name] = value;
        }
        return colors;
    }

    private static VerticalAdOverlay? ReadOverlay(ContractReader reader, JsonElement root)
    {
        if (reader.RequiredObject(root, "overlay", "$.overlay") is not { } overlay) return null;
        var timeline = reader.RequiredString(overlay, "timeline", "$.overlay.timeline", 1000);
        var html = reader.OptionalString(overlay, "html", "$.overlay.html", 1000);
        var css = reader.OptionalString(overlay, "css", "$.overlay.css", 1000);
        if (html is not null && !(html.EndsWith(".html", StringComparison.OrdinalIgnoreCase) || html.EndsWith(".htm", StringComparison.OrdinalIgnoreCase)))
            reader.Error("invalid_overlay_html", "$.overlay.html", "overlay.html deve apontar para um arquivo .html.");
        if (css is not null && !css.EndsWith(".css", StringComparison.OrdinalIgnoreCase))
            reader.Error("invalid_overlay_css", "$.overlay.css", "overlay.css deve apontar para um arquivo .css.");
        var data = ReadOverlayData(reader, overlay);
        string? browser = null;
        if (overlay.TryGetProperty("browser", out var mode))
        {
            browser = mode.ValueKind == JsonValueKind.String ? mode.GetString() : null;
            if (browser is not ("gpu" or "software"))
                reader.Error("invalid_overlay_browser", "$.overlay.browser", "overlay.browser deve ser \"gpu\" ou \"software\".");
        }
        string? color = null;
        if (overlay.TryGetProperty("color", out var matrix))
        {
            color = matrix.ValueKind == JsonValueKind.String ? matrix.GetString() : null;
            if (color is not "bt709")
                reader.Error("invalid_overlay_color", "$.overlay.color", "overlay.color, quando existe, deve ser \"bt709\".");
        }
        return timeline is null ? null : new(timeline, html, css, data, browser, color);
    }

    /// <summary><c>adlib.OVERLAY_DATA_MAX</c>.</summary>
    public const int OverlayDataMax = 64;

    // adlib.validate_overlay_data: {"<name>": "<file>.json"}, names like source ids, at least one and at most 64 entries.
    private static IReadOnlyDictionary<string, string>? ReadOverlayData(ContractReader reader, JsonElement overlay)
    {
        if (!overlay.TryGetProperty("data", out var value)) return null;
        const string path = "$.overlay.data";
        if (value.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_overlay_data", path, "overlay.data deve ser um objeto {\"<nome>\": \"<arquivo>.json\"}.");
            return null;
        }
        var data = new Dictionary<string, string>(StringComparer.Ordinal);
        var count = 0;
        foreach (var property in value.EnumerateObject())
        {
            count++;
            var itemPath = $"{path}.{property.Name}";
            if (!VerticalAdNames.IsIdentifier(property.Name))
            {
                reader.Error("invalid_overlay_data_name", itemPath, "O nome deve seguir ^[A-Za-z0-9_-]{1,32}$.");
                continue;
            }
            if (property.Value.ValueKind != JsonValueKind.String || property.Value.GetString() is not { } file
                || string.IsNullOrWhiteSpace(file) || file.Length > 1000 || !file.EndsWith(".json", StringComparison.OrdinalIgnoreCase))
            {
                reader.Error("invalid_overlay_data", itemPath, "Cada entrada de overlay.data aponta para um arquivo .json relativo ao edit.json.");
                continue;
            }
            data[property.Name] = file;
        }
        if (count == 0)
            reader.Error("invalid_overlay_data", path, "overlay.data precisa de ao menos uma entrada.");
        else if (count > OverlayDataMax)
            reader.Error("invalid_overlay_data", path, $"overlay.data aceita no máximo {OverlayDataMax} arquivos.");
        return data;
    }

    private static VerticalAdAnchor? ReadAnchor(ContractReader reader, JsonElement obj, string name, string path,
        IReadOnlyDictionary<string, VerticalAdTake> takes, bool required)
    {
        if (!obj.TryGetProperty(name, out var value) || value.ValueKind == JsonValueKind.Null)
        {
            if (required) reader.Error("missing_property", path, "Campo obrigatório ausente.");
            return null;
        }
        VerticalAdAnchor? anchor;
        if (value.ValueKind == JsonValueKind.Number)
        {
            var seconds = reader.ReadNumber(value, path, 0, 86_400, false, allowNull: false);
            return seconds is null ? null : VerticalAdAnchor.FromSeconds(seconds.Value);
        }
        if (value.ValueKind != JsonValueKind.String)
        {
            reader.Error("invalid_anchor", path, "A âncora deve ser um número de segundos ou um texto como R1:palavra.");
            return null;
        }
        if (!VerticalAdAnchor.TryParse(value.GetString(), out anchor, out var error))
        {
            reader.Error("invalid_anchor", path, error!);
            return null;
        }
        // Takes are validated before the anchors; a take that failed validation is reported once, at its own path.
        var problem = anchor!.ValidateAgainst(takes);
        if (problem is not null)
        {
            reader.Error("unresolvable_anchor", path, problem);
            return null;
        }
        return anchor;
    }

    /// <summary>
    /// capstyle.validate_style: <c>{y, size, outline, shadow, box}</c>, all optional, unknown keys and null rejected (a typo
    /// such as <c>Y</c> would otherwise leave the caption where it was).
    /// </summary>
    private static VerticalAdCaptionStyle? ReadCaptionStyle(ContractReader reader, JsonElement element, string path,
        bool perTake = false)
    {
        if (element.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", path, $"A legenda deve ser um objeto {{{string.Join(", ", CaptionStyleKeys)}}}.");
            return null;
        }
        RejectUnknownProperties(reader, element, path, perTake ? TakeCaptionKeys : CaptionStyleKeys);
        var hide = false;
        if (perTake && element.TryGetProperty("hide", out var hideValue))
        {
            if (hideValue.ValueKind is JsonValueKind.True or JsonValueKind.False) hide = hideValue.GetBoolean();
            else reader.Error("invalid_type", path + ".hide", "hide deve ser true ou false.");
            // capstyle.split_take_caption: a hidden caption has nothing to place or check
            var others = element.EnumerateObject().Select(property => property.Name).Where(name => name != "hide").ToList();
            if (hide && others.Count > 0)
                reader.Error("caption_hide_with_style", path + ".hide",
                    $"Com hide: true o trecho fica sem legenda; tire {string.Join(", ", others)}.");
        }
        var faceChecked = perTake && element.TryGetProperty("faceChecked", out var faceCheckedValue)
            ? ReadFaceCheck(reader, faceCheckedValue, path + ".faceChecked") : null;
        var y = element.TryGetProperty("y", out var yValue) ? reader.ReadNumber(yValue, path + ".y", 60, 1860, false, allowNull: false) : null;
        var size = element.TryGetProperty("size", out var sizeValue)
            ? reader.ReadNumber(sizeValue, path + ".size", 1, 1920, false, allowNull: false) : null;
        VerticalAdCaptionOutline? outline = null;
        if (element.TryGetProperty("outline", out var outlineValue))
        {
            if (outlineValue.ValueKind == JsonValueKind.String && outlineValue.GetString() == "none") outline = new(true, 0, null);
            else if (outlineValue.ValueKind != JsonValueKind.Object || !outlineValue.TryGetProperty("width", out var width))
                reader.Error("invalid_caption_outline", path + ".outline", "outline deve ser \"none\" ou {\"width\": px, \"color\": \"#RRGGBB[AA]\"}.");
            else
            {
                RejectUnknownProperties(reader, outlineValue, path + ".outline", ["width", "color"]);
                var w = reader.ReadNumber(width, path + ".outline.width", 0, CaptionPixels, exclusiveMinimum: true, allowNull: false);
                var color = ReadCaptionColor(reader, outlineValue, path + ".outline.color");
                if (w is not null) outline = new(false, w.Value, color);
            }
        }
        VerticalAdCaptionShadow? shadow = null;
        if (element.TryGetProperty("shadow", out var shadowValue))
        {
            if (shadowValue.ValueKind == JsonValueKind.String)
            {
                var preset = shadowValue.GetString();
                if (preset is not null && VerticalAdEditContract.CaptionShadowPresets.Contains(preset)) shadow = new(preset, null, null, null, null);
                else reader.Error("invalid_value", path + ".shadow",
                    $"Use um destes valores: {string.Join(", ", VerticalAdEditContract.CaptionShadowPresets)} ou um objeto {{x, y, blur, color}}.");
            }
            else if (shadowValue.ValueKind == JsonValueKind.Object)
            {
                RejectUnknownProperties(reader, shadowValue, path + ".shadow", ["x", "y", "blur", "color"]);
                double? Offset(string name) => shadowValue.TryGetProperty(name, out var v)
                    ? reader.ReadNumber(v, $"{path}.shadow.{name}", -CaptionPixels, CaptionPixels, false, allowNull: false) : null;
                var blur = shadowValue.TryGetProperty("blur", out var blurValue)
                    ? reader.ReadNumber(blurValue, path + ".shadow.blur", 0, CaptionPixels, false, allowNull: false) : null;
                shadow = new(null, Offset("x"), Offset("y"), blur, ReadCaptionColor(reader, shadowValue, path + ".shadow.color"));
            }
            else reader.Error("invalid_type", path + ".shadow", "shadow deve ser o nome de um preset ou um objeto {x, y, blur, color}.");
        }
        var box = element.TryGetProperty("box", out var boxValue) ? ReadCaptionBox(reader, boxValue, path + ".box") : null;
        return new(y, size, outline, shadow, faceChecked, hide, box, ReadCaptionLook(reader, element, path));
    }

    /// <summary>The fields of 2026-12-23 of capstyle.validate_style, or null when the style has none of them.</summary>
    private static VerticalAdCaptionLook? ReadCaptionLook(ContractReader reader, JsonElement element, string path)
    {
        string? Hex(JsonElement from, string name, string where)
        {
            if (!from.TryGetProperty(name, out var value)) return null;
            if (value.ValueKind == JsonValueKind.String && ColorValueRegex.IsMatch(value.GetString()!)) return value.GetString();
            reader.Error("invalid_color", $"{where}.{name}", "A cor deve ser \"#RRGGBB\".");
            return null;
        }
        string? Name(string name, string[] allowed)
        {
            if (!element.TryGetProperty(name, out var value)) return null;
            if (value.ValueKind == JsonValueKind.String && allowed.Contains(value.GetString())) return value.GetString();
            reader.Error("invalid_value", $"{path}.{name}", $"Use um destes valores: {string.Join(", ", allowed)}.");
            return null;
        }
        var color = Hex(element, "color", path);
        var weight = element.TryGetProperty("weight", out var weightValue)
            ? reader.ReadInteger(weightValue, path + ".weight", 100, 900, allowNull: false) : null;
        var (letters, align, enter) = (Name("case", CaptionCases), Name("align", CaptionAligns), Name("enter", CaptionEnters));
        var x = element.TryGetProperty("x", out var xValue) ? reader.ReadNumber(xValue, path + ".x", 0, 1080, false, allowNull: false) : null;
        VerticalAdCaptionKeyword? keyword = null;
        if (element.TryGetProperty("keyword", out var keywordValue))
        {
            var where = path + ".keyword";
            var look = keywordValue.ValueKind == JsonValueKind.Object && keywordValue.TryGetProperty("look", out var lookValue)
                && lookValue.ValueKind == JsonValueKind.String ? lookValue.GetString() : null;
            if (look is not ("pill" or "text"))
                reader.Error("invalid_value", where, "keyword deve ser {look: \"pill\", color, ink, radius} ou {look: \"text\", color}.");
            else
            {
                RejectUnknownProperties(reader, keywordValue, where, look == "pill" ? ["look", "color", "ink", "radius"] : ["look", "color"]);
                if (look == "text" && !keywordValue.TryGetProperty("color", out _))
                    reader.Error("missing_property", where + ".color", "Com look \"text\", diga a cor: sem ela a palavra-chave fica igual às outras.");
                keyword = new(look, Hex(keywordValue, "color", where), look == "pill" ? Hex(keywordValue, "ink", where) : null,
                    look == "pill" && keywordValue.TryGetProperty("radius", out var radius)
                        ? reader.ReadNumber(radius, where + ".radius", 0, CaptionPixels, false, allowNull: false) : null);
            }
        }
        return color is null && weight is null && letters is null && align is null && x is null && enter is null && keyword is null
            ? null : new(color, weight, letters, align, x, enter, keyword);
    }

    /// <summary>capstyle.validate_style <c>box</c>: <c>"none"</c> or <c>{color, opacity, padding, radius}</c>.</summary>
    private static VerticalAdCaptionBox? ReadCaptionBox(ContractReader reader, JsonElement element, string path)
    {
        if (element.ValueKind == JsonValueKind.String && element.GetString() == "none") return new(true, null, null, null, null);
        if (element.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", path, "box deve ser \"none\" ou um objeto {color, opacity, padding, radius}.");
            return null;
        }
        RejectUnknownProperties(reader, element, path, CaptionBoxKeys);
        string? color = null;
        if (element.TryGetProperty("color", out var colorValue))
        {
            if (colorValue.ValueKind == JsonValueKind.String && ColorValueRegex.IsMatch(colorValue.GetString()!)) color = colorValue.GetString();
            else reader.Error("invalid_color", path + ".color", "A cor da caixa deve ser \"#RRGGBB\" (a transparência é opacity).");
        }
        var opacity = element.TryGetProperty("opacity", out var opacityValue)
            ? reader.ReadNumber(opacityValue, path + ".opacity", 0, 1, exclusiveMinimum: true, allowNull: false) : null;
        var padding = element.TryGetProperty("padding", out var paddingValue)
            ? reader.ReadNumber(paddingValue, path + ".padding", 0, CaptionPixels, false, allowNull: false) : null;
        var radius = element.TryGetProperty("radius", out var radiusValue)
            ? reader.ReadNumber(radiusValue, path + ".radius", 0, CaptionPixels, false, allowNull: false) : null;
        return new(false, color, opacity, padding, radius);
    }

    /// <summary>capstyle.validate_face_checked: <c>{by, at, note?}</c>, <c>at</c> a calendar date <c>YYYY-MM-DD</c>.</summary>
    private static VerticalAdFaceCheck? ReadFaceCheck(ContractReader reader, JsonElement element, string path)
    {
        if (element.ValueKind != JsonValueKind.Object)
        {
            reader.Error("invalid_type", path, "faceChecked deve ser um objeto {\"by\": \"quem conferiu\", \"at\": \"AAAA-MM-DD\"}.");
            return null;
        }
        RejectUnknownProperties(reader, element, path, FaceCheckKeys);
        var by = reader.RequiredString(element, "by", path + ".by", 80);
        var at = reader.RequiredString(element, "at", path + ".at", 10);
        if (at is not null && !(FaceCheckDate.IsMatch(at)
                && DateOnly.TryParseExact(at, "yyyy-MM-dd", System.Globalization.CultureInfo.InvariantCulture,
                    System.Globalization.DateTimeStyles.None, out _)))
        {
            reader.Error("invalid_date", path + ".at", "Use a data da conferência no formato AAAA-MM-DD.");
            at = null;
        }
        var note = element.TryGetProperty("note", out var noteValue) ? reader.ReadString(noteValue, path + ".note", 300, allowNull: false) : null;
        return by is null || at is null ? null : new(by, at, note);
    }

    private static string? ReadCaptionColor(ContractReader reader, JsonElement obj, string path)
    {
        if (!obj.TryGetProperty("color", out var value)) return null;
        if (value.ValueKind == JsonValueKind.String && CaptionColor.IsMatch(value.GetString()!)) return value.GetString();
        reader.Error("invalid_color", path, "A cor deve ser \"#RRGGBB\" ou \"#RRGGBBAA\".");
        return null;
    }

    private static void RejectUnknownProperties(ContractReader reader, JsonElement obj, string path, IReadOnlyCollection<string> allowed)
    {
        foreach (var property in obj.EnumerateObject())
            if (!allowed.Contains(property.Name))
                reader.Error("unknown_property", $"{path}.{property.Name}",
                    $"Campo desconhecido; os permitidos são: {string.Join(", ", allowed)}.");
    }

    private static string? ReadEnum(ContractReader reader, JsonElement obj, string name, string path, IReadOnlyCollection<string> allowed)
    {
        var value = reader.OptionalString(obj, name, path, 40);
        if (value is null || allowed.Contains(value)) return value;
        reader.Error("invalid_value", path, $"Use um destes valores: {string.Join(", ", allowed)}.");
        return null;
    }
}
