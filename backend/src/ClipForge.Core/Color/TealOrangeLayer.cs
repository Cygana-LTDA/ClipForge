using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>
/// Warm hues go towards one orange and cold ones towards one teal, with a little of each in the highlights and in the shadows
/// (docs/index.html#cor-estilos). Halfway between the two targets, on both sides of the circle, nothing is pulled: without these two still
/// points two neighbouring greens would go to opposite sides and leave a contour.
/// </summary>
internal sealed class TealOrangeLayer : GradeLayerType
{
    /// <summary>Below 1, so that hues get closer to the target and never all become it.</summary>
    private const double MostPull = .85;
    /// <summary>The most vivid colours stop following: a pure blue has twice the chroma the screen can show in teal, and would arrive as a flat patch.</summary>
    private const double Vivid = .12, Pure = .24;

    public override string Name => "teal-orange";

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["tealHue"] = new(215, 170, 240, "deg"), ["orangeHue"] = new(55, 30, 80, "deg"), ["pull"] = new(60, 0, 100, "percent"),
        ["shadowAmount"] = new(25, 0, 100, "percent"), ["highlightAmount"] = new(20, 0, 100, "percent"),
        ["skinProtection"] = new(80, 0, 100, "percent"), ["skinHue"] = new(GradeSkin.Hue, 20, 90, "deg"), ["skinWidth"] = new(40, 30, 60, "deg")
    });

    public override GradePixel? Compile(GradeLayer layer, GradeContext context)
    {
        var (teal, orange, pull) = (Number(layer, "tealHue"), Number(layer, "orangeHue"), MostPull * Number(layer, "pull") / 100);
        var (shadow, highlight) = (Number(layer, "shadowAmount") / 100, Number(layer, "highlightAmount") / 100);
        if (pull == 0 && shadow == 0 && highlight == 0) return null;
        var split = new GradeSplit(teal, shadow, orange, highlight);
        var skin = new GradeSkin(Number(layer, "skinHue"), Number(layer, "skinWidth"), Number(layer, "skinProtection") / 100);
        return colour =>
        {
            var light = GradeSpaces.Decode(colour);
            var from = GradeSpaces.ToOklab(light);
            var (lab, keep, chroma) = (from, skin.Keep(from), GradeStyling.Chroma(from));
            if (pull != 0 && chroma > GradeStyling.GreyChroma)
            {
                var part = keep * GradeSpaces.Smooth(GradeStyling.GreyChroma, GradeStyling.HueChroma, chroma) * (1 - GradeSpaces.Smooth(Vivid, Pure, chroma));
                var (sin, cos) = Math.SinCos(part * pull * Turn(Math.Atan2(from.B, from.A) / GradeStyling.Degree, orange, teal) * GradeStyling.Degree);
                lab = new(from.L, from.A * cos - from.B * sin, from.A * sin + from.B * cos);
            }
            return GradeSpaces.Encode(GradeStyling.Fit(light, split.Tint(lab, GradeStyling.Tone(light), keep)));
        };
    }

    /// <summary>Degrees to the nearer target at a whole pull: one turn of a sine from orange to teal and another one back. It is 0 at both targets and
    /// halfway between them, and never steeper than one degree per degree, so no hue passes over another.</summary>
    internal static double Turn(double hue, double orange, double teal)
    {
        var along = GradeStyling.Between(orange, hue);
        if (along < 0) along += 360;
        var way = teal - orange;
        if (along >= way) (along, way) = (along - way, 360 - way);
        return -way / Math.Tau * Math.Sin(Math.Tau * along / way);
    }
}
