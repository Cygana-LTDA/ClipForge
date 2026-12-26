using System.Text;
using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing.Color;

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
    internal long Bytes => Animated ? Clocks.Count * (Picture?.Bytes ?? GradeMotion.Bytes(Size)) : 0;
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
    internal const string Recipe = "/grade-v2";
    /// <summary>In the name of each table, with its grade and its size. Bump only when the same grade and size give other bytes: a new way to choose the size gives another
    /// name by itself, and the tables that a project keeps go on serving.</summary>
    private const string TableRecipe = "/grade-v1";

    /// <summary>False when every colour would come back and no light spreads: no filter is written, and the picture is the one without a grade. The grain is not
    /// here, because it is not of the picture of a segment (<see cref="GradeGraph.Grained"/>).</summary>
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
        [.. GradeStages.Of(GradeEffects.Colours(grade), Find(luts), ct).Select(stage => Grading.IsAnimated(stage.Part) ? stage with { Size = Size(stage.Part, luts, ct) } : stage)];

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

    /// <summary>Points on each side of the table (<see cref="GradeMotion.Size"/>), the same in every window of an animated grade and in a still image of it.</summary>
    internal static int Size(GradeDocument grade, IReadOnlyDictionary<string, CubeLut>? luts = null, CancellationToken ct = default) => GradeMotion.Size(grade, Find(luts), ct);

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
        var points = size ?? Size(grade, luts);
        return new($"cor-{Key(grade, $"{points} {clock} {count}")}.f32", grade, points, [.. GradeMotion.Frames(grade, clock, count)], luts);
    }

    private static string Key(GradeDocument grade, string rest) => SequenceReviewService.Hash($"{TableRecipe}\n{Grading.Signature(grade)}\n{rest}")[..32];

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

    private static async Task WriteTablesAsync(GradeFile file, string path, CancellationToken ct)
    {
        await using var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None, 0, useAsync: true);
        var pictures = file.Picture is { } mask ? file.Clocks.Select(clock => (ReadOnlyMemory<byte>)mask.Draw(clock, ct))
            : GradeMotion.Pictures(file.Grade, file.Clocks, file.Size, CubeLut.Context(Find(file.Luts)), ct);
        foreach (var picture in pictures) await stream.WriteAsync(picture, ct);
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
