using System.Text.Json;
using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

/// <summary>The formulas of docs/index.html#cor, against numbers that did not come from this code.</summary>
public sealed class GradeMathTests
{
    private sealed record Pair(double[] From, double[] To);
    private sealed record Reference(string Name, string Origin, GradeLayer Layer, Pair[] Colours, double Levels = .001);

    internal static GradeDocument Adjust(string values = "{}", string curves = "{}") =>
        Grading.Read($$"""{ "version": 1, "mathVersion": 1, "layers": [{ "id": "a", "type": "adjust", "values": {{values}}, "curves": {{curves}} }] }""");
    internal static double Levels(Rgb a, Rgb b) => 255 * Math.Max(Math.Abs(a.R - b.R), Math.Max(Math.Abs(a.G - b.G), Math.Abs(a.B - b.B)));
    internal static IEnumerable<Rgb> Cube(int size) => from r in Enumerable.Range(0, size) from g in Enumerable.Range(0, size) from b in Enumerable.Range(0, size)
        select new Rgb(r / (size - 1d), g / (size - 1d), b / (size - 1d));

    [Fact]
    public void EveryControlGivesTheReferenceValue()
    {
        var cases = JsonSerializer.Deserialize<Reference[]>(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Fixtures", "color-grade.json")),
            new JsonSerializerOptions(JsonSerializerDefaults.Web))!;
        Assert.All(cases, reference =>
        {
            Assert.NotEmpty(reference.Origin);
            var grade = new GradeDocument(1, 1, [reference.Layer]);
            Grading.Validate(grade);
            var pixel = Grading.Compile(grade);
            Assert.All(reference.Colours, pair => Assert.True(
                Levels(pixel(new(pair.From[0], pair.From[1], pair.From[2])), new(pair.To[0], pair.To[1], pair.To[2])) < reference.Levels, $"{reference.Name}: {pair.From[0]}"));
        });
        // Each control and curve appears in a reference, so that a new one without it is noticed.
        var type = GradeLayerTypes.Default.Single(known => known.Name == "adjust");
        var used = cases.SelectMany(reference => (reference.Layer.Values?.Keys ?? []).Concat(reference.Layer.Curves?.Keys ?? [])).ToHashSet();
        // What a channel does alone is in TheControlOfAChannelMovesOnlyThatChannel.
        string[] sameFormula = ["tint", "liftGreen", "liftBlue", "gammaRed", "gammaGreen", "gammaBlue", "gainRed", "gainBlue", "offsetRed", "offsetGreen", "green", "blue"];
        Assert.Empty(type.Parameters.Keys.Concat(type.Curves.Keys).Except(used).Except(sameFormula));
    }

    [Theory]
    // The pairs of the author of OKLab, rounded by the author to three places: XYZ, then Lab.
    [InlineData(.950, 1, 1.089, 1, 0, 0)]
    [InlineData(1, 0, 0, .450, 1.236, -.019)]
    [InlineData(0, 1, 0, .922, -.671, .263)]
    [InlineData(0, 0, 1, .153, -1.415, -.449)]
    public void OklabMatchesThePairsOfItsAuthor(double x, double y, double z, double l, double a, double b)
    {
        var lab = GradeSpaces.ToOklab(GradeMatrix.Xyz.Inverse().Times(new Rgb(x, y, z)));
        Assert.Equal(l, lab.L, .0015);
        Assert.Equal(a, lab.A, .0015);
        Assert.Equal(b, lab.B, .0015);
    }

