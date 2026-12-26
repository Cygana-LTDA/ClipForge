using System.Text.Json;
using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

/// <summary>Measure, Auto, Match and skin (docs/index.html#cor-automatico) on a scene made here: greys, skin, leaves, sky and a wooden wall in the same light.</summary>
public sealed class AutoColorTests
{
    private const int Width = 96, Height = 54;
    private static readonly Rgb lightSkin = new(.78, .58, .48), darkSkin = new(.36, .23, .17);
    /// <summary>Coded colours of eight columns, each in the light of its place.</summary>
    private static readonly Rgb[] day = [new(.93, .93, .93), new(.6, .6, .6), new(.85, .85, .85), lightSkin, new(.4, .5, .3), new(.25, .25, .25), new(.55, .65, .8), new(.75, .75, .75)];
    private static readonly ShotRectangle white = new(0, 0, .125, 1), grey = new(.125, 0, .125, 1), skin = new(.375, 0, .125, 1), leaves = new(.5, 0, .125, 1);

    private static ShotFrame Scene(Rgb[]? columns = null, params (string Name, double Value)[] spoiled) => Scene(columns, 1, spoiled);
    private static ShotFrame Scene(Rgb[]? columns, double light, params (string Name, double Value)[] spoiled)
    {
        columns ??= day;
        var pixel = Pixel(spoiled);
        var pixels = new byte[3 * Width * Height];
        for (var y = 0; y < Height; y++)
            for (var x = 0; x < Width; x++)
            {
                // From full light to a sixth of it, down each column.
                var seen = pixel(GradeSpaces.Encode(GradeSpaces.Decode(columns[x * columns.Length / Width]) is var c ? Times(c, light * Math.Pow(2, -2.6 * y / Height)) : default)).Clip();
                (pixels[3 * (y * Width + x)], pixels[3 * (y * Width + x) + 1], pixels[3 * (y * Width + x) + 2]) = (Code(seen.R), Code(seen.G), Code(seen.B));
            }
        return new(Width, Height, pixels);

        static byte Code(double value) => (byte)Math.Round(255 * value);
        static Rgb Times(Rgb colour, double k) => new(colour.R * k, colour.G * k, colour.B * k);
    }

    private static GradePixel Pixel(IEnumerable<(string Name, double Value)> values) => Compile(new GradeLayer("a", "adjust", Values: values.ToDictionary(value => value.Name, value => value.Value)));
    private static GradePixel Compile(params GradeLayer?[] layers)
    {
        var grade = new GradeDocument(1, 1, [.. layers.OfType<GradeLayer>()]);
        // Whatever is proposed has to be a document the program takes.
        Grading.Validate(grade);
        return Grading.Compile(grade);
    }

    private static ShotMeasure Measure(ShotFrame frame, ShotRectangle? region = null) => ShotMeasure.Of([region is null ? frame : frame.Within(region)]);
    private static double Value(GradeProposal proposal, string name, double absent = 0) => proposal.Controls.SingleOrDefault(control => control.Name == name)?.Value ?? absent;
    private static Oklab Lab(Rgb colour) => GradeSpaces.ToOklab(GradeSpaces.Decode(colour));

    /// <summary>Mean OKLab difference of the pixels, times 100, with a layer over the second picture.</summary>
    private static double Difference(ShotFrame wanted, ShotFrame shot, GradeLayer? layer = null)
    {
        var pixel = Compile(layer);
        return Enumerable.Range(0, Width * Height / 7).Average(i =>
        {
            var (a, b) = (Lab(At(wanted, 7 * i)), Lab(pixel(At(shot, 7 * i)).Clip()));
            return 100 * Math.Sqrt((a.L - b.L) * (a.L - b.L) + (a.A - b.A) * (a.A - b.A) + (a.B - b.B) * (a.B - b.B));
        });
        static Rgb At(ShotFrame frame, int i) => new(frame.Rgb.Span[3 * i] / 255d, frame.Rgb.Span[3 * i + 1] / 255d, frame.Rgb.Span[3 * i + 2] / 255d);
    }

