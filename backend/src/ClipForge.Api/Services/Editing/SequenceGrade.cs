using System.Collections.Concurrent;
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
    /// <summary>Some segment converts the recording (HDR, Log or a technical LUT). The whole video then leaves in ordinary colour, and says so: with the
    /// marks of the original, a player would convert again what is already converted, and two segments cannot carry different marks.</summary>
    internal bool Converted { get; init; }

    /// <summary>The file does not say its matrix. Sony writes S-Log3 so, and in BT.709 (docs/index.html#cor-render).</summary>
    internal bool Silent { get; init; }

    // The names that «scale» takes. Any other is read, and written back, as FFmpeg does without a mark.
    private static readonly string[] Matrices = ["bt709", "smpte170m", "bt470bg", "fcc", "smpte240m", "bt2020nc"];

    /// <param name="json">The answer of ffprobe about one video stream.</param>
    internal static SourceColor Read(string json)
    {
        using var document = JsonDocument.Parse(json);
        var stream = document.RootElement.TryGetProperty("streams", out var streams) ? streams.EnumerateArray().FirstOrDefault() : default;
        string? Value(string key) => stream.ValueKind == JsonValueKind.Object && stream.TryGetProperty(key, out var value) ? value.GetString() : null;
        var (matrix, format) = (Value("color_space"), Value("pix_fmt") ?? "");
        var rgb = matrix == "gbr" || format.StartsWith("gbr", StringComparison.Ordinal) || format.StartsWith("rgb", StringComparison.Ordinal) || format.StartsWith("bgr", StringComparison.Ordinal);
        return new(Matrices.Contains(matrix) ? matrix : null, SequenceReviewRenderer.IsFullRange(json) ? "pc" : Value("color_range") == "tv" ? "tv" : null,
            rgb) { Silent = !rgb && matrix is null or "unknown" };
    }

    /// <summary>The marks of the composed picture, in the names of <c>setparams</c>.</summary>
    internal (string Matrix, string Range) Tags => Converted ? ("bt709", "tv") : Rgb ? ("unknown", "unknown") : (Matrix ?? "unknown", Range ?? "unknown");

    /// <summary>From the table back to eight bits. In the full range FFmpeg rounds the colour down on its way to eight bits, almost a whole
    /// level; going through sixteen it does not (measured with FFmpeg 9.0).</summary>
    internal string Back => Converted ? SequenceColorPreview.Marked : Rgb ? "scale=flags=bicubic,format=gbrp" :
        $"scale=flags=bicubic:out_color_matrix={Matrix ?? "bt601"}:out_range={Range ?? "tv"},format=" +
        (Range == "pc" ? "yuv420p16le,scale=flags=bicubic:out_range=pc,format=yuv420p" : "yuv420p") + $",{Named}";

    /// <summary>The marks of the original, written on a picture that has its values already.</summary>
    internal string Named => $"setparams=colorspace={Matrix ?? "unknown"}:range={Range ?? "unknown"}";

    /// <summary>The picture as it arrived, in eight bits and with the marks of <see cref="Back"/>, so that the two can be joined.</summary>
    internal string Same => Rgb ? "format=gbrp" : $"scale=flags=bicubic{(Range is null ? "" : $":out_range={Range}")},format=yuv420p,{Named}";
}

/// <summary>A file of colour tables that a graph names (docs/index.html#cor-render). The name is its content: the same grade in another
/// segment, frame or side of a comparison is the same file.</summary>
/// <param name="Clocks">The frames, on the clock of the keys, whose tables are in the file, in order. Empty for a still grade, which is one <c>.cube</c>.</param>
/// <param name="Luts">The imported tables the grade names, by SHA-256.</param>
internal sealed record GradeFile(string Name, GradeDocument Grade, int Size, IReadOnlyList<long> Clocks, IReadOnlyDictionary<string, CubeLut>? Luts = null)
{
    /// <summary>For a file that no grade describes by itself (<see cref="SequenceEffects"/>).</summary>
    internal static readonly GradeDocument Nothing = new(1, 1, []);

