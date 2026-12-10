using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// <c>scenes.fitSafe</c> (2026-12-10, IRISAC «O desconto das duas»): opt-in that keeps the Scenes cards inside the
/// safe area of the destinations, mirrored from adlib.validate_scenes (tests/test_scenes_fitsafe.py checks the same
/// documents on the Skill side). Accepted in v1 and v2.
/// </summary>
public sealed class VerticalAdEditScenesTests
{
    private static JsonObject Edit(string name) => JsonNode.Parse(VerticalAdEditContractTests.Read(name))!.AsObject();

    private static VerticalAdParseResult<VerticalAdEdit> Parse(JsonObject edit) => VerticalAdEditContract.Parse(edit.ToJsonString());

    private static void AssertError(JsonObject edit, string code, string path)
    {
        var result = Parse(edit);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == code && error.Path == path);
    }

    [Theory]
    [InlineData("edit-v1-irisac.json")]
    [InlineData("edit-v2-pixel.json")]
    public void Scenes_fit_is_an_opt_in_boolean(string fixture)
    {
        var doc = Edit(fixture);
        Assert.False(Parse(doc).Require().ScenesFitSafe);
        doc["scenes"] = new JsonObject { ["fitSafe"] = true };
        Assert.True(Parse(doc).Require().ScenesFitSafe);
        doc["scenes"] = new JsonObject { ["fitSafe"] = false };
        Assert.False(Parse(doc).Require().ScenesFitSafe);
        doc["scenes"] = new JsonObject();
        Assert.False(Parse(doc).Require().ScenesFitSafe);
    }

    [Fact]
    public void Invalid_scenes_are_rejected_never_repaired()
    {
        var doc = Edit("edit-v1-irisac.json");
        doc["scenes"] = new JsonObject { ["fitSafe"] = "yes" };
        AssertError(doc, "invalid_type", "$.scenes.fitSafe");
        doc["scenes"] = new JsonObject { ["fitSafe"] = null };
        AssertError(doc, "invalid_type", "$.scenes.fitSafe");
        doc["scenes"] = new JsonObject { ["fitSafe"] = true, ["margin"] = 20 };
        AssertError(doc, "unknown_field", "$.scenes.margin");
        doc["scenes"] = null;
        AssertError(doc, "invalid_type", "$.scenes");
        doc["scenes"] = true;
        AssertError(doc, "invalid_type", "$.scenes");
    }
}
