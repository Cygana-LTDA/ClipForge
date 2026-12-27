using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

/// <summary>Halation and grain (docs/index.html#cor-halo-grao): their place in the contract, and the numbers the render draws with.</summary>
public sealed class GradeEffectTests
{
    private static GradeEffect Effect(params (string Name, double Value)[] values) => new(Values: values.ToDictionary(pair => pair.Name, pair => pair.Value));
    private static GradeDocument Grade(GradeEffect? halation, GradeEffect? grain, params GradeLayer[] layers) => new(1, 1, layers, halation, grain);
    private static GradeLayer Adjust(string id, double exposure = .5) => new(id, "adjust", Values: new Dictionary<string, double> { ["exposure"] = exposure });

    [Fact]
    public void AGradeWithoutThemKeepsItsBytesAndItsSignature()
    {
        const string text = """{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust","enabled":true,"strength":1,"values":{"exposure":0.5}}]}""";
        Assert.Equal(text, Grading.Write(Grading.Read(text)));
        // The SHA-256 of «15:clipforge.grade1;L6:adjust1;v8:exposure0.5;», which is what was written before the two fields existed.
        Assert.Equal("1e071ad71ea216fe8ee25069066ad25dff34c4db7f0dfaee2350662cbcf19d60", Grading.Signature(Grading.Read(text)));
    }

    [Fact]
    public void TheyAreWrittenReadAndIdentified()
    {
        const string text = """{"version":1,"mathVersion":1,"layers":[],"halation":{"enabled":true,"values":{"size":1.5}},"grain":{"enabled":true}}""";
        var grade = Grading.Read(text);
        Grading.Validate(grade);
        Assert.Equal(text, Grading.Write(grade));

        var empty = Grading.Signature(Grade(null, null));
        // What draws nothing is not part of the identity, and a default written down is still the default.
        Assert.Equal(empty, Grading.Signature(Grade(new(false), new(false))));
        Assert.Equal(empty, Grading.Signature(Grade(Effect(("strength", 0)), Effect(("amount", 0)))));
        Assert.Equal(Grading.Signature(Grade(new(), new())), Grading.Signature(Grade(Effect(("size", .6)), Effect(("size", 2.5)))));
        string[] all = [empty, Grading.Signature(Grade(new(), null)), Grading.Signature(Grade(null, new())), Grading.Signature(Grade(Effect(("size", 1)), null)), Grading.Signature(Grade(null, Effect(("size", 3))))];
        Assert.Equal(all.Length, all.Distinct().Count());
    }

    [Fact]
    public void WhatIsWrongIsRefusedWithTheReason()
    {
        Refused("Halo: controle que não existe (brilho). Use threshold, size, strength, hue, saturation", Grade(Effect(("brilho", 1)), null));
        Refused("Halo: size: use um valor entre 0,2 e 3", Grade(Effect(("size", 4)), null));
        Refused("Grão: amount: use um valor entre 0 e 100", Grade(null, Effect(("amount", double.NaN))));
        // Checked even when it is off: the numbers are kept for later.
        Refused("Grão: size", Grade(null, Effect(("size", 0)) with { Enabled = false }));
        Assert.Contains("clipforge.grade", Assert.Throws<ArgumentException>(() => Grading.Read("""{"version":1,"mathVersion":1,"layers":[],"grain":{"seed":3}}""")).Message);

        var reader = new GradeLayer("volta", "film-fade", Input: GradeBlend.Base);
        Refused("Cor, camada volta: com o halo ligado, input base não funciona depois de uma correção", Grade(new(), null, Adjust("a"), reader));
        Grading.Validate(Grade(new(false), null, Adjust("a"), reader));
        Grading.Validate(Grade(new(), null, reader));
        // The base of a technical table has the light when nothing is corrected between the two, or when the table comes after it.
        GradeLayer table = new("tabela", "lut", Options: new Dictionary<string, string> { ["table"] = new('a', 64), ["role"] = "technical" }), style = new("estilo", "sepia");
        Grading.Validate(Grade(new(), null, Adjust("a"), table, style, reader));
        Grading.Validate(Grade(new(), null, Adjust("a"), style, table, Adjust("b"), reader));
        Refused("Cor, camada volta: com o halo ligado", Grade(new(), null, table, Adjust("a"), style, reader));

        static void Refused(string reason, GradeDocument grade) => Assert.Contains(reason, Assert.Throws<ArgumentException>(() => Grading.Validate(grade)).Message);
    }

