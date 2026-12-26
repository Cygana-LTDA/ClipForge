using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using static ClipForge.Core.Tests.Color.GradeMathTests;

namespace ClipForge.Core.Tests.Color;

/// <summary>Where a layer acts (docs/index.html#cor-mascaras): the contract, the windows, the range of colours, how they are joined and how the list is divided.</summary>
public sealed class GradeMaskTests
{
    private static Dictionary<string, double> Values(params (string Name, double Value)[] values) => values.ToDictionary(one => one.Name, one => one.Value);
    private static GradeMaskPart Window(string type, string combine = "add", params (string, double)[] values) => new(type, type, combine, Values: Values(values));
    private static GradeDocument Grade(params GradeLayer[] layers) => new(1, 1, layers);
    private static GradeLayer Offset(string id, double value, GradeMask? mask = null, string? input = null) => new(id, "adjust", Values: Values(("offset", value)), Mask: mask, Input: input);
    private static GradeDocument Read(string mask) => Grading.Read($$"""{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust","enabled":true,"strength":1,"values":{"exposure":1},"mask":{{mask}}}]}""");

    [Fact]
    public void AMaskIsReadCheckedAndWrittenWithTheSameBytes()
    {
        const string mask = """
            {"parts":[{"id":"rosto","type":"ellipse","combine":"add","strength":1,"values":{"feather":0.2},"keys":{"x":[{"frame":0,"value":0.4,"curve":"hold"},{"frame":30,"value":0.6,"curve":"linear"}]},"unseen":[{"startFrame":3,"endFrame":9,"reason":"no-face"}]},{"id":"p","type":"polygon","combine":"subtract","invert":true,"strength":0.5,"points":[{"x":0,"y":0},{"x":1,"y":0},{"x":0,"y":1}]}],"invert":true}
            """;
        var grade = Read(mask);
        Grading.Validate(grade, 31);
        Assert.Contains($"\"mask\":{mask.Trim()}", Grading.Write(grade));
        Assert.Equal(31, Grading.KeyExtent(grade));
        Assert.False(Grading.IsAnimated(grade));
        Assert.True(GradeMasks.Moves(grade.Layers[0].Mask!));
        var still = Grading.At(grade, 30).Layers[0].Mask!;
        Assert.Equal((.6, .2), (still.Parts[0].Values!["x"], still.Parts[0].Values!["feather"]));
        Assert.Null(still.Parts[0].Keys);
        Assert.Contains("internos ao trecho", Assert.Throws<ArgumentException>(() => Grading.Validate(grade, 30)).Message);
    }

    [Fact]
    public void WhatIsWrongIsRefusedWithTheReason()
    {
        Refused("de 1 a 8 partes", """{"parts":[]}""");
        Refused("id só dela", """{"parts":[{"id":"a","type":"person"},{"id":"a","type":"person"}]}""");
        Refused("camada a: máscara, parte j: tipo desconhecido (star). Use ellipse", """{"parts":[{"id":"j","type":"star"}]}""");
        Refused("só pode somar", """{"parts":[{"id":"j","type":"person","combine":"subtract"}]}""");
        Refused("combine: use add, subtract, intersect", """{"parts":[{"id":"j","type":"person","combine":"xor"}]}""");
        Refused("strength: use um valor entre 0 e 1", """{"parts":[{"id":"j","type":"person","strength":2}]}""");
        Refused("controle que não existe (width). Use x, y, rotation, feather", """{"parts":[{"id":"j","type":"gradient","values":{"width":1}}]}""");
        Refused("feather: use um valor entre 0 e 2", """{"parts":[{"id":"j","type":"ellipse","values":{"feather":-1}}]}""");
        Refused("parado e animado", """{"parts":[{"id":"j","type":"ellipse","values":{"x":0},"keys":{"x":[{"frame":0,"value":0}]}}]}""");
        Refused("só as janelas aceitam quadros-chave", """{"parts":[{"id":"j","type":"range","keys":{"blur":[{"frame":0,"value":0}]}}]}""");
        Refused("de 3 a 32 pontos", """{"parts":[{"id":"j","type":"polygon"}]}""");
        Refused("só polygon tem points", """{"parts":[{"id":"j","type":"ellipse","points":[{"x":0,"y":0}]}]}""");
        Refused("lumaStart precisa ser menor", """{"parts":[{"id":"j","type":"range","values":{"lumaStart":0.8,"lumaEnd":0.2}}]}""");
        Refused("são o mesmo matiz", """{"parts":[{"id":"j","type":"range","values":{"hueStart":20,"hueEnd":20}}]}""");
        Refused("são o mesmo matiz", """{"parts":[{"id":"j","type":"range","values":{"hueStart":360,"hueEnd":0}}]}""");
        Refused("unseen", """{"parts":[{"id":"j","type":"ellipse","unseen":[{"startFrame":9,"endFrame":3,"reason":"x"}]}]}""");
        Assert.Contains("não segue o contrato", Assert.Throws<ArgumentException>(() => Read("""{"shape":"ellipse"}""")).Message);
        var hdr = Grade(new GradeLayer("c", "hdr", Options: new Dictionary<string, string> { ["transfer"] = "hlg" }, Mask: new([Window("ellipse")])));
        Assert.Contains("vale para a imagem inteira", Assert.Throws<ArgumentException>(() => Grading.Validate(hdr)).Message);

        static void Refused(string expected, string mask) => Assert.Contains(expected, Assert.Throws<ArgumentException>(() => Grading.Validate(Read(mask), 90)).Message);
    }

