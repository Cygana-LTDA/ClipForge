using ClipForge.Core.Color;
using static ClipForge.Core.Tests.Color.GradeMathTests;

namespace ClipForge.Core.Tests.Color;

/// <summary>What each style promises (docs/index.html#cor-estilos). The reference values are in <c>Fixtures/color-grade.json</c>, read by <see cref="GradeMathTests"/>.</summary>
public sealed class GradeStyleTests
{
    private static readonly string[] styles = ["bleach-bypass", "cinematic", "color-isolation", "duotone", "film-emulation", "film-fade", "sepia", "split-toning", "teal-orange"];
    private static readonly Rgb black = new(0, 0, 0), middle = new(.5, .5, .5), white = new(1, 1, 1);
    public static TheoryData<string> Styles => [.. styles];

    private static GradePixel Style(string type, params (string Name, double Value)[] values) => Grading.Compile(Document(type, values));
    private static GradeDocument Document(string type, params (string Name, double Value)[] values)
    {
        var grade = new GradeDocument(1, 1, [new("a", type, Values: values.ToDictionary(value => value.Name, value => value.Value))]);
        Grading.Validate(grade);
        return grade;
    }

    private static GradeLayerType Type(string name) => GradeLayerTypes.Default.Single(type => type.Name == name);
    private static Oklab Lab(Rgb colour) => GradeSpaces.ToOklab(GradeSpaces.Decode(colour));
    private static double Chroma(Rgb colour) => Lab(colour) is var lab ? Math.Sqrt(lab.A * lab.A + lab.B * lab.B) : 0;
    private static double Hue(Rgb colour) => Lab(colour) is var lab ? (Math.Atan2(lab.B, lab.A) * 180 / Math.PI + 360) % 360 : 0;
    private static Rgb Colour(double light, double chroma, double hue) => GradeSpaces.Encode(GradeSpaces.FromOklab(
        new(light, chroma * Math.Cos(hue * Math.PI / 180), chroma * Math.Sin(hue * Math.PI / 180))));
    private static Rgb Grey(double level) => new(level, level, level);
    private static void Same(Rgb expected, Rgb actual, double levels = .01) => Assert.True(Levels(expected, actual) < levels, $"{expected} {actual}");
    private static void Neutral(Rgb colour) => Same(Grey(colour.G), colour);

    [Fact]
    public void EveryStyleIsHereAndIsOnlyAnOffer()
    {
        Assert.Subset(GradeLayerTypes.Default.Select(type => type.Name).ToHashSet(), styles.ToHashSet());
        Assert.All(styles, name => Assert.True(Type(name) is { TakesStrength: true, First: false }));
        // No layer, no style.
        Same(new(.7, .3, .2), Grading.Compile(new(1, 1, []))(new(.7, .3, .2)), 1e-12);
    }

    [Theory]
    [MemberData(nameof(Styles))]
    public void AtStrengthZeroThePictureIsTheOriginalAndPastTheEndsNothingBreaks(string name)
    {
        var off = Grading.Compile(new(1, 1, [new("a", name, Strength: 0)]));
        Assert.All(Cube(5), colour => Assert.Equal(colour, off(colour)));
        var type = Type(name);
        foreach (var pixel in new[] { Style(name), Style(name, Ends(limit => limit.Max)), Style(name, Ends(limit => limit.Min)) })
            foreach (var colour in new Rgb[] { new(-.2, -.1, -.3), new(1.4, 1.2, 1.6), new(1.3, -.2, .5), new(-.1, .4, 1.2) }.Concat(Cube(5)))
                Assert.True(pixel(colour) is var made && double.IsFinite(made.R + made.G + made.B), $"{colour}");

        (string, double)[] Ends(Func<Editing.FinishParameter, double> of) => [.. type.Parameters.Select(pair => (pair.Key, of(pair.Value)))];
    }

