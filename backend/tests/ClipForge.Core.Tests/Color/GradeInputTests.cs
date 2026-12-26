using ClipForge.Core.Color;
using static ClipForge.Core.Tests.Color.GradeMathTests;

namespace ClipForge.Core.Tests.Color;

/// <summary>HDR and Log recordings as ordinary video (docs/index.html#cor-entrada), against numbers published by ITU and by the makers.</summary>
public sealed class GradeInputTests
{
    internal static GradeLayer Layer(string type, string options, string values = "", string id = "a") => new(id, type, Options: Pairs(options, text => text),
        Values: values == "" ? null : Pairs(values, text => double.Parse(text, System.Globalization.CultureInfo.InvariantCulture)));
    private static Dictionary<string, T> Pairs<T>(string text, Func<string, T> read) => text.Split(' ').Select(pair => pair.Split('=')).ToDictionary(pair => pair[0], pair => read(pair[1]));
    internal static GradeDocument Grade(params GradeLayer[] layers)
    {
        var grade = new GradeDocument(1, 1, layers);
        Grading.Validate(grade);
        return grade;
    }
    private static Rgb Grey(double level) => new(level, level, level);
    private static Rgb Light(Rgb coded) => new(Math.Pow(coded.R, 2.4), Math.Pow(coded.G, 2.4), Math.Pow(coded.B, 2.4));
    private static Rgb Coded(Rgb light) => new(Math.Pow(Math.Max(light.R, 0), 1 / 2.4), Math.Pow(Math.Max(light.G, 0), 1 / 2.4), Math.Pow(Math.Max(light.B, 0), 1 / 2.4));
    private static double Hue(Rgb light) => GradeSpaces.ToOklab(light) is var lab ? Math.Atan2(lab.B, lab.A) * 180 / Math.PI : 0;

    [Theory]
    // Report BT.2408-9, Table 1: cd/m², % of HLG and of PQ, rounded there to whole numbers.
    [InlineData(26, 38, 38)]
    [InlineData(162, 71, 56)]
    [InlineData(179, 73, 57)]
    [InlineData(203, 75, 58)]
    [InlineData(1000, 100, 75)]
    public void HlgAndPqGiveTheLightOfTheItuTable(double nits, double hlg, double pq)
    {
        Assert.Equal(hlg, 100 * GradeHdr.HlgSignal(Math.Pow(nits / 1000, 1 / 1.2)), .75);
        Assert.Equal(pq, 100 * GradeHdr.PqSignal(nits), .75);
        Assert.Equal(nits, GradeHdr.PqLight(GradeHdr.PqSignal(nits)), 1e-6 * nits);
        var signal = GradeHdr.HlgSignal(Math.Pow(nits / 1000, 1 / 1.2));
        Assert.Equal(nits, GradeHdr.HlgLight(Grey(signal)).G, 1e-6 * nits);
    }

    [Fact]
    public void DiffuseWhiteIsTheSameInHlgAndPqAndIsWhereTheItuCurvePutsIt()
    {
        var hlg = Grading.Compile(Grade(Layer("hdr", "transfer=hlg")));
        var pq = Grading.Compile(Grade(Layer("hdr", "transfer=pq")));
        // BT.2446 method A by hand for 203 of 1,000 cd/m²: 0.687. libplacebo's bt.2446a, measured before this code existed, gives 175 for white and 85 for grey.
        Assert.Equal(.687, pq(Grey(GradeHdr.PqSignal(203))).G, .001);
        Assert.Equal(175, 255 * hlg(Grey(.75)).G, 1.5);
        Assert.Equal(85, 255 * hlg(Grey(.38)).G, 1.5);
        Assert.Equal(0, hlg(Grey(0)).G);
        // The published matrices of OKLab have ten digits, so going there and back misses white by 2e-8.
        Assert.Equal(1, hlg(Grey(1)).G, 1e-6);
        Assert.Equal(1, pq(Grey(GradeHdr.PqSignal(1000))).G, 1e-6);
        // The peak the file informs keeps the detail that a peak of 1,000 would cut, and does not darken the rest.
        var bright = Grading.Compile(Grade(Layer("hdr", "transfer=pq", "peak=4000")));
        foreach (var nits in new[] { 5, 26, 100, 203 }) Assert.Equal(pq(Grey(GradeHdr.PqSignal(nits))).G, bright(Grey(GradeHdr.PqSignal(nits))).G, .012);
        Assert.InRange(bright(Grey(GradeHdr.PqSignal(1000))).G, .75, .95);
        Assert.Equal(1, bright(Grey(GradeHdr.PqSignal(4000))).G, 1e-6);
    }

