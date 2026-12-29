using System.Buffers.Binary;
using System.Text;

namespace ClipForge.Api.Services;

/// <summary>The font families this machine has, by the names libass can ask for. Only names are read, never copied or
/// downloaded, so a requested font that does not exist can be reported instead of silently becoming another one.</summary>
internal static class InstalledFonts
{
    private static readonly Lazy<Dictionary<string, List<(string Path, bool Bold)>>> Families = new(Read);

    internal static bool Has(string family) => Families.Value.ContainsKey(family.Trim());

    internal static string? BoldFile(string family) =>
        Families.Value.GetValueOrDefault(family.Trim())?.Where(face => face.Bold && !face.Path.EndsWith(".ttc", StringComparison.OrdinalIgnoreCase))
            .Select(face => face.Path).FirstOrDefault();

    /// <summary>What reading a broken or forbidden font file throws.</summary>
    internal static bool Unreadable(Exception error) => error is IOException or UnauthorizedAccessException or InvalidDataException or
        ArgumentException or IndexOutOfRangeException or OverflowException or KeyNotFoundException;

    private static Dictionary<string, List<(string, bool)>> Read()
    {
        var home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        string[] folders = OperatingSystem.IsWindows()
            ? [Environment.GetFolderPath(Environment.SpecialFolder.Fonts),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Microsoft", "Windows", "Fonts")]
            : ["/usr/share/fonts", "/usr/local/share/fonts", Path.Combine(home, ".fonts"), Path.Combine(home, ".local", "share", "fonts")];
        var options = new EnumerationOptions { RecurseSubdirectories = !OperatingSystem.IsWindows(), IgnoreInaccessible = true };
        var families = new Dictionary<string, List<(string, bool)>>(StringComparer.OrdinalIgnoreCase);
        foreach (var path in folders.Where(Directory.Exists).SelectMany(folder => Directory.EnumerateFiles(folder, "*", options))
            .Where(path => Path.GetExtension(path).ToLowerInvariant() is ".ttf" or ".otf" or ".ttc").Order(StringComparer.OrdinalIgnoreCase))
        {
            try
            {
                foreach (var (name, bold) in Names(path))
                {
                    if (!families.TryGetValue(name, out var files)) families[name] = files = [];
                    files.Add((path, bold));
                }
            }
            catch (Exception error) when (Unreadable(error)) { } // One broken file must not hide the other fonts.
        }
        return families;
    }

    private static HashSet<(string, bool)> Names(string path)
    {
        using var stream = File.OpenRead(path);
        var header = Part(stream, 0, 12);
        var origins = Encoding.ASCII.GetString(header, 0, 4) == "ttcf"
            ? Enumerable.Range(0, checked((int)Math.Min(U32(header, 8), 64))).Select(i => (long)U32(Part(stream, 12 + 4 * i, 4), 0)).ToArray()
            : [0L];
        var names = new HashSet<(string, bool)>();
        foreach (var origin in origins)
        {
            var count = U16(Part(stream, origin + 4, 2), 0);
            var directory = Part(stream, origin + 12, 16 * count);
            byte[]? table = null, os2 = null;
            for (var i = 0; i < count; i++)
            {
                var tag = Encoding.ASCII.GetString(directory, 16 * i, 4);
                if (tag == "name") table = Part(stream, U32(directory, 16 * i + 8), checked((int)Math.Min(U32(directory, 16 * i + 12), 1 << 20)));
                if (tag == "OS/2") os2 = Part(stream, U32(directory, 16 * i + 8), 64);
            }
            if (table is null || os2 is null) continue;
            var bold = (U16(os2, 62) & 0x20) != 0;
            for (var i = 0; i < U16(table, 2); i++)
            {
                var record = 6 + 12 * i;
                if (U16(table, record) != 3 || U16(table, record + 6) is not (1 or 4 or 16)) continue;
                names.Add((Encoding.BigEndianUnicode.GetString(table, U16(table, 4) + U16(table, record + 10), U16(table, record + 8)), bold));
            }
        }
        return names;
    }

    private static byte[] Part(FileStream stream, long offset, int length)
    {
        var part = new byte[length];
        stream.Position = offset;
        stream.ReadExactly(part);
        return part;
    }

    private static int U16(byte[] data, int at) => BinaryPrimitives.ReadUInt16BigEndian(data.AsSpan(at));
    private static uint U32(byte[] data, int at) => BinaryPrimitives.ReadUInt32BigEndian(data.AsSpan(at));
}
