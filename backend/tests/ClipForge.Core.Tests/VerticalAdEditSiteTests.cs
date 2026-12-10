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
}
