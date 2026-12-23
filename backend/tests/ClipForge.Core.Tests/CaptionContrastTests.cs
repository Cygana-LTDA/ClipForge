using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class CaptionContrastTests
{
    private sealed record Case(string Name, CaptionColors Colors, string Video, string[] Weak);

    [Fact]
    public void SaysWhichPairIsWeakAndStaysQuietAboutTheOthers()
    {
        var cases = JsonSerializer.Deserialize<Case[]>(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Fixtures", "caption-contrast.json")),
            JsonSerializerOptions.Web)!;
        foreach (var item in cases)
        {
            var found = new[] { CaptionContrast.Inside(item.Colors) }.OfType<WeakPair>().Concat(CaptionContrast.Over(item.Colors, item.Video)).ToArray();
            Assert.True(item.Weak.SequenceEqual(found.Select(weak => weak.Pair)), $"{item.Name}: {string.Join(", ", found.Select(weak => weak.Pair))}");
        }
        Assert.Equal(21, CaptionContrast.Ratio("#FFFFFF", "#000000"), 6);
    }

    // One measure for every caption of the repository: whoever recalibrates the vertical ad sees this fail.
    [Fact]
    public void KeepsTheLimitsOfTheVerticalAd()
    {
        var folder = new DirectoryInfo(AppContext.BaseDirectory);
        while (folder is not null && !File.Exists(Path.Combine(folder.FullName, "AGENTS.md")))
            folder = folder.Parent;
        var script = File.ReadAllText(Path.Combine(folder!.FullName, "verticalad", "scripts", "legenda", "capcontrast.py"));
        double Limit(string name) => double.Parse(Regex.Match(script, $@"^{name} = ([\d.]+)", RegexOptions.Multiline).Groups[1].Value, CultureInfo.InvariantCulture);
        Assert.Equal(Limit("CONTRAST_MIN"), CaptionContrast.OverVideo);
        Assert.Equal(Limit("BOX_CONTRAST_MIN"), CaptionContrast.OverBox);
    }
}
