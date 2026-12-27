using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests.Color;

/// <summary>What a screen reads of a refusal instead of its message (docs/index.html#cor-recusas).</summary>
public sealed class EditRefusalTests
{
    [Theory]
    [InlineData("""{"id":"a","type":"adjust","name":"Rosto","values":{"exposure":9}}""", """{"code":"out-of-range","layer":"a","values":{"control":"exposure","min":-4,"max":4,"unit":"stops"}}""")]
    [InlineData("""{"id":"a","type":"adjust","curves":{"master":[{"x":0,"y":0},{"x":1,"y":1.1}]}}""", """{"code":"out-of-range","layer":"a","values":{"control":"master","min":0,"max":1,"axis":"y"}}""")]
    [InlineData("""{"id":"a","type":"adjust","curves":{"master":[{"x":0.5,"y":0},{"x":0.5,"y":1}]}}""", """{"code":"curve-gap","layer":"a","values":{"control":"master","gap":0.04,"around":false}}""")]
    [InlineData("""{"id":"a","type":"adjust","curves":{"hueHue":[{"x":20,"y":40},{"x":70,"y":-20}]}}""", """{"code":"hue-folds","layer":"a","values":{"control":"hueHue"}}""")]
    [InlineData("""{"id":"a","type":"adjust","mask":{"parts":[{"id":"r","type":"range","values":{"lumaStart":0.9,"lumaEnd":0.2}}]}}""", """{"code":"mask-order","layer":"a","part":"r","values":{"from":"lumaStart","to":"lumaEnd"}}""")]
    [InlineData("""{"id":"a","type":"adjust","mask":{"parts":[{"id":"r","type":"ellipse","values":{"feather":3}}]}}""", """{"code":"out-of-range","layer":"a","part":"r","values":{"control":"feather","min":0,"max":2,"unit":"side"}}""")]
    [InlineData("""{"id":"a","type":"log","options":{"profile":"s-log3"},"blend":"color"}""", """{"code":"conversion-takes","layer":"a","values":{"what":"blend"}}""")]
    [InlineData("""{"id":"b","type":"adjust"},{"id":"a","type":"log","options":{"profile":"s-log3"}}""", """{"code":"conversion-late","layer":"a"}""")]
    [InlineData("""{"id":"m","type":"adjust","values":{"exposure":1},"mask":{"parts":[{"id":"r","type":"ellipse"}]}},{"id":"a","type":"adjust","values":{"exposure":1},"input":"base","blend":"color"}""", """{"code":"base-after-mask","layer":"a"}""")]
    public void ARefusalSaysWhichControlOfWhichLayerAndWhichLimit(string layers, string expected)
    {
        var grade = Grading.Read($$"""{"version":1,"mathVersion":1,"layers":[{{layers}}]}""");
        Assert.Equal(expected, Told(Assert.Throws<ArgumentException>(() => Grading.Validate(grade, 90))));
    }

    [Fact]
    public void AnEffectIsNamedWhereThereIsNoLayer()
    {
        var grade = new GradeDocument(1, 1, [], new GradeEffect(Values: new Dictionary<string, double> { ["size"] = 4 }));
        Assert.Equal("""{"code":"out-of-range","part":"halation","values":{"control":"size","min":0.2,"max":3,"unit":"% of the longer side"}}""", Told(Assert.Throws<ArgumentException>(() => Grading.Validate(grade))));
    }

    [Fact]
    public void WhoeverRepeatsARefusalKeepsItsPlaceAndWhatHasOnlyAMessageHasNoData()
    {
        var first = EditRefusal.OfLayer(EditRefusal.LutMissing, "a", "a LUT não está neste computador.");
        Assert.Equal("Cor, camada a: a LUT não está neste computador.", first.Message);
        var away = EditRefusal.Carry(new InvalidOperationException("No outro projeto."), first, layer: "b", away: true);
        Assert.Equal(new EditRefusal("lut-missing", "a", Away: true), EditRefusal.Find(new AssemblyOperationException(2, "Lote.", away)));
        Assert.Null(EditRefusal.Find(EditRefusal.Carry(new ArgumentException("Outra."), new ArgumentException("Só o texto."))));
        Assert.Equal("frame: escolha um quadro.", EditRefusal.Field("frame", "Escolha um quadro.").Message);
    }

    private static string Told(Exception error) => JsonSerializer.Serialize(EditRefusal.Find(error), JsonSerializerOptions.Web);
}
