using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>The look of a film that kept its silver: the brightness of the picture laid over the picture itself, which gives hard contrast, and less colour.
/// Black, white and middle grey stay (docs/index.html#cor-estilos).</summary>
internal sealed class BleachBypassLayer : GradeLayerType
{
    public override string Name => "bleach-bypass";

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["silver"] = new(60, 0, 100, "percent"), ["saturation"] = new(.55, 0, 1, "factor")
    });

    public override GradePixel? Compile(GradeLayer layer, GradeContext context)
    {
        var (silver, saturation) = (Number(layer, "silver") / 100, Number(layer, "saturation"));
        if (silver == 0 && saturation == 1) return null;
        return colour =>
        {
            var tone = Math.Clamp(GradeStyling.Tone(GradeSpaces.Decode(colour)), 0, 1);
            // The silver is the same for the three channels, so the brightness decides which half of the formula they all take.
            double Laid(double x) => GradeStyling.Within(x, inside => inside + (GradeBlend.HardLight(inside, tone) - inside) * silver);
            var hard = new Rgb(Laid(colour.R), Laid(colour.G), Laid(colour.B));
            if (saturation == 1) return hard;
            var lab = GradeSpaces.ToOklab(GradeSpaces.Decode(hard));
            return GradeSpaces.Encode(GradeSpaces.FromOklab(new(lab.L, lab.A * saturation, lab.B * saturation)));
        };
    }
}
