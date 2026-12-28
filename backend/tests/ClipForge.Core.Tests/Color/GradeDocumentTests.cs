using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests.Color;

/// <summary>The contract <c>clipforge.grade</c> and its place in the finish of a segment (docs/index.html#cor).</summary>
public sealed class GradeDocumentTests
{
    private static readonly JsonSerializerOptions Web = new(JsonSerializerDefaults.Web);
    private const string Whole = """
        {"version":1,"mathVersion":1,"layers":[{"id":"base","type":"adjust","enabled":true,"strength":0.8,
        "values":{"temperature":12,"liftBlue":-0.02},"curves":{"hueSaturation":[{"x":15,"y":1},{"x":50,"y":0.7},{"x":85,"y":1}]},
        "keys":{"exposure":[{"frame":0,"value":0,"curve":"speed(0.2,0.6)"},{"frame":60,"value":1,"curve":"linear"}]}}]}
        """;

    private static GradeDocument One(GradeLayer layer) => new(1, 1, [layer]);
    private static GradeLayer Layer(string rest) => Grading.Read($$"""{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust"{{rest}}}]}""").Layers[0];

    [Fact]
    public void ADocumentComesBackWithTheSameBytes()
    {
        var text = string.Concat(Whole.Split('\n').Select(line => line.Trim()));
        var grade = Grading.Read(text);
        Grading.Validate(grade, 61);
        Assert.Equal(text, Grading.Write(grade));
        Assert.Equal(text, JsonSerializer.Serialize(grade, Web));
    }

    [Fact]
    public void AFinishWithoutTheFieldIsWrittenAsBefore()
    {
        // The bytes a document had before the field existed.
        Assert.Equal("""{"fit":"fit","background":"blur","crop":null,"blur":0,"transition":null,"keys":null}""", JsonSerializer.Serialize(new VideoFinish(), Web));
        const string old = """{"fit":"fill","background":"black","crop":null,"blur":2,"transition":null,"keys":{"brightness":[{"frame":0,"value":0.1,"curve":"linear"}]}}""";
        var finish = JsonSerializer.Deserialize<VideoFinish>(old, Web)!;
        SequenceFinishing.Validate(finish, 30);
        Assert.Null(finish.Grade);
        Assert.Equal(old, JsonSerializer.Serialize(finish, Web));
    }

