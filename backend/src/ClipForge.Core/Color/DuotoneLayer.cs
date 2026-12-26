using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>The brightness of the picture drawn between two colours: black becomes the one of the shadows, white the one of the highlights
/// (docs/index.html#cor-estilos).</summary>
internal sealed class DuotoneLayer : GradeLayerType
{
    public override string Name => "duotone";

    /// <summary>The limits of the two lights never meet: the picture cannot turn into its negative, and there is always something left to see.</summary>
    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["shadowHue"] = new(275, 0, 360, "deg"), ["shadowSaturation"] = new(60, 0, 100, "percent"), ["shadowLight"] = new(.2, 0, .45, "lightness"),
        ["highlightHue"] = new(75, 0, 360, "deg"), ["highlightSaturation"] = new(50, 0, 100, "percent"), ["highlightLight"] = new(.93, .6, 1, "lightness"),
        ["balance"] = new(0, -100, 100, "percent")
    });

    public override GradePixel Compile(GradeLayer layer, GradeContext context)
    {
        var (dark, bright) = (Ink(layer, "shadow"), Ink(layer, "highlight"));
        var bend = Math.Pow(2, Number(layer, "balance") / 100);
        return colour =>
        {
            var part = Math.Clamp(GradeStyling.Tone(GradeSpaces.Decode(colour)), 0, 1);
            if (bend != 1) part = Math.Pow(part, bend);
            var mixed = new Oklab(dark.L + (bright.L - dark.L) * part, dark.A + (bright.A - dark.A) * part, dark.B + (bright.B - dark.B) * part);
            // Between two vivid colours the straight way may leave BT.709.
            return GradeSpaces.Encode(GradeSpaces.FromOklab(Inside(mixed)));
        };
    }

    private Oklab Ink(GradeLayer layer, string end)
    {
        var (light, hue) = (Number(layer, end + "Light"), Number(layer, end + "Hue") * GradeStyling.Degree);
        // 100 is the most vivid colour a screen has for this hue and this light, so that any pair of numbers is a colour that exists.
        var chroma = Number(layer, end + "Saturation") / 100 * GradeGamut.Limit(light, hue);
        return new(light, chroma * Math.Cos(hue), chroma * Math.Sin(hue));
    }

    private static Oklab Inside(Oklab lab)
    {
        var chroma = GradeStyling.Chroma(lab);
        if (chroma < 1e-9) return lab;
        var part = Math.Min(1, GradeGamut.Limit(lab.L, Math.Atan2(lab.B, lab.A)) / chroma);
        return new(lab.L, lab.A * part, lab.B * part);
    }
}
