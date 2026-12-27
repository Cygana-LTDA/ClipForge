namespace ClipForge.Core.Color;

/// <summary>What the styles share (docs/index.html#cor-estilos): the tone they read, the way back into BT.709, the split tones and the protection of skin.</summary>
internal static class GradeStyling
{
    internal const double Degree = Math.PI / 180;
    /// <summary>The same limits as <see cref="AdjustLayer"/>: below the first a hue is noise, from the second on it counts in full.</summary>
    internal const double GreyChroma = .02, HueChroma = .06;
    /// <summary>Up to this purity a colour stays as the style made it.</summary>
    private const double Knee = .8;

    /// <summary>The brightness as a level from 0 to 1. Used instead of OKLab's lightness because that one rises too fast at black for a table to follow.</summary>
    internal static double Tone(Rgb light) => GradeSpaces.Encode(GradeSpaces.Luminance(light));

    internal static double Chroma(Oklab lab) => Math.Sqrt(lab.A * lab.A + lab.B * lab.B);

    /// <summary>The difference between two hues in degrees, by the short way: -180 to 180.</summary>
    internal static double Between(double from, double to) => to - from - 360 * Math.Round((to - from) / 360);

    /// <summary>The light of a colour a style made, brought back to what BT.709 can show with a soft end instead of a cut channel. The original says how pure
    /// a colour may be: one the style did not touch comes back as it is, however vivid. It is not done with <see cref="GradeGamut"/>, whose limit has a sharp
    /// ridge at the most vivid colours: measured, the table of 65 missed it by twice as much.</summary>
    internal static Rgb Fit(Rgb from, Oklab made)
    {
        var light = GradeSpaces.FromOklab(made);
        var (least, most) = Ends(light);
        if (most <= 0) return light;
        var (own, brightest) = Ends(from);
        // How far the weakest channel is from the strongest: 1 is a colour with a channel at zero, and past it the channel is negative.
        var purity = (most - least) / most;
        var start = Math.Max(Knee, brightest <= 0 ? 0 : (brightest - own) / brightest);
        if (purity > start)
        {
            var room = 1 - start;
            var kept = (room <= 1e-9 ? start : start + room * (purity - start) / (room + purity - start)) / purity;
            light = new(most - (most - light.R) * kept, most - (most - light.G) * kept, most - (most - light.B) * kept);
        }
        var top = Math.Max(1, brightest);
        if (most <= top) return light;
        var grey = Math.Min(top, GradeSpaces.Luminance(light));
        var part = (top - grey) / (most - grey);
        return new(grey + (light.R - grey) * part, grey + (light.G - grey) * part, grey + (light.B - grey) * part);

        static (double Least, double Most) Ends(Rgb c) => (Math.Min(c.R, Math.Min(c.G, c.B)), Math.Max(c.R, Math.Max(c.G, c.B)));
    }

    /// <summary>How many times the chroma is multiplied when a hue turns to one the screen shows with less of it: 1 near grey, and at the old limit just what
    /// takes it to the new one, with no corner on the way.</summary>
    internal static double Room(double lightness, double chroma, double from, double to)
    {
        var (before, after) = (GradeGamut.Limit(lightness, from), GradeGamut.Limit(lightness, to));
        if (after >= before || after <= 0) return 1;
        var part = Math.Min(1, chroma / before);
        return 1 / (1 + part * part * (before / after - 1));
    }

    /// <summary>A curve made for 0 to 1; what passes these ends keeps the same distance from them, so that a later layer still finds it.</summary>
    internal static double Within(double x, Func<double, double> curve) => Math.Clamp(x, 0, 1) is var inside && inside == x ? curve(x) : curve(inside) + x - inside;
}

/// <summary>One tint for the dark and one for the bright, both gone at the middle, at black and at white.</summary>
internal readonly struct GradeSplit
{
    /// <summary>The chroma of a tint of 100.</summary>
    private const double FullTint = .1;
    /// <summary>How far from black and white the tints reach their whole force.</summary>
    private const double Ends = .2;
    private readonly double middle, reach, shadowA, shadowB, highlightA, highlightB;

    /// <param name="shadow">0 to 1, like <paramref name="highlight"/>.</param>
    /// <param name="balance">-1 to 1: positive gives more of the picture to the shadows.</param>
    /// <param name="blending">0 to 1: how slowly each tint fades towards the middle.</param>
    public GradeSplit(double shadowHue, double shadow, double highlightHue, double highlight, double balance = 0, double blending = .5)
    {
        (middle, reach) = (.5 + .25 * balance, .2 + .3 * blending);
        (shadowB, shadowA) = Math.SinCos(shadowHue * GradeStyling.Degree);
        (highlightB, highlightA) = Math.SinCos(highlightHue * GradeStyling.Degree);
        (shadowA, shadowB) = (shadowA * shadow * FullTint, shadowB * shadow * FullTint);
        (highlightA, highlightB) = (highlightA * highlight * FullTint, highlightB * highlight * FullTint);
    }

    public Oklab Tint(Oklab lab, double tone, double part = 1)
    {
        part *= GradeSpaces.Smooth(0, Ends, tone) * (1 - GradeSpaces.Smooth(1 - Ends, 1, tone));
        var dark = part * (1 - GradeSpaces.Smooth(middle - reach, middle, tone));
        var bright = part * GradeSpaces.Smooth(middle, middle + reach, tone);
        return new(lab.L, lab.A + dark * shadowA + bright * highlightA, lab.B + dark * shadowB + bright * highlightB);
    }
}

/// <summary>How much of an effect reaches a colour that may be skin. It is judged by colour alone: wood, sand and brick are spared too, and skin under
/// coloured light is not. Lightness never takes part, so that dark and light skin are treated alike.</summary>
internal readonly struct GradeSkin(double hue, double width, double protection)
{
    /// <summary>Measured skin has chroma .04 to .06 (Xiao et al. 2017), and more under warm light or in a vivid recording; past the last value it is paint.</summary>
    private const double Pale = .01, Certain = .035, Vivid = .15, Paint = .22;
    /// <summary>Between the 46° and the 63° of the measured averages.</summary>
    internal const double Hue = 52;

    public double Keep(Oklab lab)
    {
        if (protection == 0) return 1;
        var away = Math.Abs(GradeStyling.Between(hue, Math.Atan2(lab.B, lab.A) / GradeStyling.Degree));
        if (away >= width) return 1;
        var chroma = GradeStyling.Chroma(lab);
        return 1 - protection * (1 - GradeSpaces.Smooth(width / 3, width, away)) * GradeSpaces.Smooth(Pale, Certain, chroma) * (1 - GradeSpaces.Smooth(Vivid, Paint, chroma));
    }
}