    [Fact]
    public void AfterAMaskTheBaseTakesNoBlendAndNoAnimatedStrength()
    {
        GradeMask mask = new([Window("ellipse")]);
        var after = new GradeLayer("b", "adjust", Input: "base");
        Grading.Validate(Grade(Offset("a", .1, mask), after));
        Assert.Contains("camada b: depois de uma camada com máscara, input base só aceita blend normal", Refused(after with { Blend = "color" }));
        Assert.Contains("não aceita força animada", Refused(after with { Keys = new Dictionary<string, FinishKey[]> { ["strength"] = [new(0, 0), new(9, 1)] } }));
        // Before the mask, and in the masked layer itself, every combination is a function of the base.
        Grading.Validate(Grade(after with { Blend = "color" }, Offset("a", .1, mask)));
        Grading.Validate(Grade(Offset("a", .1), after with { Blend = "color", Mask = mask }));
        // Switched off, a mask does not get in the way.
        Grading.Validate(Grade(Offset("a", .1, mask) with { Enabled = false }, after with { Blend = "color" }));

        string Refused(GradeLayer layer) => Assert.Throws<ArgumentException>(() => Grading.Validate(Grade(Offset("a", .1, mask), layer))).Message;
    }

    [Fact]
    public void TheSignatureFollowsTheMask()
    {
        var signatures = new[]
        {
            Grade(Offset("a", .1)), Grade(Offset("a", .1, new([Window("ellipse")]))), Grade(Offset("a", .1, new([Window("ellipse")], true))),
            Grade(Offset("a", .1, new([Window("ellipse", "add", ("x", .4))]))), Grade(Offset("a", .1, new([Window("rectangle")]))),
            Grade(Offset("a", .1, new([Window("ellipse") with { Strength = .5 }]))), Grade(Offset("a", .1, new([Window("ellipse") with { Invert = true }]))),
            Grade(Offset("a", .1, new([Window("ellipse"), Window("rectangle", "subtract")]))), Grade(Offset("a", .1, new([Window("ellipse"), Window("rectangle", "intersect")]))),
            Grade(Offset("a", .1, new([Window("ellipse") with { Keys = new Dictionary<string, FinishKey[]> { ["x"] = [new(0, .4)] } }]))),
            Grade(Offset("a", .1, new([Window("polygon") with { Points = [new(0, 0), new(1, 0), new(0, 1)] }]))), Grade(Offset("a", .1, new([Window("polygon") with { Points = [new(0, 0), new(1, 0), new(0, .9)] }])))
        }.Select(grade => Grading.Signature(grade)).ToArray();
        Assert.Equal(signatures.Length, signatures.Distinct().Count());
        // A default written down, the name of a part and the marks of a followed face draw nothing.
        Assert.Equal(signatures[1], Grading.Signature(Grade(Offset("a", .1, new([Window("ellipse", "add", ("x", .5)) with { Id = "other", Unseen = [new(0, 3, "no-face")] }])))));
    }

    /// <summary>A part with no strength draws nothing, so with it the colour, the way the list is divided and the signature are the ones without it.</summary>
    [Fact]
    public void APartWithNoStrengthIsAsIfItWereNotThere()
    {
        var range = Window("range", "add", ("hueStart", 0), ("hueEnd", 60), ("hueSoftness", 30));
        foreach (var kept in new[] { range, Window("rectangle", "add", ("width", .5)) })
            foreach (var idle in new[] { Window("ellipse", "intersect"), Window("person", "subtract"), Window("gradient") with { Invert = true, Keys = new Dictionary<string, FinishKey[]> { ["y"] = [new(0, 0), new(9, 1)] } } })
                foreach (var invert in new[] { false, true })
                {
                    GradeDocument Of(params GradeMaskPart[] parts) => Grade(Offset("a", .1), Offset("b", -.2, new(parts, invert)));
                    var (plain, more) = (Of(kept), Of(kept, idle with { Strength = 0 }));
                    Grading.Validate(more);
                    Assert.Equal(Grading.Signature(plain), Grading.Signature(more));
                    Assert.NotEqual(Grading.Signature(plain), Grading.Signature(Of(kept, idle with { Strength = .5 })));
                    Assert.Equal(GradeSteps.Of(plain).Steps.Count, GradeSteps.Of(more).Steps.Count);
                    foreach (var colour in new Rgb[] { new(.7, .3, .25), new(.25, .6, .3) })
                        Assert.Equal(GradeSteps.Compile(plain, _ => .3)(colour), GradeSteps.Compile(more, _ => .3)(colour));
                }
    }