    [Theory]
    [InlineData("hdr", "transfer=hlg", "")]
    [InlineData("hdr", "transfer=pq", "")]
    [InlineData("hdr", "transfer=hlg", "exposure=3")]
    [InlineData("hdr", "transfer=pq", "highlights=-2 highlightsStart=0 shadows=2 shadowsStart=0")]
    [InlineData("hdr", "transfer=hlg", "highlights=2 highlightsStart=0 shadows=-2 shadowsStart=0 exposure=-1")]
    [InlineData("log", "profile=s-log3-cine", "")]
    [InlineData("log", "profile=c-log3", "highlights=-2 shadows=2 exposure=2")]
    [InlineData("log", "profile=v-log levels=video", "")]
    public void GreyStaysGreyAndMoreLightNeverGetsDarker(string type, string options, string values)
    {
        var pixel = Grading.Compile(Grade(Layer(type, options, values)));
        var before = -1d;
        for (var i = 0; i <= 1000; i++)
        {
            var grey = pixel(Grey(i / 1000d));
            Assert.True(Levels(grey, Grey(grey.G)) < .01, $"{i}: {grey}");
            Assert.True(grey.G >= before - 1e-9 && grey.G <= 1 + 1e-9, $"{i}: {before} {grey.G}");
            before = grey.G;
        }
    }

    [Theory]
    // HLG in BT.2020. zscale with hable, the way of the ads today, gives 15,144,226 for the sky and 255,109,0 for the orange: a channel cut, and orange turned red.
    [InlineData(.55, .68, .85)]
    [InlineData(.95, .75, .30)]
    [InlineData(1, .5, .2)]
    [InlineData(.2, .3, .95)]
    [InlineData(.3, .9, .3)]
    [InlineData(1, 0, 0)]
    [InlineData(0, 1, 1)]
    public void AVividColourKeepsItsHueAndNoChannelIsCut(double red, double green, double blue)
    {
        var signal = new Rgb(red, green, blue);
        var shown = Grading.Compile(Grade(Layer("hdr", "transfer=hlg")))(signal);
        Assert.True(Math.Min(shown.R, Math.Min(shown.G, shown.B)) > .01, $"{shown}");
        Assert.True(Math.Max(shown.R, Math.Max(shown.G, shown.B)) < .999, $"{shown}");
        var wanted = Hue(GradePrimaries.Bt2020.To(GradePrimaries.Bt709).Times(GradeHdr.HlgLight(signal)));
        Assert.InRange(Math.Abs(Math.IEEERemainder(Hue(Light(shown)) - wanted, 360)), 0, 6);
        // A step of the recording is still a step in the picture.
        var next = Grading.Compile(Grade(Layer("hdr", "transfer=hlg")))(new(red * .98, green * .98, blue * .98));
        Assert.True(Levels(shown, next) > .5);
    }

    [Fact]
    public void AColourTheScreenHasKeepsItsChroma()
    {
        for (var hue = 0; hue < 360; hue += 2)
            for (var light = .05; light < .995; light += .02)
            {
                var (sin, cos) = Math.SinCos(hue * Math.PI / 180);
                var limit = GradeGamut.Limit(light, Math.Atan2(sin, cos));
                Rgb Fitted(double part) => GradeRendering.Fit(GradeSpaces.FromOklab(new(light, part * limit * cos, part * limit * sin)));
                double Kept(double part) => GradeSpaces.ToOklab(Fitted(part)) is var after ? Math.Sqrt(after.A * after.A + after.B * after.B) / (part * limit) : 0;
                Assert.InRange(Kept(.6), .98, 1 + 1e-5);
                Assert.InRange(Kept(.85), .95, 1 + 1e-5);
                // Next to black and to white the screen has so little colour that these steps are already less than a level.
                if (light is < .1 or > .95) continue;
                // Past the edge it is pressed, not cut: the screen has it, and a different colour in is still a different one out. It may be darker instead of
                // having more chroma, which is what the moving grey is for.
                foreach (var (one, two) in new[] { (Fitted(1), Fitted(1.2)), (Fitted(1.2), Fitted(1.6)) })
                {
                    Assert.True(Levels(Coded(two), Coded(two).Clip()) < 1, $"{hue} {light}: {Coded(two)}");
                    Assert.True(Levels(Coded(one), Coded(two)) > .5, $"{hue} {light}: {Coded(one)} {Coded(two)}");
                }
            }
    }

