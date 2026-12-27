using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>
/// The glow around strong lights on film: light crosses the emulsion, comes back from behind it and exposes the red layer once more
/// (docs/index.html#cor-halo-grao). Here are its numbers; whoever draws the picture makes these steps, in light and with no rounding to 8 bits:
/// <c>source = Source(colour)</c>, made small; <c>spread = Near × blur(source) + (1 - Near) × blur(source, Far times as wide)</c>;
/// and <c>light + (1 - light) × Amount(spread, channel)</c>, which never cuts a channel.
/// </summary>
public static class GradeHalation
{
    public const string Threshold = "threshold", Size = "size", Strength = "strength", Hue = "hue", Saturation = "saturation";

    /// <summary>The defaults are a starting point for whoever turned it on. On film the glow is smaller: a quarter to half a hundredth of the picture.</summary>
    public static IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        [Threshold] = new(.75, .3, .95, "level"), [Size] = new(.6, .2, 3, "% of the longer side"), [Strength] = new(35, 0, 100, "%"),
        [Hue] = new(50, 0, 360, "degrees"), [Saturation] = new(95, 0, 100, "%")
    });

    /// <summary>How much of the light is in the narrow glow. The rest makes the long tail that a single one does not have.</summary>
    public const double Near = .65;
    public const double Far = 2.5;
    /// <summary>The standard deviation of the glow in the small picture. Fewer points and it stops being round; more only cost time.</summary>
    private const double Spread = 4;
    /// <summary>The small picture never passes this, so a very small glow is drawn with a deviation below <see cref="Spread"/>.</summary>
    private const int Largest = 640;

    internal static double Number(GradeEffect halation, string name) => GradeEffects.Number(halation, Parameters, name);

    /// <summary>The longer side of the small picture. It depends on the size of the glow and not on the one of the recording, so 1080 and 4K spread the same light.</summary>
    public static int Side(GradeEffect halation) => (int)Math.Min(Largest, Math.Round(100 * Spread / Number(halation, Size)));

    /// <summary>The weights of the blur along a line of the small picture, the middle one in the centre. They add up to <see cref="KernelSum"/>. The same line along the two
    /// directions makes a round glow, which a recursive blur does not.</summary>
    public static IReadOnlyList<int> Kernel(GradeEffect halation)
    {
        var deviation = Number(halation, Size) / 100 * Side(halation);
        const int reach = 16;
        var weights = Enumerable.Range(-reach, 2 * reach + 1).Select(x => Math.Exp(-x * x / (2 * deviation * deviation))).ToArray();
        var total = weights.Sum();
        var whole = weights.Select(weight => (int)Math.Round(KernelSum * weight / total)).ToArray();
        whole[reach] += KernelSum - whole.Sum();
        return whole;
    }
    /// <summary>Times a sample of 16 bits it still fits 32 bits with a sign.</summary>
    public const int KernelSum = 32_000;

    /// <summary>The colour of the glow, in light, with its strongest channel at 1.</summary>
    public static Rgb Tint(GradeEffect halation)
    {
        var pure = Pure(Number(halation, Hue));
        return new Rgb(1, 1, 1).Mix(pure, Number(halation, Saturation) / 100);
    }

    /// <summary>The most vivid colour of a hue of OKLab: around the cube of BT.709 it always has one channel full and one empty.</summary>
    private static Rgb Pure(double hue)
    {
        static Rgb Edge(double at) => (int)at switch
        {
            0 => new(1, at, 0), 1 => new(2 - at, 1, 0), 2 => new(0, 1, at - 2), 3 => new(0, 4 - at, 1), 4 => new(at - 4, 0, 1), _ => new(1, 0, 6 - at)
        };
        static double Angle(Rgb light)
        {
            var lab = GradeSpaces.ToOklab(light);
            return Math.Atan2(lab.B, lab.A) / GradeStyling.Degree;
        }
        static double Turn(double degrees) => degrees - 360 * Math.Floor(degrees / 360);
        var red = Angle(new(1, 0, 0));
        var wanted = Turn(hue - red);
        // From red around to red the hue only grows.
        var (low, high) = (0d, 6d);
        for (var i = 0; i < 40; i++)
        {
            var middle = (low + high) / 2;
            if (Turn(Angle(Edge(middle)) - red) <= wanted) low = middle; else high = middle;
        }
        return Edge(Math.Min(low, 6 - 1e-9));
    }

    /// <summary>The light a colour gives to the glow, the same number in the three channels. What counts is the light of the glow's own colour: a white lamp makes a red
    /// glow and a blue one almost none, as on film, and a large blue surface does not turn pink.</summary>
    public static GradePixel Source(GradeEffect halation)
    {
        var (tint, threshold) = (Tint(halation), Number(halation, Threshold));
        var total = tint.R + tint.G + tint.B;
        return colour =>
        {
            var light = GradeSpaces.Decode(colour.Clip());
            var own = (tint.R * light.R + tint.G * light.G + tint.B * light.B) / total;
            // Up to white and not to a point near the threshold: a light that moves across it must not blink.
            var given = own * GradeSpaces.Smooth(threshold, 1, GradeSpaces.Encode(own));
            return new(given, given, given);
        };
    }

    /// <summary>The slope and the ceiling of <see cref="Amount"/>. A video cuts a lamp at white, so its light has to be multiplied to spread as it did; the ceiling keeps
    /// a window from filling the room.</summary>
    public static (double Gain, double Ceiling) Force(GradeEffect halation)
    {
        var part = Number(halation, Strength) / 100;
        return (6 * part, 1 - (1 - part) * (1 - part));
    }

    /// <summary>How much of the way to white one channel goes, from 0 to 1.</summary>
    /// <param name="tint">The channel in <see cref="Tint"/>.</param>
    public static double Amount(GradeEffect halation, double spread, double tint)
    {
        var (gain, ceiling) = Force(halation);
        return ceiling <= 0 ? 0 : tint * ceiling * (1 - Math.Exp(-gain / ceiling * spread));
    }
}
