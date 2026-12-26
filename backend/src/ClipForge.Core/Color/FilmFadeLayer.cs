using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>An old print: black rises, white falls and the colour weakens. The middle grey and its contrast stay, because each end bends only its own half
/// (docs/index.html#cor-estilos).</summary>
internal sealed class FilmFadeLayer : GradeLayerType
{
    public override string Name => "film-fade";

    /// <summary>Past a quarter the half of the curve would stop rising.</summary>
    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["black"] = new(.08, 0, .2, "level"), ["white"] = new(.95, .8, 1, "level"), ["saturation"] = new(.85, 0, 1, "factor")
    });

    public override GradePixel? Compile(GradeLayer layer, GradeContext context)
    {
        var (black, white, saturation) = (Number(layer, "black"), 1 - Number(layer, "white"), Number(layer, "saturation"));
        if (black == 0 && white == 0 && saturation == 1) return null;
        double Faded(double x) => GradeStyling.Within(x, inside => inside < .5 ? inside + black * Part(1 - 2 * inside) : inside - white * Part(2 * inside - 1));
        return colour =>
        {
            var faded = new Rgb(Faded(colour.R), Faded(colour.G), Faded(colour.B));
            if (saturation == 1) return faded;
            var lab = GradeSpaces.ToOklab(GradeSpaces.Decode(faded));
            return GradeSpaces.Encode(GradeSpaces.FromOklab(new(lab.L, lab.A * saturation, lab.B * saturation)));
        };

        static double Part(double toEnd) => toEnd * toEnd;
    }
}
