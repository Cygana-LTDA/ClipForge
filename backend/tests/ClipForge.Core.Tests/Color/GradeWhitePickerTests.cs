using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

/// <summary>The dropper is the way back of the white: what it answers has to turn the patch grey (docs/index.html#cor-tela).</summary>
public sealed class GradeWhitePickerTests
{
    private static GradeDocument Grade(params GradeLayer[] layers) => new(1, 1, layers);
    private static GradeLayer White(double temperature = 0, double tint = 0, string? input = null) => new("base", "adjust",
        Values: new Dictionary<string, double> { ["temperature"] = temperature, ["tint"] = tint }, Input: input);

    [Theory]
    [InlineData(0, 0)]
    [InlineData(35, -12)]
    [InlineData(-60, 20)]
    [InlineData(90, 60)]
    [InlineData(-95, -45)]
    public void ItFindsTheTwoNumbersThatMadeTheWhite(double temperature, double tint)
    {
        var recorded = GradeSpaces.Encode(GradeWhite.Matrix(temperature, tint).Inverse().Times(new Rgb(.3, .3, .3)));
        var (foundTemperature, foundTint) = GradeWhitePicker.Solve(GradeSpaces.Decode(recorded))!.Value;
        Assert.InRange(foundTemperature - temperature, -.06, .06);
        Assert.InRange(foundTint - tint, -.06, .06);
    }

    [Fact]
    public void ThePatchComesOutGreyAlsoAfterOtherLayers()
    {
        // The first layer already changed the colours that arrive at the one that is going to be corrected.
        var before = new GradeLayer("antes", "adjust", Values: new Dictionary<string, double> { ["exposure"] = .4, ["gammaRed"] = 1.15 });
        Rgb[] patch = [new(.62, .55, .44), new(.6, .56, .45), new(.61, .54, .43)];
        foreach (var layers in new GradeLayer[][] { [before, White()], [White()], [before, White(input: "base")] })
        {
            var (temperature, tint) = GradeWhitePicker.Pick(patch, Grade(layers), "base", 0);
            var graded = Grading.Compile(Grade([.. layers[..^1], White(temperature, tint, layers[^1].Input)]))(new(.61, .55, .44));
            Assert.InRange(Math.Max(graded.R, Math.Max(graded.G, graded.B)) - Math.Min(graded.R, Math.Min(graded.G, graded.B)), 0, .004);
        }
    }

    /// <summary>With <c>input: base</c>, the patch is seen after the last conversion, a technical table included.</summary>
    [Fact]
    public void AWhiteThatReadsTheBaseSeesThePatchAfterATechnicalTable()
    {
        var warm = CubeLut.Read("LUT_1D_SIZE 2\n0 0 0\n1 .95 .85\n"u8.ToArray());
        var table = new GradeLayer("tabela", "lut", Options: new Dictionary<string, string> { ["table"] = warm.Sha256, ["role"] = "technical" });
        GradeLayer dim = new("estilo", "adjust", Values: new Dictionary<string, double> { ["saturation"] = 0 });
        var context = CubeLut.Context(_ => warm);
        Rgb[] patch = [new(.6, .6, .6)];
        Assert.Equal(GradeWhitePicker.Pick(patch, Grade(table, White()), "base", 0, context), GradeWhitePicker.Pick(patch, Grade(table, dim, White(input: "base")), "base", 0, context));
        Assert.NotEqual((0d, 0d), GradeWhitePicker.Pick(patch, Grade(table, dim, White(input: "base")), "base", 0, context));
    }

    [Fact]
    public void ItRefusesWhatCannotBeAWhite()
    {
        string Refusal(Rgb colour, string layer = "base", GradeDocument? grade = null) =>
            Assert.Throws<ArgumentException>(() => GradeWhitePicker.Pick([colour], grade ?? Grade(White()), layer, 0)).Message;

        Assert.Contains("estourado", Refusal(new(1, .9, .8)));
        Assert.Contains("escuro demais", Refusal(new(.02, .02, .02)));
        Assert.Contains("cor demais", Refusal(new(.8, .1, .1)));
        Assert.Contains("cor demais", Refusal(new(.1, .2, .9)));
        Assert.Contains("não está", Refusal(new(.5, .5, .5), "outra"));
        Assert.Contains("adjust", Refusal(new(.5, .5, .5), "tom", Grade(new GradeLayer("tom", "sepia"))));
    }
}
