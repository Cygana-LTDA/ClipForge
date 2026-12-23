using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

namespace ClipForge.Core;

/// <summary>A frame-addressed composition with layers ordered from back to front.</summary>
public sealed record MotionDocument(
    [property: JsonRequired] string Contract,
    [property: JsonRequired] int Version,
    [property: JsonRequired] int DurationFrames,
    [property: JsonRequired] string Background,
    [property: JsonRequired] MotionLayer[] Layers,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] MotionScene[]? Scenes = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] MotionAudio? Audio = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Width = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Height = null,
    // Added on 23/12/2026: how the MP4 stores the colors the document asks for, whatever they are. Null keeps the
    // earlier conversion (BT.601, untagged), so a revision saved before the field never changes its look by itself.
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Color = null)
{
    public const string ContractName = "clipforge.motion-document";
    // Documents written before the frame size became configurable omit width/height and stay 9:16.
    public const int DefaultWidth = 1080;
    public const int DefaultHeight = 1920;
    /// <summary>The only value of <c>color</c>: the MP4 is converted and tagged as BT.709.</summary>
    public const string Bt709 = "bt709";
    public const int Fps = 30;
    public const int MaxFrames = 30 * Fps;
    public const int MaxLayers = 24;
    public const int MaxScenes = 12;
    public const int MaxTransitionFrames = 30;
    public const int MaxStrokeWidth = 40;
    public const double MinLetterSpacing = -20;
    public const double MaxLetterSpacing = 100;

    /// <summary>Feed 4:5, square and vertical 9:16. The export probe and the painter use the same size.</summary>
    public static readonly (int Width, int Height)[] FrameSizes = [(1080, 1920), (1080, 1350), (1080, 1080)];

    /// <summary>Arial is the historical default; the others are the local brand-kit fonts served by the API.</summary>
    public static readonly string[] FontFamilies = ["Arial", "Exo 2", "Urbanist"];

    [JsonIgnore] public int FrameWidth => Width ?? DefaultWidth;
    [JsonIgnore] public int FrameHeight => Height ?? DefaultHeight;

    public IEnumerable<MotionLayer> AllLayers() =>
        Scenes is null ? Layers : Scenes.SelectMany(scene => scene.Layers);
}

/// <summary>In v2 the scene array fixes presentation order and layers are relative to their scene.</summary>
public sealed record MotionScene(
    [property: JsonRequired] Guid Id,
    [property: JsonRequired] string Name,
    [property: JsonRequired] int DurationFrames,
    [property: JsonRequired] string Background,
    [property: JsonRequired] MotionLayer[] Layers,
    [property: JsonRequired] string Transition,
    [property: JsonRequired] int TransitionFrames);

/// <summary>One source-audio interval on the same exact frame grid as the video.</summary>
public sealed record MotionAudio(
    [property: JsonRequired] Guid AssetId,
    [property: JsonRequired] int StartFrame,
    [property: JsonRequired] int EndFrame,
    [property: JsonRequired] int SourceStartFrame,
    [property: JsonRequired] double Volume,
    [property: JsonRequired] int FadeInFrames,
    [property: JsonRequired] int FadeOutFrames);


public sealed record MotionLayer(
    [property: JsonRequired] Guid Id,
    [property: JsonRequired] string Name,
    [property: JsonRequired] string Kind,
    [property: JsonRequired] int StartFrame,
    [property: JsonRequired] int EndFrame,
    [property: JsonRequired] int Width,
    [property: JsonRequired] int Height,
    [property: JsonRequired] string Fill,
    [property: JsonRequired] int Radius,
    [property: JsonRequired] int FontSize,
    string? Text,
    Guid? AssetId,
    [property: JsonRequired] int SourceStartFrame,
    [property: JsonRequired] MotionKeyframe[] Keys,
    // Optional styling added after v2 shipped. Null keeps the original behavior: top-left pivot,
    // Arial 700 aligned left. Omitted when null so older revisions serialize unchanged.
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? AnchorX = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? AnchorY = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? FontFamily = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? FontWeight = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Align = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Color = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Padding = null,
    // Added on 10/12/2026. Null means no outline and the font's own spacing, as before.
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? StrokeColor = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? StrokeWidth = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? LetterSpacing = null);

/// <summary>Frame index relative to entry. Easing belongs to the segment entering this key.</summary>
public sealed record MotionKeyframe(
    [property: JsonRequired] int Frame,
    [property: JsonRequired] double X,
    [property: JsonRequired] double Y,
    [property: JsonRequired] double Scale,
    [property: JsonRequired] double Opacity,
    [property: JsonRequired] string Easing);