    [Theory]
    [MemberData(nameof(Styles))]
    public void ABrighterGreyNeverComesOutDarkerAtAnyEndOfAnyControl(string name)
    {
        var type = Type(name);
        var all = type.Parameters.SelectMany(pair => new[] { (pair.Key, pair.Value.Min), (pair.Key, pair.Value.Max) }).Select(value => Style(name, value))
            .Append(Style(name)).Append(Style(name, [.. type.Parameters.Select(pair => (pair.Key, pair.Value.Max))]));
        Assert.All(all, pixel =>
        {
            var light = Enumerable.Range(0, 101).Select(i => GradeSpaces.Luminance(GradeSpaces.Decode(pixel(Grey(i / 100d))))).ToArray();
            Assert.All(light.Zip(light.Skip(1)), pair => Assert.True(pair.Second > pair.First));
        });
    }

    /// <summary>The style itself, at its defaults, fits the table of 65.</summary>
    [Theory]
    [MemberData(nameof(Styles))]
    public void TheTableFollowsEachStyle(string name)
    {
        var random = new Random(1);
        Assert.InRange(GradeTableTests.Ninetynine(Document(name), () => new(random.NextDouble(), random.NextDouble(), random.NextDouble())), 0, 1);
    }

    [Theory]
    [InlineData("split-toning")]
    [InlineData("teal-orange")]
    [InlineData("cinematic")]
    [InlineData("sepia")]
    public void NoTintTakesAColourOutOfTheScreen(string name)
    {
        var pixel = Style(name, [.. Type(name).Parameters.Where(pair => pair.Key.EndsWith("mount") || pair.Key == "pull").Select(pair => (pair.Key, pair.Value.Max))]);
        Assert.All(Cube(17), colour => Assert.True(pixel(colour) is var made && Levels(made, made.Clip()) < .01, $"{colour}"));
    }

    [Fact]
    public void SplitToningTintsTheTwoEndsAndLeavesBlackMiddleAndWhite()
    {
        var pixel = Style("split-toning", ("shadowHue", 230), ("shadowAmount", 100), ("highlightHue", 70), ("highlightAmount", 100));
        foreach (var kept in new[] { black, middle, white }) Same(kept, pixel(kept));
        // At half force: at 100 the darkest blues reach the end of the screen, and coming back turns them a little.
        var half = Style("split-toning", ("shadowHue", 230), ("shadowAmount", 50), ("highlightHue", 70), ("highlightAmount", 50), ("blending", 50));
        var (dark, bright) = (half(Grey(.25)), half(Grey(.75)));
        Assert.Equal(230, Hue(dark), .5);
        Assert.Equal(70, Hue(bright), .5);
        Assert.InRange(Chroma(dark), .03, .0501);
        // Lightness is not the tint's business.
        Assert.Equal(Lab(Grey(.25)).L, Lab(dark).L, .002);
        // More balance takes the grey that stays neutral up.
        var up = Style("split-toning", ("shadowHue", 230), ("shadowAmount", 100), ("balance", 100));
        Neutral(up(Grey(.75)));
        Assert.True(Chroma(up(middle)) > .03);
        // Only one side.
        Same(Grey(.8), Style("split-toning", ("highlightAmount", 0))(Grey(.8)));
        Assert.Equal(new(.3, .7, .2), Style("split-toning", ("highlightAmount", 0), ("shadowAmount", 0))(new(.3, .7, .2)));
    }

    [Fact]
    public void TealAndOrangePullsBothWaysWithoutPassingOneHueOverAnother()
    {
        var pull = Style("teal-orange", ("tealHue", 200), ("orangeHue", 50), ("pull", 100), ("shadowAmount", 0), ("highlightAmount", 0), ("skinProtection", 0));
        for (var level = 0d; level <= 1; level += .125) Same(Grey(level), pull(Grey(level)));
        Assert.Equal(50, Hue(pull(Colour(.6, .08, 50))), .1);
        Assert.Equal(200, Hue(pull(Colour(.6, .08, 200))), .1);
        // Halfway, 125 on the side of green and 305 on the side of violet, nothing moves.
        Assert.Equal(125, Hue(pull(Colour(.6, .08, 125))), .1);
        Assert.Equal(305, Hue(pull(Colour(.6, .08, 305))), .1);
        Assert.InRange(Hue(pull(Colour(.6, .08, 90))), 50, 80);
        Assert.InRange(Hue(pull(Colour(.6, .08, 250))), 200, 225);
        var hues = Enumerable.Range(0, 361).Select(hue => hue + .85 * TealOrangeLayer.Turn(hue, 50, 200)).ToArray();
        Assert.All(hues.Zip(hues.Skip(1)), pair => Assert.True(pair.Second > pair.First));
        Assert.Equal(TealOrangeLayer.Turn(0, 50, 200), TealOrangeLayer.Turn(360, 50, 200), 1e-9);
    }