    [Fact]
    public void WhatIsWrongIsRefusedWithTheReason()
    {
        Refused("versão 2", new(2, 1, []));
        Refused("até a versão 2, e o ajuste pede a versão 9", new(1, 9, []));
        Refused("até a versão 2, e o ajuste pede a versão 0", new(1, 0, []));
        Refused("Cor, camada a: mathVersion: este programa conhece a conta de cor até a versão 2", One(new("a", "adjust", MathVersion: 3)));
        Refused("até 16 camadas", new(1, 1, [.. Enumerable.Range(0, 17).Select(i => new GradeLayer($"l{i}", "adjust"))]));
        Refused("id só dela", new(1, 1, [new("a", "adjust"), new("a", "adjust")]));
        Refused("id só dela", One(new("com espaço", "adjust")));
        Refused("tipo desconhecido (sepia-2). Use adjust", One(new("a", "sepia-2")));
        Refused("Cor, camada a: strength: use um valor entre 0 e 1", One(new("a", "adjust", Strength: 1.2)));
        Refused("strength", One(new("a", "adjust", Strength: double.NaN)));
        Refused("de 1 a 8 partes", One(Layer(""","mask":{"parts":[]}""")));
        foreach (var name in new[] { "", " Céu", "duas\\nlinhas", new string('x', 61) }) Refused("name: use de 1 a 60 letras", One(Layer($$""","name":"{{name}}" """)));
        Refused("blend: use normal, multiply, screen, overlay, soft-light, color, luminosity", One(Layer(""","blend":"dodge" """)));
        Refused("input: use previous, base", One(Layer(""","input":"original" """)));
        Refused("controle que não existe (brilho). Use exposure, temperature", One(Layer(""","values":{"brilho":1}""")));
        Refused("exposure: use um valor entre -4 e 4", One(Layer(""","values":{"exposure":9}""")));
        Refused("gain", One(new("a", "adjust", Values: new Dictionary<string, double> { ["gain"] = double.PositiveInfinity })));
        Refused("curva que não existe (hue)", One(Layer(""","curves":{"hue":[]}""")));
        Refused("master: use de 2 a 16 pontos", One(Layer(""","curves":{"master":[{"x":0,"y":0}]}""")));
        Refused("master: use de 2 a 16 pontos", One(Layer(""","curves":{"master":[null,{"x":0,"y":0}]}""")));
        Refused("master, y: use um valor entre 0 e 1", One(Layer(""","curves":{"master":[{"x":0,"y":0},{"x":1,"y":1.1}]}""")));
        Refused("da esquerda para a direita, com pelo menos 0,04", One(Layer(""","curves":{"master":[{"x":0.5,"y":0},{"x":0.5,"y":1}]}""")));
        Refused("com pelo menos 35 entre um e outro", One(Layer(""","curves":{"hueLuma":[{"x":20,"y":1},{"x":49,"y":0.7}]}""")));
        Refused("também na volta do círculo", One(Layer(""","curves":{"hueLuma":[{"x":10,"y":1},{"x":100,"y":1},{"x":345,"y":0.7}]}""")));
        Refused("360 e 0 são o mesmo lugar", One(Layer(""","curves":{"hueLuma":[{"x":360,"y":1}]}""")));
        Refused("passaria por cima do outro", One(Layer(""","curves":{"hueHue":[{"x":20,"y":40},{"x":70,"y":-20}]}""")));
        Refused("não tem opção", One(Layer(""","options":{"profile":"s-log3"}""")));
        Refused("não tem malha", One(Layer(""","grids":{"hue":[[1]]}""")));
        Refused("parado e animado", One(Layer(""","values":{"exposure":1},"keys":{"exposure":[{"frame":0,"value":0}]}""")));
        Refused("parado e animado", One(Layer(""","strength":0.5,"keys":{"strength":[{"frame":0,"value":0}]}""")));
        Refused("internos ao trecho", One(Layer(""","keys":{"exposure":[{"frame":90,"value":0}]}""")));
        Refused("leva o valor a", One(Layer(""","keys":{"strength":[{"frame":0,"value":0,"curve":"elastic(2,0.4)"},{"frame":30,"value":1}]}""")));

        static void Refused(string expected, GradeDocument grade) =>
            Assert.Contains(expected, Assert.Throws<ArgumentException>(() => Grading.Validate(grade, 90)).Message);
    }

    /// <summary>The name is of the person and draws nothing: with it the document only gains the field, and without it every byte is the one of before.</summary>
    [Fact]
    public void TheNameOfALayerIsKeptAsWrittenAndIsNotInTheSignature()
    {
        var text = string.Concat(Whole.Split('\n').Select(line => line.Trim()));
        var plain = Grading.Read(text);
        var named = plain with { Layers = [plain.Layers[0] with { Name = "Céu mais frio" }] };
        Grading.Validate(named, 61);
        Assert.Equal("Céu mais frio", Grading.Read(Grading.Write(named)).Layers[0].Name);
        Assert.Equal(Grading.Signature(plain), Grading.Signature(named));
        Assert.DoesNotContain("name", Grading.Write(plain));
        Assert.StartsWith("Cor, camada Céu mais frio: strength", Assert.Throws<ArgumentException>(() =>
            Grading.Validate(One(new("a", "adjust", Strength: 2, Name: "Céu mais frio")))).Message);
        Assert.Equal(text, Grading.Write(named with { Layers = [named.Layers[0] with { Name = null }] }));
        Assert.Equal(60, JsonSerializer.SerializeToElement(Grading.Capabilities()).GetProperty("maxLayerName").GetInt32());
    }