public static partial class MotionValidation
{
    public static void Validate(MotionDocument document)
    {
        if (document.Contract != MotionDocument.ContractName || document.Version is not (1 or 2))
            throw new ArgumentException("Versão do documento de composição inválida.");
        if (document.DurationFrames is < 1 or > MotionDocument.MaxFrames || !IsColor(document.Background) || document.Layers is null)
            throw new ArgumentException("Duração, fundo ou camadas inválidos.");
        if ((document.Width is null) != (document.Height is null) ||
            (document.Width is not null && !MotionDocument.FrameSizes.Contains((document.FrameWidth, document.FrameHeight))))
            throw new ArgumentException("Use um quadro de 1080 × 1920, 1080 × 1350 ou 1080 × 1080.");
        if (document.Color is not (null or MotionDocument.Bt709))
            throw new ArgumentException("Em “color”, na raiz do documento, use \"bt709\" ou deixe o campo de fora.");

        var ids = new HashSet<Guid>();
        if (document.Version == 1)
        {
            if (document.Scenes is not null || document.Audio is not null)
                throw new ArgumentException("Cenas e áudio exigem o documento v2.");
            ValidateLayers(document.Layers, document.DurationFrames, ids);
            return;
        }

        if (document.Layers.Length != 0 || document.Scenes is null || document.Scenes.Length is < 1 or > MotionDocument.MaxScenes)
            throw new ArgumentException("Na versão 2 use de 1 a 12 cenas e defina suas camadas dentro de cada cena.");

        var sceneIds = new HashSet<Guid>();
        var total = 0;
        foreach (var scene in document.Scenes)
        {
            if (scene is null || scene.Id == Guid.Empty || !sceneIds.Add(scene.Id) ||
                string.IsNullOrWhiteSpace(scene.Name) || scene.Name.Length > 80 ||
                scene.DurationFrames is < 1 or > MotionDocument.MaxFrames || !IsColor(scene.Background) ||
                scene.Transition is not ("cut" or "fade" or "slide") ||
                (scene.Transition == "cut" ? scene.TransitionFrames != 0 :
                    scene.TransitionFrames < 2 || scene.TransitionFrames > Math.Min(MotionDocument.MaxTransitionFrames, scene.DurationFrames)))
                throw new ArgumentException("Cenas precisam de identificação única, duração, fundo e transição válidos.");
            ValidateLayers(scene.Layers, scene.DurationFrames, ids);
            total += scene.DurationFrames;
        }
        if (total != document.DurationFrames)
            throw new ArgumentException("A duração total deve ser a soma da duração das cenas.");
        if (document.Audio is { } audio)
            ValidateAudio(audio, total);
    }

    private static void ValidateAudio(MotionAudio audio, int duration)
    {
        if (audio.AssetId == Guid.Empty || audio.StartFrame < 0 || audio.EndFrame <= audio.StartFrame ||
            audio.EndFrame > duration || audio.SourceStartFrame < 0 || !Between(audio.Volume, 0, 1) ||
            audio.FadeInFrames < 0 || audio.FadeOutFrames < 0 ||
            (long)audio.FadeInFrames + audio.FadeOutFrames > audio.EndFrame - audio.StartFrame)
            throw new ArgumentException("Posição, recorte, volume ou fades inválidos na trilha.");
    }

    private static void ValidateLayers(MotionLayer[]? layers, int duration, HashSet<Guid> ids)
    {
        if (layers is null || layers.Length > MotionDocument.MaxLayers)
            throw new ArgumentException("Cada cena aceita até 24 camadas.");
        foreach (var layer in layers)
        {
            if (layer is null || layer.Id == Guid.Empty || !ids.Add(layer.Id) ||
                string.IsNullOrWhiteSpace(layer.Name) || layer.Name.Length > 80)
                throw new ArgumentException("Cada camada precisa de identificador único e nome válidos.");
            ValidateLayer(layer, duration);
        }
    }