    [Fact]
    public void TheLightSpreadsAfterTheCorrectionsAndBeforeTheFirstStyle()
    {
        GradeLayer hdr = new("hdr", "hdr", Options: new Dictionary<string, string> { ["transfer"] = "hlg" }), off = new("off", "sepia", Enabled: false), fade = new("fade", "film-fade");
        Assert.Equal(("hdr off a|", "fade b"), Ids(Grade(new(), new(), hdr, off, Adjust("a"), fade, Adjust("b"))));
        Assert.Equal(("|", "fade"), Ids(Grade(new(), null, fade)));
        Assert.Equal(("a|", ""), Ids(Grade(new(), null, Adjust("a"))));
        // The table of the camera is a correction; the one of a look is a style.
        GradeLayer Lut(string role) => new(role, "lut", Options: new Dictionary<string, string> { ["role"] = role, ["table"] = new('a', 64) });
        Assert.Equal(("technical|", "creative"), Ids(Grade(new(), null, Lut("technical"), Lut("creative"))));

        static (string, string) Ids(GradeDocument grade)
        {
            var (before, after) = GradeEffects.Split(grade);
            Assert.Null(before.Halation ?? before.Grain ?? after.Halation ?? after.Grain);
            return (string.Join(' ', before.Layers.Select(layer => layer.Id)) + "|", string.Join(' ', after.Layers.Select(layer => layer.Id)));
        }
    }

    [Fact]
    public void ACubeFileSaysThatItLeavesThemOut()
    {
        Assert.Equal(["halation", "grain"], GradeNotices.Export(Grade(new(), new(), Adjust("a"))).Select(notice => notice.Code));
        Assert.Empty(GradeNotices.Export(Grade(new(false), new(false), Adjust("a"))));
    }

    [Fact]
    public void OnlyStrongLightOfTheGlowsOwnColourSpreads()
    {
        var source = GradeHalation.Source(new());
        Assert.Equal(1, source(new(1, 1, 1)).R, 6);
        Assert.Equal(0, source(new(.74, .74, .74)).R);
        Assert.InRange(source(new(1, .9, .6)).R, .7, 1);
        Assert.Equal(0, source(new(.3, .5, 1)).R);
        // It grows without a jump from the threshold to white, so a light that moves does not blink.
        var levels = Enumerable.Range(0, 256).Select(level => source(new(level / 255d, level / 255d, level / 255d)).R).ToArray();
        for (var i = 1; i < 256; i++) Assert.InRange(levels[i] - levels[i - 1], 0, .04);
        // A blue glow is made by blue light.
        Assert.True(GradeHalation.Source(Effect(("hue", 264), ("saturation", 100)))(new(.3, .5, 1)).R > .8);
    }

    [Fact]
    public void TheTintHasTheHueThatWasAsked()
    {
        foreach (var hue in Enumerable.Range(0, 24).Select(step => step * 15d))
        {
            var tint = GradeHalation.Tint(Effect(("hue", hue), ("saturation", 100)));
            var lab = GradeSpaces.ToOklab(tint);
            var turned = (Math.Atan2(lab.B, lab.A) * 180 / Math.PI - hue + 540) % 360 - 180;
            Assert.InRange(turned, -.01, .01);
            Assert.Equal(1, Math.Max(tint.R, Math.Max(tint.G, tint.B)), 9);
            Assert.Equal(0, Math.Min(tint.R, Math.Min(tint.G, tint.B)), 6);
        }
        Assert.Equal(new Rgb(1, 1, 1), GradeHalation.Tint(Effect(("saturation", 0))));
        var usual = GradeHalation.Tint(new());
        Assert.True(usual.R == 1 && usual.G is > .1 and < .4 && usual.B < .1, $"{usual}");
    }

    [Theory]
    [InlineData(.2), InlineData(.6), InlineData(3)]
    public void TheBlurIsAsWideAsTheSizeSays(double size)
    {
        var halation = Effect(("size", size));
        var kernel = GradeHalation.Kernel(halation);
        Assert.Equal(GradeHalation.KernelSum, kernel.Sum());
        Assert.Equal(kernel, kernel.Reverse());
        var middle = kernel.Count / 2;
        var deviation = Math.Sqrt(kernel.Select((weight, i) => weight * Math.Pow(i - middle, 2)).Sum() / (double)GradeHalation.KernelSum);
        Assert.Equal(size, 100 * deviation / GradeHalation.Side(halation), 2);
    }