    [Fact]
    public void ProtectionSparesTheHueOfSkinInVibranceAndInTealAndOrange()
    {
        foreach (var light in new[] { .35, .5, .75 })
        {
            var (skin, sky) = (Colour(light, .055, 52), Colour(light, .055, 240));
            foreach (var (type, name, value) in new[] { ("adjust", "vibrance", 100d), ("teal-orange", "shadowAmount", 100) })
            {
                double Change(Rgb colour, double protection) => Levels(colour, Style(type, (name, value), ("skinProtection", protection))(colour));
                Assert.True(Change(skin, 0) > 1);
                Assert.True(Change(skin, 100) < .01);
                Assert.True(Change(skin, 50) < Change(skin, 0));
                Assert.Equal(Change(sky, 0), Change(sky, 100), 1e-9);
            }
        }
        // Off by default, and saturation does not ask for it.
        Assert.Equal(Style("adjust", ("vibrance", 60))(new(.8, .5, .4)), Style("adjust", ("vibrance", 60), ("skinHue", 30))(new(.8, .5, .4)));
        Assert.Equal(Style("adjust", ("saturation", 1.4))(new(.8, .5, .4)), Style("adjust", ("saturation", 1.4), ("skinProtection", 100))(new(.8, .5, .4)));
        // Another centre protects another colour.
        var foliage = Colour(.6, .055, 90);
        Same(foliage, Style("adjust", ("vibrance", 100), ("skinProtection", 100), ("skinHue", 90))(foliage));
    }

    /// <summary>The starting point of a style that is not meant to recolour people leaves skin, light or dark, looking like skin.</summary>
    [Theory]
    [InlineData("film-emulation", 1.15, 5)]
    [InlineData("cinematic", 1.15, 9)]
    [InlineData("split-toning", 1.2, 8)]
    [InlineData("teal-orange", 1.15, 8)]
    public void AtTheDefaultsSkinStaysSkin(string name, double mostChroma, double mostTurn)
    {
        var pixel = Style(name);
        foreach (var (light, chroma, hue) in new[] { (.4, .046, 41d), (.43, .07, 48), (.57, .06, 42), (.57, .1, 48), (.73, .07, 28), (.8, .05, 55) })
        {
            var made = pixel(Colour(light, chroma, hue));
            Assert.InRange(Chroma(made) / chroma, .8, mostChroma);
            Assert.InRange(Hue(made) - hue, -mostTurn, mostTurn);
            Assert.True(Lab(made).L > light - .04);
        }
    }

    [Fact]
    public void BleachBypassHardensTheContrastAndKeepsBlackMiddleAndWhite()
    {
        var pixel = Style("bleach-bypass");
        foreach (var kept in new[] { black, middle, white }) Same(kept, pixel(kept));
        Neutral(pixel(Grey(.3)));
        Assert.True(pixel(Grey(.3)).G < .27 && pixel(Grey(.7)).G > .73);
        Assert.True(Chroma(pixel(new(.7, .5, .4))) < .7 * Chroma(new(.7, .5, .4)));
        Assert.Equal(new(.3, .7, .2), Style("bleach-bypass", ("silver", 0), ("saturation", 1))(new(.3, .7, .2)));
    }

    [Fact]
    public void SepiaHasOneHueAndTheClassicIsAnOptionWithoutControls()
    {
        var pixel = Style("sepia", ("hue", 60));
        Same(black, pixel(black));
        Same(white, pixel(white));
        Assert.All(new Rgb[] { new(.2, .6, .9), new(.8, .3, .3), middle }, colour =>
        {
            Assert.Equal(60, Hue(pixel(colour)), .5);
            Assert.Equal(Lab(colour).L, Lab(pixel(colour)).L, .002);
        });
        Neutral(Style("sepia", ("amount", 0))(new(.2, .6, .9)));
        // Half strength is the amount .5 of the W3C: its matrix halfway to the identity.
        var classic = new GradeLayer("a", "sepia", Strength: .5, Options: new Dictionary<string, string> { ["style"] = "classic" });
        Same(new(.5 * .6 + .5 * (.393 * .6 + .769 * .4 + .189 * .2), .5 * .4 + .5 * (.349 * .6 + .686 * .4 + .168 * .2), .5 * .2 + .5 * (.272 * .6 + .534 * .4 + .131 * .2)),
            Grading.Compile(new(1, 1, [classic]))(new(.6, .4, .2)), 1e-9);
        Assert.Contains("só tem força", Assert.Throws<ArgumentException>(() => Grading.Validate(new(1, 1, [classic with { Values = new Dictionary<string, double> { ["hue"] = 60 } }]))).Message);
        Grading.Validate(new(1, 1, [classic with { Strength = 1, Keys = new Dictionary<string, Editing.FinishKey[]> { ["strength"] = [new(0, 0), new(9, 1)] } }]));
    }