    [Theory]
    [InlineData("null")]
    [InlineData("[]")]
    [InlineData("""{"version":1,"layers":[]}""")]
    [InlineData("""{"version":1,"mathVersion":1,"layers":[],"note":"x"}""")]
    [InlineData("""{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust","stage":"look"}]}""")]
    [InlineData("""{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust","values":{"exposure":"1"}}]}""")]
    [InlineData("""{"version":1,"version":1,"mathVersion":1,"layers":[]}""")]
    public void AnotherShapeIsNotRead(string json) => Assert.Contains("ajuste de cor", Assert.Throws<ArgumentException>(() => Grading.Read(json)).Message);

    [Fact]
    public void AFrameOfAnAnimatedGradeIsAGradeWithoutKeys()
    {
        var grade = Grading.Read(Whole);
        Assert.True(Grading.IsAnimated(grade));
        Assert.Equal(61, Grading.KeyExtent(grade));
        FinishKey[] keys = [new(0, 0, "speed(0.2,0.6)"), new(60, 1)];
        foreach (var frame in new[] { 0, 7, 30, 59, 60, 200 })
        {
            var still = Grading.At(grade, frame).Layers[0];
            Assert.Null(still.Keys);
            Assert.Equal((SequenceFinishing.Sample(keys, frame, 0), 12, .8), (still.Values!["exposure"], still.Values["temperature"], still.Strength));
        }
        Assert.False(Grading.IsAnimated(Grading.At(grade, 3)));
        var fading = One(Layer(""","values":{"exposure":1},"keys":{"strength":[{"frame":0,"value":0},{"frame":10,"value":1}]}"""));
        Assert.Equal(.3, Grading.At(fading, 3).Layers[0].Strength, 1e-12);
        Assert.Equal(1, Grading.At(fading, 3).Layers[0].Values!["exposure"]);
        Assert.False(Grading.IsAnimated(One(Layer(""","keys":{"exposure":[{"frame":0,"value":1},{"frame":9,"value":1}]}"""))));
    }

    [Fact]
    public void TheSignatureFollowsWhatIsDrawn()
    {
        var grade = Grading.Read(Whole);
        var signature = Grading.Signature(grade);
        Assert.Matches("^[0-9a-f]{64}$", signature);
        string Of(string from, string to) { Assert.Contains(from, Whole); return Grading.Signature(Grading.Read(Whole.Replace(from, to))); }

        // The same picture.
        Assert.Equal(signature, Of("\"temperature\":12,\"liftBlue\":-0.02", "\"liftBlue\":-0.02,\"temperature\":12.0,\"gain\":1"));
        Assert.Equal(signature, Of("\"id\":\"base\",\"type\":\"adjust\"", "\"type\":\"adjust\",\"id\":\"other\""));
        Assert.Equal(signature, Grading.Signature(grade with { Layers = [.. grade.Layers, new("off", "adjust", false, 1, new Dictionary<string, double> { ["gain"] = 2 })] }));
        // Another picture.
        string[] others = [Of("\"temperature\":12", "\"temperature\":12.5"), Of("\"temperature\"", "\"tint\""), Of("0.7", "0.71"), Of("\"strength\":0.8", "\"strength\":0.9"),
            Of("speed(0.2,0.6)", "linear"), Of("\"frame\":60", "\"frame\":61"), Of("\"enabled\":true", "\"enabled\":false"), Of("\"mathVersion\":1", "\"mathVersion\":2"),
            Grading.Signature(Grading.At(grade, 10)), Grading.Signature(Grading.At(grade, 11))];
        Assert.Equal(others.Length + 1, others.Append(signature).Distinct().Count());
        // Pinned: a cache written by another run of the program has to be found again.
        Assert.Equal("7a077428e94b903472ad80ec859d15f6311ecd3a93d1bf5535dd6151bea0ed7e", signature);
    }

