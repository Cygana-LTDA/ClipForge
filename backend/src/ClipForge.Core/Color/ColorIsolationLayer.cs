using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>One range of hues keeps its colour and the rest loses it (docs/index.html#cor-estilos). It is chosen by colour: two red things are one.</summary>
internal sealed class ColorIsolationLayer : GradeLayerType
{
    public override string Name => "color-isolation";

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["hue"] = new(29, 0, 360, "deg"), ["width"] = new(25, 10, 90, "deg"), ["softness"] = new(35, 30, 90, "deg"), ["rest"] = new(0, 0, 1, "factor")
    });

    public override GradePixel? Compile(GradeLayer layer, GradeContext context)
    {
        var (hue, width, softness, rest) = (Number(layer, "hue"), Number(layer, "width"), Number(layer, "softness"), Number(layer, "rest"));
        if (rest == 1) return null;
        return colour =>
        {
            var lab = GradeSpaces.ToOklab(GradeSpaces.Decode(colour));
            var away = Math.Abs(GradeStyling.Between(hue, Math.Atan2(lab.B, lab.A) / GradeStyling.Degree));
            // Near grey a hue is noise: without this, a white wall would keep spots of colour.
            var kept = (1 - GradeSpaces.Smooth(width, width + softness, away)) * GradeSpaces.Smooth(0, GradeStyling.HueChroma, GradeStyling.Chroma(lab));
            if (kept == 1) return colour;
            var factor = rest + (1 - rest) * kept;
            return GradeSpaces.Encode(GradeSpaces.FromOklab(new(lab.L, lab.A * factor, lab.B * factor)));
        };
    }
}