    /// <summary>Makes a file that is not the table of <see cref="Grade"/>: the light that a halo takes, or the plate of a grain.</summary>
    internal Func<CancellationToken, byte[]>? Content { get; init; }
    internal bool Animated => Clocks.Count > 0;
    internal long Bytes => Animated ? Clocks.Count * (Picture?.Bytes ?? SequenceGrades.TableBytes(Size)) : 0;
    /// <summary>The file has the pictures of a mask, one for each clock, and no table.</summary>
    internal MaskPicture? Picture { get; init; }
    /// <summary>The table is of this, and not of the colours of the grade.</summary>
    internal GradePixel? Pixel { get; init; }
}

/// <summary>Which table a grade asks for, and how it is written for FFmpeg.</summary>
internal static class SequenceGrades
{
    /// <summary>Added to the recipe of a result with a grade. Bump when the filters, the size of the tables or the way they are written change.
    /// The formulas have their own version, inside the document.</summary>
    internal const string Recipe = "/grade-v1";
    /// <summary>FFmpeg takes one table a frame only as a picture whose side is a cube: 36 points or 64 (level 6 or 8 of <c>haldclut</c>). Only an imported
    /// table that moves, with corners of its own, asks for the ones above: 81, 100 or 121.</summary>
    internal const int SmallSize = 36, LargeSize = 64;

    internal static long TableBytes(int size) => 3L * sizeof(float) * size * size * size;

    /// <summary>False when every colour would come back and no light spreads: no filter is written, and the picture is the one without a grade. The grain is not
    /// here, because it is not of the picture of a segment (<see cref="SequenceRenderPlan.Grained"/>).</summary>
    internal static bool Acts(GradeDocument? grade) => Grading.Acts(grade) || GradeEffects.Halates(grade);

    /// <summary>True when something of a grade is drawn, grain included.</summary>
    internal static bool Acts(SequenceDocument document) => Of(document).Any(grade => Acts(grade) || GradeEffects.Grains(grade));

    /// <summary>Every grade of a document: the one of the sequence and the ones of its segments.</summary>
    internal static IEnumerable<GradeDocument> Of(SequenceDocument document) => (document.Assembly?.Segments ?? [])
        .Select(segment => segment.VideoFinish?.Settings.Grade).Append(document.Assembly?.Grade).OfType<GradeDocument>();

    /// <summary>The imported tables that a grade needs to be drawn, by SHA-256.</summary>
    internal static IEnumerable<string> Tables(GradeDocument grade) =>
        grade.Layers.Where(layer => layer.Type == "lut" && layer.Enabled).Select(layer => layer.Options?.GetValueOrDefault("table")).OfType<string>();

    /// <summary>True when the picture leaves the grade in ordinary colour and did not arrive in it.</summary>
    internal static bool Converts(GradeDocument? grade) => grade?.Layers.Any(layer => layer.Enabled && (layer.Type is "hdr" or "log" ||
        layer.Type == "lut" && layer.Options is { } options && options.GetValueOrDefault("role") == "technical" &&
            options.GetValueOrDefault("expects") != Ordinary && options.GetValueOrDefault("produces") is null or Ordinary)) == true;
    private const string Ordinary = "bt709";

    /// <summary>The tables of a grade, in order (<see cref="GradeStages.Of"/>), with the sizes that FFmpeg takes in the ones that move. The render, the
    /// images and the live preview all ask here. Halation and grain are not colours, and do not change the tables nor their names.</summary>
    internal static IReadOnlyList<GradeStage> Stages(GradeDocument grade, IReadOnlyDictionary<string, CubeLut>? luts, CancellationToken ct = default) =>
        [.. GradeStages.Of(GradeEffects.Colours(grade), Find(luts), ct).Select(stage => Grading.IsAnimated(stage.Part) ? stage with { Size = Size(stage.Part, luts) } : stage)];

    internal static Func<string, CubeLut?> Find(IReadOnlyDictionary<string, CubeLut>? luts) => table => luts?.GetValueOrDefault(table);

    /// <summary>True when the recording is Log: it says so in a layer, or in the table that converts it.</summary>
    internal static bool FromLog(GradeDocument? grade) => grade?.Layers.Any(layer => layer.Enabled && (layer.Type == "log" ||
        layer.Type == "lut" && layer.Options is { } options && options.GetValueOrDefault("role") == "technical" && GradeLogProfiles.Find(options.GetValueOrDefault("expects") ?? "") is not null)) == true;

    /// <summary>Added to the recipe when a Log recording that names no matrix is read as BT.709.</summary>
    internal const string LogRecipe = "/log-bt709-v1";

