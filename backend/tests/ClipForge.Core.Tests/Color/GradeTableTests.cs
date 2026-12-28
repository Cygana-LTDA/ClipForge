using System.Globalization;
using ClipForge.Core.Color;
using static ClipForge.Core.Tests.Color.GradeMathTests;

namespace ClipForge.Core.Tests.Color;

/// <summary>The table against the exact colour (docs/index.html#cor).</summary>
public sealed class GradeTableTests
{
    private const string Usual = """{"exposure":0.3,"temperature":15,"tint":-5,"contrast":1.1,"lift":0.02,"gamma":1.1,"gain":1.05,"highlights":-30,"shadows":20,"saturation":1.1,"vibrance":20}""";

    [Fact]
    public void WithoutAnyAdjustmentTheTableIsTheIdentity()
    {
        var table = GradeTable.Bake(new GradeDocument(1, 1, []));
        Assert.Equal((65, 3 * 65 * 65 * 65), (table.Size, table.Values.Length));
        // Red first, blue last, as a .cube is read.
        Assert.Equal([1 / 64f, 0, 0], table.Values.Slice(3, 3).ToArray());
        Assert.Equal([0, 0, 1 / 64f], table.Values.Slice(3 * 65 * 65, 3).ToArray());
        Assert.All(Cube(17), colour => Assert.True(Levels(colour, table.Sample(colour)) < .1));
    }

    [Theory]
    [InlineData(Usual, "{}")]
    [InlineData("""{"exposure":1.5}""", "{}")]
    [InlineData("""{"temperature":-60,"tint":20}""", "{}")]
    [InlineData("""{"highlights":-70,"shadows":60,"whites":40,"blacks":-40}""", "{}")]
    [InlineData("""{"liftBlue":0.05,"gammaRed":1.15,"gainRed":1.1,"offset":-0.03}""", """{"luma":[{"x":0,"y":0.03},{"x":0.5,"y":0.6},{"x":1,"y":1}]}""")]
    [InlineData("{}", """{"master":[{"x":0,"y":0},{"x":0.25,"y":0.12},{"x":0.75,"y":0.88},{"x":1,"y":1}],"red":[{"x":0,"y":0.05},{"x":1,"y":0.95}]}""")]
    [InlineData("""{"saturation":1.5,"vibrance":60}""", "{}")]
    [InlineData("""{"saturation":1.2}""", """{"lumaSaturation":[{"x":0,"y":0.3},{"x":0.3,"y":1}]}""")]
    public void TheTableDiffersFromTheExactColourByOneLevelAtMostInNinetyNineOfAHundred(string values, string curves)
    {
        var random = new Random(1);
        Assert.InRange(Ninetynine(Adjust(values, curves), () => new(random.NextDouble(), random.NextDouble(), random.NextDouble())), 0, 1);
    }

    /// <summary>The narrowest curve the contract takes, on every hue, judged only by the colours it catches, from skin to vivid.</summary>
    [Theory]
    [InlineData("hueSaturation", 0, 1)]
    [InlineData("hueSaturation", 2, 1)]
    [InlineData("hueLuma", .5, 1)]
    [InlineData("hueLuma", 1.5, 1)]
    [InlineData("hueHue", 21, 0)]
    [InlineData("hueHue", -21, 0)]
    [InlineData("hueHue", 21, 0, 2)]
    [InlineData("hueHue", -21, 0, 2)]
    public void EvenTheNarrowestCurveOfHueFitsTheTable(string name, double peak, double rest, int mathVersion = 1)
    {
        var random = new Random(1);
        var narrow = GradeLayerTypes.Default.Single(known => known.Name == "adjust").Curves[name].MinGap;
        // Peaks far apart share a curve, flat between them: each has the shape it would have alone, and a table is baked for several.
        foreach (var centres in new double[][] { [40, 160, 280], [100, 220] })
        {
            var grade = new GradeDocument(1, mathVersion, [new("a", "adjust", Curves: new Dictionary<string, GradePoint[]>
                { [name] = [.. centres.SelectMany(centre => new GradePoint[] { new(centre - narrow, rest), new(centre, peak), new(centre + narrow, rest) })] })]);
            Grading.Validate(grade);
            var (table, exact) = (GradeTable.Bake(grade), Grading.Compile(grade));
            Assert.All(centres, centre => Assert.InRange(Ninetynine(table, exact, () => Caught(centre), 3000), 0, 1));

            Rgb Caught(double centre)
            {
                while (true)
                {
                    var (hue, chroma) = ((centre + narrow * (2 * random.NextDouble() - 1)) * Math.PI / 180, .03 + .09 * random.NextDouble());
                    var colour = GradeSpaces.Encode(GradeSpaces.FromOklab(new(.3 + .6 * random.NextDouble(), chroma * Math.Cos(hue), chroma * Math.Sin(hue))));
                    if (colour == colour.Clip()) return colour;
                }
            }
        }
    }

