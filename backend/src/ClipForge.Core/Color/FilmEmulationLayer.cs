using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>
/// A picture taken on a negative and printed, computed in density, as film works (docs/index.html#cor-estilos). It is this program's own small model, inspired by
/// film: no real stock was measured, and no name or text may say otherwise. Light → density of the negative → light of the enlarger → density of the print →
/// light, for each of the three colours. At exposure 0, black, white and 18% grey come out neutral and where they were.
/// </summary>
internal sealed class FilmEmulationLayer : GradeLayerType
{
    private const double Grey = .18;
    /// <summary>Light scattered in the lens. Without it the logarithm goes to infinity at black, where no table could follow.</summary>
    private const double Flare = .004;
    /// <summary>Greatest density and slope of the negative, whose straight part is long, and the same for the print, whose straight part is short.</summary>
    private const double NegativeDensity = 3, NegativeSlope = .6, PrintDensity = 2.4, PrintSlope = 1.14;
    /// <summary>How much more of the curve the red takes, and the blue less, at a crossover of 100. Both ends of the picture then lean to opposite colours.</summary>
    private const double Crossing = .35;
    /// <summary>What is added to the density of a pure colour at 100.</summary>
    private const double Deepening = .5;

    private static readonly double filter = Filter(), black = Raw(0), scale = 1 / (Raw(1) - Raw(0));

    public override string Name => "film-emulation";

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["exposure"] = new(0, -2, 2, "stops"), ["contrast"] = new(20, 0, 100, "percent"),
        ["crossover"] = new(25, -100, 100, "percent"), ["density"] = new(5, 0, 100, "percent")
    });

    public override GradePixel? Compile(GradeLayer layer, GradeContext context)
    {
        var (contrast, crossover) = (Number(layer, "contrast") / 100, Crossing * Number(layer, "crossover") / 100);
        var exposure = Math.Pow(2, Number(layer, "exposure"));
        var deep = 1 + Deepening * Number(layer, "density") / 100;
        if (exposure == 1 && contrast == 0 && crossover == 0 && deep == 1) return null;
        return colour =>
        {
            var light = GradeSpaces.Decode(colour);
            var print = new Rgb(Print(Lit(light.R), contrast + crossover), Print(Lit(light.G), contrast), Print(Lit(light.B), contrast - crossover));
            // More dye takes light from the weaker channels and never adds any to the strongest: a vivid colour gets darker, not brighter.
            var most = Math.Max(print.R, Math.Max(print.G, print.B));
            if (deep != 1 && most > 0) print = new(Deep(print.R), Deep(print.G), Deep(print.B));
            return GradeSpaces.Encode(print);

            // A negative that gets too much light has no more silver to turn, so more exposure stops at white; less exposure darkens white like the rest.
            double Lit(double channel) => exposure <= 1 || channel <= 0 ? channel * exposure : channel * exposure / (1 + channel * (exposure - 1));
            double Deep(double channel) => channel <= 0 ? channel : most * Math.Pow(channel / most, deep);
        };
    }

    /// <param name="part">How much of the density comes from the film, the rest being the one of the recording: at 0 the tones stay, at 1 the whole curve acts.
    /// The recording already has the contrast of a camera, and the whole curve on top of it is harsh.</param>
    private static double Print(double light, double part)
    {
        if (light <= 0 || part == 0) return light;
        // A tint of the layer before leaves channels with a light of 1e-19. There the curve and its black are the same number, and a negative part of zero is
        // infinite. The curve is straight long before that, so the relation between the two is read where it still can be.
        var read = Math.Max(light, 1e-9);
        return light * Math.Pow((Raw(read) - black) * scale / read, part);
    }

    private static double Raw(double light) => Raw(light, filter);
    private static double Raw(double light, double filter)
    {
        var negative = NegativeDensity / (1 + Math.Pow((light + Flare) / (Grey + Flare), -NegativeSlope));
        return Math.Pow(10, -PrintDensity / (1 + Math.Pow(10, -PrintSlope * (filter - negative))));
    }

    /// <summary>The filter of the enlarger that keeps the grey where it was, found by halves because black and white move with it.</summary>
    private static double Filter()
    {
        var (low, high) = (0d, NegativeDensity);
        for (var i = 0; i < 60; i++)
        {
            var middle = (low + high) / 2;
            if ((Raw(Grey, middle) - Raw(0, middle)) / (Raw(1, middle) - Raw(0, middle)) > Grey) low = middle; else high = middle;
        }
        return low;
    }
}