    /// <summary>A style saved with the old formulas enters a grade of the new ones, and the other way around, without a pixel of it changing.</summary>
    [Fact]
    public void ALayerMayBringItsOwnFormulas()
    {
        GradeLayer Turned(int? math) => new("a", "adjust", Curves: new Dictionary<string, GradePoint[]> { ["hueHue"] = [new(0, 60)] }, MathVersion: math);
        var green = new Rgb(0, 1, 0);
        Rgb Of(int document, int? layer) => Grading.Compile(new(1, document, [Turned(layer)]))(green);
        Assert.Equal(Of(1, null), Of(2, 1));
        Assert.Equal(Of(2, null), Of(1, 2));
        Assert.NotEqual(Of(1, null), Of(2, null));

        string Signed(int document, int? layer) => Grading.Signature(new(1, document, [Turned(layer)]));
        // Written as its absence means, it is the same picture.
        Assert.Equal(Signed(1, null), Signed(1, 1));
        Assert.Equal(4, new[] { Signed(1, null), Signed(1, 2), Signed(2, null), Signed(2, 1) }.Distinct().Count());

        var text = Grading.Write(new(1, 2, [Turned(1)]));
        Assert.EndsWith("""
            "mathVersion":1}]}
            """, text);
        Assert.Equal(text, Grading.Write(Grading.Read(text)));
        Assert.DoesNotContain("mathVersion", Grading.Write(new(1, 1, [Turned(null)]))[30..]);
    }

    /// <summary>What is written exactly as its absence means is the same picture, and must not be drawn and kept twice.</summary>
    [Fact]
    public void ACurveAMeshAndAnOptionAtRestAreNotInTheSignature()
    {
        var adjust = Layer(""","values":{"exposure":1}""");
        Same(adjust, adjust with { Curves = new Dictionary<string, GradePoint[]> { ["master"] = [new(0, 0), new(1, 1)], ["hueSaturation"] = [new(30, 1)], ["hueHue"] = [new(30, 0)] } });
        Dictionary<string, string> log = new() { ["profile"] = "v-log" };
        Same(new("a", "log", Options: log), new("a", "log", Options: new Dictionary<string, string>(log) { ["levels"] = "full" }));
        Same(new("a", "sepia"), new("a", "sepia", Options: new Dictionary<string, string> { ["style"] = "soft" }));
        double[][] Mesh(double value) => [.. Enumerable.Range(0, 5).Select(_ => Enumerable.Repeat(value, 12).ToArray())];
        var warped = new GradeLayer("a", "color-warper", Grids: new Dictionary<string, double[][]> { ["hue"] = Mesh(5) });
        Same(warped, warped with { Grids = new Dictionary<string, double[][]> { ["hue"] = Mesh(5), ["saturation"] = Mesh(1) } });

        // What draws something else, or has no default, still counts.
        string[] others = [.. new GradeLayer[] { new("a", "log", Options: log), new("a", "log", Options: new Dictionary<string, string>(log) { ["levels"] = "video" }), new("a", "sepia"),
            new("a", "sepia", Options: new Dictionary<string, string> { ["style"] = "classic" }), new("a", "hdr", Options: new Dictionary<string, string> { ["transfer"] = "hlg" }),
            new("a", "hdr", Options: new Dictionary<string, string> { ["transfer"] = "pq" }), warped, warped with { Grids = new Dictionary<string, double[][]> { ["hue"] = Mesh(6) } },
            adjust, adjust with { Curves = new Dictionary<string, GradePoint[]> { ["master"] = [new(0, 0), new(1, .9)] } } }.Select(Signed)];
        Assert.Equal(others.Length, others.Distinct().Count());
        Assert.DoesNotContain("default", JsonSerializer.SerializeToElement(Grading.Capabilities(), Web).GetProperty("types").GetProperty("sepia").GetProperty("options").GetRawText());

        static void Same(GradeLayer one, GradeLayer other) => Assert.Equal(Signed(one), Signed(other));
        static string Signed(GradeLayer layer)
        {
            Grading.Validate(One(layer));
            return Grading.Signature(One(layer));
        }
    }