    [Fact]
    public void TheWhiteOfALampBecomesTheWhiteOfTheScreen()
    {
        // Illuminant A, 2856 K: x 0.44758, y 0.40745 (CIE 015).
        var (u, v) = GradeWhite.Locus(2856);
        Assert.Equal(4 * .44758 / (-2 * .44758 + 12 * .40745 + 3), u, 3e-4);
        Assert.Equal(6 * .40745 / (-2 * .44758 + 12 * .40745 + 3), v, 3e-4);
        foreach (var (temperature, tint) in new[] { (-80d, 0d), (60, 0), (0, 50), (-30, -40) })
        {
            var lit = GradeMatrix.Xyz.Inverse().Times(GradeWhite.Source(temperature, tint));
            var seen = GradeWhite.Matrix(temperature, tint).Times(lit);
            Assert.Equal(seen.R, seen.G, 1e-9);
            Assert.Equal(seen.G, seen.B, 1e-9);
        }
        Assert.True(Levels(Rounded(GradeWhite.Matrix(0, 0)), new(1, 1, 1)) < 1e-9);
        Assert.Equal(1, GradeSpaces.Luminance(Rounded(GradeWhite.Matrix(70, -20))), 1e-12);
        var (warm, magenta) = (Grading.Compile(Adjust("""{"temperature":30}"""))(new(.5, .5, .5)), Grading.Compile(Adjust("""{"tint":30}"""))(new(.5, .5, .5)));
        Assert.True(warm.R > .5 && warm.B < .5);
        Assert.True(magenta.G < .5 && magenta.R > .5 && magenta.B > .5);

        static Rgb Rounded(GradeMatrix matrix) => matrix.Times(new Rgb(1, 1, 1));
    }

    [Fact]
    public void NothingChangesWithNothingAskedAndAlmostNothingWithAlmostNothing()
    {
        Assert.All(new[] { new(1, 1, []), Adjust(), Adjust("""{"exposure":0,"gain":1,"saturation":1}""", """{"master":[{"x":0,"y":0},{"x":0.5,"y":0.5},{"x":1,"y":1}],"hueHue":[{"x":0,"y":0}]}""") }, grade =>
        {
            var pixel = Grading.Compile(grade);
            Assert.All(Cube(9), colour => Assert.Equal(colour, pixel(colour)));
        });
        // Every space is crossed and comes back: this is the error of the path itself.
        var barely = Grading.Compile(Adjust("""{"exposure":1e-9,"tint":1e-7,"contrast":1.000000001,"highlights":1e-7,"shadows":-1e-7,"whites":1e-7,"blacks":1e-7,"saturation":1.000000001,"vibrance":1e-7}""",
            """{"luma":[{"x":0,"y":0},{"x":0.5,"y":0.500000001},{"x":1,"y":1}],"hueLuma":[{"x":0,"y":1.000000001}]}"""));
        Assert.All(Cube(17), colour => Assert.True(Levels(colour, barely(colour)) < .01));
    }

    [Theory]
    [InlineData("whites", -100, 0)]
    [InlineData("whites", 100, 0)]
    [InlineData("gain", 1.6, 0)]
    [InlineData("highlights", -80, 0)]
    [InlineData("highlights", -80, 1)]
    [InlineData("shadows", 80, 0)]
    [InlineData("shadows", 80, 1)]
    [InlineData("gamma", 1.5, 0)]
    [InlineData("gamma", 1.5, 1)]
    [InlineData("lift", .2, 1)]
    [InlineData("lift", -.2, 1)]
    [InlineData("blacks", -100, 1)]
    [InlineData("blacks", 100, 1)]
    public void EachToneLeavesItsOwnEndAlone(string name, double value, double end)
    {
        var pixel = Grading.Compile(Adjust(FormattableString.Invariant($$"""{"{{name}}":{{value}}}""")));
        Assert.True(Levels(new(end, end, end), pixel(new(end, end, end))) < 1e-9);
    }

    [Fact]
    public void NoToneTurnsThePictureOverEvenAtTheLimits()
    {
        var type = GradeLayerTypes.Default.Single(known => known.Name == "adjust");
        string[] tones = [.. type.Parameters.Keys.Except(["contrastPivot", "saturation", "vibrance", "temperature", "tint"])];
        foreach (var name in tones)
            foreach (var value in new[] { type.Parameters[name].Min, type.Parameters[name].Max }) Rises(new() { [name] = value });
        Rises(new() { ["gain"] = 2, ["gainRed"] = 2, ["lift"] = -.25, ["liftRed"] = -.25 });

        void Rises(Dictionary<string, double> values)
        {
            var pixel = Grading.Compile(new(1, 1, [new("a", "adjust", Values: values)]));
            var greys = Enumerable.Range(-20, 141).Select(i => pixel(new(i / 100d, i / 100d, i / 100d)).R).ToArray();
            Assert.All(greys.Zip(greys.Skip(1)), pair => Assert.True(pair.Second > pair.First, string.Join(", ", values)));
        }
    }

