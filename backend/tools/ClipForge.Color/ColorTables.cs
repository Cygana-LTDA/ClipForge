using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Color;

/// <summary>Which layers are asked for. In an ad with a person cut out, the conversion of the recording goes under the cut-out and the look over the finished picture.</summary>
public enum ColorPart { All, Conversion, Look }

/// <param name="Type">The type of the layer: <c>hdr</c>, <c>log</c> or <c>lut</c>.</param>
/// <param name="Expects">What the recording has to be: <c>hlg</c>, <c>pq</c>, a Log profile, or null when the layer does not say.</param>
public sealed record ColorConversion(string LayerId, string Type, string? Expects)
{
    /// <summary>The recording is Log: a file of it that names no matrix is read as BT.709 (docs/index.html#cor-render).</summary>
    public bool FromLog => GradeLogProfiles.Find(Expects) is not null;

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

/// <summary>From a grade to the files of <c>lut3d</c> and <c>haldclut</c>. The formulas, the number of tables, their points and how a moving colour is written come from the
/// Core, as in the Edição (docs/index.html#cor-render).</summary>
public static class ColorTables
{
    /// <summary>One minute at 30 frames a second: 3 GB in the small size.</summary>
    public const int MaxMoving = SequenceFinishing.MaxGradeFrames;
    /// <summary>Room to leave on the disk besides the tables.</summary>
    private const long Spare = 1L << 30;

    internal static IEnumerable<GradeLayer> Acting(GradeDocument grade) =>
        grade.Layers.Where(layer => layer.Enabled && (layer.Strength != 0 || layer.Keys?.ContainsKey(Grading.Strength) == true));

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
        if (Grading.Acts(asked))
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
        // One more than the most: a long animation is refused without walking all of it.
        var clocks = GradeMotion.Frames(grade, clock, count).Take(MaxMoving + 1).ToArray();
        if (clocks.Length > MaxMoving)
            throw new ArgumentException($"A cor animada pede mais de {MaxMoving} tabelas neste trecho. Encurte a animação ou divida o trecho.");
        var context = CubeLut.Context(find);
        var size = GradeMotion.Size(grade, find);
        // Some of the tables stand for all of them: a formula that changed gives other names, and nobody makes hundreds of tables to learn a name.
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        hash.AppendData(Encoding.UTF8.GetBytes(FormattableString.Invariant($"{Grading.Signature(grade)} {size} {clock} {count}")));
        foreach (var sample in Spread(clocks)) hash.AppendData(MemoryMarshal.AsBytes(GradeTable.Bake(Grading.At(grade, sample), size, context).Values.Span));
        var name = $"cor-{Convert.ToHexStringLower(hash.GetHashAndReset())[..32]}-{size}.f32";
        var path = Path.Combine(folder, name);
        var bytes = GradeMotion.Bytes(size) * clocks.Length;
        if (!later && !File.Exists(path))
        {
            var free = new DriveInfo(Path.GetFullPath(folder)).AvailableFreeSpace;
            if (free < bytes + Spare)
                throw new IOException(FormattableString.Invariant($"As tabelas da cor animada precisam de {(bytes + Spare) / 1e9:F1} GB livres no disco, e há {free / 1e9:F1} GB. Libere {(bytes + Spare - free) / 1e9:F1} GB."));
            Write(path, stream =>
            {
                foreach (var picture in GradeMotion.Pictures(grade, clocks, size, context)) stream.Write(picture.Span);
            });
        }
        return new(name, size, clocks.Length, GradeMotion.Side(size), GradeMotion.Times(clocks), bytes, File.Exists(path));
    }

    private static IEnumerable<long> Spread(long[] clocks)
    {
        var some = Math.Min(5, clocks.Length);
        return Enumerable.Range(0, some).Select(index => clocks[index * (clocks.Length - 1) / Math.Max(1, some - 1)]).Distinct();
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
