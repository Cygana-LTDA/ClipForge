using System.Globalization;
using System.Text;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using static ClipForge.Core.Tests.Color.GradeInputTests;
using static ClipForge.Core.Tests.Color.GradeMathTests;

namespace ClipForge.Core.Tests.Color;

/// <summary>Imported tables, the stages they need and the notices about them (docs/index.html#cor-entrada).</summary>
public sealed class CubeLutTests
{
    private const string Two = "0 0 0\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1\n";
    private static CubeLut Read(string text) => CubeLut.Read(Encoding.UTF8.GetBytes(text));
    private static string Line(Rgb colour) => string.Create(CultureInfo.InvariantCulture, $"{colour.R:R} {colour.G:R} {colour.B:R}\n");

    /// <summary>A file of any size and domain that holds the given colours at its points.</summary>
    private static CubeLut Made(int size, GradePixel pixel, double min = 0, double max = 1)
    {
        var text = new StringBuilder(FormattableString.Invariant($"DOMAIN_MIN {min} {min} {min}\nLUT_3D_SIZE {size}\nDOMAIN_MAX {max} {max} {max}\n"));
        double At(int i) => min + (max - min) * i / (size - 1);
        for (var b = 0; b < size; b++) for (var g = 0; g < size; g++) for (var r = 0; r < size; r++) text.Append(Line(pixel(new(At(r), At(g), At(b)))));
        return Read(text.ToString());
    }

    private static readonly Rgb Asked = new(64 / 255d, 128 / 255d, 193 / 255d);

    [Theory]
    // Each of these gives a wrong colour in FFmpeg 9 with no error, except the first.
    [InlineData(0, 1)]
    [InlineData(-.5, 1.5)]
    [InlineData(0, 1.5)]
    public void AnIdentityWithAnyDomainGivesTheColourItReceived(double min, double max)
    {
        var lut = Made(17, colour => colour, min, max);
        Assert.True(Levels(Asked, lut.Sample(Asked)) < 1e-3);
        var range = Read(FormattableString.Invariant($"LUT_3D_SIZE 2\nLUT_3D_INPUT_RANGE {min} {max}\n") + Two);
        Assert.True(Levels(new((Asked.R - min) / (max - min), (Asked.G - min) / (max - min), (Asked.B - min) / (max - min)), range.Sample(Asked)) < 1e-3);
    }

    [Fact]
    public void ADomainNarrowerThanThePictureHoldsItsEndsAndEachChannelMayHaveItsOwn()
    {
        Assert.Equal(new Rgb(.25, .5, .5), Made(3, colour => colour, 0, .5).Sample(new(.25, .5, .9)));
        var own = Read("LUT_3D_SIZE 2\nDOMAIN_MIN 0 0.5 0\nDOMAIN_MAX 1 1 2\n" + Two);
        Assert.True(Levels(new(.4, .5, .3), own.Sample(new(.4, .75, .6))) < 1e-3);
    }

    [Fact]
    public void CurvesAreReadInStraightLinesPerChannel()
    {
        var lut = Read("LUT_1D_SIZE 3\n0 0 1\n0.25 0.5 0.5\n1 1 0\n");
        Assert.False(lut.Is3D);
        Assert.True(Levels(new(.125, .25, .75), lut.Sample(new(.25, .25, .25))) < 1e-3);
        Assert.True(Levels(new(1, 1, 0), lut.Sample(new(1, 2, 1))) < 1e-3);
    }