    [Fact]
    public void ACurveNeverPassesItsPointsAndGoesAroundWithoutASeam()
    {
        var tone = GradeLayerTypes.Default.Single(known => known.Name == "adjust").Curves["master"];
        // The points where FFmpeg's natural spline turns everything above middle grey into white.
        var hard = new GradeCurve([new(0, 0), new(.4, .1), new(.5, .8), new(1, 1)], tone);
        for (var i = 0; i <= 1000; i++)
        {
            var x = i / 1000d;
            var (low, high) = x < .4 ? (0d, .1) : x < .5 ? (.1, .8) : (.8, 1);
            Assert.InRange(hard.At(x), low - 1e-12, high + 1e-12);
        }
        var around = new GradeCurve([new(10, 20), new(120, -10), new(300, 5)], GradeLayerTypes.Default.Single(known => known.Name == "adjust").Curves["hueHue"]);
        Assert.Equal(20, around.At(370), 1e-9);
        Assert.Equal(around.At(-1), around.At(359), 1e-9);
        Assert.Equal((around.At(1e-4) - around.At(0)) / 1e-4, (around.At(0) - around.At(-1e-4)) / 1e-4, 1e-3);
        for (var hue = -400; hue <= 400; hue++) Assert.InRange(around.At(hue), -10, 20);
        var steepest = Enumerable.Range(0, 36000).Min(i => (around.At((i + 1) / 100d) - around.At(i / 100d)) * 100);
        Assert.Equal(steepest, around.SteepestFall, 1e-3);
    }

    [Fact]
    public void GreyStaysGreyInTheCurvesOfHueAndTheHueReadIsTheOneThatArrived()
    {
        const string selective = """{"hueHue":[{"x":0,"y":30},{"x":120,"y":-20}],"hueSaturation":[{"x":0,"y":2},{"x":180,"y":0}],"hueLuma":[{"x":40,"y":0.5},{"x":200,"y":1.5}],"lumaSaturation":[{"x":0.5,"y":2}],"saturationSaturation":[{"x":0,"y":2}]}""";
        var pixel = Grading.Compile(Adjust("""{"saturation":1.5,"vibrance":100}""", selective));
        for (var i = 0; i <= 255; i++) Assert.True(Levels(new(i / 255d, i / 255d, i / 255d), pixel(new(i / 255d, i / 255d, i / 255d))) < .001);
        // Red goes to where green is; the curve that removes green does not see it there.
        var red = new Rgb(.8, .3, .3);
        const string turn = """{"x":25,"y":50},{"x":180,"y":0},{"x":240,"y":0}""";
        var turned = Grading.Compile(Adjust(curves: $$"""{"hueHue":[{{turn}}]}"""))(red);
        var both = Grading.Compile(Adjust(curves: $$"""{"hueHue":[{{turn}}],"hueSaturation":[{"x":25,"y":1},{"x":60,"y":0},{"x":95,"y":1}]}"""))(red);
        Assert.True(Levels(red, turned) > 40);
        Assert.True(Levels(turned, both) < 1e-6);
    }

    /// <summary>The control of a channel does to it what the general one does to the three, and leaves the other two.</summary>
    [Theory]
    [InlineData("lift", .1)]
    [InlineData("gamma", 1.3)]
    [InlineData("gain", 1.2)]
    [InlineData("offset", .1)]
    [InlineData("curve", 0)]
    public void TheControlOfAChannelMovesOnlyThatChannel(string name, double value)
    {
        var colour = new Rgb(.3, .5, .7);
        GradePixel Of(string channel) => Grading.Compile(name == "curve" ? Adjust(curves: $$"""{"{{(channel == "" ? "master" : channel.ToLowerInvariant())}}":[{"x":0,"y":0.1},{"x":1,"y":0.8}]}""")
            : Adjust(FormattableString.Invariant($$"""{"{{name}}{{channel}}":{{value}}}""")));
        var all = Of("")(colour);
        Assert.True(all.R != colour.R && all.G != colour.G && all.B != colour.B);
        Assert.Equal(colour with { R = all.R }, Of("Red")(colour));
        Assert.Equal(colour with { G = all.G }, Of("Green")(colour));
        Assert.Equal(colour with { B = all.B }, Of("Blue")(colour));
    }

