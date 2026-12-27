using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>One brown over the picture without its colours. <c>soft</c> keeps the brightness, with black and white neutral; <c>classic</c> is the matrix of the
/// W3C, the one of the browsers, which brightens and yellows the white (docs/index.html#cor-estilos).</summary>
internal sealed class SepiaLayer : GradeLayerType
{
    private const string Soft = "soft", Classic = "classic";
    private const double FullTint = .12, Ends = .3;
    /// <summary>https://www.w3.org/TR/filter-effects-1/#sepiaEquivalent with amount 1, on coded values. Its amount is the strength of the layer.</summary>
    private static readonly GradeMatrix matrix = new(.393, .769, .189, .349, .686, .168, .272, .534, .131);

    public override string Name => "sepia";

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["hue"] = new(70, 30, 110, "deg"), ["amount"] = new(50, 0, 100, "percent")
    });

    /// <summary>The first word is what an absent option means.</summary>
    public override IReadOnlyDictionary<string, GradeOptionSpec> Options { get; } = new Dictionary<string, GradeOptionSpec> { ["style"] = new([Soft, Classic], Soft) }.AsReadOnly();

    public override void Validate(GradeLayer layer)
    {
        if (IsClassic(layer) && (layer.Values?.Count > 0 || layer.Keys?.Keys.Any(name => name != Grading.Strength) == true))
            throw EditRefusal.Of(EditRefusal.ClassicSepia, "a sépia clássica é uma conta fixa e só tem força. Tire hue e amount ou use style soft.");
    }

    public override GradePixel Compile(GradeLayer layer, GradeContext context)
    {
        if (IsClassic(layer)) return matrix.Times;
        var (b, a) = Math.SinCos(Number(layer, "hue") * GradeStyling.Degree);
        var tint = FullTint * Number(layer, "amount") / 100;
        return colour =>
        {
            var light = GradeSpaces.Decode(colour);
            var (tone, dark) = (GradeStyling.Tone(light), GradeSpaces.ToOklab(light).L);
            var part = tint * GradeSpaces.Smooth(0, Ends, tone) * (1 - GradeSpaces.Smooth(1 - Ends, 1, tone));
            return GradeSpaces.Encode(GradeStyling.Fit(default, new(dark, a * part, b * part)));
        };
    }

    private static bool IsClassic(GradeLayer layer) => layer.Options?.GetValueOrDefault("style") == Classic;
}
