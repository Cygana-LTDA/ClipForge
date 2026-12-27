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
public sealed record GradeStage(GradeDocument Part, int Size)
{
    /// <summary>The table of the whole stage, when measuring already made it, so that a drag does not pay for it twice. Null in all the others. It has the
    /// points of the measure: whoever asks for another <see cref="Size"/> makes its own.</summary>
    public GradeTable? Made { get; init; }
}

/// <summary>
/// How many tables a grade needs. Normally one, but an imported table has corners at its own points, and a table with other points cuts them: harmless
/// in a soft style, up to 20 levels wrong in a conversion with 25, 32 or 64 points (docs/index.html#cor-entrada).
/// </summary>
public static class GradeStages
{
    /// <summary>What folding this file into the table of the picture would cost.</summary>
    public static GradeFit Fold(CubeLut lut, double strength = 1, int size = GradeTable.DefaultSize, CancellationToken ct = default) =>
        Fold(colour => colour.Mix(lut.Sample(colour), strength), size, ct);

    /// <summary>The same for a whole grade at one frame. The colours tried are always the same, so preview and render reach the same answer.</summary>
    public static GradeFit Fold(GradePixel exact, int size = GradeTable.DefaultSize, CancellationToken ct = default) => Fold(exact, size, out _, ct);

    private static GradeFit Fold(GradePixel exact, int size, out GradeTable table, CancellationToken ct)
    {
        var made = table = GradeTable.Bake(exact, size, ct: ct);
        return Compare(exact, made.Sample, ct);
    }

    /// <param name="count">How many colours are tried.</param>
    /// <param name="start">Where the walk over the cube starts.</param>
    internal static GradeFit Compare(GradePixel exact, GradePixel made, CancellationToken ct, int count = 20_000, double start = .5)
    {
        var errors = new double[count];
        // The additive recurrence of Martin Roberts: it covers the cube evenly, with no luck involved.
        const double a = .8191725133961645, b = .6710436067037893, c = .5497004779019703;
        Parallel.For(0, count, new ParallelOptions { CancellationToken = ct }, i =>
        {
            var colour = new Rgb((start + a * i) % 1, (start + b * i) % 1, (start + c * i) % 1);
            var (one, two) = (exact(colour).Clip(), made(colour).Clip());
            errors[i] = 255 * Math.Max(Math.Abs(one.R - two.R), Math.Max(Math.Abs(one.G - two.G), Math.Abs(one.B - two.B)));
        });
        Array.Sort(errors);
        return new(errors[count * 99 / 100], errors[^1]);
    }

    /// <summary>The points a table of this grade needs: 129 with a conversion of the recording in it, 65 without. Near white the screen has almost no colour left, so
    /// the edge of its gamut turns sharply there, and one step of a table of 65 in Log covers more light than the same step in HLG.</summary>
    public static int Size(GradeDocument grade) => grade.Layers.Any(layer => IsConversion(layer) && Grading.Acts(layer, grade.MathVersion)) ? GradeTable.MaxSize : GradeTable.DefaultSize;

    /// <summary>
    /// The tables of a valid grade, in order, each with its number of points. Normally one. An imported table is a stage of its own unless measuring shows that it
    /// folds into the others. An animated grade is not measured frame by frame: there every imported table stays apart, so that the number of
    /// stages never changes in the middle of the video, and so does a conversion that stands still, whose 129 points would be made again on every frame.
    /// What a layer with <c>input: base</c> reads has to enter its own table: from the first layer after a conversion to the last one that reads that base, nothing is divided.
    /// </summary>
    /// <remarks>Between two stages the values are cut to 0–1, which is all a table covers. When a later layer would bring back what went past these ends,
    /// everything after the conversions stays in one table.</remarks>
    /// <param name="find">The imported table of a SHA-256.</param>
    public static IReadOnlyList<GradeStage> Of(GradeDocument grade, Func<string, CubeLut?> find, CancellationToken ct = default)
    {
        var acting = grade.Layers.Where(layer => Grading.Acts(layer, grade.MathVersion)).ToArray();
        var animated = Grading.IsAnimated(grade);
        bool Still(GradeLayer layer) => IsConversion(layer) && !Grading.IsAnimated(grade with { Layers = [layer] });
        GradeTable? made = null;
        var whole = animated ? !acting.Any(IsLut) && !acting.Any(Still)
            // Keys that move nothing, as the first one of an animation always is, are the number they hold.
            : !acting.Any(IsLut) || Fold(Grading.Compile(Grading.At(grade, 0), CubeLut.Context(find)), Size(grade), out made, ct).Fits;
        if (whole) return [new(grade, Size(grade)) { Made = made }];

        var first = acting.TakeWhile(IsConversion).Count();
        // Two bases never cross: the first ends where a technical table makes the other.
        var readers = Enumerable.Range(0, acting.Length).Where(index => acting[index].Input == GradeBlend.Base)
            .GroupBy(index => Base(acting[..index]), (from, them) => (From: from, To: them.Last()))
            // Without an imported table inside, what reads the base is never divided anyway.
            .Where(range => range.To > range.From && acting[range.From..(range.To + 1)].Any(IsLut)).ToArray();
        var stages = Divide(grade, acting, animated ? Still : _ => false, readers, find, ct);
        if (stages.Count == 1 || !acting.Skip(first).Any(IsLut)) return stages;
        var context = CubeLut.Context(find);
        var clocks = animated ? Clocks(grade) : [0];
        return clocks.All(clock =>
        {
            var parts = stages.Select(stage => Grading.Compile(Grading.At(stage.Part, clock), context)).ToArray();
            return Compare(Grading.Compile(Grading.At(grade, clock), context), colour => parts.Aggregate(colour, (now, part) => part(now.Clip())), ct).Fits;
        }) ? stages : Divide(grade, acting, animated ? Still : _ => false, [(first, acting.Length - 1)], find, ct);
    }