    [Fact]
    public void ColourKeepsItsHueUnderALumaCurveAndLiftedBlackComesAsGrey()
    {
        var skin = new Rgb(.8, .5, .4);
        var darker = Grading.Compile(Adjust(curves: """{"luma":[{"x":0,"y":0},{"x":0.5,"y":0.35},{"x":1,"y":1}]}"""))(skin);
        Assert.Equal(Hue(skin), Hue(darker), 1e-6);
        var lifted = Grading.Compile(Adjust(curves: """{"luma":[{"x":0,"y":0.2},{"x":1,"y":1}]}"""));
        Assert.True(Levels(new(.2, .2, .2), lifted(new(0, 0, 0))) < 1e-9);
        Assert.True(Levels(new(.2, .2, .2), lifted(new(2 / 255d, 0, 0))) < 6);

        static double Hue(Rgb colour) => GradeSpaces.ToOklab(GradeSpaces.Decode(colour)) is var lab ? Math.Atan2(lab.B, lab.A) : 0;
    }

    [Fact]
    public void MoreSaturationGoesToTheLimitOfTheScreenAndNeverPastIt()
    {
        // The most vivid red there is (its OKLab lightness, chroma and hue are 0.62796, 0.25768 and 29.234°). The measured limit rounds that tip.
        Assert.Equal(.25768, GradeGamut.Limit(.62796, 29.234 * Math.PI / 180), .004);
        Assert.Equal((0, 0), (GradeGamut.Limit(0, 1), GradeGamut.Limit(1, 1)));
        var most = Grading.Compile(Adjust("""{"saturation":2,"vibrance":100}""", """{"saturationSaturation":[{"x":0,"y":2}]}"""));
        Assert.All(Cube(17), colour =>
        {
            var vivid = most(colour);
            Assert.True(Levels(vivid, vivid.Clip()) < 3, $"{colour} {vivid}");
            Assert.True(Chroma(vivid) > Chroma(colour) - 1e-6);
        });
        var pushed = Enumerable.Range(1, 200).Select(i => i / 1000d * GradeGamut.Push(8, i / 1000d, .2)).ToArray();
        Assert.All(pushed.Zip(pushed.Skip(1)), pair => Assert.True(pair.Second > pair.First));

        static double Chroma(Rgb colour) => GradeSpaces.ToOklab(GradeSpaces.Decode(colour)) is var lab ? Math.Sqrt(lab.A * lab.A + lab.B * lab.B) : 0;
    }

    /// <summary>What was saved with the first formulas keeps its pixels: the numbers came from the program of before the second ones (0f7a0df6).</summary>
    [Fact]
    public void ATurnedHueOfBeforeStillLeavesTheScreenByTheSameNumbers()
    {
        var old = Grading.Compile(Adjust(curves: """{"hueHue":[{"x":0,"y":60}]}"""));
        Assert.True(Levels(old(new(0, 1, 0)), new(-0.7738268143079187, 1.0155765592277926, 1.1525919436342191)) < 1e-6);
        Assert.True(Levels(old(new(.8, .2, .1)), new(0.6125059832949694, 0.4166157209248178, -0.2828422564335884)) < 1e-6);
        // The worst of all: 197 levels past black.
        Assert.Equal(197.3, 255 * -Cube(17).Min(colour => old(colour) is var made ? Math.Min(made.R, Math.Min(made.G, made.B)) : 0), .1);
    }

    /// <summary>In the second formulas the vivid colours share what the new hue has: none leaves the screen, and none becomes another.</summary>
    [Theory]
    [InlineData(60, 1)]
    [InlineData(-60, 1)]
    [InlineData(20, 1)]
    [InlineData(60, 2)]
    [InlineData(-30, .7)]
    public void ATurnedHueFitsTheScreen(double turn, double saturation)
    {
        GradePixel With(double degrees) => Grading.Compile(Adjust(FormattableString.Invariant($$"""{"saturation":{{saturation}}}"""),
            FormattableString.Invariant($$"""{"hueHue":[{"x":0,"y":{{degrees}}}]}""")) with { MathVersion = 2 });
        var (turned, before) = (With(turn), Grading.Compile(Adjust(FormattableString.Invariant($$"""{"saturation":{{saturation}}}"""), FormattableString.Invariant($$"""{"hueHue":[{"x":0,"y":{{turn}}}]}"""))));
        var same = 0;
        Assert.All(Cube(17), colour =>
        {
            var made = turned(colour);
            Assert.True(Levels(made, made.Clip()) < 1, $"{colour} {made}");
            var (now, then) = (GradeSpaces.ToOklab(GradeSpaces.Decode(made)), GradeSpaces.ToOklab(GradeSpaces.Decode(before(colour))));
            // The hue is the one asked for.
            Assert.Equal(0, now.A * then.B - now.B * then.A, 1e-7);
            // A colour with room in its new hue, in chroma and in the light of its strongest channel, keeps both. More saturation goes to the exact edge, and before it went to the one of the table.
            var room = .8 * GradeGamut.Edge(then.L, Math.Atan2(then.B, then.A));
            var light = GradeSpaces.Decode(before(colour));
            if (Math.Sqrt(then.A * then.A + then.B * then.B) < room && Math.Max(light.R, Math.Max(light.G, light.B)) < .8) Assert.True(Levels(made, before(colour)) < (saturation > 1 ? 3 : .001), $"{colour} {made} {before(colour)}");
            if (Levels(made, before(colour)) < .01) same++;
        });
        // The pale and the ordinary ones do not change.
        Assert.InRange(same, 1500, 4913);
    }

