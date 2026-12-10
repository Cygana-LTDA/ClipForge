using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// <c>sources.&lt;id&gt;.kind</c> (2026-12-10): "camera" (default) or "screen", mirrored from adlib._load_sources.
/// review.py leaves the takes of a screen source out of the colour median and warnings. The skill's
/// tests/test_review_kinds.py checks the same documents with adlib.
/// </summary>
public sealed class VerticalAdEditSourceKindTests
{
    private static JsonObject Pixel() =>
        JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();

    private static VerticalAdParseResult<VerticalAdEdit> Parse(JsonObject edit) => VerticalAdEditContract.Parse(edit.ToJsonString());

    [Fact]
    public void Kind_is_absent_by_default_and_tonemap_off_is_not_a_screen()
    {
        var edit = Parse(Pixel()).Require();

        Assert.All(edit.Sources, source => Assert.Null(source.Kind));
        Assert.Equal("off", edit.TonemapOf(edit.Sources[1]));
        Assert.Equal("camera", VerticalAdEdit.KindOf(edit.Sources[1]));
        Assert.False(VerticalAdEdit.IsScreen(edit.Sources[1]));
    }

    [Theory]
    [InlineData("camera", false)]
    [InlineData("screen", true)]
    public void Declared_kinds_are_read(string kind, bool screen)
    {
        var doc = Pixel();
        doc["sources"]!["B"]!["kind"] = kind;

        var source = Parse(doc).Require().Sources[1];
        Assert.Equal(kind, source.Kind);
        Assert.Equal(screen, VerticalAdEdit.IsScreen(source));
    }

    [Theory]
    [InlineData("\"photo\"", "invalid_value")]
    [InlineData("\"Screen\"", "invalid_value")]
    [InlineData("null", "invalid_type")]
    [InlineData("1", "invalid_type")]
    public void Unknown_or_null_kinds_are_rejected(string value, string code)
    {
        var doc = Pixel();
        doc["sources"]!["B"]!["kind"] = JsonNode.Parse(value);

        var result = Parse(doc);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == code && error.Path == "$.sources.B.kind");
    }
}
