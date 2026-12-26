using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <param name="Ninetynine">The error, in levels of 255, that 99% of the colours do not pass.</param>
/// <param name="Fits">True when one table is enough: at most 1 level in 99% of the colours and never more than 3.</param>
public sealed record GradeFit(double Ninetynine, double Worst)
{
    public bool Fits => Ninetynine <= 1 && Worst <= 3;
}

/// <summary>One table to make and to apply. The stages follow each other, and the values between them must not be rounded to 8 bits.</summary>
/// <param name="Part">Consecutive layers, with their keys.</param>
/// <param name="Size">The points of its table.</param>
public sealed record GradeStage(GradeDocument Part, int Size);

/// <summary>
/// How many tables a grade needs. Normally one, but an imported table has corners at its own points, and a table with other points cuts them: harmless
/// in a soft style, up to 20 levels wrong in a conversion with 25, 32 or 64 points (docs/index.html#cor-entrada).
/// </summary>
public static class GradeStages
{
    /// <summary>What folding this file into the table of the picture would cost.</summary>
    public static GradeFit Fold(CubeLut lut, double strength = 1, int size = GradeTable.DefaultSize, CancellationToken ct = default) =>
        Fold(colour => colour.Mix(lut.Sample(colour), strength), size, ct);

    /// <summary>The same for a whole grade without keys. The colours tried are always the same, so preview and render reach the same answer.</summary>
    public static GradeFit Fold(GradePixel exact, int size = GradeTable.DefaultSize, CancellationToken ct = default)
    {
        const int count = 20_000;
        var table = GradeTable.Bake(exact, size, ct: ct);
        var errors = new double[count];
        // The additive recurrence of Martin Roberts: it covers the cube evenly, with no luck involved.
        const double a = .8191725133961645, b = .6710436067037893, c = .5497004779019703;
        Parallel.For(0, count, new ParallelOptions { CancellationToken = ct }, i =>
        {
            var colour = new Rgb((.5 + a * i) % 1, (.5 + b * i) % 1, (.5 + c * i) % 1);
            var (one, two) = (exact(colour).Clip(), table.Sample(colour).Clip());
            errors[i] = 255 * Math.Max(Math.Abs(one.R - two.R), Math.Max(Math.Abs(one.G - two.G), Math.Abs(one.B - two.B)));
        });
        Array.Sort(errors);
        return new(errors[count * 99 / 100], errors[^1]);
    }

    /// <summary>
    /// The tables of a valid grade, in order. A grade with no imported table is always one. Otherwise it is one only if measuring shows that it fits;
    /// if not, each imported table is a stage of its own, with the number of points that repeats it. An animated grade is not measured frame by
    /// frame: there every imported table stays apart, so that the number of stages never changes in the middle of the video.
    /// </summary>
    /// <param name="find">The imported table of a SHA-256.</param>
    public static IReadOnlyList<GradeStage> Of(GradeDocument grade, Func<string, CubeLut?> find, CancellationToken ct = default)
    {
        var acting = grade.Layers.Where(Acts).ToArray();
        if (!acting.Any(IsLut) || !Grading.IsAnimated(grade) && Fold(Grading.Compile(Grading.At(grade, 0), CubeLut.Context(find)), ct: ct).Fits)
            return [new(grade, GradeTable.DefaultSize)];

        var stages = new List<GradeStage>();
        var together = new List<GradeLayer>();
        void Close()
        {
            if (together.Count > 0) stages.Add(new(grade with { Layers = [.. together] }, GradeTable.DefaultSize));
            together.Clear();
        }
        foreach (var layer in acting)
        {
            if (!IsLut(layer)) { together.Add(layer); continue; }
            Close();
            var lut = find(layer.Options!["table"]) ?? throw new ArgumentException($"Cor, camada {layer.Id}: a LUT não está neste computador. Importe o arquivo de novo.");
            stages.Add(new(grade with { Layers = [layer] }, lut.ExactSize()));
        }
        Close();
        return stages;
    }

    /// <summary>The same question as the one of <see cref="Grading.Compile"/>.</summary>
    internal static bool Acts(GradeLayer layer) => layer.Enabled && (layer.Strength != 0 || layer.Keys?.ContainsKey(Grading.Strength) == true);
    internal static bool IsLut(GradeLayer layer) => layer.Type == "lut";
}