    /// <summary>From the RGB of a picture read as BT.601, which is what the screen has of a file without a matrix, to the one the render reads for a Log grade.</summary>
    internal static Rgb Reread(Rgb read)
    {
        var y = .299 * read.R + .587 * read.G + .114 * read.B;
        var (u, v) = ((read.B - y) / 1.772, (read.R - y) / 1.402);
        return new(y + 1.5748 * v, y - (.2126 * 1.5748 * v + .0722 * 1.8556 * u) / .7152, y + 1.8556 * u);
    }

    /// <summary>Points on each side of the table. An animated grade has the same size in every window, also in a still image of it,
    /// so that a preview, a piece of an export and the whole export draw the same colours.</summary>
    internal static int Size(GradeDocument grade, IReadOnlyDictionary<string, CubeLut>? luts = null)
    {
        if (!Grading.IsAnimated(grade)) return GradeStages.Size(grade);
        // Measured, not deduced from the names of the controls: a kind of layer added later chooses well by itself.
        int[] sizes = Tables(grade).Any() ? [SmallSize, LargeSize, 81, 100, 121] : [SmallSize, LargeSize];
        var context = CubeLut.Context(Find(luts));
        var moments = GradeStages.Clocks(grade).Select(clock => Grading.Compile(Grading.At(grade, clock), context)).ToArray();
        return sizes[..^1].FirstOrDefault(size => !moments.Any(exact => Misses(exact, size)), sizes[^1]);
    }

    /// <summary>True when more than one colour in a hundred would be off by more than a level in 255 with a table of this size: the promise of
    /// the large one (docs/index.html#cor). A narrow curve of hue or a strong gamma asks for it.</summary>
    private static bool Misses(GradePixel exact, int size)
    {
        const int colours = 8000;
        var table = GradeTable.Bake(exact, size);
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
    internal static GradeFile Still(GradeDocument grade, int? size = null, IReadOnlyDictionary<string, CubeLut>? luts = null)
    {
        // The keys of a still grade hold one value each: any frame has it, and only a grade without keys has a table.
        grade = Grading.At(grade, 0);
        return new($"cor-{Key(grade, $"{size ?? GradeStages.Size(grade)}")}.cube", grade, size ?? GradeStages.Size(grade), [], luts);
    }

    /// <summary>The tables of a stretch of an animated grade: only the frames where the colour changes, and always the first one.</summary>
    internal static GradeFile Moving(GradeDocument grade, long clock, long count, int? size = null, IReadOnlyDictionary<string, CubeLut>? luts = null)
    {
        var clocks = new List<long>();
        string? before = null;
        for (var frame = clock; frame < clock + count; frame++)
        {
            var now = Grading.Signature(Grading.At(grade, frame));
            if (now != before) clocks.Add(frame);
            before = now;
        }
        var points = size ?? Size(grade, luts);
        return new($"cor-{Key(grade, $"{points} {clock} {count}")}.f32", grade, points, clocks, luts);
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
            if (file.Content is { } content) await File.WriteAllBytesAsync(path, await Task.Run(() => content(ct), ct), ct);
            else if (file.Animated) await WriteTablesAsync(file, path, ct);
            else
            {
                var key = Path.GetFileNameWithoutExtension(file.Name);
                var bytes = kept is null ? null : await kept.ReadAsync(key, ct);
                if (bytes is null)
                {
                    bytes = Cube(file.Pixel is { } pixel ? GradeTable.Bake(pixel, file.Size, ct: ct) : GradeTable.Bake(file.Grade, file.Size, CubeLut.Context(Find(file.Luts)), ct: ct), ct);
                    if (kept is not null) await kept.KeepAsync(key, bytes, folder, ct);
                }
                await File.WriteAllBytesAsync(path, bytes, ct);
            }
        }
    }

    /// <summary>Some fifty tables of 65 points, with 7 MB each, or seven of the 129 a conversion asks for, with 58 MB. The large one takes a second to make
    /// again and a tenth of it to read.</summary>
    private const long MaxCachedBytes = 420L << 20;

    internal static byte[] Cube(GradeTable table, CancellationToken ct)
    {
        // 27 letters a line. Growing by doubling would hold three times the text of a table of 129 points.
        using var memory = new MemoryStream(256 + 28 * table.Size * table.Size * table.Size);
        using (var writer = new StreamWriter(memory, new UTF8Encoding(false), 1 << 16, leaveOpen: true)) table.WriteCube(writer, ct);
        return memory.ToArray();
    }