    [Fact]
    public void TheMeasureIsTheSameWithAnyThreadsAndSurvivesJson()
    {
        var frames = Enumerable.Range(0, 6).Select(i => Scene(null, 1 - .1 * i)).ToArray();
        var text = JsonSerializer.Serialize(ShotMeasure.Of(frames, 1), JsonSerializerOptions.Web);
        Assert.Equal(text, JsonSerializer.Serialize(ShotMeasure.Of(frames, 6), JsonSerializerOptions.Web));
        Assert.Equal(text, JsonSerializer.Serialize(JsonSerializer.Deserialize<ShotMeasure>(text, JsonSerializerOptions.Web), JsonSerializerOptions.Web));
        var measure = ShotMeasure.Of(frames);
        Assert.Equal((6, 6d * Width * Height), (measure.Frames, measure.Counted));
        Assert.Equal(1, measure.Colours.Sum(colour => colour.Share), 3);
        Assert.InRange(measure.Drift, .02, .2);
        Assert.All(measure.Light.Levels.Zip(measure.Light.Levels.Skip(1)), pair => Assert.True(pair.First <= pair.Second));
    }

    [Fact]
    public void TheMeasureCountsOnlyWhatHasWeightAndLeavesBlackBarsOut()
    {
        var region = Measure(Scene(), grey);
        Assert.Equal(12 * Height, region.Counted);
        Assert.All(region.Colours, colour => Assert.InRange(Math.Abs(colour.R - colour.B), 0, .005));
        // A pixel of half weight is half a pixel, and the mean does not move.
        var half = ShotMeasure.Of([Scene() with { Weights = Enumerable.Repeat((byte)51, Width * Height).ToArray() }]);
        Assert.Equal((Width * Height / 5d, Measure(Scene()).Light.Mean), (half.Counted, half.Light.Mean));

        var scene = Scene();
        var barred = new byte[3 * Width * (Height + 40)];
        scene.Rgb.CopyTo(barred.AsMemory(3 * Width * 20));
        Assert.Equal(JsonSerializer.Serialize(Measure(scene)), JsonSerializer.Serialize(Measure(new(Width, Height + 40, barred))));
        Assert.Equal(0, Measure(new(Width, Height, new byte[3 * Width * Height])).Light.At(50), 2);
    }

    [Fact]
    public void WhatCannotBeMeasuredIsRefusedInPortuguese()
    {
        Assert.Contains("pelo menos um quadro", Assert.Throws<ArgumentException>(() => ShotMeasure.Of([])).Message);
        Assert.Contains("tamanho do quadro", Assert.Throws<ArgumentException>(() => ShotMeasure.Of([new(10, 10, new byte[299])])).Message);
        Assert.Contains("área maior", Assert.Throws<ArgumentException>(() => Measure(Scene(), new(0, 0, .03, .03))).Message);
        Assert.Contains("dentro da imagem", Assert.Throws<ArgumentException>(() => Scene().Within(new ShotRectangle(.8, 0, .3, 1))).Message);
        var old = Measure(Scene()) with { Version = 0 };
        Assert.Contains("Meça a tomada de novo", Assert.Throws<ArgumentException>(() => AutoColor.Propose(old)).Message);
        Assert.Contains("Meça a tomada de novo", Assert.Throws<ArgumentException>(() => ColorMatch.Propose(Measure(Scene()), Measure(Scene()) with { Colours = [] })).Message);
    }

    [Fact]
    public void AGoodPictureGetsNothing()
    {
        var proposal = AutoColor.Propose(Measure(Scene()));
        Assert.Empty(proposal.Controls);
        Assert.Null(proposal.ToLayer("auto"));
        Assert.Contains("Nada a propor", Assert.Single(proposal.Notes));
    }

    [Theory]
    [InlineData("temperature", 25)]
    [InlineData("temperature", -25)]
    [InlineData("tint", -25)]
    [InlineData("exposure", -.7)]
    [InlineData("contrast", .7)]
    public void AutoUndoesMostOfASmallMistake(string control, double value)
    {
        var (good, bad) = (Scene(), Scene(null, (control, value)));
        var proposal = AutoColor.Propose(Measure(bad));
        Assert.True(Difference(good, bad, proposal.ToLayer("auto")) < .5 * Difference(good, bad), JsonSerializer.Serialize(proposal));
        Assert.All(proposal.Controls, made => Assert.True(made.Confidence is > 0 and < 1 && made.Reason.Length > 10));
    }

