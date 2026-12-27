using System.Runtime.InteropServices;

namespace ClipForge.Core.Color;

/// <summary>A colour that moves, as one table a frame: how many points, which frames, and how the tables lie in the file that FFmpeg reads
/// (docs/index.html#cor-render). The render of the Edição and the program of the vertical ad both ask here, so the same animation is the same colour in both.</summary>
public static class GradeMotion
{
    /// <summary>FFmpeg takes one table a frame only as a picture whose side is a whole number: these are the levels 6 and 8 of <c>haldclut</c>, and 9, 10 and 11 for an
    /// imported table that moves, whose corners fall between the points of the others.</summary>
    private static readonly int[] Sizes = [36, 64], LutSizes = [.. Sizes, 81, 100, 121];

    /// <summary>The bytes of one table in 32-bit floats.</summary>
    public static long Bytes(int size) => 3L * sizeof(float) * size * size * size;

    /// <summary>The side, in pixels, of the picture that is one table.</summary>
    public static int Side(int size) => (int)Math.Round(Math.Pow(size, 1.5));

    /// <summary>Points on each side of the table of a grade: the fewest that are enough. An animated grade is measured whole, never by the stretch, so that a preview, a piece of
    /// an export, the whole export and every take of an ad draw the same colours.</summary>
    public static int Size(GradeDocument grade, Func<string, CubeLut?> find, CancellationToken ct = default)
    {
        if (!Grading.IsAnimated(grade)) return GradeStages.Size(grade);
        // Measured, not deduced from the names of the controls: a kind of layer added later chooses well by itself.
        var sizes = grade.Layers.Any(layer => layer.Enabled && GradeStages.IsLut(layer)) ? LutSizes : Sizes;
        var context = CubeLut.Context(find);
        var moments = GradeStages.Clocks(grade).Select(clock => Grading.Compile(Grading.At(grade, clock), context)).ToArray();
        return sizes[..^1].FirstOrDefault(size => moments.All(exact => Enough(exact, size, ct)), sizes[^1]);
    }

    /// <summary>True when 99 colours in a hundred stay within a level of 255 in each of two walks over the cube, of 20,000 and of 8,000 colours. Either walk alone calls some tables
    /// enough that the other refuses: in 3,998 random animated grades, 22 and 31 of them (26/12/2026). To refuse the same ones, the long walk alone would need a limit of 0.75%, and
    /// would make 155 tables larger.</summary>
    private static bool Enough(GradePixel exact, int size, CancellationToken ct)
    {
        var table = GradeTable.Bake(exact, size, ct: ct);
        return GradeStages.Compare(exact, table.Sample, ct).Ninetynine <= 1 && GradeStages.Compare(exact, table.Sample, ct, 8000, 0).Ninetynine <= 1;
    }

    /// <summary>The frames of a stretch that need a table: the first one, and each one where the colour is not the one of the frame before. A pause costs nothing.</summary>
    public static IEnumerable<long> Frames(GradeDocument grade, long clock, long count)
    {
        string? before = null;
        for (var frame = clock; frame < clock + count; frame++)
        {
            var now = Grading.Signature(Grading.At(grade, frame));
            if (now != before) yield return frame;
            before = now;
        }
    }

    /// <summary>The frame of each picture of the file, as an expression of <c>setpts</c> in a time base of one frame: pictures in a row differ by one frame, and each pause adds its length.</summary>
    public static string Times(IReadOnlyList<long> frames)
    {
        var runs = new List<(int First, long Shift)>();
        for (var index = 0; index < frames.Count; index++)
            if (frames[index] - frames[0] - index is var shift && (runs.Count == 0 || runs[^1].Shift != shift)) runs.Add((index, shift));
        return Tree(CollectionsMarshal.AsSpan(runs));

        // Balanced: FFmpeg refuses an expression a hundred levels deep.
        static string Tree(ReadOnlySpan<(int First, long Shift)> runs)
        {
            if (runs.Length == 1) return FormattableString.Invariant($"N+{runs[0].Shift}");
            var half = runs.Length / 2;
            return FormattableString.Invariant($"if(lt(N,{runs[half].First}),{Tree(runs[..half])},{Tree(runs[half..])})");
        }
    }

    /// <summary>The tables, one picture for each frame, with the planes in the order of FFmpeg: green, blue and red.</summary>
    /// <returns>The bytes of one picture at a time. The next one is written over them.</returns>
    public static IEnumerable<ReadOnlyMemory<byte>> Pictures(GradeDocument grade, IEnumerable<long> frames, int size, GradeContext? context, CancellationToken ct = default)
    {
        var bytes = new byte[Bytes(size)];
        foreach (var frame in frames)
        {
            Planes(GradeTable.Bake(Grading.At(grade, frame), size, context, ct: ct).Values.Span, MemoryMarshal.Cast<byte, float>(bytes.AsSpan()));
            yield return bytes;
        }

        static void Planes(ReadOnlySpan<float> values, Span<float> target)
        {
            var points = target.Length / 3;
            for (var index = 0; index < points; index++)
                (target[index], target[points + index], target[2 * points + index]) = (values[3 * index + 1], values[3 * index + 2], values[3 * index]);
        }
    }
}
