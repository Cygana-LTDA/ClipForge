using System.Globalization;

namespace ClipForge.Core.Color;

/// <summary>A grade without keys as a table of colours: what FFmpeg and the browser apply, so that the formulas exist only here.</summary>
public sealed class GradeTable
{
    /// <summary>With 65, a table differs from the exact colour by at most one level in 255 for 99% of the colours (docs/index.html#cor).</summary>
    public const int DefaultSize = 65;
    public const int MinSize = 2, MaxSize = 129;

    private readonly float[] values;
    public int Size { get; }
    /// <summary>Red, green and blue of each point, red changing first and blue last, as in a <c>.cube</c>. Not clipped: a value past 0 or 1 has to pass
    /// through the interpolation as it is, and whoever writes the picture clips it. An integer format must clip it on the way in.</summary>
    public ReadOnlyMemory<float> Values => values;

    private GradeTable(int size, float[] values) => (Size, this.values) = (size, values);

    /// <param name="threads">The most threads to use; null leaves it to the machine.</param>
    /// <exception cref="ArgumentException">The grade still has keys: ask for <see cref="Grading.At"/> of a frame first.</exception>
    public static GradeTable Bake(GradeDocument grade, int size = DefaultSize, GradeContext? context = null, GradeLayerTypes? types = null,
        int? threads = null, CancellationToken ct = default) => Bake(Grading.Compile(grade, context, types), size, threads, ct);

    public static GradeTable Bake(GradePixel pixel, int size = DefaultSize, int? threads = null, CancellationToken ct = default)
    {
        if (size is < MinSize or > MaxSize) throw new ArgumentOutOfRangeException(nameof(size), size, $"Use de {MinSize} a {MaxSize} pontos.");
        var values = new float[3 * size * size * size];
        double last = size - 1;
        Parallel.For(0, size, new ParallelOptions { CancellationToken = ct, MaxDegreeOfParallelism = threads ?? -1 }, blue =>
        {
            var at = 3 * blue * size * size;
            for (var green = 0; green < size; green++)
            {
                ct.ThrowIfCancellationRequested();
                for (var red = 0; red < size; red++)
                {
                    var colour = pixel(new(red / last, green / last, blue / last));
                    values[at++] = (float)colour.R;
                    values[at++] = (float)colour.G;
                    values[at++] = (float)colour.B;
                }
            }
        });
        return new(size, values);
    }

    /// <summary>The colour the table gives, by the same tetrahedra as FFmpeg's <c>lut3d</c>. The input is clipped to 0 to 1, the output is not.</summary>
    public Rgb Sample(Rgb colour)
    {
        var (red, green, blue) = (Place(colour.R), Place(colour.G), Place(colour.B));
        var (r, g, b) = (red.Part, green.Part, blue.Part);
        var origin = 3 * ((blue.Cell * Size + green.Cell) * Size + red.Cell);
        var (stepR, stepG, stepB) = (red.Step * 3, green.Step * 3 * Size, blue.Step * 3 * Size * Size);
        // From black to white of the cell, one side at a time, the channel that advanced most going first.
        var (first, second, big, middle, small) = r > g
            ? g > b ? (stepR, stepR + stepG, r, g, b) : r > b ? (stepR, stepR + stepB, r, b, g) : (stepB, stepB + stepR, b, r, g)
            : b > g ? (stepB, stepB + stepG, b, g, r) : b > r ? (stepG, stepG + stepB, g, b, r) : (stepG, stepG + stepR, g, r, b);
        return new(Along(0), Along(1), Along(2));

        double Along(int channel) => values[origin + channel] * (1 - big) + values[origin + first + channel] * (big - middle) +
            values[origin + second + channel] * (middle - small) + values[origin + stepR + stepG + stepB + channel] * small;
    }

    private (int Cell, int Step, double Part) Place(double value)
    {
        var at = Math.Clamp(value, 0, 1) * (Size - 1);
        var cell = (int)at;
        return (cell, cell == Size - 1 ? 0 : 1, at - cell);
    }

    /// <summary>The table as the text of a <c>.cube</c>, with a point as decimal separator and LF on every machine.</summary>
    public void WriteCube(TextWriter writer, CancellationToken ct = default)
    {
        writer.Write(string.Create(CultureInfo.InvariantCulture, $"LUT_3D_SIZE {Size}\n"));
        Span<char> line = stackalloc char[160];
        for (var i = 0; i < values.Length;)
        {
            if (i % (3 * Size) == 0) ct.ThrowIfCancellationRequested();
            var length = 0;
            for (var channel = 0; channel < 3; channel++, i++)
            {
                // Zero is added so that a tiny negative does not become "-0.000000".
                (MathF.Round(values[i], 6) + 0f).TryFormat(line[length..], out var written, "F6", CultureInfo.InvariantCulture);
                length += written;
                line[length++] = channel == 2 ? '\n' : ' ';
            }
            writer.Write(line[..length]);
        }
    }

    public string ToCube(CancellationToken ct = default)
    {
        using var writer = new StringWriter(CultureInfo.InvariantCulture);
        WriteCube(writer, ct);
        return writer.ToString();
    }
}