    [Fact]
    public void WhatMayBeOnPurposeIsLeftAloneAndSaid()
    {
        var sunset = AutoColor.Propose(Measure(Scene(null, ("temperature", 70))));
        Assert.Empty(sunset.Controls);
        Assert.Contains(sunset.Notes, note => note.Contains("Pode ser de propósito"));
        var night = AutoColor.Propose(Measure(Scene(null, ("exposure", -3))));
        Assert.Empty(night.Controls);
        Assert.Contains(night.Notes, note => note.Contains("A cena é escura"));
        // A game: one colour everywhere and no grey to go by.
        var game = AutoColor.Propose(Measure(Scene([new(.3, .2, .9), new(.5, .1, .8), new(.2, .3, .95), new(.95, .9, .2)])));
        Assert.Empty(game.Controls);
        Assert.Contains(game.Notes, note => note.Contains("Não há cinza ou branco suficiente"));
        var product = AutoColor.Propose(Measure(new(Width, Height, Enumerable.Repeat((byte)245, 3 * Width * Height).ToArray())));
        Assert.DoesNotContain(product.Controls, control => control.Name == "exposure");
    }

    [Fact]
    public void AMarkedGreyDecidesTheWhiteEvenInColouredLight()
    {
        var (good, bad) = (Scene(), Scene(null, ("temperature", 55), ("tint", 15)));
        var proposal = AutoColor.Propose(Measure(bad), Measure(bad, grey));
        Assert.True(Difference(good, bad, proposal.ToLayer("auto")) < .35 * Difference(good, bad));
        Assert.InRange(proposal.Confidence, .7, 1);
        // Asked twice, the same answer.
        Assert.Equal(JsonSerializer.Serialize(proposal), JsonSerializer.Serialize(AutoColor.Propose(Measure(bad), Measure(bad, grey))));
        var cut = AutoColor.Propose(Measure(bad), Measure(Scene([new(1, 1, 1)], 16)));
        Assert.Contains(cut.Notes, note => note.Contains("escura demais ou estourada"));
    }

    [Fact]
    public void AutoNeverPassesItsLimits()
    {
        foreach (var (name, value) in new[] { ("exposure", -1.8), ("exposure", 2d), ("contrast", .5), ("lift", .25), ("tint", 100), ("temperature", -100) })
        {
            var proposal = AutoColor.Propose(Measure(Scene(null, (name, value))));
            Assert.InRange(Value(proposal, "exposure"), -.7, 1);
            Assert.InRange(Value(proposal, "contrast", 1), 1, 1.35);
            Assert.InRange(Value(proposal, "lift"), -.12, 0);
            Assert.InRange(Math.Abs(Value(proposal, "temperature")) + Math.Abs(Value(proposal, "tint")), 0, 60);
        }
    }

    [Theory]
    [InlineData("temperature", 30)]
    [InlineData("temperature", -30)]
    [InlineData("tint", -25)]
    [InlineData("exposure", -1)]
    [InlineData("exposure", .5)]
    [InlineData("contrast", .75)]
    [InlineData("contrast", 1.2)]
    public void MatchBringsAShotBackToTheReference(string control, double value)
    {
        var (good, bad) = (Scene(), Scene(null, (control, value)));
        MatchRegion[] regions = [.. new[] { white, grey, skin }.Select((area, i) => new MatchRegion($"região {i}", Measure(good, area), Measure(bad, area)))];
        foreach (var match in new[] { ColorMatch.Propose(Measure(good), Measure(bad), regions), ColorMatch.Propose(Measure(good), Measure(bad)) })
        {
            Assert.True(match.Comparable && match.After < .5 * match.Before, $"{match.Before} {match.After}");
            // On pixels that were in no region too, and not only by the number it gives of itself.
            Assert.True(Difference(good, bad, match.Proposal.ToLayer("match")) < .5 * Difference(good, bad));
        }
    }

