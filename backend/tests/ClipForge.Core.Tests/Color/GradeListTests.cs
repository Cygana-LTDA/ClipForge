using System.Text.Json;
using ClipForge.Core.Color;
using static ClipForge.Core.Tests.Color.GradeMathTests;

namespace ClipForge.Core.Tests.Color;

/// <summary>How one layer joins the others: <c>blend</c> and <c>input</c> (docs/index.html#cor-estilos).</summary>
public sealed class GradeListTests
{
    private static Dictionary<string, double> Values(string name, double value) => new() { [name] = value };
    private static Rgb Of(Rgb colour, params GradeLayer[] layers)
    {
        var grade = new GradeDocument(1, 1, layers);
        Grading.Validate(grade);
        return Grading.Compile(grade)(colour);
    }

    /// <summary>The formulas of the W3C worked out by hand. Below is (0.2, 0.5, 0.8); the layer is the same colour with its channels moved by an offset or, in the last two, without colour.</summary>
    [Theory]
    [InlineData("normal", .3, .6, .9)]
    [InlineData("multiply", .06, .3, .72)]
    [InlineData("screen", .44, .8, .98)]
    // Below .5 it multiplies, above it screens: 2·.2·.3; 1 − 2·.5·.4; 1 − 2·.2·.1.
    [InlineData("overlay", .12, .6, .96)]
    // .2 − .4·.2·.8; .5 + .2·(√.5 − .5); .8 + .8·(√.8 − .8).
    [InlineData("soft-light", .136, .5414214, .8755418)]
    public void EachModeFollowsItsFormula(string blend, double r, double g, double b) =>
        Assert.True(Levels(new(r, g, b), Of(new(.2, .5, .8), new GradeLayer("a", "adjust", Values: Values("offset", .1), Blend: blend))) < .001);

    [Fact]
    public void ColourAndLuminosityTakeOneSideOfEach()
    {
        var picture = new Rgb(.2, .5, .8);
        // Luma .3·.2 + .59·.5 + .11·.8 = .443: a grey layer in "color" leaves the picture with this grey, and its luma is given back by "luminosity".
        Assert.True(Levels(new(.443, .443, .443), Of(picture, new GradeLayer("a", "adjust", Values: Values("saturation", 0), Blend: "color"))) < .001);
        Assert.True(Levels(picture, Of(picture, new("a", "adjust", Values: Values("offset", .1)), new("b", "adjust", Input: "base", Blend: "luminosity"))) < .001);
        // A colour too light for its new luma is taken towards grey until it fits, and keeps the luma.
        var fitted = Of(new(1, .9, .1), new GradeLayer("a", "adjust", Values: Values("gain", .4), Blend: "luminosity"));
        Assert.Equal(.4 * (.3 + .59 * .9 + .011), .3 * fitted.R + .59 * fitted.G + .11 * fitted.B, 1e-9);
        Assert.Equal(fitted, fitted.Clip());
    }

    [Fact]
    public void ALayerThatChangesNothingStillMixesAndTheBaseIsThePictureThatArrived()
    {
        var colour = new Rgb(.6, .4, .2);
        Assert.True(Levels(new(.36, .16, .04), Of(colour, new GradeLayer("a", "adjust", Blend: "multiply"))) < 1e-9);
        GradeLayer grey = new("grey", "adjust", Values: Values("saturation", 0)), back = new("back", "adjust", Input: "base");
        Assert.Equal(colour, Of(colour, grey, back));
        // At half strength, half of what was there before and half of the original.
        Assert.True(Levels(Of(colour, grey).Mix(colour, .5), Of(colour, grey, back with { Strength = .5 })) < 1e-9);
        Assert.Equal(Of(colour, grey), Of(colour, grey, back with { Strength = 0 }));
        Assert.Equal(Of(colour, grey), Of(colour, grey, back with { Enabled = false }));
    }

    private sealed class Conversion : GradeLayerType
    {
        public override string Name => "conversion";
        public override bool First => true;
        public override bool TakesStrength => false;
        public override GradePixel Compile(GradeLayer layer, GradeContext context) => colour => new(colour.R / 2, colour.G / 2, colour.B / 2);
    }

    [Fact]
    public void TheBaseIsAlreadyConverted()
    {
        var types = new GradeLayerTypes([new Conversion(), .. GradeLayerTypes.Default]);
        var grade = new GradeDocument(1, 1, [new("in", "conversion"), new("a", "adjust", Values: Values("offset", .2)), new("b", "adjust", Input: "base")]);
        Grading.Validate(grade, types: types);
        Assert.Equal(new(.4, .3, .2), Grading.Compile(grade, types: types)(new(.8, .6, .4)));
    }

    [Theory]
    [InlineData("multiply")]
    [InlineData("screen")]
    [InlineData("overlay")]
    [InlineData("soft-light")]
    [InlineData("color")]
    [InlineData("luminosity")]
    public void WhatPassesTheEndsIsKeptAndBlackAndWhiteStay(string blend)
    {
        var same = new GradeLayer("a", "adjust", Blend: blend);
        foreach (var end in new[] { 0d, 1 }) Assert.True(Levels(new(end, end, end), Of(new(end, end, end), same)) < 1e-9);
        var past = Of(new(1.25, 1.25, 1.25), same);
        Assert.True(Levels(new(1.25, 1.25, 1.25), past) < 1e-9);
        Assert.All(Cube(6), colour => Assert.True(Levels(Of(colour, same).Clip(), Of(colour, same)) < 1e-9));
    }

    [Fact]
    public void OldDocumentsKeepTheirBytesAndSignaturesAndTheNewFieldsEnterBoth()
    {
        const string old = """{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust","enabled":true,"strength":1,"values":{"exposure":1}}]}""";
        var grade = Grading.Read(old);
        Assert.Equal(old, Grading.Write(grade));
        string Signed(GradeLayer layer) => Grading.Signature(new(1, 1, [layer]));
        var layer = grade.Layers[0];
        // Computed apart, from the text the signature had before blend and input existed.
        Assert.Equal("00f022a435bbe729346685a219ea8669484108164789a86550e6255c6c5fb8d8", Signed(layer));
        Assert.Equal(Signed(layer), Signed(layer with { Blend = "normal", Input = "previous" }));
        string[] all = [Signed(layer), Signed(layer with { Blend = "screen" }), Signed(layer with { Blend = "multiply" }), Signed(layer with { Input = "base" }), Signed(layer with { Blend = "screen", Input = "base" })];
        Assert.Equal(all.Length, all.Distinct().Count());

        var text = old.Replace("\"values\":{\"exposure\":1}", "\"values\":{\"exposure\":1},\"blend\":\"soft-light\",\"input\":\"base\"");
        Assert.Equal(text, Grading.Write(Grading.Read(text)));
        Assert.Contains("contrato", Assert.Throws<ArgumentException>(() => Grading.Read(text.Replace("\"soft-light\"", "{}"))).Message);
        var announced = JsonSerializer.SerializeToElement(Grading.Capabilities(), new JsonSerializerOptions(JsonSerializerDefaults.Web));
        Assert.Equal("""["normal","multiply","screen","overlay","soft-light","color","luminosity"]""", announced.GetProperty("blends").GetRawText());
        Assert.Equal("""["previous","base"]""", announced.GetProperty("inputs").GetRawText());
    }
}
