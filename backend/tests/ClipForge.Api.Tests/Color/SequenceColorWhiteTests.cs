using System.Text.Json;
using ClipForge.Api.Services.Editing.Color;

namespace ClipForge.Api.Tests;

/// <summary>What the dropper of the screen may send (docs/index.html#cor-tela). The calculation is tested in Core.</summary>
public sealed class SequenceColorWhiteTests
{
    private const string Grade = """{"version":1,"mathVersion":1,"layers":[{"id":"ajuste","type":"adjust"}]}""";
    private static JsonElement Body(string layer, string pixels, string rest = "") =>
        JsonDocument.Parse($$"""{"grade":{{Grade}},"layer":"{{layer}}","pixels":{{pixels}}{{rest}}}""").RootElement;

    [Fact]
    public void AWarmPatchAsksForColderAndGreyAsksForNothing()
    {
        Assert.Equal(new ColorWhite(0, 0), SequenceColorWhite.Pick(Body("ajuste", "[[128,128,128],[130,130,130]]", ",\"frame\":4")));
        Assert.InRange(SequenceColorWhite.Pick(Body("ajuste", "[[160,140,110]]")).Temperature, -99, -10);
    }

    [Theory]
    [InlineData("ajuste", "[]", "")]
    [InlineData("ajuste", "[[1,2]]", "")]
    [InlineData("ajuste", "[[1,2,300]]", "")]
    [InlineData("ajuste", "[[1,2,\"3\"]]", "")]
    [InlineData("ajuste", "[[120,120,120]]", ",\"frame\":-1")]
    [InlineData("ajuste", "[[120,120,120]]", ",\"kelvin\":6500")]
    [InlineData("outra", "[[120,120,120]]", "")]
    public void ABadRequestIsRefusedWithAReason(string layer, string pixels, string rest) =>
        Assert.NotEmpty(Assert.Throws<ArgumentException>(() => SequenceColorWhite.Pick(Body(layer, pixels, rest))).Message);
}