    /// <summary>More vivid before is more vivid after, up to the edge; and the pure blue, whose edge is not where the others end, does not jump at a small turn.</summary>
    [Fact]
    public void TheFitKeepsTheOrderOfTheColoursAndStartsFromNoTurn()
    {
        var fitted = Enumerable.Range(1, 290).Select(i => GradeGamut.Fit(i / 1000d, .29, .15, .8)).ToArray();
        Assert.All(fitted.Zip(fitted.Skip(1)), pair => Assert.True(pair.Second > pair.First));
        Assert.Equal((.1, .15), (fitted[99], fitted[^1]), new Near());
        Assert.Equal(.2, GradeGamut.Fit(.2, .2, .25, .8));
        // The edge of the most vivid red (OKLab 0.62796, 0.25768, 29.234°), which the table of Limit rounds.
        Assert.Equal(.25768, GradeGamut.Edge(.62796, 29.234 * Math.PI / 180), 2e-4);

        foreach (var colour in new Rgb[] { new(0, 0, 1), new(0, 1, 0), new(1, 0, 0), new(1, 1, 0) })
            Assert.True(Levels(colour, Grading.Compile(Adjust(curves: """{"hueHue":[{"x":0,"y":0.001}]}""") with { MathVersion = 2 })(colour)) < 1.5, $"{colour}");
    }

    /// <summary>Two colours one level apart stay as close as the first formulas left them: a gradient of a sky or of a logo gets no border, neither in the exact colour nor in the
    /// table that draws the video. On the faces of the cube, where the most vivid colours are and the worst jumps were.</summary>
    [Fact]
    public void NeighboursStayNeighboursAfterTheTurn()
    {
        var turns = new double[] { 5, -5, 15, -15, 30, -30, 60, -60 };
        var jumps = turns.AsParallel().AsOrdered().Select(turn => (Of(turn, 1), Of(turn, 2))).ToArray();
        Assert.All(turns.Zip(jumps), pair =>
        {
            var (turn, (before, now)) = pair;
            Assert.True(now.Exact <= before.Exact + .05 && now.Table <= before.Table + .05, $"{turn}°: {before} {now}");
        });

        static (double Exact, double Table) Of(double turn, int mathVersion)
        {
            var exact = Grading.Compile(Adjust(curves: FormattableString.Invariant($$"""{"hueHue":[{"x":0,"y":{{turn}}}]}""")) with { MathVersion = mathVersion });
            // A colour on a face is made only from points of the same face.
            var table = GradeTable.Bake(colour => colour.R is 0 or 1 || colour.G is 0 or 1 || colour.B is 0 or 1 ? exact(colour) : default, threads: 1);
            return (Jump(exact), Jump(table.Sample));
        }

        static double Jump(GradePixel pixel)
        {
            var most = 0d;
            foreach (var side in new[] { 0d, 1 })
                for (var line = 0; line <= 255; line += 15)
                    foreach (var way in new Func<double, double, Rgb>[] { (u, v) => new(side, u, v), (u, v) => new(side, v, u), (u, v) => new(u, side, v), (u, v) => new(v, side, u), (u, v) => new(u, v, side), (u, v) => new(v, u, side) })
                    {
                        var last = pixel(way(line / 255d, 0)).Clip();
                        for (var step = 1; step <= 255; step++)
                        {
                            var here = pixel(way(line / 255d, step / 255d)).Clip();
                            most = Math.Max(most, Levels(last, here));
                            last = here;
                        }
                    }
            return most;
        }
    }