    /// <summary>The limit between layers is also there on both sides of a mask, and inside the table of a range.</summary>
    [Fact]
    public void StrongLayersAroundAMaskNeverLeaveTheNumbersOfATable()
    {
        var strong = new GradeLayer("l", "adjust", Values: Values(("exposure", 4), ("contrast", 2), ("gain", 2), ("gamma", .5), ("saturation", 2)));
        foreach (var part in new[] { Window("ellipse"), Window("range", "add", ("hueStart", 0), ("hueEnd", 60)) })
        {
            var grade = Grade([.. Enumerable.Range(0, Grading.MaxLayers).Select(i => strong with { Id = $"l{i}", Mask = i is 7 or 12 ? new([part]) : null })]);
            Grading.Validate(grade);
            foreach (var step in GradeSteps.Of(grade).Steps) Assert.All(GradeTable.Bake(step.Part, 5).Values.ToArray(), value => Assert.True(float.IsFinite(value)));
            var made = GradeSteps.Compile(grade, _ => .5);
            foreach (var colour in new Rgb[] { new(1, .5, .2), new(0, 0, 0), new(.2, .9, .4) })
                Assert.True(made(colour) is var one && double.IsFinite(one.R) && double.IsFinite(one.G) && double.IsFinite(one.B));
        }
    }

    /// <summary>A recording of 200 by 100, so the shorter side is 100. Points at the centre, on the edge and at the two ends of the passage.</summary>
    [Fact]
    public void EachWindowIsWhereItsNumbersSay()
    {
        // Half axes 40 and 20 at (100, 50); a feather of .2 is 20 pixels, which on the short axis goes from half of it to one and a half.
        var ellipse = MaskWindows.Shape(Window("ellipse", "add", ("width", .4), ("height", .4), ("feather", .2)), 200, 100);
        Assert.Equal([1, 1, .5, .5, 0, 0], [ellipse(100, 50), ellipse(100, 60), ellipse(100, 70), ellipse(140, 50), ellipse(100, 80), ellipse(160, 50)]);
        // Three quarters of the passage: 1 − (3·.75² − 2·.75³).
        Assert.Equal(.15625, ellipse(100, 75), 1e-9);

        var rectangle = MaskWindows.Shape(Window("rectangle", "add", ("width", .4), ("height", .4), ("feather", .1)), 200, 100);
        Assert.Equal([1, .5, .5, 0, 0], [rectangle(100, 50), rectangle(140, 50), rectangle(100, 30), rectangle(145, 50), rectangle(100, 25)]);
        // Outside a corner the distance is the diagonal: 3 and 4 away are 5, the end of the passage.
        Assert.Equal(0, rectangle(143, 74), 1e-9);

        // A quarter of a turn puts the 80 of the width on the vertical: clockwise, the right side goes down.
        var turned = MaskWindows.Shape(Window("rectangle", "add", ("width", .4), ("height", .1), ("rotation", 90), ("feather", 0)), 200, 100);
        Assert.Equal([1, 0, 1, 0], [turned(100, 89), turned(100, 91), turned(104, 50), turned(106, 50)]);

        // Everything above the middle, and the passage of half the shorter side: 25 pixels to each side.
        var gradient = MaskWindows.Shape(Window("gradient"), 200, 100);
        Assert.Equal([1, 1, .5, 0], [gradient(3, 10), gradient(190, 25), gradient(100, 50), gradient(100, 75)]);

        var triangle = MaskWindows.Shape(Window("polygon", "add", ("feather", 0)) with { Points = [new(0, 0), new(1, 0), new(0, 1)] }, 200, 100);
        Assert.Equal([1, 0, .5], [triangle(20, 20), triangle(180, 90), triangle(100, 50)]);
    }

    /// <summary>Two windows and a colour, worked out by hand: .8 in the first, .5 in the second, .3 in the third.</summary>
    [Theory]
    [InlineData("add", "add", .8)]
    // min(.8, 1 − .5) and then max(.5, .3).
    [InlineData("subtract", "add", .5)]
    [InlineData("subtract", "subtract", .5)]
    [InlineData("add", "intersect", .3)]
    [InlineData("intersect", "add", .5)]
    [InlineData("intersect", "subtract", .5)]
    [InlineData("add", "subtract", .7)]
    public void PartsAreJoinedInOrder(string second, string third, double expected)
    {
        var mask = new GradeMask([Window("ellipse"), Window("rectangle", second), Window("range", third)]);
        Assert.Equal(expected, GradeMasks.Value(mask, One), 1e-12);
        Assert.Equal(1 - expected, GradeMasks.Value(mask with { Invert = true }, One), 1e-12);
        // With no strength, a part is as if it were not there; at half, it goes half of the way.
        Assert.Equal(.8, GradeMasks.Value(new([mask.Parts[0], mask.Parts[1] with { Strength = 0 }, mask.Parts[2] with { Strength = 0 }]), One), 1e-12);
        Assert.Equal(second switch { "subtract" => .75, "intersect" => .75, _ => .8 }, GradeMasks.Value(new([mask.Parts[0], mask.Parts[1] with { Strength = .5 }]), One), 1e-12);
        // Inverted, the part is .5 of the other side; the third becomes .7.
        Assert.Equal(third switch { "subtract" => .3, "intersect" => .7, _ => .8 }, GradeMasks.Value(new([mask.Parts[0], mask.Parts[2] with { Invert = true }]), One), 1e-12);

        static double One(GradeMaskPart part) => part.Type switch { "ellipse" => .8, "rectangle" => .5, _ => .3 };
    }

