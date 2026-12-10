using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// React de site (2026-12-10, Cygana react «site feito por IA»): <c>overlay.data</c>, the JSON files (the scroll.json of
/// <c>renderer/site.cjs</c>) the overlay reads, mirrored from adlib.validate_overlay_data. The skill's
/// tests/test_page_data.py rejects the same documents.
/// </summary>
public sealed class VerticalAdEditSiteTests
{
    private static JsonObject Pixel() => JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();

    private static VerticalAdParseResult<VerticalAdEdit> Parse(JsonObject edit) => VerticalAdEditContract.Parse(edit.ToJsonString());

    private static void AssertError(JsonObject edit, string code, string path)
    {
        var result = Parse(edit);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == code && error.Path == path);
    }

    [Fact]
    public void Overlay_data_is_read_by_name_and_absent_without_the_field()
    {
        Assert.Null(Parse(Pixel()).Require().Overlay.Data);

        var doc = Pixel();
        doc["overlay"]!["data"] = JsonNode.Parse("""{"A": "../site/A/0247.scroll.json", "extra": "x.JSON"}""");
        var data = Parse(doc).Require().Overlay.Data!;
        Assert.Equal("../site/A/0247.scroll.json", data["A"]);
        Assert.Equal(["A", "extra"], data.Keys.Order());
    }

    [Fact]
    public void Overlay_data_is_accepted_in_v1()
    {
        var doc = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v1-irisac.json"))!.AsObject();
        doc["overlay"]!["data"] = JsonNode.Parse("""{"main": "main.scroll.json"}""");
        Assert.Equal("main.scroll.json", Parse(doc).Require().Overlay.Data!["main"]);
    }

    [Theory]
    [InlineData("""[]""", "invalid_overlay_data", "$.overlay.data")]
    [InlineData("""{}""", "invalid_overlay_data", "$.overlay.data")]
    [InlineData("""null""", "invalid_overlay_data", "$.overlay.data")]
    [InlineData("""{"bad name": "a.json"}""", "invalid_overlay_data_name", "$.overlay.data.bad name")]
    [InlineData("""{"A": "a.txt"}""", "invalid_overlay_data", "$.overlay.data.A")]
    [InlineData("""{"A": ""}""", "invalid_overlay_data", "$.overlay.data.A")]
    [InlineData("""{"A": null}""", "invalid_overlay_data", "$.overlay.data.A")]
    [InlineData("""{"A": 3}""", "invalid_overlay_data", "$.overlay.data.A")]
    public void Invalid_overlay_data_is_rejected(string data, string code, string path)
    {
        var doc = Pixel();
        doc["overlay"]!["data"] = JsonNode.Parse(data);
        AssertError(doc, code, path);
    }

    [Fact]
    public void Overlay_data_has_a_ceiling()
    {
        var doc = Pixel();
        var data = new JsonObject();
        for (var i = 0; i <= VerticalAdEditContract.OverlayDataMax; i++) data[$"p{i}"] = $"p{i}.json";
        doc["overlay"]!["data"] = data;
        AssertError(doc, "invalid_overlay_data", "$.overlay.data");
    }

    // ---------------------------------------------------------------- sources.<id>.kind "site"

    private const string Site = """{"kind": "site", "url": "mock/index.html", "scroll": [{"t": 0, "y": 0}, {"t": 1.5, "y": "#sobre"}, {"t": 3, "text": "Planos", "offset": 90}], "targets": [{"name": "cta", "selector": ".cta"}]}""";

    private static JsonObject WithSite(string site = Site)
    {
        var doc = Pixel();
        doc["sources"]!["W"] = JsonNode.Parse(site);
        doc["takes"]![0]!["picture"] = JsonNode.Parse("""{"source": "W", "start": 0.5}""");
        return doc;
    }

    [Fact]
    public void Site_source_is_read_with_its_spec()
    {
        var edit = Parse(WithSite()).Require();
        var w = edit.Sources.Single(source => source.Id == "W");
        Assert.Equal(("site", "mock/index.html", "off"), (w.Kind, w.File, w.Tonemap));
        Assert.Equal("mobile", w.Site!.Viewport);
        Assert.Equal([0.0, 1.5, 3.0], w.Site.Scroll.Select(key => key.T));
        Assert.Equal("#sobre", w.Site.Scroll[1].Y!.Value.GetString());
        Assert.Equal(("Planos", 90.0), (w.Site.Scroll[2].Text, w.Site.Scroll[2].Offset!.Value));
        Assert.Equal("cta", Assert.Single(w.Site.Targets).Name);
        Assert.False(w.Site.Still);
        Assert.All(edit.Sources.Where(source => source.Id != "W"), source => Assert.Null(source.Kind));
        Assert.True(VerticalAdEdit.IsScreen(w));
        Assert.Equal("site", VerticalAdEdit.KindOf(w));

        var web = Parse(WithSite("""{"kind": "site", "url": "https://example.com/", "viewport": "mobile", "scroll": [{"t": 0, "y": "bottom"}], "still": true}""")).Require();
        Assert.True(web.Sources.Single(source => source.Id == "W").Site!.Still);
    }

    [Theory]
    [InlineData("""{"kind": "panel", "url": "a.html", "scroll": [{"t": 0, "y": 0}]}""", "invalid_value", "$.sources.W.kind")]
    [InlineData("""{"kind": null, "url": "a.html", "scroll": [{"t": 0, "y": 0}]}""", "invalid_type", "$.sources.W.kind")]
    [InlineData("""{"kind": "camera", "url": "a.html", "scroll": [{"t": 0, "y": 0}]}""", "unknown_property", "$.sources.W.url")]
    [InlineData("""{"kind": "site", "file": "a.mp4", "url": "a.html", "scroll": [{"t": 0, "y": 0}]}""", "unknown_property", "$.sources.W.file")]
    [InlineData("""{"kind": "site", "scroll": [{"t": 0, "y": 0}]}""", "missing_property", "$.sources.W.url")]
    [InlineData("""{"kind": "site", "url": "ftp://x", "scroll": [{"t": 0, "y": 0}]}""", "invalid_site_url", "$.sources.W.url")]
    [InlineData("""{"kind": "site", "url": "a.php", "scroll": [{"t": 0, "y": 0}]}""", "invalid_site_url", "$.sources.W.url")]
    [InlineData("""{"kind": "site", "url": "a.html", "viewport": "desktop", "scroll": [{"t": 0, "y": 0}]}""", "invalid_value", "$.sources.W.viewport")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": []}""", "invalid_site_scroll", "$.sources.W.scroll")]
    [InlineData("""{"kind": "site", "url": "a.html"}""", "missing_property", "$.sources.W.scroll")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 0}]}""", "invalid_site_scroll", "$.sources.W.scroll[0]")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 0, "y": 0, "text": "a"}]}""", "invalid_site_scroll", "$.sources.W.scroll[0]")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 1, "y": 0}, {"t": 1, "y": 9}]}""", "invalid_site_scroll", "$.sources.W.scroll[1].t")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": -1, "y": 0}]}""", "out_of_range", "$.sources.W.scroll[0].t")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 0, "y": ""}]}""", "invalid_site_scroll", "$.sources.W.scroll[0].y")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 0, "y": null}]}""", "invalid_site_scroll", "$.sources.W.scroll[0].y")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 0, "y": 0, "ease": 1}]}""", "unknown_property", "$.sources.W.scroll[0].ease")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 0, "y": 0}], "targets": [{"name": "a", "selector": ".a"}, {"name": "a", "text": "b"}]}""", "invalid_site_target", "$.sources.W.targets[1].name")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 0, "y": 0}], "targets": [{"name": "a"}]}""", "invalid_site_target", "$.sources.W.targets[0]")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 0, "y": 0}], "targets": [{"name": "a b", "selector": ".a"}]}""", "invalid_site_target", "$.sources.W.targets[0].name")]
    [InlineData("""{"kind": "site", "url": "a.html", "scroll": [{"t": 0, "y": 0}], "still": "yes"}""", "invalid_type", "$.sources.W.still")]
    public void Invalid_site_sources_are_rejected(string site, string code, string path) =>
        AssertError(WithSite(site), code, path);

    [Fact]
    public void A_take_cannot_cut_its_sound_from_a_site()
    {
        var doc = WithSite();
        doc["takes"]![1]!["source"] = "W";
        AssertError(doc, "site_take_source", "$.takes[1].source");
    }
}
