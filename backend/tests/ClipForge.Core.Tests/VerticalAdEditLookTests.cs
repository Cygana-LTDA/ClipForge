using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// Caption look, <c>defaults</c> and <c>review</c> of <c>edit.json</c> (2026-12-23). The caption cases are the skill's own
/// fixture (verticalad/tests/legenda/test_caption_look.py reads the same file).
/// </summary>
public sealed class VerticalAdEditLookTests
{
    private static JsonObject Pixel() => JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();

    [Fact]
    public void Core_and_skill_accept_and_refuse_the_same_looks()
    {
        var root = VerticalAdEditContractTests.FindRepositoryRoot();
        Assert.NotNull(root);
        using var fixture = JsonDocument.Parse(File.ReadAllText(Path.Combine(root, "verticalad", "tests", "fixtures", "captions", "edit-looks.json")));
        foreach (var item in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var document = Pixel();
            document["captions"] = new JsonObject { ["style"] = JsonNode.Parse(item.GetProperty("style").GetRawText()) };
            var result = VerticalAdEditContract.Parse(document.ToJsonString());
            Assert.True(result.IsValid != item.TryGetProperty("error", out _), item.GetProperty("name").GetString());
        }
    }

    [Fact]
    public void Neutral_defaults_replace_only_what_is_absent()
    {
        var document = Pixel();
        document.Remove("grade");
        document.Remove("frame");
        var historical = VerticalAdEditContract.Parse(document.ToJsonString()).Require();
        Assert.Equal((VerticalAdFrame.BuildDefaults, "lotus-dark"), (historical.Frame, historical.Grade));

        document["defaults"] = "neutral";
        document["frame"] = new JsonObject { ["scale"] = 1.4 };
        var neutral = VerticalAdEditContract.Parse(document.ToJsonString()).Require();
        Assert.Equal((VerticalAdFrame.NeutralDefaults with { Scale = 1.4 }, "neutral"), (neutral.Frame, neutral.Grade));
    }

    [Theory]
    [InlineData("defaults", "\"lotus\"", "$.defaults")]
    [InlineData("defaults", "null", "$.defaults")]
    [InlineData("review", "[]", "$.review")]
    [InlineData("review", "{\"rhythm\": {}}", "$.review.rhythm")]
    [InlineData("review", "{\"glitchMax\": -1}", "$.review.glitchMax")]
    [InlineData("review", "{\"musicUnderVoiceDb\": \"off\"}", "$.review.musicUnderVoiceDb")]
    public void Invalid_defaults_and_review_are_refused(string field, string value, string path)
    {
        var document = Pixel();
        document[field] = JsonNode.Parse(value);
        Assert.Equal(path, Assert.Single(VerticalAdEditContract.Parse(document.ToJsonString()).Errors).Path);
    }

    [Fact]
    public void Review_limits_of_the_edit_are_accepted()
    {
        var document = Pixel();
        document["review"] = JsonNode.Parse("{\"rhythm\": {\"minGap\": 0.4, \"maxGap\": 12}, \"glitchMax\": \"off\", \"musicUnderVoiceDb\": 12}");
        Assert.True(VerticalAdEditContract.Parse(document.ToJsonString()).IsValid);
    }
}
