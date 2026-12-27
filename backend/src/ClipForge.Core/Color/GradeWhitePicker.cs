using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>The inverse of <see cref="GradeWhite"/>, for a dropper: which temperature and tint turn a patch that should be grey into grey
/// (docs/index.html#cor-tela). The document keeps the two numbers, so the correction stays editable.</summary>
public static class GradeWhitePicker
{
    /// <summary>Past this the sensor clipped a channel and the colour of the patch is lost.</summary>
    private const double Brightest = .985;
    /// <summary>Below this luminance, in light, the patch is mostly noise.</summary>
    private const double Darkest = .003;

    /// <param name="patch">Coded colours of the picture as it was recorded, 0 to 1.</param>
    /// <param name="layerId">The correction that receives the two numbers. The patch crosses the layers that come before it.</param>
    /// <param name="clock">Frame of the clock of the keys.</param>
    /// <exception cref="ArgumentException">With the reason in Portuguese. A patch out of reach is refused, never brought to the nearest number.</exception>
    public static (double Temperature, double Tint) Pick(IReadOnlyCollection<Rgb> patch, GradeDocument grade, string layerId, double clock, GradeContext? context = null)
    {
        if (patch.Count == 0) throw new ArgumentException("Conta-gotas: aponte para dentro da imagem.");
        if (patch.Any(colour => !Inside(colour.R) || !Inside(colour.G) || !Inside(colour.B)))
            throw new ArgumentException("Conta-gotas: as cores vão de 0 a 1.");
        if (Mean(patch) is var recorded && Math.Max(recorded.R, Math.Max(recorded.G, recorded.B)) > Brightest)
            throw new ArgumentException("Este ponto está estourado e perdeu a cor. Escolha um cinza ou um branco com detalhe.");
        var before = Before(grade, layerId, clock, context);
        // The mean is taken in light, where the camera added it up.
        var arrived = patch.Select(colour => GradeSpaces.Decode(before(colour))).ToArray();
        var light = Mean(arrived);
        if (GradeSpaces.Luminance(light) < Darkest) throw new ArgumentException("Este ponto é escuro demais para ler o branco. Escolha um cinza ou um branco mais claro.");
        return Solve(light) ?? throw new ArgumentException("Este ponto tem cor demais para ser um branco. Escolha algo que devia ser cinza ou branco na cena.");

        static bool Inside(double value) => value is >= 0 and <= 1;
    }

    private static Rgb Mean(IReadOnlyCollection<Rgb> patch) => new(patch.Average(colour => colour.R), patch.Average(colour => colour.G), patch.Average(colour => colour.B));

    /// <summary>What the picture went through when it reaches the layer.</summary>
    private static GradePixel Before(GradeDocument grade, string layerId, double clock, GradeContext? context)
    {
        var index = grade.Layers.ToList().FindIndex(layer => layer.Id == layerId);
        if (index < 0) throw EditRefusal.Of(EditRefusal.LayerMissing, $"Cor: a camada {layerId} não está neste ajuste.");
        if (grade.Layers[index].Type != "adjust") throw new ArgumentException("O conta-gotas escreve temperatura e matiz, que só existem numa camada adjust.");
        var before = grade.Layers.Take(index).ToArray();
        if (grade.Layers[index].Input == GradeBlend.Base) before = before[..GradeStages.Base(before)];
        // Nobody here knows on which side of a mask the patch is. The white comes before the corrections of a part of the picture, so what is left out is almost always nothing.
        return Grading.Compile(Grading.At(grade with { Layers = [.. before.Where(layer => !GradeSteps.IsPlaced(layer))] }, clock), context);
    }

    /// <summary>The numbers whose white is the colour of this light, or null when they are out of the range of the controls.</summary>
    internal static (double Temperature, double Tint)? Solve(Rgb light)
    {
        if (Chromaticity(GradeMatrix.Xyz.Times(light)) is not { } white) return null;
        // Tint walks at a right angle to the locus, so the temperature is where the rest of the way has nothing along it. What is left along
        // it falls all over the range as the temperature grows, and halving the range always arrives.
        var (low, high) = (-100d, 100d);
        if (Way(low).Along < 0 || Way(high).Along > 0) return null;
        for (var step = 0; step < 60; step++)
        {
            var middle = (low + high) / 2;
            if (Way(middle).Along > 0) low = middle; else high = middle;
        }
        var temperature = (low + high) / 2;
        var tint = 100 * Way(temperature).Across;
        return Math.Abs(tint) <= 100 ? (Math.Round(temperature, 1) + 0d, Math.Round(tint, 1) + 0d) : null;

        // From the white of a temperature to this one, in units of the whole reach of the tint.
        (double Along, double Across) Way(double at)
        {
            var (from, full) = (Chromaticity(GradeWhite.Source(at, 0))!.Value, Chromaticity(GradeWhite.Source(at, 100))!.Value);
            var (acrossU, acrossV) = (full.U - from.U, full.V - from.V);
            var (u, v, size) = (white.U - from.U, white.V - from.V, acrossU * acrossU + acrossV * acrossV);
            return ((v * acrossU - u * acrossV) / size, (u * acrossU + v * acrossV) / size);
        }
    }

    /// <summary>CIE 1960 uv, the space where <see cref="GradeWhite"/> walks.</summary>
    private static (double U, double V)? Chromaticity(Rgb xyz) => xyz.R + 15 * xyz.G + 3 * xyz.B is > 0 and var sum ? (4 * xyz.R / sum, 6 * xyz.G / sum) : null;
}
