using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

namespace ClipForge.Core;

/// <summary>A frame-addressed composition with layers ordered from back to front.</summary>
public sealed record MotionDocument(
    [property: JsonRequired] string Contract,
    [property: JsonRequired] int Version,
    [property: JsonRequired] int DurationFrames,
    [property: JsonRequired] string Background,
    [property: JsonRequired] MotionLayer[] Layers)
{
    public const string ContractName = "clipforge.motion-document";
    public const int Width = 1080;
    public const int Height = 1920;
    public const int Fps = 30;
    public const int MaxFrames = 30 * Fps;
    public const int MaxLayers = 24;
}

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
    [property: JsonRequired] MotionKeyframe[] Keys);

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
        if (document.Contract != MotionDocument.ContractName || document.Version != 1)
            throw new ArgumentException("Versão do documento de composição inválida.");
        if (document.DurationFrames is < 1 or > MotionDocument.MaxFrames || !IsColor(document.Background) ||
            document.Layers is null || document.Layers.Length > MotionDocument.MaxLayers)
            throw new ArgumentException("Duração, fundo ou quantidade de camadas inválida.");

        var ids = new HashSet<Guid>();
        foreach (var layer in document.Layers)
        {
            if (layer is null || layer.Id == Guid.Empty || !ids.Add(layer.Id) ||
                string.IsNullOrWhiteSpace(layer.Name) || layer.Name.Length > 80)
                throw new ArgumentException("Cada camada precisa de identificador e nome válidos.");
            ValidateLayer(layer, document.DurationFrames);
        }
    }

    private static void ValidateLayer(MotionLayer layer, int duration)
    {
        if (layer.Kind is not ("shape" or "text" or "image" or "video") ||
            layer.StartFrame < 0 || layer.EndFrame > duration || layer.EndFrame <= layer.StartFrame ||
            layer.Width is < 1 or > MotionDocument.Width * 2 || layer.Height is < 1 or > MotionDocument.Height * 2 ||
            !IsColor(layer.Fill) || layer.Radius is < 0 or > 540 || layer.FontSize is < 8 or > 400)
            throw new ArgumentException($"Intervalo, dimensões ou estilo inválido na camada “{layer.Name}”.");

        var usesAsset = layer.Kind is "image" or "video";
        if (usesAsset != layer.AssetId.HasValue || layer.AssetId == Guid.Empty ||
            layer.SourceStartFrame < 0 || (layer.Kind != "video" && layer.SourceStartFrame != 0) ||
            (layer.Text?.Length ?? 0) > 500)
            throw new ArgumentException($"Conteúdo inválido na camada “{layer.Name}”.");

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

    private static bool Between(double value, double min, double max) => value >= min && value <= max;
    private static bool IsColor(string? value) => value is not null && HexColor().IsMatch(value);

    [GeneratedRegex(@"\A#[A-Fa-f0-9]{6}\z")]
    private static partial Regex HexColor();
}
