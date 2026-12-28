namespace ClipForge.Core.Color;

/// <summary>How much chroma BT.709 has for a lightness and a hue, in OKLab. More saturation goes towards this limit and never past it, so
/// that a vivid colour keeps its hue and its detail instead of having a channel cut.</summary>
public static class GradeGamut
{
    private const int Hues = 360, Lights = 128;
    private static readonly double[] limits = Measure();
    private static readonly double[] dark = DarkSide();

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

    /// <summary><see cref="Limit"/> without the rounding of its table, which near the pure blue and the pure green is up to 50 levels of a dark channel. It costs
    /// a few conversions of colour, so only who needs the exact edge asks for it.</summary>
    internal static double Edge(double light, double hue)
    {
        if (light is <= 0 or >= 1) return 0;
        var (sin, cos) = Math.SinCos(hue);
        var chroma = Limit(light, hue);
        // Newton, on the channel that leaves the picture first. The light of a channel is a cubic of the chroma, so from this close it takes two or three turns.
        for (var turn = 0; turn < 8; turn++)
        {
            const double nudge = 1e-5;
            var (here, ahead) = (At(chroma), At(chroma + nudge));
            var next = Math.Max(0, Math.Min(Leaves(here.R, ahead.R), Math.Min(Leaves(here.G, ahead.G), Leaves(here.B, ahead.B))));
            var moved = Math.Abs(next - chroma);
            chroma = next;
            if (moved < 1e-7) break;

            double Leaves(double value, double after) => (after - value) / nudge is var slope && slope < 0 ? chroma - value / slope : slope > 0 ? chroma + (1 - value) / slope : double.MaxValue;
        }
        return chroma;

        Rgb At(double chroma) => GradeSpaces.FromOklab(new(light, chroma * cos, chroma * sin));
    }

    /// <summary>The part of what the new hue holds that a turned colour may use as it is: the chroma, and the light of its strongest channel. Measured with turns up to 60°.
    /// Less than this changes colours that fitted. More chroma than this lifts a dark channel so fast that a border shows between two neighbours.</summary>
    private const double UntouchedChroma = .95, UntouchedLight = .8;

    /// <summary>A colour that loses chroma has a weaker strongest channel, and the blue of a logo turned to cyan would come out nearly black. It gets this part of that light back, in
    /// proportion to the chroma it lost. Measured: with all of it the pure blue passes the light of a sky that was brighter.</summary>
    private const double Return = .5;

    /// <summary>Past this turn, in radians, a colour outside the limit of its own hue comes all the way in.</summary>
    private const double Pocket = 10 * Math.PI / 180;

    /// <summary>How much the limit may change from a hue to the next, in chroma for each light, by degree. Next to the pure blue the real one changes by a third in less than a
    /// degree, and two neighbours of a sky or of a logo would come out with a border between them.</summary>
    private const double Slope = .02;

    /// <summary>A turned colour that fits its new hue: the light and the chroma it gets. A colour that has room keeps both.</summary>
    /// <remarks>What does not fit leaves the picture by one of two sides, and each has its own way back. By the dark side a channel goes below zero: there the limit is a chroma
    /// <em>for each light</em>, the same for every light of a hue, and the colour loses chroma. By the bright side a channel passes 1: the colour loses light and chroma
    /// together, so that its channels keep their proportion. Taking chroma away there too would lift the dark channel out of black, where one step of light is many levels:
    /// measured, that draws borders of up to 45 levels between two colours one level apart.</remarks>
    /// <param name="less">Saturation taken away at the same time, 1 when none is.</param>
    internal static (double Light, double Chroma) Turn(double light, double hue, double angle, double chroma, double less)
    {
        if (light <= 0 || chroma <= 0 || angle == 0) return (light, chroma * less);
        var was = chroma / light;
        // The blues are past a limit that changes slowly. A turn close to zero is close to no turn, so the new hue takes that part back little by little.
        var past = Math.Max(0, was - DarkSide(hue));
        var (from, to) = (DarkSide(hue) + past, DarkSide(hue + angle) + Math.Max(0, 1 - Math.Abs(angle) / Pocket) * past);
        var now = Fit(was * less, from * less, to, UntouchedChroma);
        var (strongest, turned) = (Strongest(was, hue), Strongest(now, hue + angle));
        // The whole scale of the old hue, up to its brightest, goes into the scale of the new one.
        if (turned > strongest)
        {
            var most = turned * light * light * light;
            light *= Math.Cbrt(Fit(most, turned / strongest, 1, UntouchedLight) / most);
        }
        else if (now < was * less) light *= Math.Pow(strongest / turned, Return * (1 - now / (was * less)) / 3);
        return (light, now * light);
    }

    /// <summary>The light of the strongest channel of a colour of lightness 1. The others follow the cube of the lightness.</summary>
    private static double Strongest(double chroma, double hue)
    {
        var (sin, cos) = Math.SinCos(hue);
        var light = GradeSpaces.FromOklab(new(1, chroma * cos, chroma * sin));
        return Math.Max(light.R, Math.Max(light.G, light.B));
    }

    private const int Steps = 10;

    private static double DarkSide(double hue)
    {
        var across = (hue / Math.Tau + 1) * Hues * Steps % (Hues * Steps);
        var column = (int)across;
        return dark[column] + (dark[column + 1] - dark[column]) * (across - column);
    }

    /// <summary>The chroma for each light where the first channel reaches zero, by hue, or less where that changes faster than <see cref="Slope"/>.</summary>
    private static double[] DarkSide()
    {
        const int count = Hues * Steps;
        var edge = new double[count];
        for (var column = 0; column < count; column++)
        {
            var (sin, cos) = Math.SinCos(column * Math.Tau / count);
            var (inside, outside) = (0d, 1d);
            for (var step = 1; step <= 200 && outside == 1; step++)
                if (Below(step / 200d)) outside = step / 200d; else inside = step / 200d;
            for (var i = 0; i < 30; i++)
            {
                var middle = (inside + outside) / 2;
                if (Below(middle)) outside = middle; else inside = middle;
            }
            edge[column] = inside;

            bool Below(double chroma)
            {
                var light = GradeSpaces.FromOklab(new(1, chroma * cos, chroma * sin));
                return Math.Min(light.R, Math.Min(light.G, light.B)) < 0;
            }
        }
        return [.. Enumerable.Range(0, count + 1).Select(column =>
            Enumerable.Range(-30 * Steps, 60 * Steps + 1).Min(away => edge[(column + away + count) % count] + Math.Abs(away) * Slope / Steps))];
    }

    /// <summary>The chroma of a colour whose hue was turned, from a hue that has up to <paramref name="from"/> to one that has up to <paramref name="to"/>. The most vivid
    /// colour of the first becomes the most vivid of the second, and the ones before it get closer without ever meeting. Where the new hue has as much
    /// room as the old one, nothing changes.</summary>
    internal static double Fit(double chroma, double from, double to, double untouched)
    {
        var knee = untouched * to;
        if (from <= to || chroma <= knee) return chroma;
        var (past, room, reach) = (chroma - knee, to - knee, from - knee);
        return room <= 0 ? 0 : knee + past / (1 + past * (1 / room - 1 / reach));
    }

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
