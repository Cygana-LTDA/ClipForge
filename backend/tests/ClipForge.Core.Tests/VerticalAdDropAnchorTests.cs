using System.Text.Json;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// The app's choice of the drop anchor, on the cases the Skill's tests/test_music_anchor_cases.py runs through music.py:
/// what the app validates has to be what the script applies.
/// </summary>
public sealed class VerticalAdDropAnchorTests
{
    [Fact]
    public void App_and_skill_choose_the_same_anchor()
    {
        var root = VerticalAdEditContractTests.FindRepositoryRoot();
        Assert.NotNull(root);
        using var fixture = JsonDocument.Parse(File.ReadAllText(Path.Combine(root, "skills", "clipforge-vertical-ad", "tests",
            "fixtures", "music-anchor", "cases.json")));
        var last = fixture.RootElement.GetProperty("takes").EnumerateArray().Last().GetString()!;
        var cases = fixture.RootElement.GetProperty("cases").EnumerateArray().ToArray();
        Assert.NotEmpty(cases);
        foreach (var item in cases)
        {
            var edit = item.GetProperty("edit");
            VerticalAdAnchor? editAnchor = null;
            if (edit.ValueKind == JsonValueKind.Number) editAnchor = VerticalAdAnchor.FromSeconds(edit.GetDouble());
            else if (edit.ValueKind == JsonValueKind.String) Assert.True(VerticalAdAnchor.TryParse(edit.GetString(), out editAnchor, out _));
            var note = item.GetProperty("note").GetString();
            var chosen = VerticalAdDropAnchor.Choose(item.GetProperty("requested").GetString(), editAnchor,
                item.GetProperty("catalog").GetString() ?? (note is null ? null : VerticalAdDropAnchor.FromLicenseNote(note)), last);
            Assert.True(chosen == new VerticalAdDropAnchor(item.GetProperty("anchor").GetString()!, item.GetProperty("source").GetString()!),
                $"{item.GetProperty("name").GetString()}: {chosen}");
        }
    }

    [Fact]
    public void Catalog_keeps_the_anchor_of_the_track()
    {
        const string track = """{"id":"a","file":"a.mp3","licenseNote":null""";
        static VerticalAdParseResult<TrackCatalog> Parse(string entry) =>
            TrackCatalogContract.Parse($$"""{"schema":"clipforge.track-catalog","version":1,"tracks":[{{entry}}]}""");

        Assert.Equal("R5:30", Parse(track + ""","dropOn":"R5:30"}""").Value!.Tracks.Single().DropOn);
        Assert.Null(Parse(track + "}").Value!.Tracks.Single().DropOn);
        Assert.False(Parse(track + ""","dropOn":5}""").IsValid);
    }
}