    [Theory]
    // Light of the scene in BT.709, how bright, and the OKLab chroma measured in FFmpeg 9 with scale intent=perceptual and with libplacebo bt.2446a.
    [InlineData(1, .02, .02, .265, .171, .172)]
    [InlineData(1, .35, .02, .265, .120, .118)]
    [InlineData(.75, .45, .32, .265, .048, .050)]
    [InlineData(.03, .8, .05, .265, .177, .177)]
    [InlineData(1, .02, .02, .7, .221, .223)]
    [InlineData(1, .35, .02, .7, .151, .155)]
    [InlineData(1.9, 1, .42, .583, .095, .095)]
    [InlineData(.12, .32, 1, .371, .128, .132)]
    public void AColourOfASceneIsAsVividAsInTheReferences(double red, double green, double blue, double bright, double scale, double placebo)
    {
        var light = GradePrimaries.Bt709.To(GradePrimaries.Bt2020).Times(new Rgb(red, green, blue)).Times(bright);
        var signal = new Rgb(GradeHdr.HlgSignal(Math.Min(light.R, 1)), GradeHdr.HlgSignal(Math.Min(light.G, 1)), GradeHdr.HlgSignal(Math.Min(light.B, 1)));
        var shown = GradeSpaces.ToOklab(Light(Grading.Compile(Grade(Layer("hdr", "transfer=hlg")))(signal)));
        Assert.InRange(Math.Sqrt(shown.A * shown.A + shown.B * shown.B), .9 * Math.Min(scale, placebo), 1.1 * Math.Max(scale, placebo));
    }

    [Fact]
    public void HighlightsAndShadowsStartWhereAskedAndLeaveTheOtherSideAlone()
    {
        double At(string values, double stops)
        {
            var signal = Grey(GradeHdr.PqSignal(26 * Math.Pow(2, stops)));
            return 255 * (Grading.Compile(Grade(Layer("hdr", "transfer=pq", values)))(signal).G - Grading.Compile(Grade(Layer("hdr", "transfer=pq")))(signal).G);
        }
        Assert.Equal(0, At("highlights=-1.5", .9), 1e-9);
        Assert.Equal(0, At("highlights=-1.5 highlightsStart=2", 1.9), 1e-9);
        Assert.InRange(At("highlights=-1.5", 5), -60, -20);
        Assert.Equal(0, At("shadows=1.5", -.9), 1e-9);
        Assert.InRange(At("shadows=1.5", -4), 5, 40);
        Assert.InRange(At("exposure=1", 0), 20, 60);
        // More exposure bends what is above diffuse white instead of cutting it.
        Assert.True(At("exposure=2", 5) < 0 || Grading.Compile(Grade(Layer("hdr", "transfer=pq", "exposure=2")))(Grey(GradeHdr.PqSignal(700))).G < .995);
    }

    public static TheoryData<string, double, double, double> Published => new()
    {
        // 10-bit code numbers for reflections of 0%, 18% and 90%; NaN where the maker gives none.
        { "s-log3", 95, 420, 598 }, { "s-log3-cine", 95, 420, 598 }, { "v-log", 128, 433, 602 }, { "f-log2", 95, 400, 570 }, { "d-log", 95, 408, 586 },
        { "c-log2", 95, 407, double.NaN }, { "c-log3", 128, 351, double.NaN },
        { "logc3", .0928 * 1023, 400, double.NaN }, { "logc4", 95, 285, double.NaN },
        // No code number of the maker could be read: the value of colour-science for the same constants.
        { "apple-log", double.NaN, .4882724585 * 1023, double.NaN }, { "apple-log-2", double.NaN, .4882724585 * 1023, double.NaN },
        { "bmd-film-gen5", double.NaN, .3835616438 * 1023, double.NaN }
    };

