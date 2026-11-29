using System.Text.Json;
using ClipForge.Core.Timeline;

namespace ClipForge.Core.Tests;

public sealed class TimelineDocumentTests
{
    [Fact]
    public void Scene_duration_rounds_up_after_padding_and_preserves_all_spoken_samples()
    {
        Assert.Equal(1, TimelineValidation.SceneFrames(800, 0));
        Assert.Equal(2, TimelineValidation.SceneFrames(801, 0));
        Assert.Equal(4, TimelineValidation.SceneFrames(2400, 1));
        Assert.Equal(301, TimelineValidation.SceneFrames(1, 10_000));
        Assert.Throws<ArgumentOutOfRangeException>(() => TimelineValidation.SceneFrames(0, 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => TimelineValidation.SceneFrames(481, 10_001));
    }

    [Fact]
    public void Rejects_unknown_contract_duplicate_paragraphs_and_invalid_visual_settings()
    {
        var scene = new TimelineScene(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), "zoom-in", 0, new(0.1m, 0.2m, 0.7m, 0.6m),
            [new(0, 0.50m, 0.50m, 1), new(42, 0.55m, 0.48m, 1.2m)], "dip", 12);
        var document = new TimelineDocument(TimelineDocument.ContractName, TimelineDocument.CurrentVersion, Guid.NewGuid(), [scene]);

        Assert.Null(TimelineValidation.Validate(document));
        Assert.NotNull(TimelineValidation.Validate(document with { Version = 2 }));
        Assert.NotNull(TimelineValidation.Validate(document with { Scenes = [scene, scene] }));
        Assert.NotNull(TimelineValidation.Validate(document with { Scenes = [scene with { Crop = new(0.5m, 0, 0.6m, 1) }] }));
        Assert.NotNull(TimelineValidation.Validate(document with { Scenes = [scene with { Transition = "cut" }] }));
        Assert.NotNull(TimelineValidation.Validate(document with { Scenes = [scene with { Keyframes = [new(1, 0.5m, 0.5m, 1)] }] }));
        Assert.NotNull(TimelineValidation.Validate(document with { Music = new(Guid.NewGuid(), 0.5m) }));
    }

    [Fact]
    public void External_document_rejects_unknown_members_in_nested_scenes()
    {
        var valid = $$"""
            {"contract":"clipforge.timeline-document","version":1,"narrationRevisionId":"{{Guid.NewGuid()}}","scenes":[
            {"paragraphId":"{{Guid.NewGuid()}}","visualSelectionId":"{{Guid.NewGuid()}}","visualAssetId":"{{Guid.NewGuid()}}",
            "imageMotion":"none","sourceInMilliseconds":0,"crop":null,"keyframes":[],"transition":"cut","transitionFrames":0}]}
            """;
        var options = new JsonSerializerOptions(JsonSerializerDefaults.Web);
        Assert.Null(TimelineValidation.Validate(JsonSerializer.Deserialize<TimelineDocument>(valid, options)));
        var invalid = valid.Replace("\"imageMotion\":\"none\"", "\"imageMotion\":\"none\",\"sceneDurationSeconds\":4", StringComparison.Ordinal);
        Assert.Throws<JsonException>(() => JsonSerializer.Deserialize<TimelineDocument>(invalid, options));
    }
}