    [Fact]
    public void DuotoneGoesFromOneColourToTheOther()
    {
        var pixel = Style("duotone", ("shadowHue", 300), ("shadowLight", .25), ("highlightHue", 100), ("highlightLight", .9));
        Assert.Equal(.25, Lab(pixel(black)).L, .001);
        Assert.Equal(300, Hue(pixel(black)), .5);
        Assert.Equal(.9, Lab(pixel(white)).L, .001);
        Assert.Equal(100, Hue(pixel(white)), .5);
        // Two colours with the same brightness become one.
        var (red, grey) = (new Rgb(.8, .3, .3), GradeSpaces.Encode(GradeSpaces.Luminance(GradeSpaces.Decode(new Rgb(.8, .3, .3)))));
        Same(pixel(Grey(grey)), pixel(red));
        // Every pair of numbers is a pair of colours the screen has, and so is the way between them.
        foreach (var (shadow, highlight) in new[] { (0, 180), (264, 110), (142, 328), (29, 195) })
        {
            var vivid = Style("duotone", ("shadowHue", shadow), ("highlightHue", highlight), ("shadowSaturation", 100), ("highlightSaturation", 100), ("shadowLight", .45), ("highlightLight", .6));
            for (var level = 0d; level <= 1; level += .05) Assert.True(vivid(Grey(level)) is var made && Levels(made, made.Clip()) < 3, $"{shadow} {level} {made}");
        }
    }

    [Fact]
    public void ColourIsolationKeepsTheChosenHueUntouchedAndTheRestLosesItsColour()
    {
        var pixel = Style("color-isolation", ("hue", 350), ("width", 30), ("softness", 40));
        // Across the seam of the circle too.
        foreach (var hue in new[] { 321d, 350, 0, 19 }) { var kept = Colour(.6, .1, hue); Assert.Equal(kept, pixel(kept)); }
        foreach (var hue in new[] { 100d, 200, 270 })
        {
            Neutral(pixel(Colour(.6, .1, hue)));
            Assert.Equal(.6, Lab(pixel(Colour(.6, .1, hue))).L, .001);
        }
        Assert.InRange(Chroma(pixel(Colour(.6, .1, 40))), .01, .09);
        for (var level = 0d; level <= 1; level += .125) Same(Grey(level), pixel(Grey(level)));
        Assert.Equal(.05, Chroma(Style("color-isolation", ("hue", 350), ("rest", .5))(Colour(.6, .1, 200))), .001);
    }

    [Fact]
    public void FilmFadeTakesBlackAndWhiteWhereAskedAndLeavesTheMiddle()
    {
        var pixel = Style("film-fade", ("black", .1), ("white", .9));
        Same(Grey(.1), pixel(black));
        Same(Grey(.9), pixel(white));
        Same(middle, pixel(middle));
        Assert.Equal(1, (pixel(Grey(.51)).G - pixel(Grey(.49)).G) / .02, .01);
        Assert.Equal(.85 * Chroma(new(.6, .4, .45)), Chroma(Style("film-fade", ("black", 0), ("white", 1), ("saturation", .85))(new(.6, .4, .45))), 1e-4);
    }

