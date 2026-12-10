using System.Text.Json;

namespace ClipForge.Api.Tests;

/// <summary>
/// sources.&lt;id&gt;.kind "site" (2026-12-10): a page the Skill records scrolling at build time. Its <c>file</c> is the url,
/// so the detail reports it as not verified, with the reason, instead of a missing raw file.
/// </summary>
public sealed class VerticalAdSiteSourceTests
{
    [Fact]
    public async Task Site_source_is_reported_as_not_verified_instead_of_missing()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var local = Path.Combine(sandbox.OutsideFolder, "IMG_0240.MOV");
        await File.WriteAllBytesAsync(local, new byte[16]);
        var edit = JsonSerializer.Serialize(new Dictionary<string, object>
        {
            ["schema"] = "clipforge.vertical-ad-edit",
            ["version"] = 2,
            ["title"] = "Site",
            ["brand"] = "demo",
            ["sources"] = new Dictionary<string, object>
            {
                ["cam"] = new { file = local.Replace('\\', '/') },
                ["site"] = new { kind = "site", url = "mock/index.html", scroll = new object[] { new { t = 0.0, y = 0 }, new { t = 2.0, y = "#planos" } } },
            },
            ["frame"] = new { scale = 1.2 },
            ["intro"] = new { seconds = 1.0 },
            ["takes"] = new object[] { new { id = "R1", source = "cam", start = 0.0, end = 2.0, text = "Olha", picture = new { source = "site", start = 0.0 } } },
            ["endCard"] = new { seconds = 1.0 },
            ["overlay"] = new { timeline = "timeline.js" },
            ["output"] = "Clips/Lote/010 - Site.mp4",
        });
        sandbox.WriteWorkspace("site", edit);

        using var detail = await sandbox.GetJsonAsync("/api/vertical-ads/site");
        var sources = detail.RootElement.GetProperty("sources").EnumerateArray().ToDictionary(source => source.GetProperty("id").GetString()!);
        var site = sources["site"];
        Assert.Equal("mock/index.html", site.GetProperty("file").GetString());
        Assert.False(site.GetProperty("exists").GetBoolean());
        Assert.False(site.GetProperty("verified").GetBoolean());
        Assert.StartsWith("Site:", site.GetProperty("unverifiedReason").GetString());
        Assert.True(sources["cam"].GetProperty("verified").GetBoolean());
        Assert.True(sources["cam"].GetProperty("exists").GetBoolean());
    }
}