    [Fact]
    public void TheGradeOfASegmentIsCheckedOnTheClockOfItsKeysAndExcludesTheOldThree()
    {
        var grade = Grading.Read(Whole);
        SequenceFinishing.Validate(new VideoFinish(Grade: grade), 61);
        Refused("internos ao trecho", new(Grade: grade), 60);
        // A trimmed segment keeps the keys it had, even the ones that are now after its end.
        SequenceFinishing.Validate(new VideoFinish(Grade: grade), 20, 30, new VideoFinish(Grade: grade));
        foreach (var name in SequenceFinishing.Colors)
            Refused("não os dois", new(Grade: grade, Keys: new Dictionary<string, FinishKey[]> { [name] = [new(0, SequenceFinishing.Video[name].Default)] }), 90);
        SequenceFinishing.Validate(new VideoFinish(Grade: grade, Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(0, 10)] }), 90);

        static void Refused(string expected, VideoFinish finish, long length) =>
            Assert.Contains(expected, Assert.Throws<ArgumentException>(() => SequenceFinishing.Validate(finish, length)).Message);
    }

    [Fact]
    public void SplittingTrimmingAndMovingASegmentKeepItsColourOnEachFrame()
    {
        var (id, second) = (Guid.NewGuid(), Guid.NewGuid());
        var entry = SequenceAssembler.FromCut(new(id, null, null, "Fonte", 0, 4, null, []), 0, false, false);
        var grade = Grading.Read(Whole);
        AssemblySegment[] Apply(params AssemblyOperation[] operations) => [.. SequenceAssembler.Apply(new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]), operations, false,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>()).Segments.OrderBy(segment => segment.StartFrame)];
        var graded = new SetVideoFinish(id, new(Grade: grade));

        var halves = Apply(graded, new SplitSegment(id, second, 25));
        Assert.Equal([0L, 25], halves.Select(half => half.VideoFinish!.Offset));
        Assert.All(halves, half => Assert.Equal(Grading.Write(grade), Grading.Write(half.VideoFinish!.Settings.Grade!)));
        var trimmed = Assert.Single(Apply(graded, new TrimSegment(id, 30, 50, null, "keep"), new MoveSegment(id, 90))).VideoFinish!;
        Assert.Equal(30, trimmed.Offset);
        // The same command the screen sends after a trim: the clock stays, and so does the last key.
        var again = Assert.Single(Apply(graded, new TrimSegment(id, 30, 50, null, "keep"), new SetVideoFinish(id, new(Blur: 1, Grade: grade), true))).VideoFinish!;
        Assert.Equal(30, again.Offset);
        Assert.Equal(Grading.At(grade, 30).Layers[0].Values!["exposure"], Grading.At(again.Settings.Grade!, again.Offset).Layers[0].Values!["exposure"]);
    }

    /// <summary>What a new kind of layer costs: this class, in a file of its own.</summary>
    private sealed class Swap : GradeLayerType
    {
        public override string Name => "swap";
        public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = new Dictionary<string, FinishParameter> { ["amount"] = new(0, 0, 1, "factor") };
        public override IReadOnlyDictionary<string, GradeOptionSpec> Options { get; } = new Dictionary<string, GradeOptionSpec> { ["with"] = new(["green", "blue"]), ["table"] = new() };
        public override IReadOnlyDictionary<string, GradeGridSpec> Grids { get; } = new Dictionary<string, GradeGridSpec> { ["mesh"] = new(1, 2, 0, -1, 1, "offset") };
        public override void Validate(GradeLayer layer)
        {
            if (layer.Options?.ContainsKey("with") != true) throw new ArgumentException("diga com qual canal trocar (with).");
        }

        public override GradePixel? Compile(GradeLayer layer, GradeContext context)
        {
            if (layer.Options!.TryGetValue("table", out var table)) return context.Asset?.Invoke(table) ?? throw new ArgumentException("no table");
            var amount = Number(layer, "amount");
            return amount == 0 ? null : colour => colour.Mix(new(colour.G, colour.R, colour.B), amount);
        }
    }

    private sealed class Conversion : GradeLayerType
    {
        public override string Name => "conversion";
        public override bool First => true;
        public override bool TakesStrength => false;
        public override GradePixel Compile(GradeLayer layer, GradeContext context) => colour => new(colour.R / 2, colour.G / 2, colour.B / 2);
    }

    [Fact]
    public void AnotherKindOfLayerOnlyDeclaresItself()
    {
        var types = new GradeLayerTypes([new Swap(), new Conversion(), .. GradeLayerTypes.Default]);
        Dictionary<string, string> green = new() { ["with"] = "green" };
        var swap = new GradeLayer("s", "swap", Options: green, Keys: new Dictionary<string, FinishKey[]> { ["amount"] = [new(0, 0), new(10, 1)] });
        var grade = new GradeDocument(1, 1, [new("in", "conversion"), swap]);
        Grading.Validate(grade, 30, types);
        var colour = Grading.Compile(Grading.At(grade, 5), types: types)(new(.8, .4, .2));
        Assert.True(GradeMathTests.Levels(new(.3, .3, .1), colour) < 1e-9);
        Assert.Equal(Grading.Signature(One(swap), types), Grading.Signature(One(swap with { Id = "x" }), types));
        Assert.NotEqual(Grading.Signature(One(swap), types), Grading.Signature(One(swap with { Options = new Dictionary<string, string> { ["with"] = "blue" } }), types));

        var still = swap with { Keys = null, Options = new Dictionary<string, string> { ["with"] = "green", ["table"] = "abc" } };
        Assert.Equal(new(1, 1, 1), Grading.Compile(One(still), new(Asset: name => name == "abc" ? _ => new(1, 1, 1) : null), types)(new(0, 0, 0)));

        Refused("diga com qual canal", One(new("s", "swap")));
        Refused("with: use green, blue", One(swap with { Options = new Dictionary<string, string> { ["with"] = "red" } }));
        Refused("1 linhas de 2 números", One(swap with { Grids = new Dictionary<string, double[][]> { ["mesh"] = [[1]] } }));
        Refused("precisa vir antes", new(1, 1, [swap, new("in", "conversion")]));
        Refused("não tem força", One(new("in", "conversion", Strength: .5)));
        Refused("não aceita blend nem input", One(new("in", "conversion", Blend: "multiply")));
        Refused("não aceita blend nem input", One(new("in", "conversion", Input: "base")));
        Grading.Validate(One(new("in", "conversion", Blend: "normal", Input: "previous")), 30, types);

        var announced = JsonSerializer.SerializeToElement(Grading.Capabilities(types), Web).GetProperty("types");
        Assert.Equal(1, announced.GetProperty("swap").GetProperty("values").GetProperty("amount").GetProperty("max").GetDouble());
        Assert.True(announced.GetProperty("conversion").GetProperty("first").GetBoolean());

        void Refused(string expected, GradeDocument refused) => Assert.Contains(expected, Assert.Throws<ArgumentException>(() => Grading.Validate(refused, 30, types)).Message);
    }

    [Fact]
    public void CapabilitiesAnnounceEveryControlWithItsLimits()
    {
        var all = JsonSerializer.SerializeToElement(Grading.Capabilities(), Web);
        Assert.Equal((Grading.Contract, 1, 2), (all.GetProperty("contract").GetString(), all.GetProperty("version").GetInt32(), all.GetProperty("mathVersion").GetInt32()));
        var adjust = all.GetProperty("types").GetProperty("adjust");
        Assert.Equal("""{"default":0,"min":-4,"max":4,"unit":"stops"}""", adjust.GetProperty("values").GetProperty("exposure").GetRawText());
        Assert.Equal("""{"minX":0,"maxX":360,"minY":-60,"maxY":60,"neutral":0,"ends":"around","minGap":35,"unitX":"deg","unitY":"deg","mathVersion":2}""",
            adjust.GetProperty("curves").GetProperty("hueHue").GetRawText());
    }
}
