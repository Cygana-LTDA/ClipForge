using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>
/// Four things that usually go together, each with its own number (docs/index.html#cor-estilos): a soft contrast that keeps both ends, a shoulder that
/// brings the highlights down, two tints, and less colour at the two ends of the light. Black and middle grey stay; white goes down with the shoulder.
/// </summary>
internal sealed class CinematicLayer : GradeLayerType
{
    /// <summary>The slope added to the middle at 100. The ends lose as much, and from 1 on they would stop rising.</summary>
    private const double MostContrast = .6;
    /// <summary>How far white falls at 100.</summary>
    private const double MostShoulder = .15;
    /// <summary>Where the colour starts to weaken, counted from each end.</summary>
    private const double Ends = .35;

    public override string Name => "cinematic";

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["contrast"] = new(35, 0, 100, "percent"), ["shoulder"] = new(40, 0, 100, "percent"),
        ["shadowHue"] = new(245, 0, 360, "deg"), ["shadowAmount"] = new(20, 0, 100, "percent"),
        ["highlightHue"] = new(75, 0, 360, "deg"), ["highlightAmount"] = new(20, 0, 100, "percent"),
        ["endsDesaturation"] = new(40, 0, 100, "percent")
    });

    public override GradePixel? Compile(GradeLayer layer, GradeContext context)
    {
        double Part(string name) => Number(layer, name) / 100;
        var (contrast, shoulder, less) = (MostContrast * Part("contrast"), MostShoulder * Part("shoulder"), Part("endsDesaturation"));
        var (shadow, highlight) = (Part("shadowAmount"), Part("highlightAmount"));
        if (contrast == 0 && shoulder == 0 && less == 0 && shadow == 0 && highlight == 0) return null;
        var split = new GradeSplit(Number(layer, "shadowHue"), shadow, Number(layer, "highlightHue"), highlight);
        return colour =>
        {
            var toned = new Rgb(Curve(colour.R), Curve(colour.G), Curve(colour.B));
            if (less == 0 && shadow == 0 && highlight == 0) return toned;
            var light = GradeSpaces.Decode(toned);
            var (from, tone) = (GradeSpaces.ToOklab(light), GradeStyling.Tone(light));
            var factor = 1 - less * (1 - GradeSpaces.Smooth(0, Ends, tone) * (1 - GradeSpaces.Smooth(1 - Ends, 1, tone)));
            return GradeSpaces.Encode(GradeStyling.Fit(light, split.Tint(new(from.L, from.A * factor, from.B * factor), tone)));
        };

        double Curve(double x)
        {
            x = GradeStyling.Within(x, inside => inside - contrast * Math.Sin(Math.Tau * inside) / Math.Tau);
            // Past white the shoulder goes on straight, with the slope it had there.
            if (x > .5) x -= shoulder * (x < 1 ? (2 * x - 1) * (2 * x - 1) : 4 * x - 3);
            return x;
        }
    }
}
