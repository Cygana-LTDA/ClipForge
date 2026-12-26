namespace ClipForge.Core.Color;

/// <summary>How much chroma BT.709 has for a lightness and a hue, in OKLab. More saturation goes towards this limit and never past it, so
/// that a vivid colour keeps its hue and its detail instead of having a channel cut.</summary>
public static class GradeGamut
{
    private const int Hues = 360, Lights = 128;
    private static readonly double[] limits = Measure();

    /// <summary>The chroma of the most vivid colour, 0 at black and at white.</summary>
    /// <param name="hue">In radians, as <c>atan2</c> gives it.</param>
    public static double Limit(double light, double hue)
    {
        var across = (hue / Math.Tau + 1) * Hues % Hues;
        var up = Math.Clamp(light, 0, 1) * Lights;
        var (column, row) = ((int)across, Math.Min((int)up, Lights - 1));
        (across, up) = (across - column, up - row);
        var at = row * (Hues + 1) + column;
        return (limits[at] * (1 - across) + limits[at + 1] * across) * (1 - up) +
            (limits[at + Hues + 1] * (1 - across) + limits[at + Hues + 2] * across) * up;
    }

    /// <summary>The chroma times <paramref name="factor"/>. Above 1 the grey end gets all of it and the most vivid colour stays where it is; in between,
    /// more saturated always stays more saturated. A colour that an earlier step already took past the limit is left as it is.</summary>
    public static double Push(double factor, double chroma, double limit) =>
        factor <= 1 ? factor : chroma >= limit ? 1 : factor * limit / (limit + (factor - 1) * chroma);

    private static double[] Measure()
    {
        var found = new double[(Lights + 1) * (Hues + 1)];
        for (var row = 1; row < Lights; row++)
            for (var column = 0; column <= Hues; column++)
            {
                var (sin, cos) = Math.SinCos(column * Math.Tau / Hues);
                var (inside, outside) = (0d, .4);
                for (var i = 0; i < 24; i++)
                {
                    var middle = (inside + outside) / 2;
                    var light = GradeSpaces.FromOklab(new((double)row / Lights, middle * cos, middle * sin));
                    if (light == light.Clip()) inside = middle; else outside = middle;
                }
                found[row * (Hues + 1) + column] = inside;
            }
        return found;
    }
}
