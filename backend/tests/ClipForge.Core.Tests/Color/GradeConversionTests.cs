using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

public sealed class GradeConversionTests
{
    /// <summary>The Edição and the vertical ad each had their own test for this. The answers here are the ones both gave.</summary>
    [Theory]
    [InlineData("hdr", "transfer=hlg", "hlg", true, false)]
    [InlineData("hdr", null, null, true, false)]
    [InlineData("log", "profile=s-log3", "s-log3", true, true)]
    [InlineData("lut", "role=technical", null, true, false)]
    [InlineData("lut", "role=technical expects=unknown", null, true, false)]
    [InlineData("lut", "role=technical expects=s-log3 produces=bt709", "s-log3", true, true)]
    [InlineData("lut", "role=technical expects=pq", "pq", true, false)]
    [InlineData("lut", "role=technical expects=s-log3 produces=v-log", "s-log3", false, true)]
    [InlineData("lut", "role=technical expects=s-log3 produces=unknown", "s-log3", false, true)]
    public void ALayerThatConvertsSaysFromWhatAndToWhat(string type, string? options, string? expects, bool ordinary, bool fromLog)
    {
        var conversion = GradeConversion.Of(Layer(type, options))!;
        Assert.Equal((type, expects, ordinary, fromLog), (conversion.Type, conversion.Expects, conversion.Ordinary, conversion.FromLog));
        Assert.Single(GradeConversion.In(new(1, 1, [new("b", "adjust"), Layer(type, options)])));
        Assert.Empty(GradeConversion.In(new(1, 1, [Layer(type, options) with { Enabled = false }])));
    }

    [Theory]
    [InlineData("adjust", null)]
    [InlineData("lut", null)]
    [InlineData("lut", "role=creative expects=s-log3")]
    [InlineData("lut", "role=technical expects=bt709")]
    [InlineData("lut", "role=technical expects=bt709 produces=bt709")]
    public void OtherLayersConvertNoRecording(string type, string? options)
    {
        Assert.Null(GradeConversion.Of(Layer(type, options)));
        // A technical table made for ordinary video still takes the place of a conversion, over the whole picture.
        Assert.Equal(options?.Contains("technical") == true, GradeStages.Converts(Layer(type, options)));
    }

    private static GradeLayer Layer(string type, string? options) => new("a", type, Options: options?.Split(' ').Select(pair => pair.Split('=')).ToDictionary(pair => pair[0], pair => pair[1]));
}
