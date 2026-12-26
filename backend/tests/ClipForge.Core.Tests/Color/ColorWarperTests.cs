using ClipForge.Core.Color;
using static ClipForge.Core.Tests.Color.GradeMathTests;

namespace ClipForge.Core.Tests.Color;

/// <summary>The mesh of hue and saturation (docs/index.html#cor-estilos).</summary>
public sealed class ColorWarperTests
{
    private const int Rings = ColorWarperLayer.Rings, Columns = ColorWarperLayer.Columns;

    private static double[][] Grid(double rest, params (int Ring, int Column, double Value)[] points)
    {
        var grid = Enumerable.Range(0, Rings).Select(_ => Enumerable.Repeat(rest, Columns).ToArray()).ToArray();
        foreach (var (ring, column, value) in points) grid[ring][column] = value;
        return grid;
    }

    private static GradeDocument Warp(double[][]? hue = null, double[][]? saturation = null)
    {
        var grids = new Dictionary<string, double[][]>();
        if (hue is not null) grids["hue"] = hue;
        if (saturation is not null) grids["saturation"] = saturation;
        return new(1, 1, [new("w", "color-warper", Grids: grids)]);
    }

    private static GradePixel Drawn(GradeDocument grade)
    {
        Grading.Validate(grade);
        return Grading.Compile(grade);
    }

    private static Rgb Colour(double light, double chroma, double hue) => GradeSpaces.Encode(GradeSpaces.FromOklab(
        new(light, chroma * Math.Cos(hue * Math.PI / 180), chroma * Math.Sin(hue * Math.PI / 180))));
    private static (double Hue, double Chroma) Place(Rgb colour)
    {
        var lab = GradeSpaces.ToOklab(GradeSpaces.Decode(colour));
        return ((Math.Atan2(lab.B, lab.A) * 180 / Math.PI + 360) % 360, Math.Sqrt(lab.A * lab.A + lab.B * lab.B));
    }

    [Fact]
    public void AMeshAtRestIsTheIdentity()
    {
        foreach (var grade in new[] { Warp(), Warp(Grid(0), Grid(1)) })
        {
            var pixel = Drawn(grade);
            Assert.All(Cube(6), colour => Assert.Equal(colour, pixel(colour)));
        }
    }

    [Fact]
    public void AColourUnderAPointGoesExactlyWhereThePointGoesAndOnlyTheNeighbourhoodMoves()
    {
        var pixel = Drawn(Warp(Grid(0, (0, 4, 15)), Grid(1, (0, 4, .8))));
        var (hue, chroma) = Place(pixel(Colour(.7, .06, 120)));
        Assert.Equal(135, hue, .001);
        Assert.Equal(.048, chroma, 1e-5);
        // Two columns away and two rings away nothing knows of it.
        foreach (var far in new[] { Colour(.7, .06, 185), Colour(.7, .06, 55), Colour(.7, .06, 300), Colour(.8, .185, 120) }) Assert.Equal(far, pixel(far));
        for (var level = 0d; level <= 1; level += .125) Assert.True(Levels(new(level, level, level), pixel(new(level, level, level))) < .001);
    }

    [Fact]
    public void TheWholeMeshTogetherMovesTheColoursNearGreyTooAndOnePointDoesNot()
    {
        var (all, one) = (Drawn(Warp(Grid(40), Grid(.5))), Drawn(Warp(Grid(0, (0, 4, 15)))));
        foreach (var chroma in new[] { .005, .03, .1 })
        {
            var (hue, left) = Place(all(Colour(.6, chroma, 120)));
            Assert.Equal(160, hue, .01);
            // A little less than half where the new hue has less room on the screen than the old one.
            Assert.InRange(left, .45 * chroma, .5 * chroma + 1e-6);
        }
        Assert.InRange(Place(one(Colour(.6, .005, 120))).Hue, 120, 121);
    }

    [Fact]
    public void ThereIsNoSeamAtZeroDegrees()
    {
        // The same movement on both sides of the seam and far from it.
        var (seam, inside) = (new ColorWarperLayer.Mesh((_, column) => column is 11 or 0 ? 12 : 0, (_, _) => 1), new ColorWarperLayer.Mesh((_, column) => column is 5 or 6 ? 12 : 0, (_, _) => 1));
        for (var hue = -60d; hue <= 60; hue += 2.5)
        {
            var (a, b) = (seam.At(hue, .1), inside.At(hue + 180, .1));
            Assert.Equal(b.Turn, a.Turn, 1e-9);
            Assert.Equal(b.Room, a.Room, 1e-9);
        }
        Assert.Equal(seam.At(-1e-9, .1).Turn, seam.At(0, .1).Turn, 1e-6);
        Assert.Equal(seam.At(360, .1).Turn, seam.At(0, .1).Turn, 1e-9);
    }