    [Fact]
    public void CinematicKeepsBlackAndMiddleAndBringsWhiteDown()
    {
        var pixel = Style("cinematic");
        Same(black, pixel(black));
        Same(middle, pixel(middle));
        Assert.InRange(pixel(white).G, .92, .96);
        // Each part alone does only its part.
        (string, double)[] none = [("contrast", 0), ("shoulder", 0), ("shadowAmount", 0), ("highlightAmount", 0), ("endsDesaturation", 0)];
        GradePixel Only(string name, double value) => Style("cinematic", [.. none.Where(pair => pair.Item1 != name), (name, value)]);
        Assert.Equal(new(.3, .7, .2), Style("cinematic", none)(new(.3, .7, .2)));
        Same(white, Only("contrast", 100)(white));
        Assert.True(Only("contrast", 100)(Grey(.3)).G < .22);
        Same(Grey(.4), Only("shoulder", 100)(Grey(.4)));
        Same(Grey(.85), Only("shoulder", 100)(white));
        var (dark, mid) = (new Rgb(.12, .06, .05), new Rgb(.6, .45, .42));
        Assert.True(Chroma(Only("endsDesaturation", 100)(dark)) < .4 * Chroma(dark));
        Same(mid, Only("endsDesaturation", 100)(mid));
    }

    [Fact]
    public void FilmEmulationKeepsBlackGreyAndWhiteAndDarkensPureColours()
    {
        var grey = Grey(GradeSpaces.Encode(.18));
        foreach (var crossover in new[] { -100d, 0, 100 })
        {
            var pixel = Style("film-emulation", ("crossover", crossover), ("contrast", 100));
            foreach (var kept in new[] { black, grey, white }) Same(kept, pixel(kept));
            // Positive crossover: cold shadows and warm highlights. Negative: the other way.
            var (dark, bright) = (pixel(Grey(.25)), pixel(Grey(.75)));
            Assert.Equal(Math.Sign(crossover), Math.Sign(Math.Round(dark.B - dark.R, 6)));
            Assert.Equal(Math.Sign(crossover), Math.Sign(Math.Round(bright.R - bright.B, 6)));
            Assert.True(dark.G < .25 && bright.G > .75);
        }
        (string, double)[] none = [("contrast", 0), ("crossover", 0), ("density", 0)];
        Assert.Equal(new(.3, .7, .2), Style("film-emulation", none)(new(.3, .7, .2)));
        var (red, denser) = (new Rgb(.8, .3, .3), Style("film-emulation", ("contrast", 0), ("crossover", 0), ("density", 100))(new(.8, .3, .3)));
        Assert.Equal(red.R, denser.R, 1e-6);
        Assert.True(denser.G < red.G - .05);
        // More exposure lifts the middle and stops at white; less takes white down too.
        var (more, less) = (Style("film-emulation", ("exposure", 2)), Style("film-emulation", ("exposure", -2)));
        Same(white, more(white));
        Assert.True(more(grey).G > grey.G + .15 && less(white).G < .7);
        Same(black, more(black));
    }

    /// <summary>The tint of a layer before leaves channels a hair above zero. A single table with one colour that is not a number spoils a corner of the picture.</summary>
    [Theory]
    [InlineData("split-toning", -70)]
    [InlineData("teal-orange", -70)]
    [InlineData("teal-orange", 70)]
    public void FilmEmulationAfterATintIsAlwaysAColour(string before, double crossover)
    {
        var grade = new GradeDocument(1, 1, [new("a", before), new("b", "film-emulation", Values: new Dictionary<string, double> { ["crossover"] = crossover })]);
        Grading.Validate(grade);
        foreach (var value in GradeTable.Bake(grade).Values.Span) Assert.InRange(value, -.5f, 1.5f);
        // Nearer and nearer to black there is no jump.
        var pixel = Style("film-emulation", ("crossover", crossover));
        for (var power = 1; power < 40; power++) Assert.InRange(pixel(Grey(Math.Pow(10, -power))) is var made ? Math.Max(made.R, made.B) : 0, 0, 2 * Math.Pow(10, -power));
    }

    /// <summary>Whoever writes the texts: inspired by film, never the name of one.</summary>
    [Fact]
    public void NoNameOfAFilmIsUsed() => Assert.All(GradeLayerTypes.Default, type =>
        Assert.DoesNotMatch("(?i)kodak|fuji|portra|velvia|vision|cinestill|agfa|ilford", string.Join(" ", [type.Name, .. type.Parameters.Keys, .. type.Options.Values.SelectMany(option => option.Choices ?? [])])));
}
