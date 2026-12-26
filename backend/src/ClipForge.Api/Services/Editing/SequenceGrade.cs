using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>How the original writes its colours. A graded segment leaves the table with the same marks it had, so everything after it
/// (fit, background, transitions, encoder) reads it as if it had not been graded.</summary>
/// <param name="Matrix">Null when the file does not say: FFmpeg reads it as BT.601, here as in every other image of the sequence.</param>
/// <param name="Range"><c>tv</c>, <c>pc</c> or null.</param>
/// <param name="Rgb">The original has no matrix at all, as some screen recordings.</param>
internal sealed record SourceColor(string? Matrix, string? Range, bool Rgb = false)
{
    // The names that «scale» takes. Any other is read, and written back, as FFmpeg does without a mark.
    private static readonly string[] Matrices = ["bt709", "smpte170m", "bt470bg", "fcc", "smpte240m", "bt2020nc"];

    /// <param name="json">The answer of ffprobe about one video stream.</param>
    internal static SourceColor Read(string json)
    {
        using var document = JsonDocument.Parse(json);
        var stream = document.RootElement.TryGetProperty("streams", out var streams) ? streams.EnumerateArray().FirstOrDefault() : default;
        string? Value(string key) => stream.ValueKind == JsonValueKind.Object && stream.TryGetProperty(key, out var value) ? value.GetString() : null;
        var (matrix, format) = (Value("color_space"), Value("pix_fmt") ?? "");
        return new(Matrices.Contains(matrix) ? matrix : null, SequenceReviewRenderer.IsFullRange(json) ? "pc" : Value("color_range") == "tv" ? "tv" : null,
            matrix == "gbr" || format.StartsWith("gbr", StringComparison.Ordinal) || format.StartsWith("rgb", StringComparison.Ordinal) || format.StartsWith("bgr", StringComparison.Ordinal));
    }

    /// <summary>From the table back to eight bits. In the full range FFmpeg rounds the colour down on its way to eight bits, almost a whole
    /// level; going through sixteen it does not (measured with FFmpeg 9.0).</summary>
    internal string Back => Rgb ? "scale=flags=bicubic,format=gbrp" :
        $"scale=flags=bicubic:out_color_matrix={Matrix ?? "bt601"}:out_range={Range ?? "tv"},format=" +
        (Range == "pc" ? "yuv420p16le,scale=flags=bicubic:out_range=pc,format=yuv420p" : "yuv420p") +
        $",setparams=colorspace={Matrix ?? "unknown"}:range={Range ?? "unknown"}";
}

/// <summary>A file of colour tables that a graph names (docs/index.html#cor-render). The name is its content: the same grade in another
/// segment, frame or side of a comparison is the same file.</summary>
/// <param name="Clocks">The frames, on the clock of the keys, whose tables are in the file, in order. Empty for a still grade, which is one <c>.cube</c>.</param>
internal sealed record GradeFile(string Name, GradeDocument Grade, int Size, IReadOnlyList<long> Clocks)
{
    internal bool Animated => Clocks.Count > 0;
    internal long Bytes => Animated ? Clocks.Count * SequenceGrades.TableBytes(Size) : 0;
}

/// <summary>Which table a grade asks for, and how it is written for FFmpeg.</summary>
internal static class SequenceGrades
{
    /// <summary>Added to the recipe of a result with a grade. Bump when the filters, the size of the tables or the way they are written change.
    /// The formulas have their own version, inside the document.</summary>
    internal const string Recipe = "/grade-v1";
    /// <summary>FFmpeg takes one table a frame only as a picture whose side is a cube: 36 points or 64 (level 6 or 8 of <c>haldclut</c>).</summary>
    internal const int SmallSize = 36, LargeSize = 64;

    internal static long TableBytes(int size) => 3L * sizeof(float) * size * size * size;

    /// <summary>False when the table would give every colour back: no filter is written, and the picture is the one without a grade.</summary>
    internal static bool Acts(GradeDocument? grade) => grade is not null && grade.Layers.Any(layer => layer.Enabled &&
        (layer.Keys is { Count: > 0 } || layer.Strength != 0 && (!GradeLayerTypes.Default.TryGet(layer.Type, out var type) ||
            type.Compile(layer, new(grade.MathVersion)) is not null)));

    internal static bool Acts(SequenceDocument document) => document.Assembly?.Segments.Any(segment => Acts(segment.VideoFinish?.Settings.Grade)) == true;

    /// <summary>Points on each side of the table. An animated grade has the same size in every window, also in a still image of it,
    /// so that a preview, a piece of an export and the whole export draw the same colours.</summary>
    internal static int Size(GradeDocument grade)
    {
        if (!Grading.IsAnimated(grade)) return GradeTable.DefaultSize;
        // Measured, not deduced from the names of the controls: a kind of layer added later chooses well by itself.
        var clocks = grade.Layers.Where(layer => layer.Enabled).SelectMany(layer => layer.Keys?.Values ?? []).SelectMany(points => points)
            .Select(point => point.Frame).Distinct().Order().ToArray();
        return Enumerable.Range(0, Math.Min(5, clocks.Length)).Select(index => clocks[index * (clocks.Length - 1) / Math.Max(1, Math.Min(5, clocks.Length) - 1)])
            .Any(clock => Misses(Grading.At(grade, clock))) ? LargeSize : SmallSize;
    }