    /// <summary>Up to five moments of an animated grade, from its first key to its last: the ones that a measure of the whole of it looks at.</summary>
    public static IReadOnlyList<long> Clocks(GradeDocument grade)
    {
        var keys = grade.Layers.Where(layer => layer.Enabled).SelectMany(layer => layer.Keys?.Values ?? []).SelectMany(points => points)
            .Select(point => point.Frame).Distinct().Order().ToArray();
        var count = Math.Min(5, keys.Length);
        return [.. Enumerable.Range(0, count).Select(index => keys[index * (keys.Length - 1) / Math.Max(1, count - 1)])];
    }

    /// <param name="alone">The conversions that take a table of their own.</param>
    /// <param name="ranges">The layers from the first to the last of each share a table. Outside of them each may have its own.</param>
    private static List<GradeStage> Divide(GradeDocument grade, GradeLayer[] acting, Func<GradeLayer, bool> alone, (int From, int To)[] ranges,
        Func<string, CubeLut?> find, CancellationToken ct)
    {
        var stages = new List<GradeStage>();
        var together = new List<GradeLayer>();
        void Close()
        {
            if (together.Count == 0) return;
            var part = grade with { Layers = [.. together] };
            stages.Add(new(part, part.Layers.Any(IsLut) ? Points(part, find, ct) : Size(part)));
            together.Clear();
        }
        for (var index = 0; index < acting.Length; index++)
        {
            var layer = acting[index];
            var inside = ranges.Any(range => index >= range.From && index <= range.To);
            // Right after the conversions, the picture that enters the table is the base.
            if (ranges.Any(range => index == range.From) || !inside && IsLut(layer)) Close();
            together.Add(layer);
            if (ranges.Any(range => index == range.To) || !inside && (IsLut(layer) || alone(layer))) Close();
        }
        Close();
        return stages;
    }

    /// <summary>The points of a table with an imported one inside. By itself, or mixed by its strength, the points that repeat it are exact. A blend draws a curve
    /// between them, and other layers have their own: there, the fewest points that keep the corners of the file and measure well.</summary>
    /// <remarks>A stage that moves is made with the sizes that its renderer has, and is measured there.</remarks>
    private static int Points(GradeDocument part, Func<string, CubeLut?> find, CancellationToken ct)
    {
        var steps = part.Layers.Where(IsLut).Select(layer => (find(layer.Options!["table"]) ?? throw Missing(layer.Id)).ExactSize() - 1).Distinct().ToArray();
        if (part.Layers is [var only] && GradeBlend.Of(only.Blend) is null) return steps[0] + 1;
        if (Grading.IsAnimated(part)) return GradeTable.DefaultSize;
        var exact = Grading.Compile(Grading.At(part, 0), CubeLut.Context(find));
        var (best, least) = (GradeTable.MaxSize, double.MaxValue);
        foreach (var size in steps.SelectMany(step => new[] { ((GradeTable.DefaultSize - 2) / step + 1) * step + 1, (GradeTable.MaxSize - 1) / step * step + 1 })
            .Append(GradeTable.DefaultSize).Append(GradeTable.MaxSize).Where(size => size is >= GradeTable.DefaultSize and <= GradeTable.MaxSize).Distinct().Order())
        {
            var fit = Fold(exact, size, ct);
            if (fit.Fits) return size;
            if (fit.Ninetynine < least) (best, least) = (size, fit.Ninetynine);
        }
        return best;
    }

    internal static ArgumentException Missing(string layerId) => EditRefusal.OfLayer(EditRefusal.LutMissing, layerId, "a LUT não está neste computador. Importe o arquivo de novo.");

    internal static bool IsConversion(GradeLayer layer) => layer.Type is "hdr" or "log";
    internal static bool IsLut(GradeLayer layer) => layer.Type == "lut";
    /// <summary>An imported table that converts the recording. It may stand anywhere in the list, but like the formulas it takes the whole picture.</summary>
    internal static bool IsTechnical(GradeLayer layer) => IsLut(layer) && layer.Options?.GetValueOrDefault("role") == LutLayer.Technical;
    /// <summary>It takes the place of a conversion: before the adjustments and over the whole picture. Whether it converts a recording is <see cref="GradeConversion.Of"/>.</summary>
    public static bool Converts(GradeLayer layer, GradeLayerTypes? types = null) => IsTechnical(layer) || (types ?? GradeLayerTypes.Default).TryGet(layer.Type, out var type) && type.First;

    /// <summary>How many of these layers make the picture that <c>input: base</c> reads in a layer right after them: up to the last one that converts the recording. A
    /// picture in Log or in HDR is no original to go back to, so a technical table gives a new base, with what was corrected before it.</summary>
    internal static int Base(IReadOnlyList<GradeLayer> before, GradeLayerTypes? types = null)
    {
        for (var index = before.Count; index > 0; index--) if (Grading.On(before[index - 1]) && Converts(before[index - 1], types)) return index;
        return 0;
    }
}