    /// <summary>A light that moves to keep the colour vivid never makes a brighter colour the darker of two, which would draw a dark spot in a highlight.</summary>
    [Theory]
    [InlineData(60)]
    [InlineData(-30)]
    [InlineData(-60)]
    public void ABrighterColourStaysTheBrighterOneAfterTheTurn(double turn)
    {
        var turned = Grading.Compile(Adjust(curves: FormattableString.Invariant($$"""{"hueHue":[{"x":0,"y":{{turn}}}]}""")) with { MathVersion = 2 });
        Assert.All(Cube(9).Where(colour => Math.Max(colour.R, Math.Max(colour.G, colour.B)) == 1), full =>
        {
            var lights = Enumerable.Range(1, 64).Select(i => GradeSpaces.ToOklab(GradeSpaces.Decode(turned(new(full.R * i / 64, full.G * i / 64, full.B * i / 64)))).L).ToArray();
            Assert.All(lights.Zip(lights.Skip(1)), pair => Assert.True(pair.Second > pair.First - 1e-3, $"{full}"));
        });
        // And the yellow of a logo turned to orange is an orange, not a white.
        var orange = Grading.Compile(Adjust(curves: """{"hueHue":[{"x":0,"y":-30}]}""") with { MathVersion = 2 })(new(1, 1, 0));
        Assert.True(Levels(orange, new(1, .7176, 0)) < 1, $"{orange}");
        // The pure blue turned to cyan keeps light enough to be seen, and stays darker than a sky.
        var (blue, sky) = (turned(new(0, 0, 1)), turned(new(.1, .4, 1)));
        if (turn < 0) Assert.True(blue.B > .55 && blue.G < sky.G, $"{blue} {sky}");
    }

    private sealed class Near : IEqualityComparer<(double, double)>
    {
        public bool Equals((double, double) a, (double, double) b) => Math.Abs(a.Item1 - b.Item1) < 1e-9 && Math.Abs(a.Item2 - b.Item2) < 1e-9;
        public int GetHashCode((double, double) pair) => 0;
    }

    /// <summary>A colour that another hue or more light still leaves on the screen is not taken out of it by the saturation that comes with them.</summary>
    [Theory]
    [InlineData("hueHue", 60)]
    [InlineData("hueHue", -30)]
    [InlineData("hueHue", 10)]
    [InlineData("hueLuma", 1.3)]
    [InlineData("hueLuma", .7)]
    public void SaturationStopsAtTheLimitOfWhereTheColourArrives(string curve, double y)
    {
        var points = FormattableString.Invariant($$"""{"{{curve}}":[{"x":30,"y":{{y}}}]}""");
        var (alone, more, slightly) = (Grading.Compile(Adjust(curves: points)), Grading.Compile(Adjust("""{"saturation":2}""", points)), Grading.Compile(Adjust("""{"saturation":1.0001}""", points)));
        var kept = 0;
        Assert.All(Cube(17), colour =>
        {
            var turned = alone(colour);
            // It starts from the colour without it, also where that one is already out.
            Assert.True(Levels(turned, slightly(colour)) < .1, $"{colour}");
            if (Levels(turned, turned.Clip()) > .01) return;
            kept++;
            var vivid = more(colour);
            Assert.True(Levels(vivid, vivid.Clip()) < 3, $"{colour} {vivid}");
        });
        Assert.InRange(kept, 1000, 4913);
    }

    [Fact]
    public void StrengthGoesFromThePictureToTheWholeEffect()
    {
        var grade = Adjust("""{"exposure":1,"saturation":0}""");
        var colour = new Rgb(.6, .3, .2);
        var whole = Grading.Compile(grade)(colour);
        Rgb With(double strength) => Grading.Compile(grade with { Layers = [grade.Layers[0] with { Strength = strength }] })(colour);
        Assert.Equal(colour, With(0));
        Assert.True(Levels(colour.Mix(whole, .25), With(.25)) < 1e-9);
        Assert.Equal(colour, Grading.Compile(grade with { Layers = [grade.Layers[0] with { Enabled = false }] })(colour));
    }
}