    [Fact]
    public void MoreStrengthIsMoreGlowAndNeverPassesWhite()
    {
        var before = 0d;
        foreach (var strength in new[] { 0, 10, 35, 70, 100 })
        {
            var halation = Effect(("strength", strength));
            var glow = GradeHalation.Amount(halation, .2, 1);
            Assert.True(strength == 0 ? glow == 0 : glow > before);
            Assert.InRange(GradeHalation.Amount(halation, 1, 1), 0, 1);
            before = glow;
        }
        Assert.Equal(0, GradeHalation.Amount(new(), 0, 1));
    }

    [Fact]
    public void ThePlateHasNoAverageAndNoSeam()
    {
        const int width = 320, height = 180, across = width + GradeGrain.Margin, down = height + GradeGrain.Margin;
        // A grain of 2 points in this small picture.
        var grain = Effect(("size", 8), ("color", 60));
        var plate = GradeGrain.Plate(grain, width, height);
        Assert.Equal(across * down * 3 / 2, plate.Length);
        Assert.Equal(plate, GradeGrain.Plate(grain, width, height, threads: 1));

        Span(plate, 0, across, down);
        Span(plate, across * down, across / 2, down / 2);
        Span(plate, across * down * 5 / 4, across / 2, down / 2);

        static void Span(byte[] plate, int start, int across, int down)
        {
            double Value(int x, int y) => plate[start + y % down * across + x % across] - GradeGrain.Middle;
            var (sum, squares) = (0d, 0d);
            for (var y = 0; y < down; y++) for (var x = 0; x < across; x++) { sum += Value(x, y); squares += Value(x, y) * Value(x, y); }
            Assert.Equal(0, sum);
            Assert.Equal(GradeGrain.Deviation, Math.Sqrt(squares / across / down), .5);
            // The step over an edge is like any other step.
            double Column(int x) => Math.Sqrt(Enumerable.Range(0, down).Average(y => Math.Pow(Value(x + 1, y) - Value(x, y), 2)));
            double Row(int y) => Math.Sqrt(Enumerable.Range(0, across).Average(x => Math.Pow(Value(x, y + 1) - Value(x, y), 2)));
            Assert.InRange(Column(across - 1) / Enumerable.Range(0, 40).Average(Column), .8, 1.2);
            Assert.InRange(Row(down - 1) / Enumerable.Range(0, 40).Average(Row), .8, 1.2);
        }
    }

    [Fact]
    public void WithoutColourTheChromaOfThePlateIsFlat() =>
        Assert.All(GradeGrain.Plate(new(), 64, 64)[((64 + GradeGrain.Margin) * (64 + GradeGrain.Margin))..], value => Assert.Equal(GradeGrain.Middle, value));

    [Fact]
    public void TheGrainNeverSlidesNorStays()
    {
        var places = Enumerable.Range(0, 20_000).Select(frame => GradeGrain.Offset(frame)).ToArray();
        Assert.All(places, place => Assert.True(place.X % 2 == 0 && place.Y % 2 == 0 && place is { X: >= 0 and < GradeGrain.Margin, Y: >= 0 and < GradeGrain.Margin }));
        for (var frame = 0; frame < places.Length - 3; frame++)
            for (var other = frame + 1; other < frame + 4; other++)
                Assert.True(Math.Max(Math.Abs(places[frame].X - places[other].X), Math.Abs(places[frame].Y - places[other].Y)) >= 66);
        // A minute has almost as many places as frames.
        Assert.InRange(places.Take(1800).Distinct().Count(), 1700, 1800);
    }

    [Fact]
    public void TheGrainKeepsAwayFromBlackAndWhiteAndFollowsTheZones()
    {
        Assert.Equal(0, GradeGrain.Weight(new(), 0));
        Assert.Equal(0, GradeGrain.Weight(new(), 1));
        Assert.Equal(1, GradeGrain.Weight(new(), .5), 9);
        Assert.Equal(.7, GradeGrain.Weight(new(), .15), 9);
        Assert.Equal(.5, GradeGrain.Weight(new(), .85), 9);
        var strongest = Effect(("amount", 100), ("shadows", 100), ("highlights", 100));
        foreach (var luma in Enumerable.Range(0, 101).Select(step => step / 100d))
            Assert.True(3 * GradeGrain.Level(strongest) * GradeGrain.Weight(strongest, luma) <= Math.Min(luma, 1 - luma) + 1e-9);
        Assert.False(GradeGrain.Acts(Effect(("shadows", 0), ("midtones", 0), ("highlights", 0))));
    }
}
