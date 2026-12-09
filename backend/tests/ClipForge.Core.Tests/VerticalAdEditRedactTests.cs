using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// <c>takes[].redact</c> (2026-12-09, Shiva Switch part 2): blur or fill regions of the plate with keyframed boxes,
/// mirrored from adlib.validate_redact. The skill's tests/test_redact.py loads the same fixtures with adlib, so both
/// sides accept and reject the same documents.
/// </summary>
public sealed class VerticalAdEditRedactTests
{
    private static JsonObject Redacted() =>
        JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-redact.json"))!.AsObject();

    private static VerticalAdParseResult<VerticalAdEdit> Parse(JsonObject edit) => VerticalAdEditContract.Parse(edit.ToJsonString());

    private static void AssertError(JsonObject edit, string code, string path)
    {
        var result = Parse(edit);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == code && error.Path == path);
    }

    private static JsonArray RegionOf(JsonObject edit) => edit["takes"]![0]!["redact"]!.AsArray();

    [Fact]
    public void Regions_are_read_per_take_and_absent_without_the_field()
    {
        var edit = Parse(Redacted()).Require();

        var regions = edit.Takes[0].Redact!;
        Assert.Equal(2, regions.Count);
        Assert.Equal("blur", regions[0].Mode);
        Assert.Null(regions[0].Color);
        Assert.Equal(new VerticalAdRedactionKey[] { new(0, 120, 980, 420, 300), new(1.5, 180, 1010, 380, 260), new(3.2, 240, 1060, 300, 220) },
            regions[0].Keys);
        Assert.Equal(new VerticalAdRedaction("fill", "#101010", regions[1].Keys), regions[1]);
        Assert.Equal(new VerticalAdRedactionKey(0, 0, 0, 1080, 160), Assert.Single(Assert.Single(edit.Takes[1].Redact!).Keys));

        var plain = VerticalAdEditContract.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json")).Require();
        Assert.All(plain.Takes, take => Assert.Null(take.Redact));
    }

    [Fact]
    public void Redact_is_accepted_in_v1()
    {
        // build_plates builds v1 plates too, so the field is additive in both versions (like takes[].caption)
        var doc = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v1-irisac.json"))!.AsObject();
        doc["takes"]![0]!["redact"] = JsonNode.Parse("""[{"mode": "fill", "keys": [{"at": 0, "box": [0, 0, 1080, 200]}]}]""");
        Assert.Equal("fill", Assert.Single(Parse(doc).Require().Takes[0].Redact!).Mode);
    }

    [Theory]
    [InlineData("""{}""", "invalid_redact", "$.takes[0].redact")]
    [InlineData("""[{"mode": "blur", "color": "#000000", "keys": [{"at": 0, "box": [0, 0, 9, 9]}]}]""",
        "redact_color_requires_fill", "$.takes[0].redact[0].color")]
    [InlineData("""[{"mode": "fill", "color": "black", "keys": [{"at": 0, "box": [0, 0, 9, 9]}]}]""",
        "invalid_color", "$.takes[0].redact[0].color")]
    [InlineData("""[{"mode": "blur", "label": "x", "keys": [{"at": 0, "box": [0, 0, 9, 9]}]}]""",
        "unknown_property", "$.takes[0].redact[0].label")]
    [InlineData("""[{"mode": "blur", "keys": []}]""", "invalid_redact_keys", "$.takes[0].redact[0].keys")]
    [InlineData("""[{"mode": "blur", "keys": [{"at": 0, "box": [0, 1900, 100, 40]}]}]""",
        "redact_box_outside_frame", "$.takes[0].redact[0].keys[0].box")]
    [InlineData("""[{"mode": "blur", "keys": [{"at": 0, "box": [0, 0, 0, 40]}]}]""", "invalid_redact_box", "$.takes[0].redact[0].keys[0].box")]
    [InlineData("""[{"mode": "blur", "keys": [{"at": 0, "box": [0, 0, 40]}]}]""", "invalid_redact_box", "$.takes[0].redact[0].keys[0].box")]
    [InlineData("""[{"mode": "blur", "keys": [{"at": 0.5, "box": [0, 0, 9, 9]}, {"at": 0.5, "box": [0, 0, 9, 9]}]}]""",
        "redact_keys_out_of_order", "$.takes[0].redact[0].keys[1].at")]
    [InlineData("""[{"mode": "blur", "keys": [{"at": -0.1, "box": [0, 0, 9, 9]}]}]""", "out_of_range", "$.takes[0].redact[0].keys[0].at")]
    [InlineData("""[{"mode": "blur", "keys": [{"box": [0, 0, 9, 9]}]}]""", "missing_property", "$.takes[0].redact[0].keys[0].at")]
    public void Invalid_regions_are_rejected_with_the_field_path(string redact, string code, string path)
    {
        var doc = Redacted();
        doc["takes"]![0]!["redact"] = JsonNode.Parse(redact);
        AssertError(doc, code, path);
    }

    [Fact]
    public void At_is_checked_against_the_frame_exact_take_length()
    {
        // R1 is 4.85-8.05: 96 frames at 30 fps (3.2 s), so a key at 3.21 is past it
        var doc = Redacted();
        RegionOf(doc)[0]!["keys"]![2]!["at"] = 3.21;
        AssertError(doc, "redact_after_take_end", "$.takes[0].redact[0].keys[2].at");
        // 24 fps: round(3.2 * 24) = 77 frames = 3.2083 s, so 3.205 fits
        doc["fps"] = 24;
        RegionOf(doc)[0]!["keys"]![2]!["at"] = 3.205;
        Assert.True(Parse(doc).IsValid);
    }

    [Fact]
    public void Hook_takes_check_at_with_the_edit_fps()
    {
        // the hook's takes are validated in a holder document; it must carry the edit's fps
        var doc = Redacted();
        doc["fps"] = 24;
        var hookTake = JsonNode.Parse(doc["takes"]![0]!.ToJsonString())!.AsObject();
        hookTake["redact"]![0]!["keys"]![2]!["at"] = 3.205;
        doc["hooks"] = new JsonArray(new JsonObject { ["id"] = "B", ["takes"] = new JsonArray(hookTake) });
        Assert.True(Parse(doc).IsValid, string.Join("; ", Parse(doc).Errors.Select(e => $"{e.Path}: {e.Message}")));
        hookTake = JsonNode.Parse(hookTake.ToJsonString())!.AsObject();
        hookTake["redact"]![0]!["keys"]![2]!["at"] = 3.25;
        doc["hooks"] = new JsonArray(new JsonObject { ["id"] = "B", ["takes"] = new JsonArray(hookTake) });
        AssertError(doc, "redact_after_take_end", "$.hooks[0].takes[0].redact[0].keys[2].at");
    }
}