    [Fact]
    public void WindowsInARowAreTwoPicturesWhateverArrives()
    {
        GradeMaskPart[] row = [Window("ellipse", "intersect"), Window("rectangle", "add", ("x", .3)) with { Strength = .6 }, Window("gradient", "subtract") with { Invert = true }, Window("ellipse", "add", ("x", .8), ("feather", 1))];
        var (high, low) = MaskWindows.Between(row, 200, 100);
        for (var x = 1; x < 200; x += 13)
            for (var y = 1; y < 100; y += 9)
                foreach (var arrives in new[] { 0, .3, .7, 1 })
                {
                    var one = row.Aggregate(arrives, (made, part) => GradeMasks.Join(made, part.Invert ? 1 - MaskWindows.Shape(part, 200, 100)(x, y) : MaskWindows.Shape(part, 200, 100)(x, y), part.Combine, part.Strength));
                    Assert.Equal(one, Math.Max(Math.Min(arrives, high!(x, y)), low!(x, y)), 1e-12);
                }
        Assert.Null(MaskWindows.Between([row[0]], 200, 100).Low);
        Assert.Null(MaskWindows.Between([row[1]], 200, 100).High);
    }

    [Fact]
    public void AWindowInMovementIsDrawnSmallOnlyWhenItsEdgeAllows()
    {
        var moving = new Dictionary<string, FinishKey[]> { ["x"] = [new(0, .2), new(30, .8)] };
        GradeMask Of(double feather, bool moves) => new([Window("ellipse", "add", ("feather", feather)) with { Keys = moves ? moving : null }]);
        Assert.Equal((3840, 2160), MaskWindows.Size(Of(.5, false), 3840, 2160));
        Assert.Equal((1280, 720), MaskWindows.Size(Of(0, true), 3840, 2160));
        Assert.Equal((720, 1280), MaskWindows.Size(Of(0, true), 1080, 1920));
        Assert.Equal((640, 360), MaskWindows.Size(Of(0, true), 640, 360));
        var (width, height) = MaskWindows.Size(Of(.3, true), 1920, 1080);
        Assert.Equal((320, 180), (width, height));
        // Enlarged by straight lines, as the render does, it is still the exact one.
        var part = Of(.3, false).Parts[0];
        var shape = MaskWindows.Shape(part, 1920, 1080, 6);
        var worst = 0d;
        for (var x = 100; x < 1800; x += 37)
            for (var y = 50; y < 1000; y += 41)
            {
                var (left, top) = (Math.Floor(x / 6d - .5), Math.Floor(y / 6d - .5));
                var (partX, partY) = (x / 6d - .5 - left, y / 6d - .5 - top);
                double At(double column, double line) => shape((column + .5) * 6, (line + .5) * 6);
                var made = (At(left, top) * (1 - partX) + At(left + 1, top) * partX) * (1 - partY) + (At(left, top + 1) * (1 - partX) + At(left + 1, top + 1) * partX) * partY;
                worst = Math.Max(worst, Math.Abs(made - shape(x, y)));
            }
        Assert.InRange(worst, 0, .004);
    }

    [Fact]
    public void APictureHasTheValuesOfItsPoints()
    {
        var drawn = MaskWindows.Draw((x, y) => x / 200 + (y > 50 ? .5 : 0), 4, 2, 200, 100);
        // The centres of the columns are at 25, 75, 125 and 175.
        Assert.Equal([8192, 24576, 40959, 57343, 40959, 57343, 65535, 65535], Enumerable.Range(0, 8).Select(index => (int)BitConverter.ToUInt16(drawn, 2 * index)));
    }

    [Fact]
    public void ARangeTakesWhatIsInsideAndFadesOutside()
    {
        Rgb Colour(double lightness, double chroma, double hue) => GradeSpaces.Encode(GradeSpaces.FromOklab(new(lightness, chroma * Math.Cos(hue * Math.PI / 180), chroma * Math.Sin(hue * Math.PI / 180))));
        double Key(Rgb colour, params (string, double)[] values) => MaskRange.Key(Window("range", "add", values))(colour);

        // Everything, until something is asked for: the greys too.
        foreach (var colour in new Rgb[] { new(0, 0, 0), new(1, 1, 1), new(.5, .5, .5), new(1, 0, 0), new(0, 0, 1) }) Assert.Equal(1, Key(colour));
        // Across 0 degrees: 340 to 20 with 20 of softness. Half of the passage is a half.
        (string, double)[] reds = [("hueStart", 340), ("hueEnd", 20), ("hueSoftness", 20)];
        Assert.Equal(1, Key(Colour(.6, .1, 350), reds), 1e-6);
        Assert.Equal(1, Key(Colour(.6, .1, 19), reds), 1e-6);
        Assert.Equal(.5, Key(Colour(.6, .1, 30), reds), 1e-4);
        Assert.Equal(.5, Key(Colour(.6, .1, 330), reds), 1e-4);
        Assert.Equal(0, Key(Colour(.6, .1, 200), reds), 1e-6);
        // A hue near grey is noise, and grey has none.
        Assert.Equal(0, Key(new(.5, .5, .5), reds));
        // Saturation 1 is a chroma of .32.
        Assert.Equal([1, .5, 0], new[] { .08, .056, .02 }.Select(chroma => Math.Round(Key(Colour(.6, chroma, 40), ("saturationStart", .2), ("saturationSoftness", .05)), 3)));
        Assert.Equal([0, .5, 1], new[] { .9, .7, .6 }.Select(light => Math.Round(Key(Colour(light, .03, 40), ("lumaEnd", .65), ("lumaSoftness", .1)), 3)));
        Assert.Equal(1, Key(new(1, 1, 1), ("lumaStart", .9)));
    }