    /// <summary>True when more than one colour in a hundred would be off by more than a level in 255 with the small table: the promise of
    /// the large one (docs/index.html#cor). A narrow curve of hue or a strong gamma asks for it.</summary>
    private static bool Misses(GradeDocument still)
    {
        const int colours = 8000;
        var exact = Grading.Compile(still);
        var table = GradeTable.Bake(exact, SmallSize);
        var off = 0;
        for (var index = 1; index <= colours; index++)
        {
            // Spread without a pattern (the steps come from the root of x⁴ = x + 1): a regular grid falls in step with the points of the
            // table, where it is always right, and missed a narrow curve of green.
            Rgb colour = new(index * .8191725133961645 % 1, index * .6710436067037893 % 1, index * .5497004779019703 % 1);
            var (right, given) = (exact(colour), table.Sample(colour));
            if (Off(right.R, given.R) || Off(right.G, given.G) || Off(right.B, given.B)) off++;
        }
        return off > colours / 100;

        static bool Off(double right, double given) => Math.Abs(Math.Clamp(right, 0, 1) - Math.Clamp(given, 0, 1)) > 1 / 255d;
    }

    /// <summary>The table of one still grade. For the frame of an animated one, pass the size of the whole of it.</summary>
    internal static GradeFile Still(GradeDocument grade, int size = GradeTable.DefaultSize) => new($"cor-{Key(grade, $"{size}")}.cube", grade, size, []);

    /// <summary>The tables of a stretch of an animated grade: only the frames where the colour changes, and always the first one.</summary>
    internal static GradeFile Moving(GradeDocument grade, long clock, long count)
    {
        var clocks = new List<long>();
        string? before = null;
        for (var frame = clock; frame < clock + count; frame++)
        {
            var now = Grading.Signature(Grading.At(grade, frame));
            if (now != before) clocks.Add(frame);
            before = now;
        }
        var size = Size(grade);
        return new($"cor-{Key(grade, $"{size} {clock} {count}")}.f32", grade, size, clocks);
    }

    private static string Key(GradeDocument grade, string rest) => SequenceReviewService.Hash($"{Recipe}\n{Grading.Signature(grade)}\n{rest}")[..32];

    /// <summary>The frame of each table, as the time FFmpeg shows it: tables in a row differ by one frame, and each pause adds its length.</summary>
    internal static string Times(GradeFile file)
    {
        var runs = new List<(int First, long Shift)>();
        for (var index = 0; index < file.Clocks.Count; index++)
            if (file.Clocks[index] - file.Clocks[0] - index is var shift && (runs.Count == 0 || runs[^1].Shift != shift)) runs.Add((index, shift));
        return Tree(CollectionsMarshal.AsSpan(runs));

        // Balanced: FFmpeg refuses an expression a hundred levels deep.
        static string Tree(ReadOnlySpan<(int First, long Shift)> runs)
        {
            if (runs.Length == 1) return FormattableString.Invariant($"N+{runs[0].Shift}");
            var half = runs.Length / 2;
            return FormattableString.Invariant($"if(lt(N,{runs[half].First}),{Tree(runs[..half])},{Tree(runs[half..])})");
        }
    }

    /// <summary>Writes the files a graph names, in the folder where FFmpeg runs.</summary>
    /// <param name="cache">The still tables of the project; null computes them and leaves nothing behind.</param>
    internal static async Task WriteAsync(IReadOnlyCollection<GradeFile> files, string folder, string? cache, CancellationToken ct)
    {
        var kept = cache is null ? null : new DerivedFiles(cache, ".cube", MaxCachedBytes);
        kept?.ForgetOldest();
        foreach (var file in files.DistinctBy(file => file.Name))
        {
            var path = Path.Combine(folder, file.Name);
            // The images of a board share the folder, and often the grade.
            if (File.Exists(path)) continue;
            if (file.Animated) await WriteTablesAsync(file, path, ct);
            else
            {
                var key = Path.GetFileNameWithoutExtension(file.Name);
                var bytes = kept is null ? null : await kept.ReadAsync(key, ct);
                if (bytes is null)
                {
                    bytes = Cube(GradeTable.Bake(file.Grade, file.Size, ct: ct), ct);
                    if (kept is not null) await kept.KeepAsync(key, bytes, folder, ct);
                }
                await File.WriteAllBytesAsync(path, bytes, ct);
            }
        }
    }

    /// <summary>Some thirty tables, of 7 MB each. They take 50 ms to make again.</summary>
    private const long MaxCachedBytes = 200L << 20;

    private static byte[] Cube(GradeTable table, CancellationToken ct)
    {
        using var memory = new MemoryStream();
        using (var writer = new StreamWriter(memory, new UTF8Encoding(false), 1 << 16, leaveOpen: true)) table.WriteCube(writer, ct);
        return memory.ToArray();
    }