    [Theory, MemberData(nameof(Published))]
    public void EachLogCurveMeetsThePublishedNumbersAndComesBack(string name, double black, double grey, double white)
    {
        var profile = GradeLogProfiles.Find(name)!;
        foreach (var (light, code) in new[] { (0, black), (.18, grey), (.9, white) })
            if (!double.IsNaN(code)) Assert.Equal(code, 1023 * profile.Encode!(light), .5);
        for (var i = 0; i <= 1023; i++)
        {
            var value = i / 1023d;
            var back = profile.Encode!(profile.Decode!(value));
            // The makers round their constants, so the two pieces of a curve may miss each other by a hair at the joint.
            Assert.True(Math.Abs(back - value) < 1e-4, $"{i}: {back * 1023}");
        }
        // The grey card comes out where a BT.709 camera would put it, and white stays under the end.
        var shown = Grading.Compile(Grade(Layer("log", "profile=" + name)));
        Assert.Equal(1.099 * Math.Pow(.18, .45) - .099, shown(Grey(profile.Encode!(.18))).G, .002);
        Assert.InRange(shown(Grey(profile.Encode(.9))).G, .75, .82);
        Assert.InRange(shown(Grey(profile.Encode(0))).G, 0, .01);
        Assert.InRange(shown(Grey(1)).G, .995, 1);
    }

    public static TheoryData<string> Formulas => [.. GradeLogProfiles.All.Where(profile => profile.Decode is not null).Select(profile => profile.Name)];

    [Theory]
    // LogC4 specification 4.3.1, V-Gamut manual 4.2, D-Gamut white paper, Log C in VFX: each camera's own matrix to XYZ, first row.
    [InlineData("logc4", .704858320407232, .129760295170463, .115837311473977, 1e-6)]
    [InlineData("v-log", .679644, .152211, .118600, 1e-6)]
    [InlineData("d-log", .6482, .1940, .1082, 1e-4)]
    [InlineData("logc3", .638008, .214704, .097744, 1e-6)]
    public void TheMatrixOfTheCameraIsTheOneOfItsMaker(string name, double a, double b, double c, double error)
    {
        var matrix = GradeLogProfiles.Find(name)!.Primaries.ToXyz();
        Assert.Equal(a, matrix.A, error);
        Assert.Equal(b, matrix.B, error);
        Assert.Equal(c, matrix.C, error);
    }

    [Fact]
    public void APrimaryListGivesTheKnownMatrixOfTheScreen()
    {
        var (known, made) = (GradeMatrix.Xyz, GradePrimaries.Bt709.ToXyz());
        Assert.Equal(known.A, made.A, 1e-9);
        Assert.Equal(known.F, made.F, 1e-9);
        Assert.Equal(known.H, made.H, 1e-9);
    }

    /// <summary>Colours that a scene has: anything BT.709 can show, from 7 stops under full light to the brightest the recording takes.</summary>
    private static double Ninetynine(GradeLayer layer, Func<Rgb, Rgb> record, double brightest)
    {
        var (exact, random, size) = (Grading.Compile(Grade(layer)), new Random(1), GradeStages.Size(Grade(layer)));
        return Enumerable.Range(0, 5000).Select(_ =>
        {
            var light = brightest * Math.Pow(2, -11 * random.NextDouble());
            var colour = record(new(light * random.NextDouble(), light * random.NextDouble(), light * random.NextDouble())).Clip();
            return Levels(InTable(exact, colour, size).Clip(), exact(colour).Clip());
        }).Order().ElementAt(4950);
    }

    /// <summary>What the whole table gives for one colour, from the eight points around it: baking all the others would only cost time.</summary>
    private static Rgb InTable(GradePixel exact, Rgb colour, int size)
    {
        var last = size - 1;
        var (r, g, b) = (Cell(colour.R), Cell(colour.G), Cell(colour.B));
        var around = GradeTable.Bake(corner => exact(new((r + corner.R) / last, (g + corner.G) / last, (b + corner.B) / last)), 2);
        return around.Sample(new(colour.R * last - r, colour.G * last - g, colour.B * last - b));

        int Cell(double value) => Math.Min((int)(value * last), last - 1);
    }

