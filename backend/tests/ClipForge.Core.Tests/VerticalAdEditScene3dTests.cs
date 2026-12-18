using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// <c>sources.&lt;id&gt;.kind "scene3d"</c> (F5 of the Cenário 3D, docs/modulo-cenario-3d.md 7.7): a room build.py renders
/// with <c>python -m scene3d.render</c>, declared by its scene document and render profile. Additive inside v2: edits
/// without the kind read as before. Mirrored from adlib.validate_scene3d_source; the skill's
/// tests/test_scene3d_source.py rejects the same documents.
/// </summary>
public sealed class VerticalAdEditScene3dTests
{
    private const string Scene = """{"kind": "scene3d", "document": "cena/scene.json", "profile": "N6"}""";

    private static JsonObject WithScene(string scene = Scene)
    {
        var doc = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();
        doc["sources"]!["SALA"] = JsonNode.Parse(scene);
        doc["takes"]![0]!["picture"] = JsonNode.Parse("""{"source": "SALA", "start": 0}""");
        return doc;
    }

    private static VerticalAdParseResult<VerticalAdEdit> Parse(JsonObject edit) => VerticalAdEditContract.Parse(edit.ToJsonString());

    private static void AssertError(JsonObject edit, string code, string path)
    {
        var result = Parse(edit);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == code && error.Path == path);
    }

    [Fact]
    public void Scene3d_source_is_read_with_its_document_and_profile()
    {
        var edit = Parse(WithScene()).Require();
        var sala = edit.Sources.Single(source => source.Id == "SALA");
        Assert.Equal(("scene3d", "cena/scene.json", "off"), (sala.Kind, sala.File, sala.Tonemap));
        Assert.Equal(new VerticalAdScene3dSource("cena/scene.json", "N6"), sala.Scene3d);
        Assert.Null(sala.Site);
        Assert.True(VerticalAdEdit.IsScreen(sala));
        Assert.Equal("SALA", edit.Takes[0].Picture!.Source);
        Assert.All(edit.Sources.Where(source => source.Id != "SALA"), source => Assert.Null(source.Scene3d));

        foreach (var profile in VerticalAdEditContract.Scene3dProfiles)
            Assert.True(Parse(WithScene($$"""{"kind": "scene3d", "document": "a.json", "profile": "{{profile}}"}""")).IsValid);
    }

    [Fact]
    public void Edits_without_the_kind_are_unchanged()
    {
        var plain = Parse(JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject()).Require();
        Assert.All(plain.Sources, source => Assert.Null(source.Scene3d));
    }

    [Theory]
    [InlineData("""{"kind": "cena", "document": "a.json", "profile": "N6"}""", "invalid_value", "$.sources.SALA.kind")]
    [InlineData("""{"kind": "scene3d", "file": "a.mp4", "document": "a.json", "profile": "N6"}""", "unknown_property", "$.sources.SALA.file")]
    [InlineData("""{"kind": "scene3d", "tonemap": "off", "document": "a.json", "profile": "N6"}""", "unknown_property", "$.sources.SALA.tonemap")]
    [InlineData("""{"kind": "scene3d", "profile": "N6"}""", "missing_property", "$.sources.SALA.document")]
    [InlineData("""{"kind": "scene3d", "document": null, "profile": "N6"}""", "invalid_type", "$.sources.SALA.document")]
    [InlineData("""{"kind": "scene3d", "document": "a.yaml", "profile": "N6"}""", "invalid_scene3d_document", "$.sources.SALA.document")]
    [InlineData("""{"kind": "scene3d", "document": "https://x/a.json", "profile": "N6"}""", "invalid_scene3d_document", "$.sources.SALA.document")]
    [InlineData("""{"kind": "scene3d", "document": "a.json"}""", "missing_property", "$.sources.SALA.profile")]
    [InlineData("""{"kind": "scene3d", "document": "a.json", "profile": "N5"}""", "invalid_value", "$.sources.SALA.profile")]
    [InlineData("""{"kind": "scene3d", "document": "a.json", "profile": "draft"}""", "invalid_value", "$.sources.SALA.profile")]
    public void Invalid_scene3d_sources_are_rejected(string scene, string code, string path) =>
        AssertError(WithScene(scene), code, path);

    [Fact]
    public void A_take_cannot_cut_its_sound_from_a_scene()
    {
        var doc = WithScene();
        doc["takes"]![1]!["source"] = "SALA";
        AssertError(doc, "scene3d_take_source", "$.takes[1].source");
    }
}
