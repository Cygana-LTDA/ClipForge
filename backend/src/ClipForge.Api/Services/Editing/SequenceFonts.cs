using System.Security.Cryptography;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <param name="File">The file libass will draw with, or null when it would have to thicken a regular face.</param>
/// <param name="Warning">What was asked for and does not exist. The text still renders, as it always did.</param>
internal sealed record SequenceFont(string Family, bool Bold, string? File, string? Warning);

internal sealed class SequenceFonts
{
    private sealed record Face(string Alias, string Family, string Regular, string Bold, string? HeavyFamily = null, string? Heavy = null);
    private readonly Face[] available;
    private readonly HashSet<string> used = new(StringComparer.Ordinal);

    internal SequenceFonts()
    {
        var windows = Environment.GetFolderPath(Environment.SpecialFolder.Fonts);
        const string dejavu = "/usr/share/fonts/truetype/dejavu";
        const string liberation = "/usr/share/fonts/truetype/liberation2";
        var candidates = OperatingSystem.IsWindows()
            ? new[] { In(windows, "sans", "Arial", "arial.ttf", "arialbd.ttf") with
                    { HeavyFamily = "Arial Black", Heavy = Path.Combine(windows, "ariblk.ttf") },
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

    /// <summary>The families with a heavier face installed on this machine.</summary>
    internal string[] HeavyFonts() => available.Where(face => File.Exists(face.Heavy)).Select(face => face.Alias).ToArray();

    internal SequenceFont Resolve(FinishType style)
    {
        var (requested, bold) = (style.Font, style.Bold);
        var face = available.FirstOrDefault(f => f.Alias == requested ||
            string.Equals(f.Family, requested, StringComparison.OrdinalIgnoreCase)) ??
            available.FirstOrDefault(f => f.Alias == "sans");
        if (face is null) return new("sans-serif", bold, null, "Nenhuma fonte da Edição existe nesta máquina. O sistema escolhe outra.");
        var warning = face.Alias == requested || string.Equals(face.Family, requested, StringComparison.OrdinalIgnoreCase) ? null :
            $"A fonte «{requested}» não existe na Edição. O texto usa {face.Family}. Disponíveis: {string.Join(", ", available.Select(f => f.Alias).Distinct())}.";
        if (style.Weight == SequenceFinishing.HeavyWeight)
        {
            if (face.HeavyFamily is { } heavy && File.Exists(face.Heavy))
            {
                used.Add(face.Heavy);
                return new(heavy, false, face.Heavy, warning);
            }
            bold = true;
            warning = $"{(warning is null ? "" : warning + " ")}{face.Family} não tem um peso acima do negrito nesta máquina. O texto usa o negrito.";
        }
        var exact = !bold || File.Exists(face.Bold);
        var file = bold && exact ? face.Bold : face.Regular;
        used.Add(file);
        return new(face.Family, bold, exact ? file : null, warning);
    }

    internal string[] Digests() => used.Order(StringComparer.Ordinal).Select(path =>
    {
        using var stream = File.OpenRead(path);
        return $"{path}\t{Convert.ToHexStringLower(SHA256.HashData(stream))}";
    }).ToArray();

    private static Face In(string directory, string alias, string family, string regular, string bold) =>
        new(alias, family, Path.Combine(directory, regular), Path.Combine(directory, bold));
}
