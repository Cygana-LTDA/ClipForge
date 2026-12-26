using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core.Color;

namespace ClipForge.Api.Services.Editing;

/// <summary>What the dropper of the screen sends: the pixels of the picture without colour around the point (docs/index.html#cor-tela).</summary>
/// <param name="Layer">The id of the correction that will receive the two numbers.</param>
/// <param name="Frame">Of the clock of the keys.</param>
/// <param name="Pixels">Red, green and blue of each one, 0 to 255, as the picture was served.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
internal sealed record ColorWhiteRequest([property: JsonRequired] JsonElement Grade, [property: JsonRequired] string Layer,
    [property: JsonRequired] int[][] Pixels, long Frame = 0);

internal sealed record ColorWhite(double Temperature, double Tint);

internal static class SequenceColorWhite
{
    /// <summary>A square of 31 pixels on the side: more than that is no longer a point.</summary>
    internal const int MaxPixels = 961;
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { NumberHandling = JsonNumberHandling.Strict, AllowDuplicateProperties = false };

    /// <exception cref="ArgumentException">The request or the point is no good, with the reason in Portuguese.</exception>
    internal static ColorWhite Pick(JsonElement input)
    {
        ColorWhiteRequest request;
        try { request = input.Deserialize<ColorWhiteRequest>(Json) ?? throw new JsonException(); }
        catch (JsonException) { throw new ArgumentException("Conta-gotas: envie grade, layer e pixels, com os três valores de cada pixel de 0 a 255."); }
        if (request.Pixels is not { Length: > 0 and <= MaxPixels } || request.Pixels.Any(pixel => pixel is not { Length: 3 } || pixel.Any(value => value is < 0 or > 255)))
            throw new ArgumentException($"Conta-gotas: envie de 1 a {MaxPixels} pixels, com os três valores de cada um de 0 a 255.");
        if (request.Frame < 0) throw new ArgumentException("frame: informe o quadro do relógio da animação, a partir de 0.");
        var (temperature, tint) = GradeWhitePicker.Pick([.. request.Pixels.Select(pixel => new Rgb(pixel[0] / 255d, pixel[1] / 255d, pixel[2] / 255d))],
            SequenceColorPreview.Read(request.Grade), request.Layer, request.Frame);
        return new(temperature, tint);
    }
}
