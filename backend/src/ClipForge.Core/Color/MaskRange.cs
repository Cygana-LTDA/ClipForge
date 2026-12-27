namespace ClipForge.Core.Color;

/// <summary>The range of colours of a mask: hue, saturation and light, each with a start, an end and a soft passage outside of them
/// (docs/index.html#cor-mascaras). The axes are the ones of the curves of <see cref="AdjustLayer"/>.</summary>
public static class MaskRange
{
    /// <summary>The chroma that counts as saturation 1, as in <c>saturationSaturation</c>.</summary>
    private const double FullChroma = .32;
    /// <summary>Below the first a hue is noise; from the second on it counts in full. The darkest skins have some .03, so it cannot start later.</summary>
    private const double Grey = .008, Hue = .025;

    /// <summary>How much a coded colour belongs to the range, from 0 to 1.</summary>
    public static Func<Rgb, double> Key(GradeMaskPart part)
    {
        double Value(string name) => GradeMasks.Number(part, name);
        var (hueStart, hueEnd, hueSoft) = (Value("hueStart"), Value("hueEnd"), Value("hueSoftness"));
        var (saturationStart, saturationEnd, saturationSoft) = (Value("saturationStart"), Value("saturationEnd"), Value("saturationSoftness"));
        var (lumaStart, lumaEnd, lumaSoft) = (Value("lumaStart"), Value("lumaEnd"), Value("lumaSoftness"));
        // From the start to the end by the way that grows, so a range may cross 0.
        var width = hueEnd - hueStart >= 0 ? hueEnd - hueStart : hueEnd - hueStart + 360;
        var middle = hueStart + width / 2;
        var everyHue = width >= 360;
        // Whole ends take everything: a vivid colour passes 1, and white has a lightness a little past it.
        (saturationEnd, lumaEnd) = (saturationEnd >= 1 ? double.PositiveInfinity : saturationEnd, lumaEnd >= 1 ? double.PositiveInfinity : lumaEnd);
        return colour =>
        {
            var lab = GradeSpaces.ToOklab(GradeSpaces.Decode(colour.Clip()));
            var chroma = GradeStyling.Chroma(lab);
            var kept = Within(chroma / FullChroma, saturationStart, saturationEnd, saturationSoft) * Within(lab.L, lumaStart, lumaEnd, lumaSoft);
            if (everyHue || kept == 0) return kept;
            var away = Math.Abs(GradeStyling.Between(middle, Math.Atan2(lab.B, lab.A) / GradeStyling.Degree)) - width / 2;
            return kept * (1 - GradeSpaces.Smooth(0, hueSoft, away)) * GradeSpaces.Smooth(Grey, Hue, chroma);
        };

        static double Within(double value, double start, double end, double soft) => value < start ? 1 - GradeSpaces.Smooth(0, soft, start - value)
            : value > end ? 1 - GradeSpaces.Smooth(0, soft, value - end) : 1;
    }

    /// <summary>The range as a grey picture: what a table of colours carries.</summary>
    public static GradePixel Picture(GradeMaskPart part)
    {
        var key = Key(part);
        return colour =>
        {
            var value = key(colour);
            return new(value, value, value);
        };
    }

    /// <summary>The points of the table of a range: 65, or 129 when it is so narrow that 65 would miss it by more than 1 part in 50.</summary>
    public static int Size(GradeMaskPart part) =>
        GradeStages.Fold(Picture(part)) is { Ninetynine: <= 255 / 50d } ? GradeTable.DefaultSize : GradeTable.MaxSize;

    /// <summary>How the mask of a range is cleaned, for a recording of this size. Loose dots are spread until they are weak and then cut away; holes close the same way.</summary>
    /// <param name="Spread">Sigma, in pixels of the recording, of the blur before <see cref="Clean"/>. Zero cleans nothing.</param>
    /// <param name="Blur">Sigma, in pixels of the recording, of the blur of the edge.</param>
    /// <param name="Divide">Each side of the recording is read this many times smaller. The average of the pixels also takes noise out of the colour,
    /// and the blur hides that the mask was made smaller.</param>
    public readonly record struct Finish(double Spread, double Blur, int Divide);

    /// <summary>What <c>clean</c> 100 spreads, as a part of the shorter side: 9 pixels in 1080.</summary>
    private const double MostSpread = .0085;
    /// <summary>The contrast that takes out what the spread left weak: under a quarter is nothing and over three quarters is everything.</summary>
    public const double CleanContrast = 2;

    public static Finish Finishing(GradeMaskPart part, int width, int height)
    {
        var side = Math.Min(width, height);
        var spread = part.Type == GradeMasks.Range ? GradeMasks.Number(part, "clean") / 100 * MostSpread * side : 0;
        var blur = GradeMasks.Number(part, "blur") * side;
        // Two pixels of sigma are the least that a small picture still draws round.
        return new(spread, blur, (int)Math.Clamp(Math.Floor(Math.Max(spread, blur) / 2), 1, 8));
    }

    public static double Clean(double value) => Math.Clamp((value - .5) * CleanContrast + .5, 0, 1);
}
