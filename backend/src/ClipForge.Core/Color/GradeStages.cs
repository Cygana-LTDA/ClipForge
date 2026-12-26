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

    /// <summary>The points a table of this grade needs: 129 with a conversion of the recording in it, 65 without. Near white the screen has almost no colour left, so
    /// the edge of its gamut turns sharply there, and one step of a table of 65 in Log covers more light than the same step in HLG.</summary>
    public static int Size(GradeDocument grade) => grade.Layers.Any(layer => Acts(layer) && IsConversion(layer)) ? GradeTable.MaxSize : GradeTable.DefaultSize;

    /// <summary>
    /// The tables of a valid grade, in order, each with its number of points. Normally one. An imported table is a stage of its own unless measuring shows that it
    /// folds into the others. An animated grade is not measured frame by frame: there every imported table stays apart, so that the number of
    /// stages never changes in the middle of the video, and so does a conversion that stands still, whose 129 points would be made again on every frame.
    /// </summary>
    /// <param name="find">The imported table of a SHA-256.</param>
    public static IReadOnlyList<GradeStage> Of(GradeDocument grade, Func<string, CubeLut?> find, CancellationToken ct = default)
    {
        var acting = grade.Layers.Where(Acts).ToArray();
        var animated = Grading.IsAnimated(grade);
        bool Still(GradeLayer layer) => IsConversion(layer) && !Grading.IsAnimated(grade with { Layers = [layer] });
        var whole = animated ? !acting.Any(IsLut) && !acting.Any(Still)
            : !acting.Any(IsLut) || Fold(Grading.Compile(grade, CubeLut.Context(find)), Size(grade), ct).Fits;
        if (whole) return [new(grade, Size(grade))];

        var stages = new List<GradeStage>();
        var together = new List<GradeLayer>();
        void Close()
        {
            if (together.Count == 0) return;
            var part = grade with { Layers = [.. together] };
            stages.Add(new(part, Size(part)));
            together.Clear();
        }
        foreach (var layer in acting)
        {
            if (IsLut(layer))
            {
                Close();
                var lut = find(layer.Options!["table"]) ?? throw new ArgumentException($"Cor, camada {layer.Id}: a LUT não está neste computador. Importe o arquivo de novo.");
                stages.Add(new(grade with { Layers = [layer] }, lut.ExactSize()));
                continue;
            }
            together.Add(layer);
            if (animated && Still(layer)) Close();
        }
        Close();
        return stages;
    }

    /// <summary>The same question as the one of <see cref="Grading.Compile"/>.</summary>
    internal static bool Acts(GradeLayer layer) => layer.Enabled && (layer.Strength != 0 || layer.Keys?.ContainsKey(Grading.Strength) == true);
    internal static bool IsConversion(GradeLayer layer) => layer.Type is "hdr" or "log";
    internal static bool IsLut(GradeLayer layer) => layer.Type == "lut";
}
