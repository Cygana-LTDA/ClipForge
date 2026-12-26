using System.Text.Json;
using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

/// <summary>The screen draws the line of a curve by itself: color-curves.json keeps it equal to the one that makes the colour (docs/index.html#cor-tela).</summary>
public sealed class GradeCurveFixtureTests
{
    private sealed record Case(string Curve, GradePoint[] Points, GradePoint[] Samples);

    [Fact]
    public void TheLineOfTheScreenIsTheCurveOfTheGrade()
    {
        var cases = JsonSerializer.Deserialize<Case[]>(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Fixtures", "color-curves.json")),
            new JsonSerializerOptions(JsonSerializerDefaults.Web))!;
        var known = GradeLayerTypes.Default.Single(type => type.Name == "adjust").Curves;
        Assert.NotEmpty(cases);
        foreach (var (name, points, samples) in cases)
        {
            var curve = new GradeCurve(points, known[name]);
            Assert.All(samples, sample => Assert.Equal(sample.Y, curve.At(sample.X), 7));
        }
    }
}