    [Fact]
    public void WindowsLinesCommentsTitleAndByteOrderMarkAreAcceptedAndTheHashIsOfTheFile()
    {
        var text = "\uFEFF# comentário\r\nTITLE \"Céu azul\"\r\n\r\nLUT_3D_SIZE 2\r\n" + Two.Replace("\n", "\r\n").TrimEnd();
        var lut = Read(text);
        Assert.Equal(("Céu azul", 2), (lut.Title, lut.Size));
        Assert.Contains("Windows", Assert.Single(lut.Notes));
        Assert.Empty(Read("LUT_3D_SIZE 2\n" + Two).Notes);
        Assert.Equal(Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(Encoding.UTF8.GetBytes(text))), lut.Sha256);
    }

    [Fact]
    public void NumbersAreReadTheSameWayInPortuguese()
    {
        var before = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = new("pt-BR");
            Assert.Equal(new Rgb(0, .125, 1), Read("LUT_1D_SIZE 2\n0.000 1.25e-1 1\n1 1 1\n").Sample(new(0, 0, 0)));
            Assert.Contains("linha 2", Assert.Throws<ArgumentException>(() => Read("LUT_1D_SIZE 2\n0,5 0 0\n1 1 1\n")).Message);
        }
        finally { CultureInfo.CurrentCulture = before; }
    }

    [Theory]
    [InlineData("LUT_1D_SIZE 2\n0 0 0\nnan 1 1\n", "linha 3", "sem valor")]
    [InlineData("LUT_1D_SIZE 2\n0 0 0\n1 -NaN 1\n", "linha 3", "")]
    [InlineData("LUT_1D_SIZE 2\n0 0 inf\n1 1 1\n", "linha 2", "")]
    [InlineData("LUT_1D_SIZE 2\n0 0 1e999\n1 1 1\n", "linha 2", "grande demais")]
    [InlineData("LUT_1D_SIZE 2\n0 0 1e38\n1 1 1\n", "linha 2", "grande demais")]
    [InlineData("LUT_1D_SIZE 2\n0 0 0\n1 1 1\n1 1 1\n", "linha 4", "a mais")]
    [InlineData("LUT_1D_SIZE 3\n0 0 0\n1 1 1\n", "linha 3", "termina cedo")]
    [InlineData("LUT_1D_SIZE 2\n0 0\n1 1 1\n", "linha 2", "três números")]
    [InlineData("LUT_1D_SIZE 2\n0 0 0 0\n1 1 1\n", "linha 2", "três números")]
    [InlineData("LUT_1D_SIZE 2\n0 0 0x1\n1 1 1\n", "linha 2", "não é um número")]
    [InlineData("LUT_1D_SIZE 2\nLUT_1D_SIZE 2\n0 0 0\n1 1 1\n", "linha 2", "duas vezes")]
    [InlineData("DOMAIN_MIN 0 0 0\nDOMAIN_MIN 0 0 0\nLUT_1D_SIZE 2\n0 0 0\n1 1 1\n", "linha 2", "duas vezes")]
    [InlineData("LUT_1D_SIZE 2\nLUT_3D_SIZE 2\n0 0 0\n1 1 1\n", "linha 2", "1D e uma 3D")]
    [InlineData("LUT_1D_SIZE 2\nGAMMA 2\n0 0 0\n1 1 1\n", "linha 2", "desconhecida (GAMMA)")]
    [InlineData("LUT_1D_SIZE 2\n0 0 0\nTITLE \"x\"\n1 1 1\n", "linha 3", "depois do começo")]
    [InlineData("0 0 0\nLUT_1D_SIZE 2\n1 1 1\n", "linha 1", "antes")]
    [InlineData("LUT_3D_SIZE 1\n0 0 0\n", "linha 1", "de 2 a 129")]
    [InlineData("LUT_3D_SIZE 256\n0 0 0\n", "linha 1", "de 2 a 129")]
    [InlineData("LUT_1D_SIZE 70000\n0 0 0\n", "linha 1", "65536")]
    [InlineData("LUT_1D_SIZE 2.5\n0 0 0\n", "linha 1", "inteiro")]
    [InlineData("LUT_1D_SIZE 2\nDOMAIN_MIN 0 0\n0 0 0\n1 1 1\n", "linha 2", "três números")]
    [InlineData("LUT_1D_SIZE 2\nDOMAIN_MIN 0 nan 0\n0 0 0\n1 1 1\n", "linha 2", "")]
    [InlineData("LUT_1D_SIZE 2\nDOMAIN_MIN 0 0 0\nLUT_1D_INPUT_RANGE 0 1\n0 0 0\n1 1 1\n", "linha 3", "duas formas")]
    [InlineData("LUT_1D_SIZE 2\nDOMAIN_MAX 1 0 1\n0 0 0\n1 1 1\n", "domínio", "menor que o máximo")]
    [InlineData("LUT_1D_SIZE 2\nLUT_3D_INPUT_RANGE 0 1\n0 0 0\n1 1 1\n", "domínio", "")]
    [InlineData("", "tamanho", "")]
    [InlineData("# nada\n", "tamanho", "")]
    [InlineData("LUT_1D_SIZE 2\n0 0 0\0\n1 1 1\n", "não é uma LUT", "")]
    public void ADefectIsRefusedWithItsLine(string text, string where, string why)
    {
        var message = Assert.Throws<ArgumentException>(() => Read(text)).Message;
        Assert.Contains(where, message);
        Assert.Contains(why, message);
    }

    [Theory]
    [InlineData("LUT_1D_SIZE 2\n0 0 0\n", "depois do começo")]
    [InlineData("LUT_1D_SIZE 2\n", "desconhecida")]
    [InlineData("LUT_1D_SIZE 2\n0 0 9", "não é um número")]
    public void AMessageNeverCarriesALineOfTheFile(string start, string why)
    {
        var message = Assert.Throws<ArgumentException>(() => Read(start + new string('x', 100_000) + "\n")).Message;
        Assert.Contains(why, message);
        Assert.InRange(message.Length, 1, 200);
    }

    [Fact]
    public void ATitleHasALimit()
    {
        CubeLut Titled(int letters) => Read($"TITLE \"{new string('é', letters)}\"\nLUT_1D_SIZE 2\n0 0 0\n1 1 1\n");
        Assert.Equal(CubeLut.MaxTitle, Titled(CubeLut.MaxTitle).Title!.Length);
        foreach (var letters in new[] { CubeLut.MaxTitle + 1, 100_000 })
            Assert.Contains("LUT, linha 1: TITLE tem mais de 1000 letras", Assert.Throws<ArgumentException>(() => Titled(letters)).Message);
    }

    [Fact]
    public void AFileTooLargeIsNotRead() =>
        Assert.Contains("MB", Assert.Throws<ArgumentException>(() => CubeLut.Read(new byte[CubeLut.MaxBytes + 1])).Message);

    /// <summary>A conversion with a hard cut, as the tables of the makers have.</summary>
    private static readonly GradePixel Hard = colour => new Rgb(Cut(1.5 * colour.R - .3 * colour.G), Cut(1.4 * colour.G - .2 * colour.B), Cut(1.5 * colour.B - .3 * colour.R));
    private static double Cut(double value) => Math.Clamp((Math.Pow(10, 2.2 * value) - 2) / 60, 0, 1);
    private static readonly GradePixel Soft = colour => new Rgb(colour.R + .05 * colour.R * (1 - colour.B), colour.G, colour.B + .04 * (1 - colour.R));

    [Theory]
    [InlineData(17, true, 17)]
    [InlineData(33, true, 33)]
    [InlineData(25, false, 25)]
    [InlineData(32, false, 32)]
    public void AConversionTableFoldsOnlyWhenItsPointsAreAlsoPointsOfTheTable(int size, bool fits, int exact)
    {
        var lut = Made(size, Hard);
        var fit = GradeStages.Fold(lut);
        Assert.Equal(fits, fit.Fits);
        if (fits) Assert.True(fit.Worst < .01, $"{fit}"); else Assert.True(fit.Worst > 3, $"{fit}");
        Assert.Equal(exact, lut.ExactSize());
        Assert.True(GradeStages.Fold(lut, size: exact).Worst < .01);
    }

    [Fact]
    public void ASoftStyleFoldsWithAnySizeAndAnOddDomainFindsItsPoints()
    {
        Assert.True(GradeStages.Fold(Made(25, Soft)).Fits);
        // From -0.5 to 1.5 in 33 points, 0 to 1 holds 17 of them.
        var odd = Made(33, colour => Hard(colour), -.5, 1.5);
        Assert.Equal(17, odd.ExactSize());
        Assert.True(GradeStages.Fold(odd, size: 17).Worst < .01);
        // The colour stops changing at 0.7, which is a point of a table of 11; no table has one at 0.7003.
        var ends = Read("LUT_3D_SIZE 2\nDOMAIN_MAX 0.7 0.7 0.7\n" + Two);
        Assert.Equal(11, ends.ExactSize());
        Assert.True(GradeStages.Fold(ends, size: 11).Worst < .01);
        Assert.Equal(CubeLut.Max3D, Read("LUT_3D_SIZE 2\nDOMAIN_MAX 0.7003 0.7003 0.7003\n" + Two).ExactSize());
    }

    private static GradeLayer Lut(CubeLut lut, string role = "creative", string more = "", string id = "lut") => Layer("lut", $"table={lut.Sha256} role={role}{more}", id: id);

    [Fact]
    public void ALutThatDoesNotFoldBecomesAStageAndTheStagesGiveTheExactColour()
    {
        var (hard, soft) = (Made(25, Hard), Made(25, Soft));
        CubeLut? Find(string sha256) => sha256 == hard.Sha256 ? hard : sha256 == soft.Sha256 ? soft : null;
        var adjust = new GradeLayer("after", "adjust", Values: new Dictionary<string, double> { ["exposure"] = .3 });
        Assert.Single(GradeStages.Of(Grade(adjust), Find));
        Assert.Equal(65, Assert.Single(GradeStages.Of(Grade(Lut(soft), adjust), Find)).Size);

        var grade = Grade(Lut(hard, "technical"), adjust);
        var stages = GradeStages.Of(grade, Find);
        Assert.Equal([25, 65], stages.Select(stage => stage.Size));
        var tables = stages.Select(stage => GradeTable.Bake(stage.Part, stage.Size, CubeLut.Context(Find))).ToArray();
        var exact = Grading.Compile(grade, CubeLut.Context(Find));
        Assert.All(Cube(7), colour => Assert.True(Levels(exact(colour).Clip(), tables[1].Sample(tables[0].Sample(colour)).Clip()) < 1.5));

        // Animated, the number of tables cannot depend on the frame.
        var moving = Grade(Lut(soft), adjust with { Values = null, Keys = new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(30, 1)] } });
        Assert.Equal(2, GradeStages.Of(moving, Find).Count);
        Assert.Contains("não está neste computador", Assert.Throws<ArgumentException>(() => GradeStages.Of(grade, _ => null)).Message);
        Assert.Contains("não está neste computador", Assert.Throws<ArgumentException>(() => Grading.Compile(grade)).Message);
    }

    /// <summary>The table that the measure made is handed over only when it is the one of the stage, point by point.</summary>
    [Fact]
    public void ALutThatFoldsBringsTheTableThatWasMeasured()
    {
        var (hard, soft) = (Made(25, Hard), Made(25, Soft));
        var adjust = new GradeLayer("after", "adjust", Values: new Dictionary<string, double> { ["exposure"] = .3 });
        var stage = Assert.Single(GradeStages.Of(Grade(Lut(soft), adjust), _ => soft));
        Assert.Equal(GradeTable.Bake(stage.Part, stage.Size, CubeLut.Context(_ => soft)).Values.ToArray(), stage.Made!.Values.ToArray());
        Assert.Null(Assert.Single(GradeStages.Of(Grade(adjust), _ => null)).Made);
        Assert.All(GradeStages.Of(Grade(Lut(hard), adjust), _ => hard), apart => Assert.Null(apart.Made));
    }

    /// <summary>A key alone, or keys that all say the same, do not move the colour: the tables are the ones of the number they hold.</summary>
    [Theory]
    [InlineData(false, 1)]
    [InlineData(true, 2)]
    public void KeysThatMoveNothingGiveTheTablesOfTheNumberTheyHold(bool sharp, int count)
    {
        var lut = Made(25, sharp ? Hard : Soft);
        var number = new GradeLayer("after", "adjust", Values: new Dictionary<string, double> { ["exposure"] = .3, ["contrast"] = 1.1 });
        var (still, context) = (Grade(Lut(lut), number), CubeLut.Context(_ => lut));
        foreach (var keys in new FinishKey[][] { [new(12, .3)], [new(0, .3), new(40, .3)] })
        {
            var keyed = Grade(Lut(lut), number with { Values = new Dictionary<string, double> { ["contrast"] = 1.1 }, Keys = new Dictionary<string, FinishKey[]> { ["exposure"] = keys } });
            var (wanted, made) = (GradeStages.Of(still, _ => lut), GradeStages.Of(keyed, _ => lut));
            Assert.Equal(count, made.Count);
            Assert.Equal(wanted.Select(stage => stage.Size), made.Select(stage => stage.Size));
            foreach (var (one, two) in wanted.Zip(made))
                Assert.Equal(GradeTable.Bake(one.Part, 9, context).Values.ToArray(), GradeTable.Bake(Grading.At(two.Part, 0), 9, context).Values.ToArray());
        }
    }

    /// <summary>How far the tables of a grade, one after the other as the render applies them, are from its colours.</summary>
    private static double Apart(GradeDocument grade, Func<string, CubeLut?> find, int count, double clock = 0)
    {
        var stages = GradeStages.Of(grade, find);
        Assert.Equal(count, stages.Count);
        return Apart(grade, find, stages, clock);
    }

    private static double Apart(GradeDocument grade, Func<string, CubeLut?> find, IReadOnlyList<GradeStage> stages, double clock = 0)
    {
        var context = CubeLut.Context(find);
        var tables = stages.Select(stage => GradeTable.Bake(Grading.At(stage.Part, clock), stage.Size, context)).ToArray();
        var exact = Grading.Compile(Grading.At(grade, clock), context);
        return Cube(5).Max(colour => Levels(exact(colour).Clip(), tables.Aggregate(colour, (now, table) => table.Sample(now).Clip()).Clip()));
    }

    [Theory]
    // The layer that brings the original back comes after the file, with and without a conversion before them, and with the file itself reading it.
    [InlineData(false, 1, "a:previous l:previous b:base")]
    [InlineData(false, 2, "l:previous b:base l:previous")]
    [InlineData(true, 2, "a:previous l:base")]
    // A technical file makes another base: read after a file of style, and with a base before it that is still read.
    [InlineData(false, 3, "a:previous t:previous l:previous b:base")]
    [InlineData(false, 3, "l:previous b:base t:previous a:previous b:base")]
    public void WhatReadsTheBaseGetsTheSamePictureWithAndWithoutTheDivision(bool converted, int count, string layers)
    {
        var hard = Made(25, Hard);
        var list = layers.Split(' ').Select((word, index) =>
        {
            var (kind, input) = (word[0], word[2..]);
            var layer = kind == 't' ? Lut(hard, "technical", id: $"n{index}") : kind == 'l' ? Lut(hard, id: $"n{index}") with { Strength = index == 2 ? .7 : 1 }
                : new GradeLayer($"n{index}", "adjust", Strength: kind == 'b' ? .4 : 1, Values: new Dictionary<string, double> { ["exposure"] = kind == 'b' ? .2 : -.3 });
            return layer with { Input = input };
        });
        var grade = Grade([.. converted ? [Layer("hdr", "transfer=hlg", id: "h")] : Array.Empty<GradeLayer>(), .. list]);
        Assert.InRange(Apart(grade, _ => hard, count), 0, 2);
    }

    [Theory]
    [InlineData("multiply", 1, 2, false)]
    [InlineData("multiply", 1, 2.5, true)]
    [InlineData("color", 1, 3, false)]
    [InlineData("color", 1, 3.5, true)]
    [InlineData("normal", .8, .01, false)]
    [InlineData("normal", .8, .51, true)]
    [InlineData("luminosity", 1, 3, false)]
    [InlineData("luminosity", 1, 3.5, true)]
    public void AFileAloneInItsStageMixesAsInsideTheList(string blend, double strength, double most, bool followed)
    {
        // The time of this test is of measuring tables, which grows with the cube of the points: a file of 13 divides as one of 25.
        var hard = Made(13, Hard);
        var adjust = new GradeLayer("a", "adjust", Values: new Dictionary<string, double> { ["contrast"] = 1.05 });
        var alone = Lut(hard) with { Blend = blend, Strength = strength };
        var grade = followed ? Grade(alone, adjust) : Grade(alone);
        // Finding the stages is most of the time of this test, so it is done once.
        var stages = GradeStages.Of(grade, _ => hard);
        Assert.Equal(followed ? 2 : 1, stages.Count);
        if (followed) Assert.Equal(blend == "normal", stages[0].Size == 13);
        Assert.InRange(Apart(grade, _ => hard, stages), 0, most);
    }

    [Fact]
    public void WhatALaterLayerBringsBackFromPastWhiteIsNotCutBetweenTheStages()
    {
        var hard = Made(25, Hard);
        GradeLayer Light(string id, double stops) => new(id, "adjust", Values: new Dictionary<string, double> { ["exposure"] = stops });
        Assert.InRange(Apart(Grade(Light("up", 1), Lut(hard) with { Strength = .7 }, Light("down", -1)), _ => hard, 1), 0, 6);
        // Without the light that goes past white, the same file has a stage of its own.
        Assert.Equal(2, GradeStages.Of(Grade(Lut(hard) with { Strength = .7 }, Light("down", -1)), _ => hard).Count);
    }

    [Theory]
    [InlineData("normal", "previous", null, false)]
    [InlineData("multiply", "previous", null, true)]
    [InlineData("normal", "base", null, true)]
    [InlineData("multiply", "previous", 0d, false)]
    public void ALayerWithNothingToChangeActsWhenItsBlendOrItsInputDraws(string blend, string input, double? strength, bool acts)
    {
        var layer = new GradeLayer("a", "adjust", Strength: strength ?? 1) { Blend = blend, Input = input };
        Assert.Equal(acts, Grading.Acts(Grade(layer)));
        Assert.False(Grading.Acts(Grade(layer with { Enabled = false })));
        // A file that nobody imported yet still counts, and nothing has to be opened to know it.
        Assert.True(Grading.Acts(Grade(Layer("lut", "table=" + new string('a', 64) + " role=creative"))));
        Assert.False(Grading.Acts((GradeDocument?)null));
    }

    [Fact]
    public void AConversionTakesMorePointsAndStandsApartOnlyWhenTheRestMoves()
    {
        var hdr = Layer("hdr", "transfer=hlg", id: "h");
        var still = new GradeLayer("a", "adjust");
        var moving = still with { Keys = new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(30, 1)] } };
        string Sizes(params GradeLayer[] layers) => string.Join(",", GradeStages.Of(Grade(layers), _ => null).Select(stage => $"{stage.Part.Layers.Count}x{stage.Size}"));
        Assert.Equal("1x65", Sizes(still));
        Assert.Equal("1x65", Sizes(moving));
        Assert.Equal("2x129", Sizes(hdr, still));
        Assert.Equal("1x129,1x65", Sizes(hdr, moving));
        Assert.Equal("2x65", Sizes(hdr with { Enabled = false }, still));
        Assert.Equal("2x129", Sizes(hdr with { Keys = moving.Keys }, moving));
    }

    [Fact]
    public void OnlyAStyleHasStrength()
    {
        var lut = Read("LUT_3D_SIZE 2\n" + Two.Replace('1', '0'));
        var context = CubeLut.Context(_ => lut);
        Assert.True(Levels(new(.3, .2, .1), Grading.Compile(Grade(Lut(lut) with { Strength = .5 }), context)(new(.6, .4, .2))) < 1e-3);
        void Refused(GradeLayer layer, string word) => Assert.Contains(word, Assert.Throws<ArgumentException>(() => Grading.Validate(new(1, 1, [layer]))).Message);
        Refused(Lut(lut, "technical") with { Strength = .5 }, "não tem força");
        Refused(Lut(lut, "technical") with { Keys = new Dictionary<string, FinishKey[]> { ["strength"] = [new(0, 1)] } }, "não tem força");
        // A conversion takes the whole picture and stands in for it.
        Refused(Lut(lut, "technical") with { Blend = "multiply" }, "LUT técnica é uma conversão e não aceita blend nem input");
        Refused(Lut(lut, "technical") with { Input = "base" }, "não aceita blend nem input");
        Refused(Lut(lut, "technical") with { Mask = new([new("j", "ellipse")]) }, "vale para a imagem inteira. Tire mask");
        Grading.Validate(Grade(Lut(lut, "technical") with { Blend = "normal", Input = "previous" }));
        Grading.Validate(Grade(Lut(lut) with { Blend = "multiply", Input = "base", Mask = new([new("j", "ellipse")]) }));
        Refused(Layer("lut", "table=abc role=creative"), "SHA-256");
        Refused(Layer("lut", "table=" + lut.Sha256), "role");
        Refused(Lut(lut, "style"), "technical, creative");
        Refused(Lut(lut, more: " expects=x"), "expects");
    }

    [Theory]
    [InlineData("arib-std-b67", "bt2020", 10, "", "", "hdr", true, "")]
    [InlineData("smpte2084", null, 10, "", "", "hdr", true, "")]
    [InlineData("smpte2084", "smpte432", 10, "", "", "hdr", false, "")]
    [InlineData("vlog", "vgamut", 10, "", "", "log", false, "v-log")]
    [InlineData("unknown", "bt2020", 10, "Apple", "iPhone 15 Pro", "log", false, "apple-log")]
    [InlineData(null, null, 10, "SONY", "ILCE-7SM3", "log", false, "s-log3-cine,s-log3")]
    [InlineData(null, null, 10, "", "DJI Mavic 3", "log", false, "d-log-m,d-log")]
    [InlineData(null, null, 12, "ARRI", "ALEXA 35", "log", false, "logc4")]
    [InlineData(null, "bt2020", 10, null, null, "log", false, "")]
    [InlineData("bt709", "bt709", 10, "Sony", "", null, false, "")]
    [InlineData(null, null, 8, "Sony", "", null, false, "")]
    [InlineData(null, null, null, null, null, null, false, "")]
    public void TheMarksOfTheFileSayHdrAndOnlySuggestLog(string? transfer, string? primaries, int? bits, string? make, string? model, string? type, bool certain, string profiles)
    {
        var hint = GradeSources.Detect(new(transfer, primaries, BitDepth: bits, Make: make, Model: model));
        Assert.Equal(type, hint?.Type);
        if (hint is null) return;
        Assert.Equal((certain, profiles), (hint.Certain, string.Join(",", hint.Profiles)));
        Assert.NotEmpty(hint.Reason);
        Assert.All(hint.Profiles, name => Assert.NotNull(GradeLogProfiles.Find(name)));
    }

    [Fact]
    public void TheFormatOfSonyPointsToSLogWhenTheFileNamesNoCamera()
    {
        // The marks of an S-Log3 file of an Alpha 7S III: full range, nothing about the colour and no maker.
        GradeSource alpha = new(Range: "pc", BitDepth: 10, Brand: "XAVC");
        Assert.Equal(["s-log3-cine", "s-log3"], GradeSources.Detect(alpha)!.Profiles);
        Assert.False(GradeSources.LogLayer("in", "s-log3-cine", alpha).Options!.ContainsKey("levels"));
        Assert.Null(GradeSources.Detect(alpha with { Brand = "mp42" }));
        Assert.Null(GradeSources.Detect(alpha with { BitDepth = 8 }));
        Assert.Null(GradeSources.Detect(alpha with { Transfer = "bt709" }));
    }

    [Fact]
    public void APeakTooHighForTheRecordingCostsLittle()
    {
        // GradeSources writes 4,000 for a PQ file that informs no peak: this is what a recording that stops at 1,000 pays for it.
        GradePixel With(double peak) => Grading.Compile(new(1, 1, [new("a", "hdr", Options: new Dictionary<string, string> { ["transfer"] = "pq" }, Values: new Dictionary<string, double> { ["peak"] = peak })]));
        var (low, high) = (With(1000), With(4000));
        double Lost(double nits) => GradeHdr.PqSignal(nits) is var signal ? 255 * (low(new(signal, signal, signal)).G - high(new(signal, signal, signal)).G) : 0;
        foreach (var nits in new[] { 1, 10, 26, 100, 203 }) Assert.InRange(Lost(nits), -.01, .01);
        Assert.InRange(Lost(400), 0, 4);
        Assert.InRange(Lost(1000), 0, 18);
    }

    [Fact]
    public void TheConversionOfAFileTakesItsPeakAndItsLevels()
    {
        double Peak(GradeSource source) => GradeSources.HdrLayer("in", source).Values?["peak"] ?? 1000;
        // A PQ file that informs nothing may bring light far above 1,000, and a peak too low cuts it.
        Assert.Equal((4000, 4000, 1600, 400), (Peak(new("smpte2084", MaxContentLight: 0)), Peak(new("smpte2084", MasteringPeak: 4000)), Peak(new("smpte2084", MaxContentLight: 1600, MasteringPeak: 4000)), Peak(new("smpte2084", MaxContentLight: 210))));
        Assert.Equal(1000, Peak(new("arib-std-b67", MasteringPeak: 4000)));
        Grading.Validate(new(1, 1, [GradeSources.HdrLayer("in", new("arib-std-b67"))]));
        Assert.Throws<ArgumentException>(() => GradeSources.HdrLayer("in", new("bt709")));
        Assert.Equal("video", GradeSources.LogLayer("in", "s-log3", new(Range: "tv")).Options!["levels"]);
        Assert.False(GradeSources.LogLayer("in", "s-log3", new(Range: "pc")).Options!.ContainsKey("levels"));
        Assert.False(GradeSources.LogLayer("in", "logc3", new(Range: "tv")).Options!.ContainsKey("levels"));
    }

    [Fact]
    public void AConversionMadeTwiceMissingOrForAnotherRecordingIsNoticed()
    {
        var lut = Read("LUT_3D_SIZE 2\n" + Two);
        var (hlg, log) = (Layer("hdr", "transfer=hlg", id: "h"), Layer("log", "profile=v-log", id: "l"));
        string Codes(GradeSource? source, params GradeLayer[] layers) => string.Join(",", GradeNotices.Conversions(Grade(layers), source).Select(notice => notice.Code));
        var fileHlg = new GradeSource("arib-std-b67");
        Assert.Equal("", Codes(null) + Codes(new("bt709"), new GradeLayer("a", "adjust")) + Codes(fileHlg, hlg, new GradeLayer("a", "adjust"), Lut(lut)));
        Assert.Equal("hdr-not-converted", Codes(fileHlg));
        Assert.Equal("wrong-input,hdr-not-converted", Codes(fileHlg, Lut(lut)));
        Assert.Equal("converted-twice", Codes(null, log, Lut(lut, "technical")));
        Assert.Equal("converted-twice", Codes(fileHlg, hlg, log));
        Assert.Equal("converted-twice", Codes(null, Lut(lut, "technical", id: "x"), Lut(lut, "technical", id: "y")));
        Assert.Equal("source-ordinary", Codes(new("bt709"), log));
        Assert.Equal("wrong-source", Codes(fileHlg, log));
        Assert.Equal("wrong-source", Codes(fileHlg, Layer("hdr", "transfer=pq")));
        Assert.Equal("conversion-late", Codes(null, new GradeLayer("a", "adjust"), Lut(lut, "technical")));
        Assert.Equal("not-ordinary", Codes(null, Lut(lut, "technical", " expects=v-log produces=hlg")));
        Assert.Equal("", Codes(new("bt709"), log with { Enabled = false }));
    }

    [Fact]
    public void TheExportSaysWhatACubeLeavesOut()
    {
        var hard = Made(25, Hard);
        var adjust = new GradeLayer("a", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(30, 1)], ["tint"] = [new(0, 1)] });
        Assert.Empty(GradeNotices.Export(Grade(new GradeLayer("a", "adjust"))));
        var notices = GradeNotices.Export(Grade(Lut(hard, "technical"), adjust, new GradeLayer("off", "adjust", Enabled: false)), _ => hard);
        Assert.Equal(["needs-source", "license", "animation", "layer-off", "precision"], notices.Select(notice => notice.Code));
        Assert.Contains("(exposure)", notices[2].Message);
        // With a comma, whatever the language of the machine.
        var before = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
            var precision = GradeNotices.Export(Grade(Lut(hard, "technical"), adjust), _ => hard)[^1];
            Assert.Equal("precision", precision.Code);
            Assert.Matches(@"até \d+,\d níveis de 255 em 99% das cores, e \d+,\d no pior caso\.$", precision.Message);
        }
        finally { CultureInfo.CurrentCulture = before; }
        Assert.Equal("needs-source", Assert.Single(GradeNotices.Export(Grade(Layer("hdr", "transfer=hlg")))).Code);
        // A small file loses the bends of a conversion too, and the message says how many points do not.
        var small = GradeNotices.Export(Grade(Layer("log", "profile=v-log")), _ => null, 17)[^1];
        Assert.Equal("precision", small.Code);
        Assert.Matches(@"^Com 17 pontos, .*até \d+,\d níveis .* Com 129, ", small.Message);
        Assert.DoesNotContain(GradeNotices.Export(Grade(Layer("log", "profile=v-log")), _ => null, 129), notice => notice.Code == "precision");
        Assert.Empty(GradeNotices.Export(Grade(new GradeLayer("a", "adjust", Values: new Dictionary<string, double> { ["exposure"] = .5 })), size: 17));
        Assert.Equal("mask", Assert.Single(GradeNotices.Export(new(1, 1, [new("a", "adjust", Mask: new([new("j", "ellipse")]))]))).Code);
    }
}