    /// <summary>A scene with an end that nobody marks: black clothes, or a bright window.</summary>
    private static readonly Rgb[] withBlack = [new(.93, .93, .93), new(.6, .6, .6), new(.05, .05, .05), lightSkin, new(.4, .5, .3), new(.03, .03, .03), new(.55, .65, .8), new(.75, .75, .75)];
    private static MatchProposal Marked(ShotFrame reference, ShotFrame shot, params ShotRectangle[] areas) =>
        ColorMatch.Propose(Measure(reference), Measure(shot), [.. areas.Select((area, i) => new MatchRegion($"região {i}", Measure(reference, area), Measure(shot, area)))]);
    private static ShotMeasure Made(ShotFrame shot, MatchProposal match) => Measure(Through(shot, match.Proposal.ToLayer("match")));
    private static ShotFrame Through(ShotFrame shot, GradeLayer? layer)
    {
        var pixel = Compile(layer);
        return shot with { Rgb = shot.Rgb.ToArray().Chunk(3).SelectMany(at => pixel(new(at[0] / 255d, at[1] / 255d, at[2] / 255d)).Clip() is var made
            ? new[] { (byte)Math.Round(255 * made.R), (byte)Math.Round(255 * made.G), (byte)Math.Round(255 * made.B) } : []).ToArray() };
    }

    [Fact]
    public void AnotherToneCurveIsMatchedWithoutGreyBlacks()
    {
        // As a converted HDR recording: lower whites, with the blacks where they were. Less contrast alone brings the marks closer and turns black into grey.
        var (reference, shot) = (Scene(withBlack, ("exposure", -1.3), ("gamma", 1.3)), Scene(withBlack));
        var match = Marked(reference, shot, white, grey, skin);
        Assert.True(match.After < .3 * match.Before, JsonSerializer.Serialize(match));
        Assert.InRange(Made(shot, match).Light.At(5), 0, Measure(reference).Light.At(5) + .025);
        Assert.True(Difference(reference, shot, match.Proposal.ToLayer("match")) < .4 * Difference(reference, shot));
        Assert.Contains(match.Proposal.Controls, control => control.Name == "gamma" && control.Reason.Contains("meios-tons"));
        // Nothing was given up, so nothing is said and the confidence stays.
        Assert.DoesNotContain(match.Proposal.Notes, note => note.Contains("parou antes"));
        Assert.InRange(match.Proposal.Confidence, .85, 1);
    }

    [Fact]
    public void WhatWouldSpoilTheBlacksIsLeftOutAndSaid()
    {
        // The recording lost its shadows: undoing its contrast would lift all of them to one grey.
        var (reference, shot) = (Scene(withBlack), Scene(withBlack, ("contrast", 1.4)));
        var (marked, whole) = (Marked(reference, shot, white, grey, skin), ColorMatch.Propose(Measure(reference), Measure(shot)));
        foreach (var match in new[] { marked, whole })
        {
            Assert.InRange(Made(shot, match).Light.At(5), 0, Measure(reference).Light.At(5) + .025);
            Assert.True(match.After < match.Before, JsonSerializer.Serialize(match));
        }
        // The marks would be closer with grey blacks, and that is said.
        Assert.InRange(marked.Proposal.Confidence, .1, .6);
        Assert.Contains(marked.Proposal.Notes, note => note.Contains("os pretos ficariam mais claros que os da referência") && note.Contains("parou antes"));
    }

    [Fact]
    public void MarksDoNotCloseTheShadowsNorCutTheLights()
    {
        // Between the two marks the reference has more contrast, but its shadows are open.
        Rgb[] deep = [.. withBlack.Select(colour => colour.G < .1 ? new Rgb(.2, .2, .2) : colour)];
        Rgb[] flat = [new(.8, .8, .8), new(.66, .66, .66), .. deep[2..]];
        var closed = Marked(Scene(deep), Scene(flat), white, grey);
        Assert.True(Made(Scene(flat), closed).Light.At(5) > Measure(Scene(deep)).Light.At(5) - .025, JsonSerializer.Serialize(closed));

        // The marks ask for more light than the brightest part of the shot can take.
        Rgb[] dim = [new(.9, .9, .9), .. day[1..].Select(colour => new Rgb(.6 * colour.R, .6 * colour.G, .6 * colour.B))];
        var bright = Marked(Scene([new(.85, .85, .85), .. day[1..]]), Scene(dim), grey, skin, leaves);
        Assert.InRange(Made(Scene(dim), bright).Light.At(99), 0, .95);
        Assert.Contains(bright.Proposal.Notes, note => note.Contains("as luzes estourariam mais que as da referência"));
    }

