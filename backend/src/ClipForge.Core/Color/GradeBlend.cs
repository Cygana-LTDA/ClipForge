namespace ClipForge.Core.Color;

/// <summary>How the result of a layer joins the picture below it. The formulas are the ones of W3C Compositing and Blending Level 1
/// (https://www.w3.org/TR/compositing-1/), on the coded values, as in the browsers and in the photo editors.</summary>
public static class GradeBlend
{
    public const string Normal = "normal";
    /// <summary>The picture the layer reads: the result of the layer before it, or the picture as it reached the list, after the conversions.</summary>
    public const string Previous = "previous", Base = "base";
    public static IReadOnlyList<string> Inputs { get; } = Array.AsReadOnly([Previous, Base]);

    private static readonly (string Name, Func<Rgb, Rgb, Rgb>? Formula)[] modes =
    [
        (Normal, null),
        ("multiply", Each((below, layer) => below * layer)),
        ("screen", Each(Screen)),
        ("overlay", Each((below, layer) => HardLight(layer, below))),
        ("soft-light", Each(SoftLight)),
        ("color", (below, layer) => WithLuma(layer, Luma(below))),
        ("luminosity", (below, layer) => WithLuma(below, Luma(layer)))
    ];
    public static IReadOnlyList<string> Modes { get; } = Array.AsReadOnly([.. modes.Select(mode => mode.Name)]);

    /// <summary>Null for the normal mode: the layer simply replaces what is below. The formulas only exist from 0 to 1, so both sides are read clipped,
    /// and what the picture below had past these ends is given back, for a later layer to use.</summary>
    internal static Func<Rgb, Rgb, Rgb>? Of(string? name)
    {
        if (name is null || modes.First(mode => mode.Name == name).Formula is not { } formula) return null;
        return (below, layer) =>
        {
            var inside = below.Clip();
            var mixed = formula(inside, layer.Clip());
            return new(mixed.R + below.R - inside.R, mixed.G + below.G - inside.G, mixed.B + below.B - inside.B);
        };
    }

    private static Func<Rgb, Rgb, Rgb> Each(Func<double, double, double> formula) =>
        (below, layer) => new(formula(below.R, layer.R), formula(below.G, layer.G), formula(below.B, layer.B));

    private static double Screen(double below, double layer) => below + layer - below * layer;
    internal static double HardLight(double below, double layer) => layer <= .5 ? below * 2 * layer : Screen(below, 2 * layer - 1);

    private static double SoftLight(double below, double layer)
    {
        if (layer <= .5) return below - (1 - 2 * layer) * below * (1 - below);
        var bright = below <= .25 ? ((16 * below - 12) * below + 4) * below : Math.Sqrt(below);
        return below + (2 * layer - 1) * (bright - below);
    }

    private static double Luma(Rgb colour) => .3 * colour.R + .59 * colour.G + .11 * colour.B;

    /// <summary>SetLum and ClipColor of the specification.</summary>
    private static Rgb WithLuma(Rgb colour, double luma)
    {
        var shift = luma - Luma(colour);
        var (least, most) = (Math.Min(colour.R, Math.Min(colour.G, colour.B)) + shift, Math.Max(colour.R, Math.Max(colour.G, colour.B)) + shift);
        var scale = 1d;
        if (least < 0) scale = luma / (luma - least);
        if (most > 1) scale = Math.Min(scale, (1 - luma) / (most - luma));
        return new(luma + (colour.R + shift - luma) * scale, luma + (colour.G + shift - luma) * scale, luma + (colour.B + shift - luma) * scale);
    }
}