    private static void ValidateLayer(MotionLayer layer, int duration)
    {
        // Layer and key bounds stay tied to the default 9:16 canvas so every existing revision remains valid.
        if (layer.Kind is not ("shape" or "text" or "pill" or "image" or "video") ||
            layer.StartFrame < 0 || layer.EndFrame > duration || layer.EndFrame <= layer.StartFrame ||
            layer.Width is < 1 or > MotionDocument.DefaultWidth * 2 || layer.Height is < 1 or > MotionDocument.DefaultHeight * 2 ||
            !IsLayerColor(layer.Fill) || layer.Radius is < 0 or > 540 || layer.FontSize is < 8 or > 400)
            throw new ArgumentException($"Intervalo, dimensões ou estilo inválido na camada “{layer.Name}”.");

        var usesAsset = layer.Kind is "image" or "video";
        if (usesAsset != layer.AssetId.HasValue || layer.AssetId == Guid.Empty ||
            layer.SourceStartFrame < 0 || (layer.Kind != "video" && layer.SourceStartFrame != 0) ||
            (layer.Text?.Length ?? 0) > 500)
            throw new ArgumentException($"Conteúdo inválido na camada “{layer.Name}”.");
        ValidateStyle(layer);

        if (layer.Keys is null || layer.Keys.Length is < 1 or > 32 || layer.Keys[0]?.Frame != 0)
            throw new ArgumentException($"A camada “{layer.Name}” precisa de um quadro-chave inicial.");
        var previous = -1;
        foreach (var key in layer.Keys)
        {
            if (key is null || key.Frame <= previous || key.Frame >= layer.EndFrame - layer.StartFrame ||
                !Between(key.X, -2160, 3240) || !Between(key.Y, -3840, 5760) ||
                !Between(key.Scale, 0.05, 4) || !Between(key.Opacity, 0, 1) ||
                key.Easing is not ("linear" or "ease-out" or "ease-in-out"))
                throw new ArgumentException($"Quadro-chave inválido na camada “{layer.Name}”.");
            previous = key.Frame;
        }
    }

    private static void ValidateStyle(MotionLayer layer)
    {
        if (layer.AnchorX is { } x && !Between(x, 0, 1) || layer.AnchorY is { } y && !Between(y, 0, 1))
            throw new ArgumentException($"A âncora da camada “{layer.Name}” vai de 0 a 1 em cada eixo.");
        // Text styling on a visual layer would be silently ignored by the painter, so it is rejected.
        var typed = layer.Kind is "text" or "pill";
        if (!typed && (layer.FontFamily ?? layer.Align) is not null || !typed && layer.FontWeight is not null ||
            layer.Kind != "pill" && (layer.Color is not null || layer.Padding is not null))
            throw new ArgumentException($"Fonte, alinhamento, cor do texto e margem não se aplicam à camada “{layer.Name}”.");
        if (layer.FontFamily is { } family && !MotionDocument.FontFamilies.Contains(family) ||
            layer.FontWeight is { } weight && (weight is < 100 or > 900 || weight % 100 != 0) ||
            layer.Align is not (null or "left" or "center" or "right") ||
            layer.Color is not null && !IsLayerColor(layer.Color) || layer.Padding is < 0 or > 400)
            throw new ArgumentException($"Fonte, peso, alinhamento, cor do texto ou margem inválidos na camada “{layer.Name}”.");

        // The outline is painted inside the rounded box, so only shapes and pills have one to draw.
        if (layer.StrokeColor is not null || layer.StrokeWidth is not null)
        {
            if (layer.Kind is not ("shape" or "pill"))
                throw new ArgumentException($"O contorno só se aplica a camadas shape e pill, não à camada “{layer.Name}”.");
            if (!IsLayerColor(layer.StrokeColor) || layer.StrokeWidth is not { } stroke || stroke is < 0 or > MotionDocument.MaxStrokeWidth)
                throw new ArgumentException($"Na camada “{layer.Name}”, envie strokeColor em #RRGGBB ou #RRGGBBAA junto com strokeWidth de 0 a {MotionDocument.MaxStrokeWidth}.");
        }
        if (layer.LetterSpacing is { } spacing && (!typed ||
            !Between(spacing, MotionDocument.MinLetterSpacing, MotionDocument.MaxLetterSpacing)))
            throw new ArgumentException($"Na camada “{layer.Name}”, letterSpacing vale só para text e pill, de {MotionDocument.MinLetterSpacing:0} a {MotionDocument.MaxLetterSpacing:0} px.");
    }

    private static bool Between(double value, double min, double max) => value >= min && value <= max;
    // Backgrounds stay opaque: the frame has no alpha channel to show through.
    private static bool IsColor(string? value) => value is not null && HexColor().IsMatch(value);
    // Layer colors may add an alpha byte, #RRGGBBAA, which the painter reads as CSS does.
    private static bool IsLayerColor(string? value) => value is not null && HexColorWithAlpha().IsMatch(value);

    [GeneratedRegex(@"\A#[A-Fa-f0-9]{6}\z")]
    private static partial Regex HexColor();

    [GeneratedRegex(@"\A#[A-Fa-f0-9]{6}(?:[A-Fa-f0-9]{2})?\z")]
    private static partial Regex HexColorWithAlpha();
}