    [Fact]
    public void ThePointsAroundAColourGiveWhatTheWholeTableGives()
    {
        var exact = Grading.Compile(Grade(Layer("log", "profile=c-log3")));
        var table = GradeTable.Bake(exact, 65);
        Assert.All(Cube(8), colour => Assert.True(Levels(table.Sample(colour), InTable(exact, colour, 65)) < 1e-3));
    }

    [Theory]
    [InlineData("hlg", "", 1)]
    [InlineData("pq", "", 1)]
    [InlineData("pq", "peak=4000", 4)]
    [InlineData("hlg", "exposure=0.5 highlights=-1.5 shadows=1", 1)]
    public void TheTableOfAnHdrRecordingMissesByOneLevelAtMost(string transfer, string values, double brightest)
    {
        // Every colour of BT.2020, not only the ones of the screen.
        Func<Rgb, Rgb> record = transfer == "hlg" ? light => new(GradeHdr.HlgSignal(light.R), GradeHdr.HlgSignal(light.G), GradeHdr.HlgSignal(light.B))
            : light => new(GradeHdr.PqSignal(1000 * light.R), GradeHdr.PqSignal(1000 * light.G), GradeHdr.PqSignal(1000 * light.B));
        Assert.InRange(Ninetynine(Layer("hdr", "transfer=" + transfer, values), record, brightest), 0, 1);
    }

    [Theory, MemberData(nameof(Formulas))]
    public void TheTableOfALogRecordingMissesByAboutOneLevel(string name)
    {
        var profile = GradeLogProfiles.Find(name)!;
        var camera = GradePrimaries.Bt709.To(profile.Primaries);
        // These four spend few numbers on each stop, and a very saturated colour misses by a little more, also with 129 points (docs/index.html#cor-entrada).
        // With 200,000 colours the others stay at 0.96 or less; the 5,000 of a quick test move that by up to 0.1.
        var limit = name switch { "c-log3" => 1.7, "logc4" => 1.4, "c-log2" => 1.35, "bmd-film-gen5" => 1.15, _ => 1.05 };
        Assert.InRange(Ninetynine(Layer("log", "profile=" + name), light =>
        {
            var seen = camera.Times(light);
            return new(profile.Encode!(seen.R), profile.Encode(seen.G), profile.Encode(seen.B));
        }, 16), 0, limit);
    }

    [Fact]
    public void VideoLevelsUndoTheExpansionOfTheFile()
    {
        // S-Log3 grey is the code number 420. A file read as video range arrives as (420 - 64) / 876.
        var full = Grading.Compile(Grade(Layer("log", "profile=s-log3")))(Grey(420 / 1023d));
        var video = Grading.Compile(Grade(Layer("log", "profile=s-log3 levels=video")))(Grey((420 - 64) / 876d));
        Assert.True(Levels(full, video) < 1e-6);
    }

    [Theory]
    [InlineData("hdr", "peak=1", "", "não existe")]
    [InlineData("hdr", "transfer=hdr10", "", "hlg, pq")]
    [InlineData("hdr", "transfer=pq", "peak=100", "400")]
    [InlineData("hdr", "", "peak=1000", "transfer")]
    [InlineData("log", "", "exposure=1", "profile")]
    [InlineData("log", "profile=x-log", "", "s-log3")]
    [InlineData("log", "profile=d-log-m", "", "Importe a LUT")]
    public void AWrongConversionIsRefusedInPortuguese(string type, string options, string values, string word)
    {
        var layer = options == "" ? Layer(type, "x=y", values) with { Options = null } : Layer(type, options, values);
        Assert.Contains(word, Assert.Throws<ArgumentException>(() => Grading.Validate(new(1, 1, [layer]))).Message);
    }

    [Fact]
    public void AConversionComesFirstAndHasNoStrength()
    {
        var hdr = Layer("hdr", "transfer=hlg", id: "b");
        Assert.Contains("vir antes", Assert.Throws<ArgumentException>(() => Grading.Validate(new(1, 1, [new("a", "adjust"), hdr]))).Message);
        Assert.Contains("não tem força", Assert.Throws<ArgumentException>(() => Grading.Validate(new(1, 1, [hdr with { Strength = .5 }]))).Message);
        Grading.Validate(new(1, 1, [hdr, new("a", "adjust")]));
    }
}