    // One picture of 32-bit floats for each table, its planes in the order of FFmpeg: green, blue and red.
    private static async Task WriteTablesAsync(GradeFile file, string path, CancellationToken ct)
    {
        var points = file.Size * file.Size * file.Size;
        var picture = new float[3 * points];
        await using var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None, 0, useAsync: true);
        if (file.Picture is { } mask)
        {
            foreach (var clock in file.Clocks) await stream.WriteAsync(mask.Draw(clock, ct), ct);
            return;
        }
        var bytes = new byte[picture.Length * sizeof(float)];
        var context = CubeLut.Context(Find(file.Luts));
        foreach (var clock in file.Clocks)
        {
            var values = GradeTable.Bake(Grading.At(file.Grade, clock), file.Size, context, ct: ct).Values;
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

    /// <summary>The imported tables that the grades of the document name, by SHA-256. A missing one refuses the plan: never a video without its colour.</summary>
    internal IReadOnlyDictionary<string, CubeLut>? Luts { get; init; }
    /// <summary>How the pictures of this document leave their tables.</summary>
    internal SourceColor? Marks => Color is null ? null : Color with { Converted = Converting ?? (Document.Assembly?.Segments ?? []).Any(segment => SequenceGrades.Converts(segment.VideoFinish?.Settings.Grade)) };
    // Measuring a grade with an imported table takes tenths of a second, and the one of the sequence is in every segment. The copies made by «with» share it.
    private readonly ConcurrentDictionary<string, IReadOnlyList<GradeStage>> stages = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<GradeMaskPart, int> rangeSizes = new(ReferenceEqualityComparer.Instance);
    private IReadOnlyList<GradeStage> StagesOf(GradeDocument grade) => stages.GetOrAdd(Grading.Signature(GradeEffects.Colours(grade)), _ => SequenceGrades.Stages(grade, Luts));

    /// <summary>Puts the grades right after the picture of the original, before the blur, the background and the fit. All the tables follow each other in RGB:
    /// the picture only goes back to eight bits after the last one.</summary>
    /// <param name="source">The label of the picture.</param>
    /// <param name="passes">Each grade with its clock at the first frame, in the order they are applied.</param>
    /// <param name="open">Adds an input to the command and returns its number.</param>
    /// <param name="person">Adds the cut-out of the person, only when a mask asks for it.</param>
    /// <returns>The label of the graded picture.</returns>
    private string Graded(List<string> graph, int i, string source, IReadOnlyList<(GradeDocument Grade, long Clock)> passes, long count, ICollection<GradeFile>? files, Func<string[], int> open,
        Func<PersonStream>? person = null)
    {
        if (Marks is not { } marks || files is null) throw new InvalidOperationException("O trecho tem ajuste de cor, e quem monta o render não preparou as tabelas dele.");
        var enter = Enter(passes.Select(pass => pass.Grade));
        if (passes.Any(pass => GradeSteps.HasPlaces(pass.Grade))) return Masked(graph, i, source, passes, marks, enter, count, files, open, person);
        var steps = passes.SelectMany(pass => Parts(pass.Grade).SelectMany(part => part.Halation is { } halation ? [(Table: (GradeStage?)null, Halation: halation, pass.Clock)]
            : StagesOf(part.Colours).Select(stage => (Table: (GradeStage?)stage, Halation: (GradeEffect?)null, pass.Clock)))).ToArray();
        // Only floats with haldclut: with integers in separate planes, it reads the table wrong (docs/index.html#cor-render).
        var floats = steps.Any(step => step.Table is { } table && Grading.IsAnimated(table.Part));
        var line = $"[{source}]{enter},format={(floats ? "gbrpf32le" : "gbrp16le")}";
        var (moved, spread) = (0, 0);
        foreach (var (table, halation, clock) in steps)
            line = halation is not null ? Halo(graph, line, $"{i}h{++spread}", halation, floats, files)
                : Table(graph, line, !Grading.IsAnimated(table!.Part) || moved++ == 0 ? $"{i}" : $"{i}n{moved}", table, clock, count, files, open);
        graph.Add($"{line},{marks.Back}[graded{i}]");
        return $"graded{i}";
    }

    /// <summary>A grade in the order it is drawn: its colours, or the two halves of them with the halo between. A part with a halo has nothing else.</summary>
    private static IEnumerable<(GradeDocument Colours, GradeEffect? Halation)> Parts(GradeDocument grade)
    {
        var (before, after) = GradeEffects.Halates(grade) ? GradeEffects.Split(grade) : new(GradeEffects.Colours(grade), GradeFile.Nothing);
        if (Grading.Acts(before)) yield return (before, null);
        if (GradeEffects.Halates(grade)) yield return (GradeFile.Nothing, grade.Halation);
        if (Grading.Acts(after)) yield return (after, null);
    }

    /// <summary>Spreads the light over the picture of a line of filters.</summary>
    /// <param name="floats">The line has fractions. The filters of the halo take whole numbers only.</param>
    /// <returns>The line, which goes on.</returns>
    private static string Halo(List<string> graph, string line, string name, GradeEffect halation, bool floats, ICollection<GradeFile> files)
    {
        graph.Add($"{line}{(floats ? ",scale=flags=bicubic,format=gbrp16le" : "")}[corrected{name}]");
        graph.AddRange(SequenceEffects.Halo(halation, $"corrected{name}", $"halo{name}", name, files));
        return $"[halo{name}]{(floats ? "scale=flags=bicubic,format=gbrpf32le" : "null")}";
    }

    /// <summary>From the original to RGB. The number of bits comes after it.</summary>
    private string Enter(IEnumerable<GradeDocument> grades) => $"scale=flags=bicubic{(Color is { Silent: true } && grades.Any(SequenceGrades.FromLog) ? LogMatrix : "")}";

    /// <summary>Adds one table to the line of filters.</summary>
    /// <param name="name">Of the labels of a table that moves, only its own in the graph.</param>
    /// <returns>The line, which goes on.</returns>
    private string Table(List<string> graph, string line, string name, GradeStage stage, long clock, long count, ICollection<GradeFile> files, Func<string[], int> open)
    {
        if (!Grading.IsAnimated(stage.Part))
        {
            var still = SequenceGrades.Still(stage.Part, stage.Size, Luts);
            files.Add(still);
            return $"{line},{Lookup(still)}";
        }
        var moving = SequenceGrades.Moving(stage.Part, clock, count, stage.Size, Luts);
        files.Add(moving);
        var side = (int)Math.Round(Math.Pow(moving.Size, 1.5));
        // A raw file and not a pipe: FFmpeg opens every input before it draws, and a pipe that waits for its turn would lock the run.
        var input = open(["-threads", "1", "-protocol_whitelist", "file", "-f", "rawvideo", "-pixel_format", "gbrpf32le",
            "-video_size", $"{side}x{side}", "-framerate", $"{Fps}", "-i", moving.Name]);
        graph.Add($"{line}[plain{name}]");
        graph.Add($"[{input}:0]settb=1/{Fps},setpts='{SequenceGrades.Times(moving)}'[tables{name}]");
        return $"[plain{name}][tables{name}]haldclut=interp=tetrahedral,settb=1/{Fps}";
    }

    /// <summary>The picture in RGB with sixteen bits. FFmpeg goes straight from video to eight bits of RGB by a shortcut that takes the colour of the nearest
    /// sample, and an edge comes out tens of levels away from the same edge through a table (docs/index.html#cor-previa).</summary>
    internal const string Rgb = "scale=flags=bicubic,format=gbrp16le";
    private const string LogMatrix = ":in_color_matrix=bt709";

    /// <summary>A grade of this document reads the original in another matrix than FFmpeg would.</summary>
    internal bool ReadsLog => Color is { Silent: true } && SequenceGrades.Of(Document).Any(SequenceGrades.FromLog);

    private static string Lookup(GradeFile still) => $"lut3d=file={still.Name}:interp=tetrahedral";

    /// <summary>The picture in RGB through still tables, one after the other. With none, it only goes to RGB.</summary>
    internal static string ThroughTables(IEnumerable<GradeFile> still, bool log = false) => $"scale=flags=bicubic{(log ? LogMatrix : "")},format=gbrp16le{Lookups(still)}";

    /// <summary>The same tables, to go on from a picture that is already in RGB. Nothing without any.</summary>
    internal static string Lookups(IEnumerable<GradeFile> still) => string.Concat(still.Select(table => "," + Lookup(table)));
}
