using ClipForge.Core;

namespace ClipForge.Core.Tests;

public sealed class MotionValidationTests
{
    private static MotionDocument Example() => new(MotionDocument.ContractName, 1, 180, "#14204c",
        [new MotionLayer(Guid.NewGuid(), "Cartão", "shape", 30, 180, 640, 360, "#123456", 28, 48,
            null, null, 0, [new(0, 80, 920, 1, 0, "linear"), new(12, 80, 780, 1, 1, "ease-out")])]);

    [Fact]
    public void Accepts_an_entrance_with_relative_keyframes()
    {
        MotionValidation.Validate(Example());
    }

    [Theory]
    [InlineData(0)]
    [InlineData(150)]
    public void Rejects_duplicate_or_out_of_range_keyframes(int secondFrame)
    {
        var example = Example();
        var layer = example.Layers[0];
        layer.Keys[1] = layer.Keys[1] with { Frame = secondFrame };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(example));
    }

    [Fact]
    public void Rejects_keyframe_values_outside_a_finite_range()
    {
        var example = Example();
        example.Layers[0].Keys[0] = example.Layers[0].Keys[0] with { Opacity = double.NaN };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(example));
    }

    [Fact]
    public void Rejects_missing_media_reference()
    {
        var example = Example();
        example.Layers[0] = example.Layers[0] with { Kind = "image" };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(example));
    }

    private static MotionDocument Carousel() => new(MotionDocument.ContractName, 2, 90, "#111111", [],
        [new(Guid.NewGuid(), "Abertura", 30, "#222222", [], "cut", 0),
         new(Guid.NewGuid(), "Destaque", 60, "#333333", [], "slide", 12)],
        new(Guid.NewGuid(), 15, 60, 6, 0.8, 3, 6));

    [Fact]
    public void Accepts_scoped_scenes_and_a_trimmed_audio_track()
    {
        MotionValidation.Validate(Carousel());
        var old = Example();
        var json = System.Text.Json.JsonSerializer.Serialize(old, new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web));
        Assert.DoesNotContain("scenes", json);
        Assert.DoesNotContain("audio", json);
        MotionValidation.Validate(System.Text.Json.JsonSerializer.Deserialize<MotionDocument>(json,
            new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web))!);
    }

    [Fact]
    public void Rejects_mixed_versions_and_inconsistent_scene_lengths()
    {
        var document = Carousel();
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document with { Version = 1 }));
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document with { DurationFrames = 91 }));
        document.Scenes![0] = document.Scenes[0] with { Transition = "fade", TransitionFrames = 31 };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document));
    }

    [Fact]
    public void Rejects_audio_outside_the_video_or_overlapping_fades()
    {
        var document = Carousel();
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document with { Audio = document.Audio! with { EndFrame = 91 } }));
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document with { Audio = document.Audio! with { FadeInFrames = 40, FadeOutFrames = 6 } }));
    }
}
