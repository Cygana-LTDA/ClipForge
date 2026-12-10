using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// <c>takes[].layers</c> (2026-12-10, Cygana react «site feito por IA»): another source, optionally cut out, composed
/// over the take's image in the plate, mirrored from adlib.validate_layers. The skill's tests/test_layers.py loads the
/// same fixtures with adlib, so both sides accept and reject the same documents.
/// </summary>
public sealed class VerticalAdEditLayersTests
{
    private static JsonObject Layered() =>
        JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-layers.json"))!.AsObject();

    private static VerticalAdParseResult<VerticalAdEdit> Parse(JsonObject edit) => VerticalAdEditContract.Parse(edit.ToJsonString());

    private static void AssertError(JsonObject edit, string code, string path)
    {
        var result = Parse(edit);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == code && error.Path == path);
    }

    [Fact]
    public void Layers_are_read_with_their_defaults_and_absent_without_the_field()
    {
        var edit = Parse(Layered()).Require();

        var face = Assert.Single(edit.Takes[0].Layers!);
        Assert.Equal(new VerticalAdLayer("cam", 0.6, "auto", 1.0, 0.52, -30, 922, 0, new VerticalAdLayerFeather(0, 220, 0, 0), 120, 235), face);
        Assert.Equal(2, edit.Takes[1].Layers!.Count);
        Assert.Equal(new VerticalAdLayer("cam", 14.0, "matte/0249", null, 0.52, -30, 922, 0, null, 120, 235), edit.Takes[1].Layers![0]);
        Assert.Equal(new VerticalAdLayer("site", 12.5, null, null, 0.3, 700, 200, 40, null, null, null), edit.Takes[1].Layers![1]);

        var plain = VerticalAdEditContract.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json")).Require();
        Assert.All(plain.Takes, take => Assert.Null(take.Layers));
    }

    [Theory]
    [InlineData("edit-v2-invalid-layers-alpha.json", "invalid_layer_alpha", "$.takes[0].layers[0].alpha")]
    [InlineData("edit-v2-invalid-layers-start.json", "layer_start_required", "$.takes[1].layers[1].start")]
    [InlineData("edit-v2-invalid-layers-unknown-key.json", "unknown_property", "$.takes[0].layers[0].opacity")]
    [InlineData("edit-v2-invalid-layers-ramp.json", "layers_with_ramp", "$.takes[0].layers")]
    public void Invalid_fixtures_are_rejected(string file, string code, string path)
    {
        var result = VerticalAdEditContract.Parse(VerticalAdEditContractTests.Read(file));
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == code && error.Path == path);
    }

    [Theory]
    [InlineData("""[]""", "invalid_layers", "$.takes[0].layers")]
    [InlineData("""{"source": "cam"}""", "invalid_layers", "$.takes[0].layers")]
    [InlineData("""[{"source": "nada"}]""", "unknown_source", "$.takes[0].layers[0].source")]
    [InlineData("""[{"source": "cam", "matte": ""}]""", "empty_text", "$.takes[0].layers[0].matte")]
    [InlineData("""[{"source": "cam", "matte": null}]""", "invalid_type", "$.takes[0].layers[0].matte")]
    [InlineData("""[{"source": "cam", "scale": 0}]""", "out_of_range", "$.takes[0].layers[0].scale")]
    [InlineData("""[{"source": "cam", "scale": null}]""", "invalid_type", "$.takes[0].layers[0].scale")]
    [InlineData("""[{"source": "cam", "x": 10.5}]""", "invalid_type", "$.takes[0].layers[0].x")]
    [InlineData("""[{"source": "cam", "x": 1080}]""", "out_of_range", "$.takes[0].layers[0].x")]
    [InlineData("""[{"source": "cam", "y": 1920}]""", "out_of_range", "$.takes[0].layers[0].y")]
    [InlineData("""[{"source": "cam", "feather": -1}]""", "out_of_range", "$.takes[0].layers[0].feather")]
    [InlineData("""[{"source": "cam", "feather": {}}]""", "invalid_layer_feather", "$.takes[0].layers[0].feather")]
    [InlineData("""[{"source": "cam", "feather": {"middle": 4}}]""", "unknown_property", "$.takes[0].layers[0].feather.middle")]
    [InlineData("""[{"source": "cam", "alpha": [0, 255]}]""", "layer_alpha_requires_matte", "$.takes[0].layers[0].alpha")]
    [InlineData("""[{"source": "cam", "matte": "auto", "alpha": [0, 256]}]""", "invalid_layer_alpha", "$.takes[0].layers[0].alpha")]
    [InlineData("""[{"source": "cam", "warmup": 0.5}]""", "layer_warmup_requires_auto", "$.takes[0].layers[0].warmup")]
    [InlineData("""[{"source": "cam", "matte": "auto", "warmup": 9}]""", "out_of_range", "$.takes[0].layers[0].warmup")]
    [InlineData("""[{"source": "cam", "start": -1}]""", "out_of_range", "$.takes[0].layers[0].start")]
    [InlineData("""[{"source": "site"}]""", "layer_start_required", "$.takes[0].layers[0].start")]
    public void Invalid_layers_are_rejected_with_the_field_path(string layers, string code, string path)
    {
        var doc = Layered();
        doc["takes"]![0]!["layers"] = JsonNode.Parse(layers);
        AssertError(doc, code, path);
    }

    [Fact]
    public void Layers_require_v2()
    {
        var doc = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v1-irisac.json"))!.AsObject();
        doc["takes"]![0]!["layers"] = JsonNode.Parse("""[{"source": "main"}]""");
        AssertError(doc, "take_layers_requires_v2", "$.takes[0].layers");
    }

    [Fact]
    public void A_frozen_picture_accepts_layers()
    {
        var doc = Layered();
        Assert.True(Parse(doc).IsValid);
        Assert.True(Parse(doc).Require().Takes[1].Picture!.Freeze);
    }
}
