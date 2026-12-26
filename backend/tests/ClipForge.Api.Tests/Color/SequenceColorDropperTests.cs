using System.Text.Json;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;

namespace ClipForge.Api.Tests;

/// <summary>The dropper of a mask (docs/index.html#cor-tela): the range it makes has to take the colour that was pointed at, and leave the others.</summary>
public sealed class SequenceColorDropperTests
{
    private static readonly int[] Shirt = [40, 90, 170];

    [Theory]
    [InlineData(0)]
    [InlineData(.8)]
    public void TheRangeTakesTheClothInTheShadeAndLeavesTheSkinTheWallAndAnotherCloth(double exposure)
    {
        // What comes before the layer changes the colour that arrives there, and the range is of that one.
        var prior = new GradeLayer("antes", "adjust", Values: new Dictionary<string, double> { ["exposure"] = exposure });
        var key = MaskRange.Key(new("cor", GradeMasks.Range, Values: Pick(Shirt, prior)));
        var arrives = Grading.Compile(new(1, 1, [prior]));
        double Of(int r, int g, int b) => key(arrives(new(r / 255d, g / 255d, b / 255d)));

        Assert.Equal(1, Of(40, 90, 170), 2);
        Assert.InRange(Of(22, 52, 100), .9, 1);
        Assert.Equal(0, Of(205, 160, 135), 2);
        Assert.Equal(0, Of(170, 170, 172), 2);
        Assert.Equal(0, Of(60, 140, 60), 2);
    }

    [Fact]
    public void AWallWithoutColourIsFoundByItsLightAndRedGoesAroundZero()
    {
        var wall = MaskRange.Key(new("parede", GradeMasks.Range, Values: Pick([190, 190, 188])));
        Assert.Equal((1d, 0d, 0d), (Math.Round(wall(new(.745, .745, .737)), 2), Math.Round(wall(new(.1, .1, .1)), 2), Math.Round(wall(new(.8, .2, .2)), 2)));
        var red = Pick([200, 20, 80]);
        Assert.True(red["hueStart"] > red["hueEnd"]);
        Assert.Equal(1, MaskRange.Key(new("vermelho", GradeMasks.Range, Values: red))(new(200 / 255d, 20 / 255d, 80 / 255d)), 2);
    }

    [Fact]
    public void ALayerThatIsNotThereIsRefused() =>
        Assert.Contains("outra", Assert.Throws<ArgumentException>(() => Pick(Shirt, layer: "outra")).Message);

    private static IReadOnlyDictionary<string, double> Pick(int[] pixel, GradeLayer? prior = null, string layer = "roupa")
    {
        var grade = new GradeDocument(1, 1, [.. prior is null ? Array.Empty<GradeLayer>() : [prior], new("roupa", "adjust")]);
        // A little noise, as a sensor has.
        int[][] pixels = [.. Enumerable.Range(-2, 5).Select(step => pixel.Select(value => Math.Clamp(value + step, 0, 255)).ToArray())];
        var (request, read) = SequenceColorWhite.Read(JsonDocument.Parse($$"""{"grade":{{Grading.Write(grade)}},"layer":"{{layer}}","pixels":{{JsonSerializer.Serialize(pixels)}}}""").RootElement);
        return SequenceColorDropper.Pick(request, read, null, false).Values;
    }
}
