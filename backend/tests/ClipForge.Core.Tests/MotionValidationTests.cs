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
}
