using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing.Color;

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
        var (request, grade) = Read(input);
        return Pick(request, grade, null, false);
    }

    internal static (ColorWhiteRequest Request, GradeDocument Grade) Read(JsonElement input)
    {
        ColorWhiteRequest request;
        try { request = input.Deserialize<ColorWhiteRequest>(Json) ?? throw new JsonException(); }
        catch (JsonException) { throw new ArgumentException("Conta-gotas: envie grade, layer e pixels, com os três valores de cada pixel de 0 a 255."); }
        if (request.Pixels is not { Length: > 0 and <= MaxPixels } || request.Pixels.Any(pixel => pixel is not { Length: 3 } || pixel.Any(value => value is < 0 or > 255)))
            throw new ArgumentException($"Conta-gotas: envie de 1 a {MaxPixels} pixels, com os três valores de cada um de 0 a 255.");
        if (request.Frame < 0) throw EditRefusal.Field("frame", "Informe o quadro do relógio da animação, a partir de 0.");
        return (request, SequenceColorPreview.Read(request.Grade));
    }

    /// <param name="luts">The imported tables of the layers that come before the correction.</param>
    /// <param name="reread">The picture of the screen was read as BT.601 and the render reads BT.709, as in <see cref="SequenceColorPreview.Tables"/>.</param>
    internal static ColorWhite Pick(ColorWhiteRequest request, GradeDocument grade, IReadOnlyDictionary<string, CubeLut>? luts, bool reread)
    {
        var (temperature, tint) = GradeWhitePicker.Pick([.. request.Pixels.Select(pixel => Recorded(pixel, reread))], grade, request.Layer, request.Frame, CubeLut.Context(SequenceGrades.Find(luts)));
        return new(temperature, tint);
    }

    /// <summary>A pixel of the screen as the render reads the recording.</summary>
    internal static Rgb Recorded(int[] pixel, bool reread)
    {
        Rgb read = new(pixel[0] / 255d, pixel[1] / 255d, pixel[2] / 255d);
        if (!reread) return read;
        read = SequenceGrades.Reread(read);
        return new(Math.Clamp(read.R, 0, 1), Math.Clamp(read.G, 0, 1), Math.Clamp(read.B, 0, 1));
    }
}