    [Fact]
    public void TheDarkOfAnotherFramingDoesNotHoldTheLight()
    {
        // The reference shows black clothes that are not in the shot, whose darkest part is a wall one stop too dark.
        Rgb[] close = [.. day.Reverse()];
        var match = ColorMatch.Propose(Measure(Scene(withBlack)), Measure(Scene(close, ("exposure", -1))),
            [new("parede", Measure(Scene(), grey), Measure(Scene(close, ("exposure", -1)), new(.75, 0, .125, 1)))]);
        Assert.InRange(Value(match.Proposal, "exposure"), .9, 1.1);
        Assert.DoesNotContain(match.Proposal.Notes, note => note.Contains("parou antes"));
    }

    [Fact]
    public void ShotsThatAlreadyMatchGetNothing()
    {
        var match = ColorMatch.Propose(Measure(Scene()), Measure(Scene(null, ("temperature", 3), ("exposure", .03))));
        Assert.Empty(match.Proposal.Controls);
        Assert.True(match.Comparable && match.After == match.Before);
        Assert.Contains(match.Proposal.Notes, note => note.Contains("já combinam"));
    }

    [Fact]
    public void WithoutRegionsTheConfidenceIsLowerAndOtherScenesAreRefused()
    {
        var (good, bad) = (Scene(), Scene(null, ("exposure", -.8)));
        var whole = ColorMatch.Propose(Measure(good), Measure(bad));
        var marked = ColorMatch.Propose(Measure(good), Measure(bad), [new("parede", Measure(good, grey), Measure(bad, grey)), new("folhas", Measure(good, leaves), Measure(bad, leaves))]);
        Assert.True(whole.Proposal.Confidence < marked.Proposal.Confidence);
        Assert.Contains(whole.Proposal.Notes, note => note.Contains("Sem regiões marcadas"));

        var other = ColorMatch.Propose(Measure(good), Measure(Scene([.. day.Reverse()])));
        Assert.False(other.Comparable);
        Assert.Empty(other.Proposal.Controls);
        Assert.Contains(other.Proposal.Notes, note => note.Contains("não serve para comparar"));
        var wrong = ColorMatch.Propose(Measure(good), Measure(good), [new("a", Measure(Scene([new(.9, .1, .1)])), Measure(Scene([new(.1, .2, .9)])))]);
        Assert.False(wrong.Comparable);
        Assert.Empty(wrong.Proposal.Controls);
    }

