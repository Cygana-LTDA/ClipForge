using System.Numerics;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>
/// Film grain: one plate of noise made from a fixed seed, laid over the picture at another place on every frame (docs/index.html#cor-halo-grao). It is added to the
/// luma, and in colour also to the two chromas, in proportion to <see cref="Weight"/>. The clock is the frame of the sequence, so a stretch
/// drawn alone has the grain it has in the whole.
/// </summary>
public static class GradeGrain
{
    public const string Amount = "amount", Size = "size", Colour = "color", Shadows = "shadows", Midtones = "midtones", Highlights = "highlights";

    /// <summary>The defaults are a soft starting point: grain is the most expensive thing to compress.</summary>
    public static IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        [Amount] = new(25, 0, 100, "%"), [Size] = new(2.5, 1.5, 8, "px at 1080"), [Colour] = new(0, 0, 100, "%"),
        [Shadows] = new(70, 0, 100, "%"), [Midtones] = new(100, 0, 100, "%"), [Highlights] = new(50, 0, 100, "%")
    });

    /// <summary>How far the plate goes past the picture, to the right and down: the room for <see cref="Offset"/>.</summary>
    public const int Margin = 512;
    /// <summary>The value of the plate with no grain, and the distance from it that is one standard deviation. Three of them is the most a point has.</summary>
    public const int Middle = 128, Deviation = 32;
    /// <summary>The standard deviation of the strongest grain, from 0, black, to 1, white.</summary>
    public const double Strongest = .04;
    /// <summary>The chroma of three layers with grains of their own, next to their luma: from the matrix of BT.709.</summary>
    public const double Chroma = .85;
    /// <summary>The end of the range where the grain disappears. The strongest one, at three deviations, still does not reach black or white:
    /// nothing is cut, so the brightness of the picture does not move.</summary>
    private const double Ends = .15;

    internal static double Number(GradeEffect grain, string name) => GradeEffects.Number(grain, Parameters, name);

    public static bool Acts(GradeEffect? grain) => grain is { Enabled: true } && Number(grain, Amount) > 0 &&
        (Number(grain, Shadows) > 0 || Number(grain, Midtones) > 0 || Number(grain, Highlights) > 0);

    /// <summary>One standard deviation of the grain where its weight is 1, from 0, black, to 1, white.</summary>
    public static double Level(GradeEffect grain) => Strongest * Number(grain, Amount) / 100;

    /// <summary>The same for each chroma; 0 in black and white.</summary>
    public static double ChromaLevel(GradeEffect grain) => Level(grain) * Chroma * Number(grain, Colour) / 100;

    /// <summary>The amounts of the three zones, from 0 to 1, for whoever writes <see cref="Weight"/> in another language.</summary>
    public static (double Shadows, double Midtones, double Highlights) Zones(GradeEffect grain) =>
        (Number(grain, Shadows) / 100, Number(grain, Midtones) / 100, Number(grain, Highlights) / 100);

    /// <summary>How much of the grain a brightness takes.</summary>
    /// <param name="luma">From 0, black, to 1, white.</param>
    public static double Weight(GradeEffect grain, double luma)
    {
        var (shadows, midtones, highlights) = Zones(grain);
        var (dark, bright) = (1 - GradeSpaces.Smooth(.15, .5, luma), GradeSpaces.Smooth(.5, .85, luma));
        return (shadows * dark + highlights * bright + midtones * (1 - dark - bright)) * Math.Clamp(Math.Min(luma, 1 - luma) / Ends, 0, 1);
    }

    private const int Prime = 65_521;

    /// <summary>
    /// The corner of the plate that a frame starts from, always even and below <see cref="Margin"/>. Two of any four frames in a row are at least 66 points apart, or the
    /// grain would seem to slide. It is made only of additions, products and remainders below 2^53, because FFmpeg does the same sum in floating point.
    /// </summary>
    /// <param name="frame">Of the sequence, from 0.</param>
    public static (int X, int Y) Offset(long frame) =>
        // Four quarters of the margin, in the order (0,0), (1,1), (1,0), (0,1), and a place inside each one.
        (Margin / 2 * (int)((frame + 1) / 2 % 2) + Place(frame, 7919, 24_593), Margin / 2 * (int)(frame % 2) + Place(frame, 6007, 49_157));

    private static int Place(long frame, long step, long start)
    {
        var place = (frame % Prime * step + start) % Prime;
        return 2 * (int)(place * place % Prime * place % Prime * 96 / Prime);
    }

    /// <summary>The plate for a picture of this size, in <c>yuv420p</c>: a plane of luma and two of chroma with half the width and height. Without colour the chromas
    /// are flat. The noise joins itself at the edges, and each plane has exactly the average of <see cref="Middle"/>.</summary>
    /// <param name="threads">The most threads to use; the bytes are the same with any number.</param>
    public static byte[] Plate(GradeEffect grain, int width, int height, int? threads = null, CancellationToken ct = default)
    {
        if (width <= 0 || height <= 0 || width % 2 != 0 || height % 2 != 0) throw new ArgumentException("The picture needs even sides.");
        var (across, down) = (width + Margin, height + Margin);
        var plate = new byte[across * down * 3 / 2];
        // The width of a grain at half its height, on the picture of this size.
        var deviation = Number(grain, Size) * Math.Min(width, height) / 1080 / 2.355;
        Noise(plate.AsMemory(0, across * down), across, down, deviation, 1, threads, ct);
        var chroma = plate.AsMemory(across * down);
        if (Number(grain, Colour) == 0) chroma.Span.Fill(Middle);
        else
            for (var plane = 0; plane < 2; plane++)
                Noise(chroma.Slice(plane * across * down / 4, across * down / 4), across / 2, down / 2, deviation / 2, 2 + (ulong)plane, threads, ct);
        return plate;
    }

    private static void Noise(Memory<byte> plane, int width, int height, double deviation, ulong seed, int? threads, CancellationToken ct)
    {
        var options = new ParallelOptions { CancellationToken = ct, MaxDegreeOfParallelism = threads ?? -1 };
        var reach = Math.Max(1, (int)Math.Ceiling(3 * deviation));
        var kernel = Enumerable.Range(-reach, 2 * reach + 1).Select(x => (float)Math.Exp(-x * x / (2 * deviation * deviation))).ToArray();
        float[] raw = new float[width * height], blurred = new float[width * height];
        // Each row has its own seed, so the threads may take them in any order.
        Parallel.For(0, height, options, () => new float[width + 2 * reach], (y, _, line) =>
        {
            var state = (seed << 32) + (ulong)y;
            for (var x = 0; x < width; x++)
            {
                var bits = Next(ref state);
                // Four uniform numbers of 16 bits: close to a normal curve, and the blur brings it closer.
                line[reach + x] = (ushort)bits + (ushort)(bits >> 16) + (ushort)(bits >> 32) + (ushort)(bits >> 48) - 131_070f;
            }
            for (var i = 0; i < reach; i++) (line[i], line[reach + width + i]) = (line[width + i], line[reach + i]);
            var row = raw.AsSpan(y * width, width);
            for (var k = 0; k < kernel.Length; k++) Add(row, line.AsSpan(k, width), kernel[k]);
            return line;
        }, _ => { });
        Parallel.For(0, height, options, y =>
        {
            var row = blurred.AsSpan(y * width, width);
            for (var k = 0; k < kernel.Length; k++) Add(row, raw.AsSpan((y + k - reach + height) % height * width, width), kernel[k]);
        });

        // One after the other: a sum made by several threads depends on how they divide it.
        var (sum, squares) = (0d, 0d);
        foreach (var value in blurred) { sum += value; squares += (double)value * value; }
        var mean = sum / blurred.Length;
        var scale = Deviation / Math.Sqrt(squares / blurred.Length - mean * mean);
        Parallel.For(0, height, options, y =>
        {
            var target = plane.Span.Slice(y * width, width);
            var row = blurred.AsSpan(y * width, width);
            for (var x = 0; x < width; x++) target[x] = (byte)(Middle + Math.Clamp(Math.Round((row[x] - mean) * scale), -3 * Deviation, 3 * Deviation));
        });

        var bytes = plane.Span;
        var over = 0L;
        foreach (var value in bytes) over += value - Middle;
        // A few points in a million, one step each, spread evenly.
        for (long i = 0, count = Math.Abs(over); i < count; i++)
        {
            var at = (int)((i * 2 + 1) * bytes.Length / (2 * count));
            bytes[at] = (byte)(bytes[at] - Math.Sign(over));
        }
    }

    private static void Add(Span<float> target, ReadOnlySpan<float> source, float weight)
    {
        var x = 0;
        // A product and a sum, never fused: a processor with the joint instruction would round differently from one without it.
        for (var factor = new Vector<float>(weight); x <= target.Length - Vector<float>.Count; x += Vector<float>.Count)
            (new Vector<float>(target[x..]) + new Vector<float>(source[x..]) * factor).CopyTo(target[x..]);
        for (; x < target.Length; x++) target[x] += source[x] * weight;
    }

    /// <summary>SplitMix64, of Sebastiano Vigna (public domain). The generator of .NET may change between versions.</summary>
    private static ulong Next(ref ulong state)
    {
        var mixed = state += 0x9E3779B97F4A7C15;
        mixed = (mixed ^ (mixed >> 30)) * 0xBF58476D1CE4E5B9;
        mixed = (mixed ^ (mixed >> 27)) * 0x94D049BB133111EB;
        return mixed ^ (mixed >> 31);
    }
}
