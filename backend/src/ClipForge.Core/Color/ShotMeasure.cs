namespace ClipForge.Core.Color;

/// <summary>One reduced frame of a shot, already in ordinary colour (coded BT.709, after any conversion of HDR or Log).</summary>
/// <param name="Rgb">Three bytes a pixel, row by row, with no padding: the <c>rgb24</c> of FFmpeg.</param>
/// <param name="Weights">One byte a pixel, 0 left out and 255 counted in full: a mask of skin, of a person or of a region. Null counts everything.</param>
public sealed record ShotFrame(int Width, int Height, ReadOnlyMemory<byte> Rgb, ReadOnlyMemory<byte>? Weights = null)
{
    /// <summary>The same frame, counting only what is inside the rectangles.</summary>
    public ShotFrame Within(params IReadOnlyList<ShotRectangle> rectangles)
    {
        if (rectangles.Any(area => !(area.X >= 0 && area.Y >= 0 && area.Width > 0 && area.Height > 0 && area.X + area.Width <= 1 + 1e-9 && area.Y + area.Height <= 1 + 1e-9)))
            throw new ArgumentException("A região marcada precisa ficar dentro da imagem. Use de 0 a 1, com largura e altura maiores que zero.");
        var weights = new byte[Width * Height];
        for (var y = 0; y < Height; y++)
            for (var x = 0; x < Width; x++)
            {
                var (across, down) = ((x + .5) / Width, (y + .5) / Height);
                if (rectangles.Any(area => across >= area.X && across < area.X + area.Width && down >= area.Y && down < area.Y + area.Height))
                    weights[y * Width + x] = Weights is { } own ? own.Span[y * Width + x] : (byte)255;
            }
        return this with { Weights = weights };
    }
}

/// <summary>A marked region, as parts of the picture from 0 to 1.</summary>
public sealed record ShotRectangle(double X, double Y, double Width, double Height);

/// <summary>One of the colours of a shot: the mean of the pixels close to it, coded, and the part of the picture they are.</summary>
public sealed record ShotColour(double R, double G, double B, double Share);

/// <param name="Levels">The brightness (coded luminance, 0 to 1) below which each of <see cref="ShotMeasure.Percents"/> of the picture is.</param>
public sealed record ShotLight(IReadOnlyList<double> Levels, double Mean)
{
    /// <param name="percent">One of <see cref="ShotMeasure.Percents"/>.</param>
    public double At(double percent) => Levels[ShotMeasure.Percents.ToList().IndexOf(percent)];
}

/// <summary>Part of the picture, 0 to 1, with each channel at the end of the range, where the recording kept no detail.</summary>
public sealed record ShotClipping(double RedLow, double GreenLow, double BlueLow, double RedHigh, double GreenHigh, double BlueHigh)
{
    internal double MostHigh => Math.Max(RedHigh, Math.Max(GreenHigh, BlueHigh));
    /// <summary>The most that can be black in all three: a strong colour has one channel at zero and is no closed shadow.</summary>
    internal double AllLow => Math.Min(RedLow, Math.Min(GreenLow, BlueLow));
}

