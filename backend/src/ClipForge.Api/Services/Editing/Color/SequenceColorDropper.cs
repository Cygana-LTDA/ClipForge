using System.Text.Json;
using ClipForge.Core.Color;

namespace ClipForge.Api.Services.Editing;

/// <summary>The values of a <c>range</c> that takes the colour of a point, for the dropper of a mask (docs/index.html#cor-tela). Each one stays editable.</summary>
internal sealed record ColorRange(IReadOnlyDictionary<string, double> Values);

internal static class SequenceColorDropper
{
    /// <summary>The chroma that counts as saturation 1 in a range, and the one below which a hue is only noise (<see cref="MaskRange"/>).</summary>
    private const double FullChroma = .32, Grey = .025;

    /// <param name="request">The same of the dropper of the white: the pixels are of the picture without colour, and cross what comes before the layer.</param>
    /// <param name="luts">The imported tables of those layers.</param>
    /// <param name="reread">The picture of the screen was read as BT.601 and the render reads BT.709, as in <see cref="SequenceColorPreview.Tables"/>.</param>
    internal static ColorRange Pick(ColorWhiteRequest request, GradeDocument grade, IReadOnlyDictionary<string, CubeLut>? luts, bool reread)
    {
        if (grade.Layers.All(layer => layer.Id != request.Layer)) throw new ArgumentException($"Cor: a camada {request.Layer} não está neste ajuste.");
        // Nobody here knows on which side of another mask the point is, nor how much of the halo falls on it: both are left out, as in the dropper of the white.
        var before = GradeSteps.Before(grade, request.Layer);
        before = before with { Halation = null, Layers = [.. before.Layers.Where(layer => !GradeSteps.IsPlaced(layer))] };
        var arrives = Grading.Compile(Grading.At(before, request.Frame), CubeLut.Context(SequenceGrades.Find(luts)));
        var seen = request.Pixels.Select(pixel => GradeSpaces.ToOklab(GradeSpaces.Decode(Inside(arrives(SequenceColorWhite.Recorded(pixel, reread)))))).ToArray();

        var (light, a, b) = (seen.Average(lab => lab.L), seen.Average(lab => lab.A), seen.Average(lab => lab.B));
        var chroma = Math.Sqrt(a * a + b * b);
        var saturation = chroma / FullChroma;
        // Without a hue of its own, what tells a grey from the rest is how little colour it has and how bright it is.
        if (chroma < Grey) return Range(0, 360, 20, 0, Math.Max(.12, 2 * saturation), .05, light, .15, .08);
        var hue = Math.Atan2(b, a);
        // The threads of a cloth and the noise of the sensor spread the hue around the one of the point.
        var spread = Math.Sqrt(seen.Average(lab => Math.Pow(Math.IEEERemainder(Math.Atan2(lab.B, lab.A) - hue, 2 * Math.PI), 2))) * 180 / Math.PI;
        var reach = Math.Clamp(2 * spread, 14, 40);
        var middle = hue * 180 / Math.PI;
        // Folds and shade change the light of a cloth much more than its hue.
        return Range(Turn(middle - reach), Turn(middle + reach), 14, .4 * saturation, Math.Min(1, 1.8 * saturation + .05), Math.Clamp(.35 * saturation, .02, .2), light, .35, .1);

        static ColorRange Range(double hueStart, double hueEnd, double hueSoft, double least, double most, double soft, double light, double reach, double lightSoft) => new(new Dictionary<string, double>
        {
            ["hueStart"] = Math.Round(hueStart, 1), ["hueEnd"] = Math.Round(hueEnd, 1), ["hueSoftness"] = hueSoft,
            ["saturationStart"] = Math.Round(least, 3), ["saturationEnd"] = Math.Round(most, 3), ["saturationSoftness"] = Math.Round(soft, 3),
            ["lumaStart"] = Math.Round(Math.Clamp(light - reach, 0, 1), 3), ["lumaEnd"] = Math.Round(Math.Clamp(light + reach, 0, 1), 3), ["lumaSoftness"] = lightSoft
        });
        static double Turn(double degrees) => (degrees % 360 + 360) % 360;
        static Rgb Inside(Rgb colour) => new(Math.Clamp(colour.R, 0, 1), Math.Clamp(colour.G, 0, 1), Math.Clamp(colour.B, 0, 1));
    }
}

public sealed partial class SequenceReviewService
{
    /// <summary>The range of colours that takes a point of the picture, as it arrives at a layer.</summary>
    internal async Task<ColorRange> ColorRangeAsync(Guid projectId, JsonElement input, CancellationToken ct)
    {
        var (request, grade) = SequenceColorWhite.Read(input);
        return SequenceColorDropper.Pick(request, grade, await ColorLuts.OpenAsync(luts, [grade], ct), SequenceGrades.FromLog(grade) && await IsSilentAsync(projectId, ct));
    }
}
