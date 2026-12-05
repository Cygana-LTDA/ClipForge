using System.Security.Cryptography;

namespace ClipForge.Api.Services.Editing;

internal sealed class SequenceFonts
{
    private sealed record Face(string Alias, string Family, string Regular, string Bold);
    private readonly Face[] available;
    private readonly HashSet<string> used = new(StringComparer.Ordinal);

    internal SequenceFonts()
    {
        var windows = Environment.GetFolderPath(Environment.SpecialFolder.Fonts);
        const string dejavu = "/usr/share/fonts/truetype/dejavu";
        const string liberation = "/usr/share/fonts/truetype/liberation2";
        var candidates = OperatingSystem.IsWindows()
            ? new[] { In(windows, "sans", "Arial", "arial.ttf", "arialbd.ttf"),
                In(windows, "serif", "Times New Roman", "times.ttf", "timesbd.ttf"),
                In(windows, "mono", "Courier New", "cour.ttf", "courbd.ttf") }
            : new[] { In(dejavu, "sans", "DejaVu Sans", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
                In(dejavu, "serif", "DejaVu Serif", "DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf"),
                In(dejavu, "mono", "DejaVu Sans Mono", "DejaVuSansMono.ttf", "DejaVuSansMono-Bold.ttf"),
                In(liberation, "sans", "Liberation Sans", "LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"),
                In(liberation, "serif", "Liberation Serif", "LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf"),
                In(liberation, "mono", "Liberation Mono", "LiberationMono-Regular.ttf", "LiberationMono-Bold.ttf") };
        available = candidates.Where(face => File.Exists(face.Regular)).ToArray();
    }

    internal string Resolve(string requested, bool bold)
    {
        var face = available.FirstOrDefault(f => f.Alias == requested ||
            string.Equals(f.Family, requested, StringComparison.OrdinalIgnoreCase)) ??
            available.FirstOrDefault(f => f.Alias == "sans");
        if (face is null) return "sans-serif";
        used.Add(bold && File.Exists(face.Bold) ? face.Bold : face.Regular);
        return face.Family;
    }

    internal string[] Digests() => used.Order(StringComparer.Ordinal).Select(path =>
    {
        using var stream = File.OpenRead(path);
        return $"{path}\t{Convert.ToHexStringLower(SHA256.HashData(stream))}";
    }).ToArray();

    private static Face In(string directory, string alias, string family, string regular, string bold) =>
        new(alias, family, Path.Combine(directory, regular), Path.Combine(directory, bold));
}