/// <summary>What a shot looks like in a few numbers (docs/index.html#cor-automatico): made once, kept as JSON and compared with others without the
/// pictures. The proposals read only this.</summary>
/// <param name="Version">Of the measuring. A measure kept by an older program is refused, never read as if it were a new one.</param>
/// <param name="Counted">Pixels counted, a pixel of half weight being half.</param>
/// <param name="Colours">The colours of the picture, the most common first. The shares add up to 1.</param>
/// <param name="Layout">The mean colour of each square of a grid of 8 by 8, by rows: enough to tell whether two shots are framed alike.</param>
/// <param name="Edges">The mean step from one pixel to the next, in light, by channel: between surfaces, the light that falls on them tints the
/// steps, however coloured the surfaces are.</param>
/// <param name="Chroma">Mean OKLab chroma.</param>
/// <param name="Drift">The largest difference of median brightness between two frames: the camera adapting, or another scene.</param>
public sealed record ShotMeasure(int Version, int Frames, double Counted, ShotLight Light, ShotClipping Clipping, IReadOnlyList<ShotColour> Colours,
    IReadOnlyList<ShotColour> Layout, Rgb Edges, double Chroma, double Drift)
{
    public const int CurrentVersion = 1;
    /// <summary>What to hand to <see cref="Of"/>: frames spread over the shot, with the longer side reduced to this. What a smaller sample costs is in docs/index.html#cor-automatico.</summary>
    public const int AdvisedFrames = 9, AdvisedSide = 256;
    public static IReadOnlyList<double> Percents { get; } = [.5, 1, 5, 10, 25, 50, 75, 90, 95, 99, 99.5];

    private const int CellBits = 4, Cells = 1 << (3 * CellBits), MostColours = 256, Squares = 8;
    /// <summary>Within these codes of an end a channel counts as cut: compression moves a cut white by one or two levels.</summary>
    private const int CutLow = 2, CutHigh = 253;
    /// <summary>A row or column with nothing above this level at the edge of a frame is a black bar, not picture.</summary>
    private const int BarLevel = 12;
    private const int LightBins = 1024;
    private const double LeastPixels = 64;
    private static readonly ushort[] light = [.. Enumerable.Range(0, 256).Select(code => (ushort)Math.Round(GradeSpaces.Decode(code / 255d) * 65535))];
    private static readonly ushort[] bins = [.. Enumerable.Range(0, 65536).Select(value => (ushort)Math.Min(LightBins - 1, GradeSpaces.Encode(value / 65535d) * LightBins))];

    /// <summary>Measures the frames of one shot together. Everything is added in whole numbers, so the result is the same with any number of threads.</summary>
    /// <param name="threads">The most threads to use; null leaves it to the machine.</param>
    /// <exception cref="ArgumentException">With the reason in Portuguese.</exception>
    public static ShotMeasure Of(IReadOnlyList<ShotFrame> frames, int? threads = null, CancellationToken ct = default) =>
        OrNull(frames, threads, ct) ?? throw new ArgumentException("A região tem poucos pixels para medir. Marque uma área maior.");

    /// <summary>The same, and null when there are too few pixels to measure.</summary>
    internal static ShotMeasure? OrNull(IReadOnlyList<ShotFrame> frames, int? threads = null, CancellationToken ct = default)
    {
        if (frames.Count == 0) throw new ArgumentException("Envie pelo menos um quadro para medir.");
        foreach (var frame in frames)
            if (frame.Width < 1 || frame.Height < 1 || frame.Rgb.Length != 3L * frame.Width * frame.Height || frame.Weights is { } weights && weights.Length != frame.Width * frame.Height)
                throw new ArgumentException("O tamanho do quadro não corresponde aos pixels recebidos.");
        var tallies = new Tally[frames.Count];
        Parallel.For(0, frames.Count, new ParallelOptions { CancellationToken = ct, MaxDegreeOfParallelism = threads ?? -1 }, i => tallies[i] = Count(frames[i]));
        var all = new Tally();
        foreach (var tally in tallies) all.Add(tally);
        if (all.Weight < LeastPixels * 255) return null;

        double total = all.Weight;
        var colours = Gather(all);
        var medians = tallies.Where(tally => tally.Weight >= LeastPixels * 255).Select(tally => Level(tally, 50)).ToArray();
        double Part(long count) => Round(count / total);
        double Edge(int channel) => all.EdgeWeight == 0 ? 0 : Round(all.Edges[channel] / 65535d / all.EdgeWeight, 7);
        return new(CurrentVersion, frames.Count, Math.Round(total / 255, 1), new([.. Percents.Select(percent => Level(all, percent))], Round(all.Luma.Select((count, bin) => count * (bin + .5)).Sum() / LightBins / total)),
            new(Part(all.Low[0]), Part(all.Low[1]), Part(all.Low[2]), Part(all.High[0]), Part(all.High[1]), Part(all.High[2])), colours, Mean(all.Square, total),
            new(Edge(0), Edge(1), Edge(2)),
            Round(colours.Sum(colour => colour.Share * GradeStyling.Chroma(GradeSpaces.ToOklab(GradeSpaces.Decode(new Rgb(colour.R, colour.G, colour.B)))))),
            medians.Length == 0 ? 0 : Round(medians.Max() - medians.Min()));
    }

    /// <exception cref="ArgumentException">The measure is of another version, or was not made by <see cref="Of"/>.</exception>
    internal void Check()
    {
        if (Version != CurrentVersion) throw new ArgumentException($"Esta medida é da versão {Version}, e o programa usa a {CurrentVersion}. Meça a tomada de novo.");
        if (Light?.Levels?.Count != Percents.Count || Colours is not { Count: >= 1 and <= MostColours } || Layout?.Count != Squares * Squares || Clipping is null || Colours.Concat(Layout).Any(colour => colour is null || !double.IsFinite(colour.R + colour.G + colour.B) || !(colour.Share >= 0)))
            throw new ArgumentException("A medida da tomada está incompleta. Meça a tomada de novo.");
    }

    private static double Round(double value, int digits = 5) => Math.Round(value, digits);

    private sealed class Tally
    {
        public long Weight, EdgeWeight;
        public readonly long[] Luma = new long[LightBins], Low = new long[3], High = new long[3], Edges = new long[3];
        /// <summary>Weight, red, green and blue of each cell.</summary>
        public readonly long[] Cell = new long[4 * Cells], Square = new long[4 * Squares * Squares];

        public void Add(Tally other)
        {
            Weight += other.Weight;
            EdgeWeight += other.EdgeWeight;
            foreach (var (mine, theirs) in new[] { (Luma, other.Luma), (Low, other.Low), (High, other.High), (Edges, other.Edges), (Cell, other.Cell), (Square, other.Square) })
                for (var i = 0; i < mine.Length; i++) mine[i] += theirs[i];
        }
    }

    private static Tally Count(ShotFrame frame)
    {
        var tally = new Tally();
        var width = frame.Width;
        var pixels = frame.Rgb.Span;
        var weights = frame.Weights is { } own ? own.Span : default;
        var (left, top, right, bottom) = Picture(frame);
        for (var y = top; y < bottom; y++)
            for (var x = left; x < right; x++)
            {
                var place = y * width + x;
                long weight = weights.IsEmpty ? 255 : weights[place];
                if (weight == 0) continue;
                var at = 3 * place;
                int r = pixels[at], g = pixels[at + 1], b = pixels[at + 2];
                tally.Weight += weight;
                // The .2126, .7152 and .0722 of BT.709 in parts of 65,536.
                tally.Luma[bins[(13933 * light[r] + 46871L * light[g] + 4732 * light[b]) >> 16]] += weight;
                var cell = 4 * ((r >> (8 - CellBits)) << (2 * CellBits) | (g >> (8 - CellBits)) << CellBits | b >> (8 - CellBits));
                var square = 4 * ((y - top) * Squares / (bottom - top) * Squares + (x - left) * Squares / (right - left));
                tally.Cell[cell] += weight;
                tally.Square[square] += weight;
                for (var channel = 0; channel < 3; channel++)
                {
                    int code = pixels[at + channel];
                    tally.Cell[cell + 1 + channel] += weight * code;
                    tally.Square[square + 1 + channel] += weight * code;
                    if (code <= CutLow) tally.Low[channel] += weight;
                    if (code >= CutHigh) tally.High[channel] += weight;
                }
                if (Math.Max(r, Math.Max(g, b)) >= CutHigh) continue;
                if (x + 1 < right) Step(pixels, weights, place + 1);
                if (y + 1 < bottom) Step(pixels, weights, place + width);

                void Step(ReadOnlySpan<byte> pixels, ReadOnlySpan<byte> weights, int next)
                {
                    var both = weights.IsEmpty ? 255 : Math.Min(weight, weights[next]);
                    next *= 3;
                    if (both == 0 || Math.Max(pixels[next], Math.Max(pixels[next + 1], pixels[next + 2])) >= CutHigh) return;
                    tally.EdgeWeight += both;
                    tally.Edges[0] += both * Math.Abs(light[r] - light[pixels[next]]);
                    tally.Edges[1] += both * Math.Abs(light[g] - light[pixels[next + 1]]);
                    tally.Edges[2] += both * Math.Abs(light[b] - light[pixels[next + 2]]);
                }
            }
        return tally;
    }

    /// <summary>The frame without black bars; all of it when it is black from side to side.</summary>
    private static (int Left, int Top, int Right, int Bottom) Picture(ShotFrame frame)
    {
        var (left, top, right, bottom) = (0, 0, frame.Width, frame.Height);
        bool Black(int from, int count, int step)
        {
            var pixels = frame.Rgb.Span;
            for (var i = 0; i < count; i++, from += step)
                if (Math.Max(pixels[3 * from], Math.Max(pixels[3 * from + 1], pixels[3 * from + 2])) > BarLevel) return false;
            return true;
        }
        while (top < bottom && Black(top * frame.Width, frame.Width, 1)) top++;
        if (top == bottom) return (0, 0, frame.Width, frame.Height);
        while (Black((bottom - 1) * frame.Width, frame.Width, 1)) bottom--;
        while (Black(left, frame.Height, frame.Width)) left++;
        while (Black(right - 1, frame.Height, frame.Width)) right--;
        return (left, top, right, bottom);
    }

    private static double Level(Tally tally, double percent)
    {
        var wanted = tally.Weight * percent / 100;
        double below = 0;
        for (var bin = 0; bin < LightBins; bin++)
        {
            var here = tally.Luma[bin];
            if (here > 0 && below + here >= wanted) return Round((bin + (wanted - below) / here) / LightBins);
            below += here;
        }
        return 1;
    }

    /// <summary>The mean of each cell. The cells past the limit join the nearest of the ones that stay, so that nothing of the picture is lost.</summary>
    private static ShotColour[] Gather(Tally tally)
    {
        var order = Enumerable.Range(0, Cells).Where(cell => tally.Cell[4 * cell] > 0).OrderByDescending(cell => tally.Cell[4 * cell]).ThenBy(cell => cell).ToArray();
        var kept = order.Take(MostColours).Select(cell => tally.Cell.AsSpan(4 * cell, 4).ToArray()).ToArray();
        var places = kept.Select(sum => (sum[1] / (double)sum[0], sum[2] / (double)sum[0], sum[3] / (double)sum[0])).ToArray();
        foreach (var cell in order.Skip(MostColours))
        {
            double weight = tally.Cell[4 * cell];
            var (r, g, b) = (tally.Cell[4 * cell + 1] / weight, tally.Cell[4 * cell + 2] / weight, tally.Cell[4 * cell + 3] / weight);
            var (nearest, least) = (0, double.MaxValue);
            for (var i = 0; i < places.Length; i++)
            {
                var (dr, dg, db) = (places[i].Item1 - r, places[i].Item2 - g, places[i].Item3 - b);
                var distance = dr * dr + dg * dg + db * db;
                if (distance < least) (nearest, least) = (i, distance);
            }
            for (var i = 0; i < 4; i++) kept[nearest][i] += tally.Cell[4 * cell + i];
        }
        return Mean([.. kept.SelectMany(sum => sum)], tally.Weight);
    }

    /// <summary>From weight, red, green and blue of each place. A place with nothing in it is black with no share.</summary>
    private static ShotColour[] Mean(long[] sums, double total) => [.. sums.Chunk(4).Select(sum => sum[0] == 0 ? new ShotColour(0, 0, 0, 0)
        : new(Round(sum[1] / 255d / sum[0]), Round(sum[2] / 255d / sum[0]), Round(sum[3] / 255d / sum[0]), Round(sum[0] / total, 6)))];
}