    internal static double Ninetynine(GradeDocument grade, Func<Rgb> next, int colours = 10_000)
    {
        Grading.Validate(grade);
        return Ninetynine(GradeTable.Bake(grade), Grading.Compile(grade), next, colours);
    }

    private static double Ninetynine(GradeTable table, GradePixel exact, Func<Rgb> next, int colours)
    {
        // Clipped here as the picture clips: after the interpolation.
        // The colours are drawn in order, so they are always the same, and compared on every processor.
        return Enumerable.Range(0, colours).Select(_ => next()).ToArray().AsParallel().Select(colour => Levels(table.Sample(colour).Clip(), exact(colour).Clip())).Order().ElementAt(colours * 99 / 100);
    }

    [Fact]
    public void ValuesPastWhiteStayInTheTableForTheInterpolation()
    {
        var table = GradeTable.Bake(Adjust("""{"gain":1.5,"offset":-0.1}"""), 17);
        Assert.Equal(1.35, table.Values.Span[^1], 1e-5);
        Assert.Equal(-.15, table.Values.Span[0], 1e-5);
    }

    /// <summary>Sixteen layers at the limits, all valid, multiply each other. An infinite number in the table would spoil the colours around it.</summary>
    [Fact]
    public void AsManyStrongLayersAsTheContractTakesNeverLeaveTheNumbersOfATable()
    {
        var strong = Adjust("""{"exposure":4,"contrast":2,"gain":2,"gamma":0.5,"saturation":2}""").Layers[0];
        var grade = new GradeDocument(1, 1, [.. Enumerable.Range(0, Grading.MaxLayers).Select(i => strong with { Id = $"l{i}" })]);
        Grading.Validate(grade);
        Assert.All(GradeTable.Bake(grade, 9).Values.ToArray(), value => Assert.True(float.IsFinite(value)));
        // What went far past white still comes back.
        GradeLayer Light(string id, double stops) => new(id, "adjust", Values: new Dictionary<string, double> { ["exposure"] = stops });
        var back = Grading.Compile(new(1, 1, [.. Enumerable.Range(0, 16).Select(i => Light($"l{i}", i < 8 ? 4 : -4))]));
        Assert.True(Levels(new(.7, .4, .2), back(new(.7, .4, .2))) < 1e-6);
    }

    [Fact]
    public void TheSameGradeGivesTheSameBytesWithAnyNumberOfThreads()
    {
        var grade = Adjust(Usual);
        Assert.True(GradeTable.Bake(grade, 33, threads: 1).Values.Span.SequenceEqual(GradeTable.Bake(grade, 33).Values.Span));
    }

    [Fact]
    public void TheCubeTextIsTheSameInEveryCulture()
    {
        var before = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = new("pt-BR");
            Assert.Equal("LUT_3D_SIZE 2\n0.000000 0.000000 0.000000\n0.500000 0.000000 0.000000\n0.000000 0.500000 0.000000\n0.500000 0.500000 0.000000\n" +
                "0.000000 0.000000 0.500000\n0.500000 0.000000 0.500000\n0.000000 0.500000 0.500000\n0.500000 0.500000 0.500000\n",
                GradeTable.Bake(colour => new(colour.R / 2, colour.G / 2, colour.B == 0 ? -1e-9 : colour.B / 2), 2).ToCube());
        }
        finally { CultureInfo.CurrentCulture = before; }
    }

    [Fact]
    public void BakingStopsWhenAskedAndRefusesWhatItCannotDraw()
    {
        using var stop = new CancellationTokenSource();
        Assert.ThrowsAny<OperationCanceledException>(() => GradeTable.Bake(colour => { stop.Cancel(); return colour; }, 65, ct: stop.Token));
        Assert.Throws<ArgumentOutOfRangeException>(() => GradeTable.Bake(Adjust(), 1));
        Assert.Throws<ArgumentException>(() => GradeTable.Bake(new GradeDocument(1, 1, [new("a", "adjust", Keys: new Dictionary<string, Editing.FinishKey[]> { ["exposure"] = [new(0, 1)] })])));
    }
}
