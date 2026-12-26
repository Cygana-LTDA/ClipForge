using static ClipForge.Core.Color.ProposalSolver;

namespace ClipForge.Core.Color;

/// <summary>The colour of a region of skin. The brightness is kept to be shown and never judged: it belongs to the person.</summary>
/// <param name="Lightness">OKLab, 0 to 1.</param>
/// <param name="Hue">OKLab, in degrees.</param>
public sealed record SkinTone(double Lightness, double Chroma, double Hue)
{
    /// <summary>Where the hue of skin in ordinary light falls, dark and light alike. Inside, nothing is wrong and nothing is proposed: there is no single right colour of skin.</summary>
    internal const double LeastHue = 30, MostHue = 70;
    /// <summary>Chroma for each part of lightness. A darker exposure lowers both together, so chroma alone would call dark skin and dark takes pale.</summary>
    internal const double LeastPurity = .07, MostPurity = .22;
    internal double Purity => Lightness <= 0 ? 0 : Chroma / Lightness;

    /// <summary>Degrees outside the hues of skin; 0 inside.</summary>
    internal double Away => Math.Max(0, Math.Abs(GradeStyling.Between((LeastHue + MostHue) / 2, Hue)) - (MostHue - LeastHue) / 2);

    /// <summary>The mean of the middle of the region, from the 10% darkest to the 10% brightest: eyes, beard and shine are not the colour of the skin.</summary>
    internal static SkinTone Of(ShotMeasure skin, GradePixel? through = null)
    {
        var (l, a, b, seen, whole) = (0d, 0d, 0d, 0d, 0d);
        foreach (var colour in skin.Colours.Select(colour => (Rgb: new Rgb(colour.R, colour.G, colour.B), colour.Share)).OrderBy(colour => GradeSpaces.Luminance(GradeSpaces.Decode(colour.Rgb))))
        {
            var part = Math.Max(0, Math.Min(seen + colour.Share, .9) - Math.Max(seen, .1));
            seen += colour.Share;
            if (part <= 0) continue;
            var lab = Lab(through is null ? colour.Rgb : through(colour.Rgb).Clip());
            (l, a, b, whole) = (l + part * lab.L, a + part * lab.A, b + part * lab.B, whole + part);
        }
        (l, a, b) = (l / whole, a / whole, b / whole);
        return new(l, Size(a, b), (Math.Atan2(b, a) / GradeStyling.Degree + 360) % 360);
    }
}