    [Fact]
    public void SkinOfTwoPeopleIsNeverMatchedAndSkinOfOneSaysWhatItSupposes()
    {
        var (light, dark) = (Scene(), Scene([.. day.Select(colour => colour == lightSkin ? darkSkin : colour)]));
        var alone = ColorMatch.Propose(Measure(light), Measure(dark), [new("rosto", Measure(light, skin), Measure(dark, skin), MatchSubject.DifferentPeople)]);
        Assert.False(alone.Comparable);
        Assert.Empty(alone.Proposal.Controls);
        // With a wall marked too, the wall decides alone and the skin stays.
        var wall = ColorMatch.Propose(Measure(light), Measure(dark), [new("rosto", Measure(light, skin), Measure(dark, skin), MatchSubject.DifferentPeople), new("parede", Measure(light, grey), Measure(dark, grey))]);
        Assert.Empty(wall.Proposal.Controls);
        Assert.Equal("parede", Assert.Single(wall.Regions).Name);
        Assert.Contains(wall.Proposal.Notes, note => note.Contains("Pele de pessoas diferentes"));

        var bad = Scene(null, ("tint", 60));
        var same = ColorMatch.Propose(Measure(light), Measure(bad), [new("rosto", Measure(light, skin), Measure(bad, skin), MatchSubject.SamePerson)]);
        Assert.Contains(same.Proposal.Notes, note => note.Contains("supõe a mesma pessoa"));
        // Skin alone may move the white only a little; a wall beside it lets it go all the way.
        Assert.InRange(Value(same.Proposal, "tint"), -10, -1);
        var both = ColorMatch.Propose(Measure(light), Measure(bad), [new("rosto", Measure(light, skin), Measure(bad, skin), MatchSubject.SamePerson), new("parede", Measure(light, grey), Measure(bad, grey))]);
        Assert.True(Value(both.Proposal, "tint") < -30 && both.After < .5 * both.Before && both.Proposal.Confidence > same.Proposal.Confidence, JsonSerializer.Serialize(both));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void SkinTurnsALittleAndKeepsItsLight(bool dark)
    {
        Rgb[] people = [dark ? darkSkin : lightSkin];
        var natural = Measure(Scene(people));
        Assert.False(SkinCorrection.Propose(natural).HasShift);
        // Exposure is not a colour: the same skin in less light is still fine.
        Assert.False(SkinCorrection.Propose(Measure(Scene(people, ("exposure", -1)))).HasShift);

        var green = Measure(Scene(people, ("tint", -75)));
        var proposal = SkinCorrection.Propose(green);
        Assert.True(proposal.HueShift is >= -25 and < -1, JsonSerializer.Serialize(proposal));
        Assert.True(Math.Abs(proposal.Before.Hue - proposal.After.Hue) is > 1 and <= 10.5);
        Assert.InRange(Math.Abs(proposal.After.Lightness - proposal.Before.Lightness), 0, .001);
        var layer = Compile(proposal.ToLayer("pele", .5));
        foreach (var colour in green.Colours)
            Assert.InRange(Math.Abs(Lab(layer(new(colour.R, colour.G, colour.B))).L - Lab(new(colour.R, colour.G, colour.B)).L), 0, .002);

        // With the same person in the right light, the skin goes to that hue and still keeps its own light.
        var warm = SkinCorrection.Propose(Measure(Scene(people, ("temperature", 25), ("exposure", -.5))), reference: natural);
        Assert.InRange(Math.Abs(warm.After.Hue - SkinTone.Of(natural).Hue), 0, 1);
        Assert.Equal(warm.Before.Lightness, warm.After.Lightness, 3);
        Assert.Contains(warm.Notes, note => note.Contains("mesma pessoa"));
    }

    [Theory]
    [InlineData(.028, 28)]
    [InlineData(.035, 24)]
    [InlineData(.05, 14)]
    [InlineData(.09, 12)]
    public void NoColourInTheMaskOfPaleSkinTurnsMoreThanTheSkinMay(double chroma, double hue)
    {
        // Pale skin with rosier cheeks: the curve hardly touches the first and turns the second whole.
        static Rgb Colour(double light, double chroma, double hue) => GradeSpaces.Encode(GradeSpaces.FromOklab(new(light, chroma * Math.Cos(hue * Math.PI / 180), chroma * Math.Sin(hue * Math.PI / 180))));
        var proposal = SkinCorrection.Propose(Measure(Scene([Colour(.78, chroma, hue), Colour(.8, chroma, hue), Colour(.76, chroma * 1.1, hue)])));
        Assert.True(proposal.HasShift);
        var layer = Compile(proposal.ToLayer("pele"));
        foreach (var times in new[] { .5, 1, 1.5, 2.2 })
        {
            var (from, to) = (Lab(Colour(.78, chroma * times, hue)), Lab(layer(Colour(.78, chroma * times, hue))));
            var turned = Math.Abs(Math.Atan2(from.A * to.B - from.B * to.A, from.A * to.A + from.B * to.B)) * 180 / Math.PI;
            Assert.True(turned <= 10.5, $"{times}: {turned}, {JsonSerializer.Serialize(proposal)}");
        }
        // A number that is shown has to do something that can be seen.
        Assert.True(proposal.HueShift == 0 || Math.Abs(proposal.After.Hue - proposal.Corrected.Hue) >= 1.5, JsonSerializer.Serialize(proposal));
    }

    [Fact]
    public void TheWhiteComesBeforeTheSkinAndColouredLightIsNotGuessed()
    {
        var bad = Scene(null, ("tint", -25));
        var proposal = SkinCorrection.Propose(Measure(bad, skin), Measure(bad));
        Assert.True(Value(proposal.White, "tint") > 5);
        Assert.False(proposal.HasShift);
        Assert.InRange(Math.Abs(proposal.After.Lightness - proposal.Before.Lightness), 0, .004);
        var blue = SkinCorrection.Propose(Measure(Scene([new(.3, .3, .8)])));
        Assert.False(blue.HasShift);
        Assert.Contains(blue.Notes, note => note.Contains("luz colorida"));
    }
}
