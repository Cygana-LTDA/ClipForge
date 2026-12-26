using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using ClipForge.Core.Color;

namespace ClipForge.Color;

/// <summary>Which layers are asked for. In an ad with a person cut out, the conversion of the recording goes under the cut-out and the look over the finished picture.</summary>
public enum ColorPart { All, Conversion, Look }

/// <param name="Type">The type of the layer: <c>hdr</c>, <c>log</c> or <c>lut</c>.</param>
/// <param name="Expects">What the recording has to be: <c>hlg</c>, <c>pq</c>, a Log profile, or null when the layer does not say.</param>
public sealed record ColorConversion(string LayerId, string Type, string? Expects)
{
    /// <summary>The conversions that open the list. A technical table says what it expects; one made for ordinary video converts no recording.</summary>
    internal static int Count(IReadOnlyList<GradeLayer> acting) => acting.TakeWhile(layer => From(layer) is not null).Count();

    public static ColorConversion? Of(GradeDocument grade) => ColorTables.Acting(grade).Select(From).FirstOrDefault(found => found is not null);

    private static ColorConversion? From(GradeLayer layer)
    {
        string? Option(string name) => layer.Options?.GetValueOrDefault(name);
        return layer.Type switch
        {
            "hdr" => new(layer.Id, "hdr", Option("transfer")),
            "log" => new(layer.Id, "log", Option("profile")),
            "lut" when Option("role") == "technical" && Option("expects") != "bt709" => new(layer.Id, "lut", Option("expects") is "unknown" ? null : Option("expects")),
            _ => null
        };
    }
}

/// <summary>One file that FFmpeg reads.</summary>
/// <param name="File">The name in the folder. It comes from the colours inside, so an equal table is the same file and a table that changed is another.</param>
/// <param name="Size">Points on each side of a table.</param>
/// <param name="Tables">0 for a still table, a <c>.cube</c> for <c>lut3d</c>. Otherwise how many pictures in <c>gbrpf32le</c> the file has, for <c>haldclut</c>.</param>
/// <param name="Side">Of the picture that is one table.</param>
/// <param name="Times">The frame of each table, as an expression of <c>setpts</c> in a time base of one frame.</param>
/// <param name="Ready">False for tables that were only described.</param>
public sealed record ColorFile(string File, int Size, int Tables, int? Side, string? Times, long? Bytes, bool Ready);

/// <param name="Stages">Applied in order, with nothing rounded to 8 bits between them. Empty when no colour changes.</param>
/// <param name="Conversion">The conversion of the recording in the whole grade, also when another part was asked for.</param>
public sealed record ColorAnswer(string Signature, bool Animated, ColorConversion? Conversion, IReadOnlyList<ColorFile> Stages, IReadOnlyList<GradeNotice> Notices);

/// <summary>From a grade to the files of <c>lut3d</c> and <c>haldclut</c>. The formulas, the number of tables and their points come from the Core. How a moving colour is
/// written follows docs/index.html#cor-render, as in the Edição.</summary>
public static class ColorTables
{
    /// <summary>One minute at 30 frames a second: 3 GB in the small size.</summary>
    public const int MaxMoving = 1800;
    /// <summary>FFmpeg takes one table a frame only as a picture whose side is a cube: these are the levels 6, 8, 10 and 11 of <c>haldclut</c>. The last two are only for
    /// an imported table, whose corners fall between the points of the others.</summary>
    private static readonly int[] sizes = [36, 64, 100, 121];
    private const int OrdinarySizes = 2;
    /// <summary>Room to leave on the disk besides the tables.</summary>
    private const long Spare = 1L << 30;

    internal static IEnumerable<GradeLayer> Acting(GradeDocument grade) =>
        grade.Layers.Where(layer => layer.Enabled && (layer.Strength != 0 || layer.Keys?.ContainsKey(Grading.Strength) == true));

