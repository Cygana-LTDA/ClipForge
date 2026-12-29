using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// 2026-12-10, mirrored from the skill: <c>captions.dropBackground</c> (adlib.validate_optional_fields; the words stage
/// leaves background voice out of captions.js, audio/analisar/voz_de_fundo.py) and the caption <c>box</c> (capstyle.validate_style; a
/// translucent box behind each caption word). The skill's tests/test_caption_drop_background.py and
/// tests/test_caption_box.py check the same rules with adlib and capstyle.
/// </summary>
public sealed class VerticalAdEditCaptionBoxTests
{
    private static JsonObject Pixel() =>
        JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();

    private static VerticalAdParseResult<VerticalAdEdit> Parse(JsonObject edit) => VerticalAdEditContract.Parse(edit.ToJsonString());

    private static JsonObject Captions(JsonObject doc)
    {
        if (doc["captions"] is not JsonObject captions)
        {
            captions = new JsonObject();
            doc["captions"] = captions;
        }
        return captions;
    }

    [Fact]
    public void Without_the_fields_nothing_is_set()
    {
        var edit = Parse(Pixel()).Require();

        Assert.False(edit.CaptionsDropBackground);
        Assert.Null(edit.CaptionStyle?.Box);
        Assert.All(edit.Takes, take => Assert.Null(take.Caption?.Box));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void Drop_background_is_read(bool value)
    {
        var doc = Pixel();
        Captions(doc)["dropBackground"] = value;

        Assert.Equal(value, Parse(doc).Require().CaptionsDropBackground);
    }

    [Theory]
    [InlineData("\"sim\"")]
    [InlineData("1")]
    [InlineData("null")]
    public void Drop_background_is_strictly_boolean(string value)
    {
        var doc = Pixel();
        Captions(doc)["dropBackground"] = JsonNode.Parse(value);

        var result = Parse(doc);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == "invalid_type" && error.Path == "$.captions.dropBackground");
    }

    [Fact]
    public void Box_is_read_in_the_default_and_per_take()
    {
        var doc = Pixel();
        Captions(doc)["style"] = JsonNode.Parse("""{"box": {}}""");
        doc["takes"]![0]!["caption"] = JsonNode.Parse("""{"box": {"color": "#102030", "opacity": 0.7, "padding": 12, "radius": 0}}""");
        doc["takes"]![1]!["caption"] = JsonNode.Parse("""{"box": "none"}""");

        var edit = Parse(doc).Require();
        Assert.Equal(new VerticalAdCaptionBox(false, null, null, null, null), edit.CaptionStyle!.Box);
        Assert.Equal(new VerticalAdCaptionBox(false, "#102030", 0.7, 12, 0), edit.Takes[0].Caption!.Box);
        Assert.Equal(new VerticalAdCaptionBox(true, null, null, null, null), edit.Takes[1].Caption!.Box);
    }

    [Theory]
    [InlineData("\"pill\"", "$.takes[0].caption.box")]
    [InlineData("""{"colour": "#000000"}""", "$.takes[0].caption.box.colour")]
    [InlineData("""{"color": "#00000080"}""", "$.takes[0].caption.box.color")]
    [InlineData("""{"opacity": 0}""", "$.takes[0].caption.box.opacity")]
    [InlineData("""{"opacity": 1.2}""", "$.takes[0].caption.box.opacity")]
    [InlineData("""{"padding": 1081}""", "$.takes[0].caption.box.padding")]
    [InlineData("""{"radius": -1}""", "$.takes[0].caption.box.radius")]
    [InlineData("""{"radius": null}""", "$.takes[0].caption.box.radius")]
    public void Invalid_boxes_are_rejected(string box, string path)
    {
        var doc = Pixel();
        doc["takes"]![0]!["caption"] = JsonNode.Parse($$"""{"box": {{box}}}""");

        var result = Parse(doc);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Path == path);
    }

    [Fact]
    public void Hide_takes_no_box()
    {
        var doc = Pixel();
        doc["takes"]![0]!["caption"] = JsonNode.Parse("""{"hide": true, "box": {}}""");

        var result = Parse(doc);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == "caption_hide_with_style");
    }
}