    [Fact]
    public void ARangeWithNothingToCleanStaysInTheTableOfItsLayer()
    {
        var range = new GradeMask([Window("range", "add", ("hueStart", 0), ("hueEnd", 60), ("hueSoftness", 30))]);
        var grade = Grade(Offset("a", .1), Offset("b", -.2, range));
        Grading.Validate(grade);
        Assert.False(GradeSteps.HasPlaces(grade));
        Assert.Same(grade, Assert.Single(GradeSteps.Of(grade).Steps).Part);
        var (red, green) = (new Rgb(.7, .3, .25), new Rgb(.25, .6, .3));
        var made = Grading.Compile(grade);
        Assert.True(Levels(new(.6, .2, .15), made(red)) < 1e-6);
        Assert.True(Levels(new(.35, .7, .4), made(green)) < 1e-6);
        Assert.True(GradeSteps.HasPlaces(Grade(Offset("b", -.2, new([range.Parts[0] with { Values = Values(("hueEnd", 60), ("clean", 10)) }])))));
        Assert.Contains("camada b: esta máscara precisa de uma imagem própria", Assert.Throws<ArgumentException>(() => Grading.Compile(Grade(Offset("b", -.2, new([Window("ellipse")]))))).Message);
    }

    /// <summary>A segment takes any mask. The whole sequence takes none: the places are the ones of the recording of each segment.</summary>
    [Fact]
    public void ASegmentTakesAMaskAndTheWholeSequenceDoesNot()
    {
        foreach (var part in new[] { Window("range", "add", ("hueStart", 0), ("hueEnd", 60)), Window("ellipse"), Window("range", "add", ("blur", .01)), Window("person") })
        {
            var grade = Grade(Offset("a", .1, new([part])));
            SequenceFinishing.Validate(new VideoFinish(Grade: grade), 90);
            Assert.Contains("camada a: máscara é por trecho", Assert.Throws<ArgumentException>(() => SequenceFinishing.ValidateSequence(grade, 90)).Message);
        }
        SequenceFinishing.ValidateSequence(Grade(Offset("a", .1)), 90);
    }

    /// <summary>What enters a layer, where the ranges of its mask are read: also when it is off.</summary>
    [Fact]
    public void ALayerReadsWhatComesBeforeItOrOnlyTheConversion()
    {
        var log = new GradeLayer("log", "log", Options: new Dictionary<string, string> { ["profile"] = "slog3" });
        var grade = Grade(log, Offset("a", .1), Offset("b", .1) with { Enabled = false }, Offset("c", .1) with { Input = "base" });
        string[] Before(string layer) => [.. GradeSteps.Before(grade, layer).Layers.Select(one => one.Id)];
        Assert.Equal(["log", "a"], Before("b"));
        Assert.Equal(["log"], Before("c"));
        Assert.Empty(Before("log"));
    }

    /// <summary>The range of a layer that comes after the light looks at the picture with the halo, and the one of a correction at the picture without it.</summary>
    [Fact]
    public void WhatALayerReadsHasTheHaloOnlyWhenTheLightSpreadsBeforeIt()
    {
        GradeLayer style = new("estilo", "film-emulation"), off = style with { Id = "desligado", Enabled = false };
        var grade = Grade(Offset("a", .1), off, Offset("b", .1), style, Offset("c", .1)) with { Halation = new(), Grain = new() };
        (int Layers, bool Halo) Before(string layer) => GradeSteps.Before(grade, layer) is var read && read.Grain is null ? (read.Layers.Count, read.Halation is not null) : default;
        Assert.Equal((0, false), Before("a"));
        // A style that is off is asked for as if it were on: it would come after the light, and with nothing else before it.
        Assert.Equal((1, true), Before("desligado"));
        Assert.Equal((2, false), Before("b"));
        Assert.Equal((3, true), Before("estilo"));
        Assert.Equal((4, true), Before("c"));
        grade = grade with { Halation = new(false) };
        Assert.Equal((4, false), Before("c"));
        // The base after the halo is the picture with it: only the conversions come before.
        grade = Grade(new GradeLayer("log", "log", Options: new Dictionary<string, string> { ["profile"] = "s-log3" }), style, Offset("c", .1) with { Input = "base" }) with { Halation = new() };
        Grading.Validate(grade);
        Assert.Equal((1, true), Before("c"));
    }

    [Fact]
    public void ThePlaceOfAPointChoosesItsColour()
    {
        var window = new GradeMaskPart("janela", "rectangle", Values: new Dictionary<string, double> { ["x"] = .25, ["width"] = .5, ["height"] = 3, ["feather"] = 0 });
        var made = GradeSteps.CompileAt(Grade(Offset("a", .2, new([window]))), part => MaskWindows.Shape(part, 100, 100));
        Assert.True(Levels(new(.6, .6, .6), made(new(.4, .4, .4), 20.5, 50)) < .001);
        Assert.True(Levels(new(.4, .4, .4), made(new(.4, .4, .4), 80.5, 50)) < .001);
    }

