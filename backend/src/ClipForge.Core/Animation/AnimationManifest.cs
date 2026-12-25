using System.Text.Json;

namespace ClipForge.Core.Animation;

/// <summary>
/// <c>clipforge.animation-manifest</c> v2 (v1, without <c>formats</c>, stays readable): the catalog of brands, templates and elements built
/// from the <c>animation/</c> package. The API reads the file and passes the parsed manifest to the
/// Core, which never touches the disk. Templates and elements are repository code; the manifest
/// only describes what was already reviewed in Git. See <c>docs/index.html#animacao-manifesto</c>.
/// </summary>
public sealed record AnimationManifest(
    string Contract,
    int Version,
    AnimationManifestPackage Package,
    int RuntimeContractVersion,
    IReadOnlyList<AnimationBrand> Brands,
    IReadOnlyList<AnimationCatalogEntry> Templates,
    IReadOnlyList<AnimationCatalogEntry> Elements,
    string Sha256)
{
    public const string ContractName = "clipforge.animation-manifest";
    public const int CurrentVersion = 2;
    public static readonly IReadOnlyList<int> Versions = [1, CurrentVersion];

    public AnimationBrand? FindBrand(string id) => Brands.FirstOrDefault(brand => brand.Id == id);
}

public sealed record AnimationManifestPackage(string Name, string Version);

/// <summary>
/// A brand kit. Every brand has the base color tokens and the display/body fonts. <see cref="Surfaces"/> are the names of
/// its surfaces; null in a manifest from before the field, and a surface is then not checked.
/// </summary>
public sealed record AnimationBrand(
    string Id,
    string Name,
    IReadOnlyDictionary<string, string> Colors,
    IReadOnlyList<AnimationBrandFont> Fonts,
    IReadOnlyList<string>? Surfaces = null);

/// <summary>A local font file. <see cref="File"/> is relative to the repository root, with <c>/</c>.</summary>
public sealed record AnimationBrandFont(
    string Token,
    string Family,
    string File,
    string Sha256,
    AnimationFontWeight Weight,
    string Style);

public sealed record AnimationFontWeight(int Min, int Max);

/// <summary>
/// A template (whole scene) or an element (one layer) at one version. <see cref="Owner"/> is who it was made for (a brand,
/// a channel, or <c>livre</c>); null when the manifest does not say. Only the library shows it: no rule reads it.
/// <see cref="Formats"/> has, by format name, what changes in a format other than the vertical, which is the base.
/// </summary>
public sealed record AnimationCatalogEntry(
    string Id,
    int Version,
    string Name,
    string Description,
    string Category,
    AnimationDurationRule DurationRule,
    AnimationEntryConstraints Constraints,
    IReadOnlyDictionary<string, AnimationPropSchema> Props,
    string? Owner = null,
    IReadOnlyDictionary<string, AnimationEntryFormat>? Formats = null)
{
    /// <summary>The entry as a document of this format sees it.</summary>
    public AnimationCatalogEntry ForFormat(FrameFormat format) =>
        Formats?.GetValueOrDefault(format.Name) is { } own
            ? this with { DurationRule = own.DurationRule ?? DurationRule, Props = own.Props ?? Props }
            : this;

    public bool SupportsSize(int width, int height) =>
        Constraints.Sizes.Any(size => size.Width == width && size.Height == height);
}

/// <summary>
/// What an entry changes in one format; null is «as in the base». <see cref="Props"/> already has every prop of the
/// entry, with the changes over the base.
/// </summary>
public sealed record AnimationEntryFormat(
    AnimationDurationRule? DurationRule,
    IReadOnlyDictionary<string, AnimationPropSchema>? Props);

/// <summary>
/// Duration requirement on the scene or layer: <c>fixed</c> (<see cref="Frames"/>), <c>range</c>
/// (<see cref="MinFrames"/>..<see cref="MaxFrames"/>), <c>perItem</c> (item count of the
/// top-level list <see cref="ItemsProp"/> times the per-item bounds) or <c>fromWords</c>.
/// </summary>
public sealed record AnimationDurationRule(
    string Kind,
    int? Frames = null,
    int? MinFrames = null,
    int? MaxFrames = null,
    string? ItemsProp = null,
    int? MinFramesPerItem = null,
    int? MaxFramesPerItem = null)
{
    public const string Fixed = "fixed";
    public const string Range = "range";
    public const string PerItem = "perItem";
    public const string FromWords = "fromWords";
}

/// <summary>
/// v1 documents only check <see cref="Sizes"/>; alpha and GPU are read by later phases. <see cref="Perspective"/>
/// (optional in the manifest, false when absent) gives each scene that uses the entry its own render page.
/// </summary>
public sealed record AnimationEntryConstraints(
    IReadOnlyList<AnimationFrameSize> Sizes,
    bool Alpha,
    bool RequiresGpu,
    bool Perspective = false);

public sealed record AnimationFrameSize(int Width, int Height);

/// <summary>
/// Declarative prop schema. Only the constraints of <see cref="Type"/> are set:
/// text/richText use <see cref="MaxChars"/>, <see cref="MaxLines"/>, <see cref="MinChars"/>
/// (and <see cref="MaxKeywords"/>); track also <see cref="Along"/>; number, integer, track and list use <see cref="Min"/>/<see cref="Max"/>;
/// enum uses <see cref="Values"/>; asset uses <see cref="Kinds"/>; list uses <see cref="Of"/>;
/// object uses <see cref="Fields"/>. <see cref="Default"/> is a detached JSON value that already
/// passed the prop's own validation; it fills an absent optional prop in the composition only.
/// </summary>
public sealed record AnimationPropSchema(
    string Type,
    bool Required,
    JsonElement? Default = null,
    string? Label = null,
    string? Description = null,
    int? MaxChars = null,
    int? MaxLines = null,
    int? MinChars = null,
    int? MaxKeywords = null,
    double? Min = null,
    double? Max = null,
    IReadOnlyList<string>? Values = null,
    IReadOnlyList<string>? Kinds = null,
    AnimationPropSchema? Of = null,
    IReadOnlyDictionary<string, AnimationPropSchema>? Fields = null,
    bool BrandSurface = false,
    string? Along = null)
{
    public const string Text = "text";
    public const string RichText = "richText";
    public const string Number = "number";
    public const string Integer = "integer";
    public const string Boolean = "boolean";
    public const string Enum = "enum";
    public const string Color = "color";
    public const string Asset = "asset";
    public const string DataRef = "dataRef";
    /// <summary>Id of another layer of the same scene, drawn inside this one.</summary>
    public const string LayerRef = "layerRef";
    /// <summary>Animated value (<c>MotionTrack</c>); <see cref="Min"/> and <see cref="Max"/> bound every value it reaches, curves included.</summary>
    public const string Track = "track";
    /// <summary>A line drawn by nodes (<c>MotionPath</c>). A track beside it names it in <see cref="Along"/>, and its points may then say <c>node</c>.</summary>
    public const string Path = "path";
    /// <summary>A drawing repeated by a rule (<c>MotionPattern</c>).</summary>
    public const string Pattern = "pattern";
    public const string List = "list";
    public const string Object = "object";

    public static readonly IReadOnlyList<string> Types =
        [Text, RichText, Number, Integer, Boolean, Enum, Color, Asset, DataRef, LayerRef, Track, Path, Pattern, List, Object];

    public static readonly IReadOnlyList<string> AssetKinds = ["image", "video", "audio", "lottie"];

    /// <summary>Text minimum length when the manifest omits <c>minChars</c>.</summary>
    public int EffectiveMinChars => MinChars ?? 1;
}
