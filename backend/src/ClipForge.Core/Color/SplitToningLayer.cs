using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>One colour in the shadows and another in the highlights. The brightness of every colour stays, and black, white and the middle grey of a
/// balance of 0 stay neutral (docs/index.html#cor-estilos).</summary>
internal sealed class SplitToningLayer : GradeLayerType
{
    public override string Name => "split-toning";

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["shadowHue"] = new(260, 0, 360, "deg"), ["shadowAmount"] = new(20, 0, 100, "percent"),
        ["highlightHue"] = new(70, 0, 360, "deg"), ["highlightAmount"] = new(20, 0, 100, "percent"),
        ["balance"] = new(0, -100, 100, "percent"), ["blending"] = new(100, 0, 100, "percent")
    });

    public override GradePixel? Compile(GradeLayer layer, GradeContext context)
    {
        var (shadow, highlight) = (Number(layer, "shadowAmount") / 100, Number(layer, "highlightAmount") / 100);
        if (shadow == 0 && highlight == 0) return null;
        var split = new GradeSplit(Number(layer, "shadowHue"), shadow, Number(layer, "highlightHue"), highlight, Number(layer, "balance") / 100, Number(layer, "blending") / 100);
        return colour =>
        {
            var light = GradeSpaces.Decode(colour);
            var lab = GradeSpaces.ToOklab(light);
            return GradeSpaces.Encode(GradeStyling.Fit(light, split.Tint(lab, GradeStyling.Tone(light))));
        };
    }
}