    /// <summary>A new mask on a layer without controls, or keys that pass by the neutral value at a frame: there is nothing to draw there, and nothing to refuse.</summary>
    [Fact]
    public void AMaskedLayerWithNothingToChangeIsNotRefused()
    {
        GradeMask window = new([Window("ellipse")]);
        var swing = new GradeLayer("b", "adjust", Mask: window, Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, -.6), new(4, .6)] });
        foreach (var layer in new[] { new GradeLayer("b", "adjust", Mask: window), Grading.At(Grade(swing), 2).Layers[0] })
        {
            Assert.True(Levels(new(.4, .4, .4), Grading.Compile(Grade(layer))(new(.4, .4, .4))) < 1e-6);
            Assert.True(Levels(new(.5, .5, .5), GradeSteps.Compile(Grade(Offset("a", .1), layer), _ => 1)(new(.4, .4, .4))) < .001);
        }
    }

    /// <summary>One point where the window is worth .5, computed by hand from a picture of (.4, .4, .4).</summary>
    [Fact]
    public void TheListIsDividedAtEachMask()
    {
        GradeMask half = new([Window("ellipse")]);
        // .4 + .1 = .5; half of the way to .7 is .6; + .1 = .7.
        Is(.7, 3, Offset("a", .1), Offset("b", .2, half), Offset("c", .1));
        // The strength is in the table of the layer: .4 + .2·.5·.5.
        Is(.45, 1, Offset("a", .2, half) with { Strength = .5 });
        // The base read by the masked layer: (.4 + .1) and, on the other side, .4 − .2, half of each.
        Is(.35, 2, Offset("a", .1), Offset("b", -.2, half, "base"));
        // The base with a blend, in the masked layer: .5 · .4 = .2; between .5 and .2.
        Is(.35, 2, Offset("a", .1), new GradeLayer("b", "adjust", Input: "base", Blend: "multiply", Mask: half));
        // After the mask, the base again: whole, with strength and with a mask of its own.
        Is(.4, 2, Offset("a", .2, half), new GradeLayer("b", "adjust", Input: "base"));
        Is(.475, 2, Offset("a", .2, half), new GradeLayer("b", "adjust", Input: "base", Strength: .25));
        Is(.45, 2, Offset("a", .2, half), new GradeLayer("b", "adjust", Input: "base", Mask: half));
        // Two masks in a row, and what follows them in one table: .5, .55, .6 and − .1.
        Is(.5, 3, Offset("a", .2, half), Offset("b", .1, half), Offset("c", .1), Offset("d", -.15));

        void Is(double expected, int steps, params GradeLayer[] layers)
        {
            var grade = Grade(layers);
            Grading.Validate(grade);
            Assert.Equal(steps, GradeSteps.Of(grade).Steps.Count);
            Assert.True(Levels(new(expected, expected, expected), GradeSteps.Compile(grade, _ => .5)(new(.4, .4, .4))) < .001, $"{expected}: {GradeSteps.Compile(grade, _ => .5)(new(.4, .4, .4))}");
        }
    }

    /// <summary>Every list of up to five layers, against the rule applied one layer at a time: <c>base</c> is the picture that the last technical table before the layer made.</summary>
    [Fact]
    public void TheBaseIsThePictureAfterTheLastTechnicalTable()
    {
        GradeMask half = new([Window("ellipse")]);
        // Swaps red and blue, so that a base from before it shows.
        var swap = CubeLut.Read("LUT_3D_SIZE 2\n0 0 0\n0 0 1\n0 1 0\n0 1 1\n1 0 0\n1 0 1\n1 1 0\n1 1 1\n"u8.ToArray());
        var context = CubeLut.Context(_ => swap);
        GradeLayer[] kinds = [Offset("a", .03), Offset("m", .04, half), Offset("b", -.02, null, "base"), Offset("n", .05, half, "base"),
            new("t", "lut", Options: new Dictionary<string, string> { ["table"] = swap.Sha256, ["role"] = "technical" })];
        var start = new Rgb(.3, .45, .6);
        var (divided, refused) = (0, 0);
        for (var length = 1; length <= 5; length++)
            for (var number = 0; number < Math.Pow(kinds.Length, length); number++)
            {
                var layers = Enumerable.Range(0, length).Select(place => kinds[number / (int)Math.Pow(kinds.Length, place) % kinds.Length] is var kind ? kind with { Id = kind.Id + place } : null!).ToArray();
                var grade = Grade(layers);
                try { Grading.Validate(grade); }
                catch (ArgumentException problem)
                {
                    // Only a base read on both sides of a table that comes after a mask.
                    Assert.Contains("só cabe uma imagem de base", problem.Message);
                    Assert.Matches("[mn][0-9].*t[0-9].*[bn][0-9]", string.Join(' ', layers.Select(layer => layer.Id)));
                    refused++;
                    continue;
                }
                var plan = GradeSteps.Of(grade);
                Assert.True(Levels(Walk(layers, .5), GradeSteps.Compile(grade, _ => .5, context)(start)) < 1e-6, string.Join(' ', layers.Select(layer => layer.Id)));
                if (plan.Steps.Count > 1) divided++;
                else if (!GradeSteps.HasPlaces(grade)) Assert.True(Levels(Walk(layers, 1), Grading.Compile(grade, context)(start)) < 1e-6);
                // The picture that enters each layer, where the ranges of its mask are read.
                for (var place = 0; place < length; place++)
                {
                    var from = layers[place].Input == "base" ? Array.FindLastIndex(layers, Math.Max(0, place - 1), layer => layer.Type == "lut") + 1 : place;
                    Assert.Equal(layers.Take(Math.Min(from, place)).Select(layer => layer.Id), GradeSteps.Before(grade, layers[place].Id).Layers.Select(layer => layer.Id));
                }
            }
        Assert.InRange(divided, 3000, 3900);
        Assert.InRange(refused, 1, 400);

        Rgb Walk(GradeLayer[] layers, double part)
        {
            var (now, original) = (start, start);
            foreach (var layer in layers)
            {
                var read = layer.Input == "base" ? original : now;
                if (layer.Type == "lut") now = original = new(read.B, read.G, read.R);
                else
                {
                    var more = layer.Values!["offset"];
                    now = now.Mix(new(read.R + more, read.G + more, read.B + more), layer.Mask is null ? 1 : part);
                }
            }
            return now;
        }
    }

    /// <summary>After a technical table, the list is whole again: what a mask before it made impossible is possible.</summary>
    [Fact]
    public void AfterATechnicalTableTheBaseTakesABlendAgain()
    {
        GradeMask half = new([Window("ellipse")]);
        var table = new GradeLayer("t", "lut", Options: new Dictionary<string, string> { ["table"] = new('a', 64), ["role"] = "technical" });
        var reader = new GradeLayer("b", "adjust", Input: "base", Blend: "color");
        Grading.Validate(Grade(Offset("a", .1, half), table, Offset("c", .1), reader));
        Assert.Contains("camada b: depois de uma camada com máscara", Assert.Throws<ArgumentException>(() => Grading.Validate(Grade(table, Offset("a", .1, half), reader))).Message);
    }

    [Fact]
    public void TheConversionIsAStepOfItsOwnOnlyWhenTheBaseIsReadAgain()
    {
        var log = new GradeLayer("log", "log", Options: new Dictionary<string, string> { ["profile"] = "s-log3" });
        GradeMask mask = new([Window("ellipse")]);
        GradePlan Plan(params GradeLayer[] layers) => GradeSteps.Of(Grade(layers));
        var plain = Plan(log, Offset("a", .1), Offset("b", .1, mask));
        Assert.Equal((2, 0, 2), (plain.Steps.Count, plain.Base, plain.Steps[0].Part.Layers.Count));
        var read = Plan(log, Offset("a", .1), Offset("b", .1, mask, "base"));
        Assert.Equal((3, 1), (read.Steps.Count, read.Base));
        Assert.Equal(["a", "b"], read.Steps[2].Part.Layers.Select(layer => layer.Id));
        Assert.True(read.Steps[2].FromBase);
        // With nothing between the conversion and the layer, the base is what arrives.
        var straight = Plan(log, Offset("b", .1, mask, "base"));
        Assert.Equal((2, 0, false), (straight.Steps.Count, straight.Base, straight.Steps[1].FromBase));
        // The exact colour is the same as without a mask when the mask is whole.
        var grade = Grade(log, Offset("a", .1), Offset("b", -.2, mask, "base"), Offset("c", .05));
        var bare = grade with { Layers = [.. grade.Layers.Select(layer => layer with { Mask = null })] };
        foreach (var colour in new Rgb[] { new(.5, .45, .4), new(.41, .41, .41), new(.6, .5, .55) })
            Assert.True(Levels(Grading.Compile(bare)(colour), GradeSteps.Compile(grade, _ => 1)(colour)) < 1e-6);
    }

    [Fact]
    public void ACleanedRangeIsReadSmallerAndTheNumbersFollowTheRecording()
    {
        var part = Window("range", "add", ("clean", 50), ("blur", .01));
        Assert.Equal(new(1080 * .0085 / 2, 10.8, 5), MaskRange.Finishing(part, 1920, 1080));
        Assert.Equal(new(2160 * .0085 / 2, 21.6, 8), MaskRange.Finishing(part, 2160, 3840));
        Assert.Equal(new(0, 0, 1), MaskRange.Finishing(Window("range"), 1920, 1080));
        Assert.Equal([0, 0, .5, 1, 1], new[] { 0, .25, .5, .75, 1 }.Select(MaskRange.Clean));
        Assert.Equal(65, MaskRange.Size(Window("range", "add", ("hueStart", 20), ("hueEnd", 80), ("hueSoftness", 30))));
        Assert.Equal(129, MaskRange.Size(Window("range", "add", ("hueStart", 40), ("hueEnd", 45), ("hueSoftness", 5))));
    }

    [Fact]
    public void AFollowedFaceBecomesKeysAndTheFramesWithoutItAreMarked()
    {
        // Walks from .3 to .7 in 90 frames with a trembling detector, is lost for 40, and comes back at .5.
        var random = new Random(7);
        FollowObservation Seen(long frame, double x) => new(frame, x - .1 + random.NextDouble() * .008, .3, x + .1 + random.NextDouble() * .008, .6);
        var observations = Enumerable.Range(0, 19).Select(index => Seen(index * 5, .3 + index * 5 * .4 / 90))
            .Concat(Enumerable.Range(19, 8).Select(index => new FollowObservation(index * 5, 0, 0, 0, 0, "no-face")))
            .Concat(Enumerable.Range(27, 10).Select(index => Seen(index * 5, .5))).ToArray();
        var part = MaskFollow.Plan("rosto", observations, 200, 1000)!;
        Grading.Validate(Grade(Offset("a", .1, new([part]))), 1200);
        Assert.Equal(new MaskGap(1091, 1135, "no-face"), Assert.Single(part.Unseen!));
        Assert.DoesNotContain(part.Keys!.Values.SelectMany(keys => keys), key => key.Frame is > 1090 and < 1135);
        double X(long frame) => SequenceFinishing.Sample(part.Keys!["x"], frame, 0);
        // Waits where the face was last seen, and is there again on the first frame that shows it.
        Assert.Equal(X(1090), X(1134));
        Assert.InRange(X(1135), .495, .515);
        // Also at the two ends: a face that is already walking is under the window on the first frame.
        for (var frame = 1000; frame <= 1090; frame++) Assert.InRange(X(frame), .3 + (frame - 1000) * .4 / 90 - .012, .3 + (frame - 1000) * .4 / 90 + .02);
        // The step from one frame to the next never goes back: the trembling of the detector is gone.
        Assert.All(Enumerable.Range(1001, 85), frame => Assert.InRange(X(frame) - X(frame - 1), 0, .008));
        // Whoever crosses the picture at one speed is followed from the first frame to the last.
        FollowObservation[] Every(long length, Func<long, double> x) => [.. Enumerable.Range(0, (int)(length - 1) / 3 + 1).Select(index => index * 3L).Append(length - 1).Distinct().Select(frame => new FollowObservation(frame, x(frame) - .05, .3, x(frame) + .05, .5))];
        var crossing = MaskFollow.Plan("rosto", Every(95, frame => .15 + frame * .008), 95)!;
        Assert.Null(crossing.Unseen);
        Assert.All(new[] { 0, 1, 47, 94 }, frame => Assert.InRange(SequenceFinishing.Sample(crossing.Keys!["x"], frame, 0) - (.15 + frame * .008), -.0025, .0025));
        // A head that shakes, once in a second and a half and by its own width to each side, stays under the window.
        double Shaking(long frame) => .5 + .1 * Math.Sin(frame * 2 * Math.PI / 45);
        var shaking = MaskFollow.Plan("rosto", Every(180, Shaking), 180)!;
        Assert.All(Enumerable.Range(0, 180), frame => Assert.InRange(SequenceFinishing.Sample(shaking.Keys!["x"], frame, 0) - Shaking(frame), -.012, .012));
        Assert.Null(MaskFollow.Plan("rosto", observations[..1].Concat(observations[19..26]).ToArray(), 200));
        // A blink of the detector is not a loss.
        Assert.Null(MaskFollow.Plan("rosto", [Seen(0, .5), new(8, 0, 0, 0, 0, "no-face"), Seen(16, .5)], 17)!.Unseen);
    }

    /// <summary>Two minutes of a face that is lost and found somewhere else twice a second: more stretches than one window has keys for.</summary>
    [Fact]
    public async Task AFaceThatComesAndGoesTooManyTimesIsNotFollowed()
    {
        var observations = Enumerable.Range(0, 1200).Select(index => index % 5 == 4 ? new FollowObservation(index * 3, 0, 0, 0, 0, "subject-lost")
            : new FollowObservation(index * 3, index / 5 % 2 * .5 + .1, .3, index / 5 % 2 * .5 + .2, .5)).ToArray();
        Assert.Null(await Task.Run(() => MaskFollow.Plan("rosto", observations, 3600)).WaitAsync(TimeSpan.FromSeconds(5)));
    }

    [Theory]
    [InlineData(.93, .80, .72)]
    [InlineData(.78, .58, .48)]
    [InlineData(.55, .37, .28)]
    [InlineData(.36, .23, .17)]
    [InlineData(.20, .13, .10)]
    public void TheMaskOfSkinTakesItsShadeAndItsLightWhateverTheTone(double r, double g, double b)
    {
        var skin = SkinTone.Of(ShotMeasure.Of([new ShotFrame(8, 8, Enumerable.Range(0, 64).SelectMany(_ => new[] { (byte)Math.Round(r * 255), (byte)Math.Round(g * 255), (byte)Math.Round(b * 255) }).ToArray())]));
        var mask = SkinMask.Of(skin, person: true, face: Window("ellipse"));
        Grading.Validate(Grade(Offset("a", .1, mask)));
        Assert.Equal(["add", "intersect", "intersect"], mask.Parts.Select(part => part.Combine));
        var key = MaskRange.Key(mask.Parts[0]);
        var exposure = (double stops) => Grading.Compile(Grade(new GradeLayer("e", "adjust", Values: Values(("exposure", stops)))));
        foreach (var stops in new[] { -1, 0, .5 }) Assert.InRange(key(exposure(stops)(new(r, g, b)).Clip()), .97, 1);
        // A white shirt, a grey wall, jeans and grass are not skin.
        foreach (var other in new Rgb[] { new(.95, .95, .95), new(.4, .4, .4), new(.2, .3, .5), new(.3, .5, .2) }) Assert.InRange(key(other), 0, .02);
        Assert.Contains("precisa da pessoa", Assert.Throws<ArgumentException>(() => SkinMask.Of(skin, person: false)).Message);
    }
}