    [Fact]
    public void SmoothMeshesAreAccepted()
    {
        double[][] Wave(double rest, double height, int waves) => [.. Enumerable.Range(0, Rings).Select(_ => Enumerable.Range(0, Columns)
            .Select(column => rest + height * Math.Sin(Math.Tau * waves * column / Columns)).ToArray())];
        Assert.All(new[] { Warp(Grid(60)), Warp(Grid(-60)), Warp(null, Grid(2)), Warp(null, Grid(.25)), Warp(Grid(30), Grid(1.5)), Warp(Wave(0, 40, 1)), Warp(Wave(0, 20, 2)),
            Warp(Wave(0, 30, 1), Wave(1, .4, 1)), Warp(Grid(0, (0, 2, 15))), Warp(Grid(0, (1, 8, -15))), Warp(null, Grid(1, (0, 2, .6))), Warp(null, Grid(1, (0, 2, 1.25))) },
            grade => Grading.Validate(grade));
    }

    [Theory]
    // The point passes its neighbour, two points cross, and a ring falls inside the one before it.
    [InlineData("hue", 1, 2, 45, 0, "linha 2, coluna 3 (matiz 60°, croma 0.12)")]
    [InlineData("hue", 0, 8, 25, -25, "linha 1, coluna")]
    [InlineData("saturation", 1, 3, .3, 1, "linha 2, coluna 4 (matiz 90°, croma 0.12)")]
    [InlineData("saturation", 0, 0, 2, 1, "linha 1, coluna 1 (matiz 0°, croma 0.06)")]
    public void AFoldIsRefusedAndTheMessageSaysWhichPointToTakeBack(string grid, int ring, int column, double value, double next, string point)
    {
        var moved = Grid(grid == "hue" ? 0 : 1, (ring, column, value), (ring, column + 1, next));
        var problem = Assert.Throws<ArgumentException>(() => Grading.Validate(grid == "hue" ? Warp(moved) : Warp(null, moved))).Message;
        Assert.Contains("a malha dobra perto do matiz", problem);
        Assert.Contains("Recue o ponto da " + point, problem);
    }

    /// <summary>Against another way of seeing a fold: small triangles of colours that come out turned over.</summary>
    [Fact]
    public void NoAcceptedMeshTurnsAPatchOfColoursOver()
    {
        var random = new Random(7);
        var (accepted, folded) = (0, 0);
        for (var i = 0; i < 40; i++)
        {
            var reach = 5 + i;
            var (hue, saturation) = (Grid(0), Grid(1));
            for (var ring = 0; ring < Rings; ring++)
                for (var column = 0; column < Columns; column++)
                    (hue[ring][column], saturation[ring][column]) = (reach * (random.NextDouble() - .5), 1 + reach / 100d * (random.NextDouble() - .5));
            var mesh = new ColorWarperLayer.Mesh((ring, column) => hue[ring][column], (ring, column) => saturation[ring][column]);
            var turned = false;
            for (var h = 0d; h < 360 && !turned; h += 3)
                for (var chroma = .01; chroma < .12 && !turned; chroma += .01)
                    turned = Turn(Moved(h, chroma), Moved(h + .01, chroma), Moved(h, chroma + 1e-5)) <= 0;
            var refused = Record.Exception(() => Grading.Validate(Warp(hue, saturation))) is ArgumentException;
            if (turned) { folded++; Assert.True(refused); }
            if (!refused) accepted++;

            (double A, double B) Moved(double h, double chroma)
            {
                var place = mesh.At(h, chroma);
                var (sin, cos) = Math.SinCos((h + place.Turn) * Math.PI / 180);
                return (chroma * place.Scale * cos, chroma * place.Scale * sin);
            }
        }
        // Both answers were put to the test.
        Assert.True(accepted > 5 && folded > 5, $"{accepted} {folded}");

        // Positive when the hue still grows to the left of the chroma, as it does before the mesh.
        static double Turn((double A, double B) at, (double A, double B) hue, (double A, double B) chroma) =>
            (chroma.A - at.A) * (hue.B - at.B) - (chroma.B - at.B) * (hue.A - at.A);
    }

    [Fact]
    public void TheTableFollowsTheMeshAndNoColourLeavesTheScreen()
    {
        var random = new Random(1);
        foreach (var grade in new[] { Warp(Grid(0, (0, 2, 18), (0, 8, -18))), Warp(null, Grid(1, (0, 2, .5), (0, 8, 1.25))), Warp(null, Grid(1.5)) }) Assert.InRange(Error(grade), 0, 1);
        // Every hue turned at once passes the level by a little, all of it in the purest colours (docs/index.html#cor-estilos).
        Assert.InRange(Error(Warp(Grid(25), Grid(1.5))), 0, 1.5);
        double Error(GradeDocument grade) => GradeTableTests.Ninetynine(grade, () => new(random.NextDouble(), random.NextDouble(), random.NextDouble()));

        var vivid = Drawn(Warp(Grid(40), Grid(2)));
        Assert.All(Cube(17), colour => Assert.True(vivid(colour) is var made && Levels(made, made.Clip()) < .01));
    }
}
