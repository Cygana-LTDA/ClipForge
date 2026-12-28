namespace ClipForge.Core.Color;

/// <summary>How much chroma BT.709 has for a lightness and a hue, in OKLab. More saturation goes towards this limit and never past it, so
/// that a vivid colour keeps its hue and its detail instead of having a channel cut.</summary>
public static class GradeGamut
{
    private const int Hues = 360, Lights = 128;
    private static readonly double[] limits = Measure();
    private static readonly double[] peaks = Highest();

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

    /// <summary>The part of the chroma of the new hue that a turned colour may use as it is. Measured with turns up to 60°: less than this changes colours that fitted,
    /// and more than this leaves the vivid ones, which have to share what is left, too close to each other.</summary>
    private const double Untouched = .8;

    /// <summary>Past this turn, in radians, nothing of the pocket of the blue is left.</summary>
    private const double Pocket = 10 * Math.PI / 180;

    /// <summary>A colour that would lose chroma walks part of the way to the light where its new hue is most vivid: without it a bright yellow turned to orange becomes nearly
    /// white. The walk is <c>Walk</c> of the way for a loss without end and half of that for a loss of <c>HalfWay</c>, so that a pale colour, which has little to lose, keeps
    /// its light. Measured with turns up to 60°: with these two a brighter colour never becomes a darker one, and with a longer walk it does.</summary>
    private const double Walk = .8, HalfWay = .2;

    /// <summary>A turned colour that fits its new hue: the light and the chroma it gets, and the most chroma there is for them. A colour that has room keeps both.</summary>
    /// <param name="less">Saturation taken away at the same time, 1 when none is.</param>
    /// <param name="shown">The colour arrives inside the picture. One that does not keeps its excess, for a later layer to bring back.</param>
    internal static (double Light, double Chroma, double Limit) Turn(double light, double hue, double angle, double chroma, double less, bool shown)
    {
        var (from, to) = (Edge(light, hue), Edge(light, hue + angle));
        // The edge is where the picture ends for the first time. Next to the pure blue it begins again, up to 18% farther, and the blue of a logo is there. The new
        // hue gives that pocket back little by little, so that a turn close to zero is close to no turn.
        var pocket = 0d;
        if (shown && chroma > from) (from, pocket) = (chroma, (chroma - from) * Math.Max(0, 1 - Math.Abs(angle) / Pocket));
        double Room(double edge) => pocket == 0 ? edge : Math.Max(edge, Math.Min(chroma, edge + pocket));
        to = Room(to);
        chroma *= less;
        from *= less;
        var fitted = Fit(chroma, from, to);
        if (fitted == chroma) return (light, chroma, to);
        var lost = chroma - fitted;
        light += Walk * lost / (lost + HalfWay) * (Peak(hue + angle) - light);
        to = Room(Edge(light, hue + angle));
        return (light, Fit(chroma, from, to), to);
    }

    /// <summary>The lightness where a hue has the most vivid of its colours.</summary>
    private static double Peak(double hue)
    {
        var across = (hue / Math.Tau + 1) * Hues % Hues;
        var column = (int)across;
        return peaks[column] + (peaks[column + 1] - peaks[column]) * (across - column);
    }

    private static double[] Highest()
    {
        var found = new double[Hues + 1];
        for (var column = 0; column <= Hues; column++)
        {
            var hue = column * Math.Tau / Hues;
            // Two straight sides meet there: the coarse best, and then a finer search between its neighbours.
            var best = Enumerable.Range(1, Lights - 1).MaxBy(row => limits[row * (Hues + 1) + column]) / (double)Lights;
            found[column] = Enumerable.Range(-16, 33).Select(step => best + step / (16d * Lights)).MaxBy(light => Edge(light, hue));
        }
        return found;
    }

    /// <summary>The chroma of a colour whose hue was turned, from a hue that has up to <paramref name="from"/> to one that has up to <paramref name="to"/>. The most vivid
    /// colour of the first becomes the most vivid of the second, and the ones before it get closer without ever meeting. Where the new hue has as much
    /// room as the old one, nothing changes.</summary>
    internal static double Fit(double chroma, double from, double to)
    {
        var knee = Untouched * to;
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