    /// <summary>False when every colour would come back as it went.</summary>
    internal static bool Acts(GradeDocument grade) => Acting(grade).Any(layer => layer.Keys is { Count: > 0 } || layer.Type == "lut" ||
        layer.Blend is not (null or "normal") || layer.Input is not (null or "previous") ||
        !GradeLayerTypes.Default.TryGet(layer.Type, out var type) || type.Compile(layer, new(grade.MathVersion)) is not null);

    /// <param name="clock">The first frame, on the clock of the keys.</param>
    /// <param name="count">With one frame, the answer is always still.</param>
    /// <param name="later">Leaves the moving tables unwritten: they take gigabytes, and whoever finds its result in a cache does not need them.</param>
    public static ColorAnswer Make(GradeDocument grade, ColorPart part, long clock, long count, Func<string, CubeLut?> find, string folder, bool later)
    {
        var (conversion, notices) = (ColorConversion.Of(grade), GradeNotices.Conversions(grade));
        var acting = Acting(grade).ToArray();
        var first = ColorConversion.Count(acting);
        var asked = grade with { Layers = part switch { ColorPart.Conversion => acting[..first], ColorPart.Look => acting[first..], _ => acting } };
        if (count == 1 || !Grading.IsAnimated(asked)) asked = Grading.At(asked, clock);

        var files = new List<ColorFile>();
        if (Acts(asked))
        {
            Directory.CreateDirectory(folder);
            foreach (var stage in GradeStages.Of(asked, find))
                files.Add(Grading.IsAnimated(stage.Part) ? Moving(stage.Part, clock, count, find, folder, later)
                    : Still(Grading.At(stage.Part, clock), stage.Size, find, folder));
        }
        return new(Grading.Signature(asked), Grading.IsAnimated(asked), conversion, files, notices);
    }

    private static ColorFile Still(GradeDocument grade, int size, Func<string, CubeLut?> find, string folder)
    {
        var table = GradeTable.Bake(grade, size, CubeLut.Context(find));
        var name = $"cor-{Name(table.Values.Span)}-{size}.cube";
        Write(Path.Combine(folder, name), stream =>
        {
            using var writer = new StreamWriter(stream, new UTF8Encoding(false), 1 << 16, leaveOpen: true);
            table.WriteCube(writer);
        });
        return new(name, size, 0, null, null, null, true);
    }

    private static ColorFile Moving(GradeDocument grade, long clock, long count, Func<string, CubeLut?> find, string folder, bool later)
    {
        // Only the frames where the colour changes, and always the first one: a pause costs nothing.
        var clocks = new List<long>();
        string? before = null;
        for (var frame = clock; frame < clock + count; frame++)
        {
            var now = Grading.Signature(Grading.At(grade, frame));
            if (now != before && clocks.Count == MaxMoving)
                throw new ArgumentException($"A cor animada pede mais de {MaxMoving} tabelas neste trecho. Encurte a animação ou divida o trecho.");
            if (now != before) clocks.Add(frame);
            before = now;
        }
        var context = CubeLut.Context(find);
        var size = Size(grade, clocks, context);
        // Some of the tables stand for all of them: a formula that changed gives other names, and nobody makes hundreds of tables to learn a name.
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        hash.AppendData(Encoding.UTF8.GetBytes(FormattableString.Invariant($"{Grading.Signature(grade)} {size} {clock} {count}")));
        foreach (var sample in Spread(clocks)) hash.AppendData(MemoryMarshal.AsBytes(GradeTable.Bake(Grading.At(grade, sample), size, context).Values.Span));
        var name = $"cor-{Convert.ToHexStringLower(hash.GetHashAndReset())[..32]}-{size}.f32";
        var path = Path.Combine(folder, name);
        var bytes = 3L * sizeof(float) * size * size * size * clocks.Count;
        if (!later && !File.Exists(path))
        {
            var free = new DriveInfo(Path.GetFullPath(folder)).AvailableFreeSpace;
            if (free < bytes + Spare)
                throw new IOException(FormattableString.Invariant($"As tabelas da cor animada precisam de {(bytes + Spare) / 1e9:F1} GB livres no disco, e há {free / 1e9:F1} GB. Libere {(bytes + Spare - free) / 1e9:F1} GB."));
            Write(path, stream =>
            {
                var points = size * size * size;
                var picture = new float[3 * points];
                foreach (var at in clocks)
                {
                    var values = GradeTable.Bake(Grading.At(grade, at), size, context).Values.Span;
                    // The planes in the order of FFmpeg: green, blue and red.
                    for (var index = 0; index < points; index++)
                        (picture[index], picture[points + index], picture[2 * points + index]) = (values[3 * index + 1], values[3 * index + 2], values[3 * index]);
                    stream.Write(MemoryMarshal.AsBytes(picture.AsSpan()));
                }
            });
        }
        return new(name, size, clocks.Count, (int)Math.Round(Math.Pow(size, 1.5)), Times(clocks), bytes, File.Exists(path));
    }