    // One picture of 32-bit floats for each table, its planes in the order of FFmpeg: green, blue and red.
    private static async Task WriteTablesAsync(GradeFile file, string path, CancellationToken ct)
    {
        var points = file.Size * file.Size * file.Size;
        var picture = new float[3 * points];
        await using var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None, 0, useAsync: true);
        var bytes = new byte[picture.Length * sizeof(float)];
        foreach (var clock in file.Clocks)
        {
            var values = GradeTable.Bake(Grading.At(file.Grade, clock), file.Size, ct: ct).Values;
            Planes(values.Span, picture);
            Buffer.BlockCopy(picture, 0, bytes, 0, bytes.Length);
            await stream.WriteAsync(bytes, ct);
        }

        void Planes(ReadOnlySpan<float> values, float[] target)
        {
            for (var index = 0; index < points; index++)
                (target[index], target[points + index], target[2 * points + index]) = (values[3 * index + 1], values[3 * index + 2], values[3 * index]);
        }
    }

    /// <summary>The tables of a long animated grade take gigabytes, and nobody reads them after the run.</summary>
    internal static void RemoveMoving(IEnumerable<GradeFile> files, string folder)
    {
        foreach (var file in files.Where(file => file.Animated))
            // The folder of the job goes away whatever happens; here a file that is still held only waits for it.
            try { File.Delete(Path.Combine(folder, file.Name)); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
    }
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>Runs a compiled plan with the colour tables it names. The tables of an animated grade go away with the run, also when it
    /// fails or is cancelled.</summary>
    /// <exception cref="SequenceDiskException">The tables do not fit.</exception>
    private async Task<ProcessResult> RunGradedAsync(SequenceRenderPlan plan, IReadOnlyCollection<GradeFile> grades, IReadOnlyList<string> arguments,
        string work, TimeSpan timeout, CancellationToken ct)
    {
        if (grades.Count == 0) return await runner.RunAsync("ffmpeg", arguments, ct, work, timeout);
        SequencePiecesDisk.RequireTables(grades.DistinctBy(file => file.Name).Sum(file => file.Bytes), FreeBytes(work));
        try
        {
            await SequenceGrades.WriteAsync(grades, work, plan.GradeCache, ct);
            return await runner.RunAsync("ffmpeg", arguments, ct, work, timeout);
        }
        finally { SequenceGrades.RemoveMoving(grades, work); }
    }
}

internal sealed partial record SequenceRenderPlan
{
    /// <summary>Read by <see cref="SequenceReviewRenderer.ReadRangeAsync"/> when a segment has a grade. <see cref="Compile"/> refuses to draw one without it.</summary>
    internal SourceColor? Color { get; init; }
    /// <summary>Where the still tables of the project are kept. Null, as in the previews of what was not saved, keeps none.</summary>
    internal string? GradeCache { get; init; }

    /// <summary>Puts the grade right after the picture of the original, before the blur, the background and the fit.</summary>
    /// <param name="open">Adds an input to the command and returns its number.</param>
    /// <returns>The label of the graded picture.</returns>
    private string Graded(List<string> graph, int i, GradeDocument grade, long clock, long count, ICollection<GradeFile>? files, Func<string[], int> open)
    {
        if (Color is null || files is null) throw new InvalidOperationException("O trecho tem ajuste de cor, e quem monta o render não preparou as tabelas dele.");
        if (!Grading.IsAnimated(grade))
        {
            var still = SequenceGrades.Still(grade);
            files.Add(still);
            graph.Add($"[raw{i}]{ThroughTable(still)},{Color.Back}[graded{i}]");
            return $"graded{i}";
        }
        var moving = SequenceGrades.Moving(grade, clock, count);
        files.Add(moving);
        var side = (int)Math.Round(Math.Pow(moving.Size, 1.5));
        // A raw file and not a pipe: FFmpeg opens every input before it draws, and a pipe that waits for its turn would lock the run.
        var input = open(["-threads", "1", "-protocol_whitelist", "file", "-f", "rawvideo", "-pixel_format", "gbrpf32le",
            "-video_size", $"{side}x{side}", "-framerate", $"{Fps}", "-i", moving.Name]);
        graph.Add($"[raw{i}]scale=flags=bicubic,format=gbrpf32le[plain{i}]");
        graph.Add($"[{input}:0]settb=1/{Fps},setpts='{SequenceGrades.Times(moving)}'[tables{i}]");
        // Only floats: with integers in separate planes, haldclut reads the table wrong (docs/index.html#cor-render).
        graph.Add($"[plain{i}][tables{i}]haldclut=interp=tetrahedral,settb=1/{Fps},{Color.Back}[graded{i}]");
        return $"graded{i}";
    }

    /// <summary>The picture in RGB through one table.</summary>
    internal static string ThroughTable(GradeFile still) => $"scale=flags=bicubic,format=gbrp16le,lut3d=file={still.Name}:interp=tetrahedral";
}