    /// <summary>The fewest points with which 99 colours in a hundred stay within a level of 255, in some moments of the stretch.</summary>
    private static int Size(GradeDocument grade, List<long> clocks, GradeContext context)
    {
        var known = grade.Layers.Any(layer => layer.Type == "lut") ? sizes : sizes[..OrdinarySizes];
        return known[..^1].FirstOrDefault(size => Spread(clocks).All(clock => GradeStages.Fold(Grading.Compile(Grading.At(grade, clock), context), size).Ninetynine <= 1), known[^1]);
    }

    private static IEnumerable<long> Spread(List<long> clocks)
    {
        var some = Math.Min(5, clocks.Count);
        return Enumerable.Range(0, some).Select(index => clocks[index * (clocks.Count - 1) / Math.Max(1, some - 1)]).Distinct();
    }

    /// <summary>Tables in a row differ by one frame, and each pause adds its length.</summary>
    internal static string Times(IReadOnlyList<long> clocks)
    {
        var runs = new List<(int First, long Shift)>();
        for (var index = 0; index < clocks.Count; index++)
            if (clocks[index] - clocks[0] - index is var shift && (runs.Count == 0 || runs[^1].Shift != shift)) runs.Add((index, shift));
        return Tree(CollectionsMarshal.AsSpan(runs));

        // Balanced: FFmpeg refuses an expression a hundred levels deep.
        static string Tree(ReadOnlySpan<(int First, long Shift)> runs)
        {
            if (runs.Length == 1) return FormattableString.Invariant($"N+{runs[0].Shift}");
            var half = runs.Length / 2;
            return FormattableString.Invariant($"if(lt(N,{runs[half].First}),{Tree(runs[..half])},{Tree(runs[half..])})");
        }
    }

    private static string Name(ReadOnlySpan<float> values) => Convert.ToHexStringLower(SHA256.HashData(MemoryMarshal.AsBytes(values)))[..32];

    /// <summary>Whole or not at all, and never over a file that another build may be reading.</summary>
    private static void Write(string path, Action<Stream> write)
    {
        if (File.Exists(path)) return;
        var making = $"{path}.{Guid.NewGuid():N}.partial";
        try
        {
            using (var stream = new FileStream(making, FileMode.CreateNew, FileAccess.Write, FileShare.None, 1 << 16)) write(stream);
            try { File.Move(making, path); }
            catch (IOException) when (File.Exists(path)) { }
        }
        finally { File.Delete(making); }
    }
}

/// <summary>The imported tables of the ad: <c>.cube</c> files in the folders it names, found by content.</summary>
internal sealed class LutFolders(IReadOnlyList<string> folders)
{
    private Dictionary<string, string>? paths;
    private readonly Dictionary<string, CubeLut> read = [];

    public CubeLut? Find(string sha256)
    {
        if (read.TryGetValue(sha256, out var known)) return known;
        paths ??= folders.Where(Directory.Exists).SelectMany(folder => Directory.EnumerateFiles(folder, "*.cube")).Order(StringComparer.Ordinal)
            .Where(path => new FileInfo(path).Length <= CubeLut.MaxBytes)
            .GroupBy(path => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)))).ToDictionary(group => group.Key, group => group.First());
        return paths.TryGetValue(sha256, out var found) ? read[sha256] = CubeLut.Read(File.ReadAllBytes(found)) : null;
    }
}
