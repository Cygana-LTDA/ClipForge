using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.Extensions.DependencyInjection;

namespace ClipForge.Api.Tests;

/// <summary>Automatic colour over a real file (docs/index.html#cor-automatico). The calculation itself is tested in Core.</summary>
public sealed partial class SequenceReviewTests
{
    // Seven colours under a warm light, slowly brighter; in the second half the same things, darker and colder.
    internal const string TwoLooks = "color=c=0x8A8272:s=96x160:r=30:d=2,drawbox=x=0:y=0:w=40:h=40:c=0xB98E70:t=fill,drawbox=x=48:y=0:w=48:h=40:c=0xE0D8BC:t=fill," +
        "drawbox=x=0:y=48:w=40:h=40:c=0x2A2620:t=fill,drawbox=x=48:y=48:w=48:h=40:c=0x5C7A4A:t=fill,drawbox=x=0:y=96:w=40:h=60:c=0x405A8C:t=fill," +
        "eq=brightness='0.02*t':eval=frame,colorchannelmixer=rr=.72:gg=.8:bb=.95:enable='gte(n,30)'";
    internal static readonly Dictionary<string, object> Grey = Box(.55, .7, .4, .25), White = Box(.55, .05, .4, .15), Face = Box(.05, .05, .3, .15), Green = Box(.55, .35, .4, .15);

    private static Dictionary<string, object> Box(double x, double y, double width, double height) => new() { ["x"] = x, ["y"] = y, ["width"] = width, ["height"] = height };
    internal static Dictionary<string, object> At(long frame, Dictionary<string, object> box) => new(box) { ["frame"] = frame };
    private static JsonNode Node(GradeDocument grade) => JsonNode.Parse(Grading.Write(grade))!;

    internal sealed record Looks(Guid Project, Guid Revision, SequenceDocument Document, Guid First, Guid Second, string Source, SequenceService Sequences, IServiceProvider Services, HttpClient Client, IAsyncDisposable App)
        : IAsyncDisposable
    {
        internal string Root => $"/api/projects/{Project}/sequence/revisions/{Revision}";
        internal Task<HttpResponseMessage> AskAsync(string route, object body) => Client.PostAsJsonAsync($"{Root}/color/{route}", body);
        internal async Task<JsonElement[]> AnswersAsync(string route, object body)
        {
            var response = await AskAsync(route, body);
            var text = await response.Content.ReadAsStringAsync();
            Assert.True(response.IsSuccessStatusCode, text);
            return [.. JsonDocument.Parse(text).RootElement.GetProperty("segments").EnumerateArray()];
        }
        public async ValueTask DisposeAsync()
        {
            Client.Dispose();
            await App.DisposeAsync();
        }
    }

    internal async Task<Looks> LooksAsync(string video = TwoLooks)
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false, video, "anullsrc=r=48000:d=2", 2);
        var (first, second) = (Guid.NewGuid(), Guid.NewGuid());
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Cor", [new(first, null)]), default);
        var saved = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), initial.Revision.Id, "Cor",
            [new TrimSegment(first, 0, 30, null, "close"), new InsertSegment(second, null, 30, "gap"), new TrimSegment(second, 30, 60, null, "close")]), false, default);
        var app = await StartContextApiAsync(factory, paths, sequences);
        return new(project, saved.Revision!.Id, saved.Document, first, second, source, sequences, app.Services, new() { BaseAddress = new(app.Urls.Single()) }, app);
    }

    private async Task<byte[]> ShownAsync(Looks looks, Guid segment, long frame, JsonElement? grade)
    {
        var path = $"{looks.Root}/segments/{segment}/color/frame?frame={frame}";
        var answer = grade is { } chosen ? await looks.Client.PostAsync(path, Json(chosen.GetRawText())) : await looks.Client.GetAsync(path);
        Assert.True(answer.IsSuccessStatusCode, await answer.Content.ReadAsStringAsync());
        var file = Path.Combine(_root, $"{Guid.NewGuid():N}.png");
        await File.WriteAllBytesAsync(file, await answer.Content.ReadAsByteArrayAsync());
        return await PixelBytesAsync(file, null, "96:160");
    }

    /// <summary>What was foreseen in a region is what FFmpeg gives there, in up to two levels.</summary>
    private static void Foreseen(JsonElement expected, byte[] picture, Dictionary<string, object> box)
    {
        var (left, top) = ((int)Math.Ceiling(96 * (double)box["x"]), (int)Math.Ceiling(160 * (double)box["y"]));
        var (right, bottom) = ((int)(96 * ((double)box["x"] + (double)box["width"])), (int)(160 * ((double)box["y"] + (double)box["height"])));
        for (var channel = 0; channel < 3; channel++)
        {
            var mean = Enumerable.Range(top, bottom - top).SelectMany(y => Enumerable.Range(left, right - left).Select(x => (double)picture[3 * (96 * y + x) + channel])).Average();
            Assert.InRange(expected[channel].GetDouble() - mean, -2, 2);
        }
    }

    private static Dictionary<string, double> Values(JsonElement layer) =>
        layer.GetProperty("layer").GetProperty("values").EnumerateObject().ToDictionary(value => value.Name, value => value.Value.GetDouble());

    [Fact]
    [Trait("Category", "Render")]
    public async Task TheProposalIsTheOneOfTheCoreOverTheFramesOfTheScreen()
    {
        await using var looks = await LooksAsync();
        var answer = Assert.Single(await looks.AnswersAsync("auto", new { segments = new[] { new { segmentId = looks.First, neutral = At(12, Grey), skin = At(20, Face) } } }));
        var frames = answer.GetProperty("frames").EnumerateArray().Select(frame => frame.GetInt64()).ToArray();
        Assert.Equal([1, 5, 8, 11, 15, 18, 21, 25, 28], frames);

        async Task<ShotFrame> Frame(long frame) => new(96, 160, await ShownAsync(looks, looks.First, frame, null));
        ShotMeasure Part(ShotFrame frame, Dictionary<string, object> box) => ShotMeasure.Of([frame.Within(new ShotRectangle((double)box["x"], (double)box["y"], (double)box["width"], (double)box["height"]))]);
        var shown = new List<ShotFrame>();
        foreach (var frame in frames) shown.Add(await Frame(frame));
        var expected = AutoColor.Propose(ShotMeasure.Of(shown), Part(await Frame(12), Grey), Part(await Frame(20), Face));
        Assert.NotEmpty(expected.Controls);
        var layer = Assert.Single(answer.GetProperty("layers").EnumerateArray());
        Assert.Equal(expected.Controls.ToDictionary(control => control.Name, control => control.Value), Values(layer));
        Assert.Equal(expected.Controls.Select(control => (control.Name, control.Reason, control.Confidence)), layer.GetProperty("controls").EnumerateArray()
            .Select(control => (control.GetProperty("name").GetString()!, control.GetProperty("reason").GetString()!, control.GetProperty("confidence").GetDouble())));
        Assert.Equal(expected.Notes, answer.GetProperty("notes").EnumerateArray().Select(note => note.GetString()!));
    }

    /// <summary>The measure is of the colours alone, the answer says so, and accepting it keeps the effects.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheHaloAndTheGrainStayOutOfTheMeasureAndTheAnswerSaysSo()
    {
        await using var looks = await LooksAsync();
        async Task<JsonElement> Ask(GradeDocument grade) =>
            Assert.Single(await looks.AnswersAsync("auto", new { segments = new[] { new { segmentId = looks.Second, grade = Node(grade), neutral = At(50, Grey) } } }));
        static string[] Notes(JsonElement answer) => [.. answer.GetProperty("notes").EnumerateArray().Select(note => note.GetString()!)];
        GradeDocument plain = new(1, 1, []);
        var (bare, film) = (await Ask(plain), await Ask(plain with { Halation = new(), Grain = new() }));
        foreach (var part in new[] { "layers", "before", "after", "regions", "confidence" }) Assert.Equal(bare.GetProperty(part).GetRawText(), film.GetProperty(part).GetRawText());
        Assert.Equal([.. Notes(bare), "O halo e o grão de filme não entraram nesta medida, que olha só as cores. Eles continuam no vídeo."], Notes(film));
        Assert.True(film.GetProperty("grade").TryGetProperty("halation", out _) && film.GetProperty("grade").TryGetProperty("grain", out _));
        Assert.Equal(Notes(bare), Notes(await Ask(plain with { Halation = new(false), Grain = new(false) })));
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task WhatIsForeseenIsWhatComesOutAlsoBetweenLayersAndWithKeys()
    {
        await using var looks = await LooksAsync();
        GradeDocument grade = new(1, 1, [Exposure(-.4, .3).Layers[0], new("estilo", "adjust", Values: new Dictionary<string, double> { ["saturation"] = .8 })]);
        var answer = Assert.Single(await looks.AnswersAsync("auto", new { segments = new[] { new { segmentId = looks.Second, grade = Node(grade), beforeLayer = "estilo", neutral = At(50, Grey) } } }));
        Assert.Equal(["base", "auto", "estilo"], answer.GetProperty("grade").GetProperty("layers").EnumerateArray().Select(layer => layer.GetProperty("id").GetString()));
        Assert.Contains(answer.GetProperty("notes").EnumerateArray(), note => note.GetString()!.Contains("antes da camada estilo"));
        var region = Assert.Single(answer.GetProperty("regions").EnumerateArray());
        Foreseen(region.GetProperty("before"), await ShownAsync(looks, looks.Second, 50, JsonDocument.Parse(Grading.Write(grade)).RootElement), Grey);
        Foreseen(region.GetProperty("after"), await ShownAsync(looks, looks.Second, 50, answer.GetProperty("grade")), Grey);

        // Accepting is a common operation: until then nothing was saved, and with it the segment gets this grade and nothing else.
        var operation = answer.GetProperty("operation");
        var body = new { contract = SequenceAssemblyContract.Name, version = 1, requestId = Guid.NewGuid(), expectedCurrentRevisionId = looks.Revision, name = "Aceito", operations = new[] { operation } };
        var accepted = await looks.Client.PostAsJsonAsync($"/api/projects/{looks.Project}/sequence/operations/apply", body);
        Assert.True(accepted.IsSuccessStatusCode, await accepted.Content.ReadAsStringAsync());
        var revision = (await accepted.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("revision").GetProperty("id").GetGuid();
        var after = (await looks.Sequences.GetRevisionAsync(looks.Project, revision, default)).Document;
        var saved = after.Assembly!.Segments.Single(entry => entry.Input.Id == looks.Second).VideoFinish!;
        Assert.Equal(3, saved.Settings.Grade!.Layers.Count);
        Assert.Null(after.Assembly.Segments.Single(entry => entry.Input.Id == looks.First).VideoFinish?.Settings.Grade);

        // Asked again over what was accepted, the layer is measured without itself and nothing doubles.
        var again = Assert.Single(await (looks with { Revision = revision }).AnswersAsync("auto", new { segments = new[] { new { segmentId = looks.Second, neutral = At(50, Grey) } } }));
        Assert.Equal(answer.GetProperty("grade").GetRawText(), again.GetProperty("grade").GetRawText());
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task AShotIsMatchedToTheOtherByWhatIsTheSameInBothAndNotByDifferentPeople()
    {
        await using var looks = await LooksAsync();
        object Pair(string name, string subject, Dictionary<string, object> box) => new { name, subject, reference = At(10, box), shot = At(40, box) };
        object Ask(params object[] regions) => new { reference = new { segmentId = looks.First }, segments = new[] { new { segmentId = looks.Second, regions } } };
        var answer = Assert.Single(await looks.AnswersAsync("match", Ask(Pair("parede", "same-thing", Grey), Pair("camisa", "same-thing", White), Pair("planta", "same-thing", Green), Pair("rosto", "different-people", Face))));
        Assert.Equal("proposed", answer.GetProperty("status").GetString());
        Assert.InRange(answer.GetProperty("difference").GetProperty("after").GetDouble(), 0, .4 * answer.GetProperty("difference").GetProperty("before").GetDouble());
        var picture = await ShownAsync(looks, looks.Second, 40, answer.GetProperty("grade"));
        foreach (var (region, box) in answer.GetProperty("regions").EnumerateArray().Zip([Grey, White, Green, Face])) Foreseen(region.GetProperty("after"), picture, box);
        var wall = answer.GetProperty("regions")[0];
        Assert.All(Enumerable.Range(0, 3), channel => Assert.InRange(wall.GetProperty("after")[channel].GetDouble() - wall.GetProperty("reference")[channel].GetDouble(), -8, 8));
        Assert.False(answer.GetProperty("regions")[3].TryGetProperty("difference", out _));

        // The skin of another person gives no number.
        var without = Assert.Single(await looks.AnswersAsync("match", Ask(Pair("parede", "same-thing", Grey), Pair("camisa", "same-thing", White), Pair("planta", "same-thing", Green))));
        Assert.Equal(without.GetProperty("grade").GetRawText(), answer.GetProperty("grade").GetRawText());

        // Everything but the reference, with the whole picture.
        var whole = Assert.Single(await looks.AnswersAsync("match", new { reference = new { segmentId = looks.First } }));
        Assert.Equal(looks.Second, whole.GetProperty("segmentId").GetGuid());
        Assert.Contains(whole.GetProperty("notes").EnumerateArray(), note => note.GetString()!.Contains("Sem regiões marcadas"));
        // Everything is still in this scene, and no colour gets near the end.
        Assert.DoesNotContain(answer.GetProperty("notes").EnumerateArray(), note => note.GetString()!.Contains("muda bastante") || note.GetString()!.Contains("estoura em"));
    }

    /// <summary>Someone enters the marked wall after the marked instant, and the red cloth has no room for the light the match gives: both are said, and the numbers are the
    /// ones of the same marks without the warnings.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task AMatchSaysWhenAMarkMovesAndWhenItCutsAColour()
    {
        await using var looks = await LooksAsync("color=c=0x9A9A9A:s=96x160:r=30:d=2,drawbox=x=0:y=0:w=48:h=40:c=0xE0E0E0:t=fill,drawbox=x=0:y=48:w=48:h=40:c=0x303030:t=fill," +
            "colorchannelmixer=rr=.6:gg=.6:bb=.6:enable='gte(n,30)',drawbox=x=60:y=100:w=30:h=50:c=0x101010:t=fill:enable='gte(n,50)',drawbox=x=0:y=130:w=40:h=30:c=0xF02020:t=fill");
        object Pair(string name, Dictionary<string, object> box) => new { name, subject = "same-thing", reference = At(10, box), shot = At(40, box) };
        object Ask(params object[] regions) => new { reference = new { segmentId = looks.First }, segments = new[] { new { segmentId = looks.Second, regions } } };
        var answer = Assert.Single(await looks.AnswersAsync("match", Ask(Pair("parede", Box(.65, .65, .3, .25)), Pair("claro", Box(.05, .05, .4, .15)), Pair("escuro", Box(.05, .35, .4, .15)))));
        Assert.Equal("proposed", answer.GetProperty("status").GetString());
        string[] notes = [.. answer.GetProperty("notes").EnumerateArray().Select(note => note.GetString()!)];
        Assert.Contains("«parede» muda bastante nesta tomada", Assert.Single(notes, note => note.Contains("muda bastante")));
        Assert.Contains("o vermelho estoura em", Assert.Single(notes, note => note.Contains("estoura em")));
    }

    internal const string Hlg = "color=c=0x9A7048:s=96x160:r=30:d=2,drawbox=x=48:y=0:w=48:h=80:c=0x808080:t=fill,scale=out_color_matrix=bt2020nc:out_range=tv,format=yuv420p10le," +
        "setparams=color_trc=arib-std-b67:color_primaries=bt2020:colorspace=bt2020nc:range=tv";

    [Fact]
    public async Task AnHdrRecordingAsksForItsConversionBeforeAnyNumber()
    {
        await using var looks = await LooksAsync(Hlg);
        var answers = await looks.AnswersAsync("auto", new { });
        Assert.Equal(2, answers.Length);
        foreach (var answer in answers)
        {
            Assert.Equal(("needs-conversion", JsonValueKind.Null, 0), (answer.GetProperty("status").GetString(), answer.GetProperty("grade").ValueKind, answer.GetProperty("layers").GetArrayLength()));
            Assert.Contains("Falta converter", answer.GetProperty("notes")[0].GetString());
        }
        // The layer that is missing comes ready, and nothing may enter before it.
        var layer = answers[0].GetProperty("conversion").GetProperty("layers")[0];
        Assert.Equal("hdr", layer.GetProperty("type").GetString());
        var early = new { segmentId = looks.First, grade = new { version = 1, mathVersion = 1, layers = new[] { layer } }, beforeLayer = layer.GetProperty("id").GetString() };
        Assert.Contains("a conversão da gravação vem antes", await (await looks.AskAsync("auto", new { segments = new[] { early } })).Content.ReadAsStringAsync());
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task AnHdrRecordingIsMeasuredAfterItsConversion()
    {
        await using var looks = await LooksAsync(Hlg);
        var layer = Assert.Single((await looks.Client.GetFromJsonAsync<SequenceColorSource>($"/api/projects/{looks.Project}/sequence/color/source"))!.Layers);
        var box = Box(.05, .1, .3, .3);
        var ready = Assert.Single(await looks.AnswersAsync("auto", new { segments = new[] { new { segmentId = looks.First, grade = Node(new(1, 1, [layer])), neutral = At(9, box) } } }));
        Assert.Equal("proposed", ready.GetProperty("status").GetString());
        Assert.Equal([layer.Id, "auto"], ready.GetProperty("grade").GetProperty("layers").EnumerateArray().Select(entry => entry.GetProperty("id").GetString()));
        Foreseen(ready.GetProperty("regions")[0].GetProperty("after"), await ShownAsync(looks, looks.First, 9, ready.GetProperty("grade")), box);
    }

    /// <summary>A window that is already in the grade changes only its part of the measure, as in the picture.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheWindowsOfTheLayersBeforeAreInTheMeasureAndThePersonIsSaidToBeOutOfIt()
    {
        await using var looks = await LooksAsync();
        GradeLayer Lift(params GradeMaskPart[] parts) => new("rosto", "adjust", Name: "Clarear o rosto", Values: new Dictionary<string, double> { ["exposure"] = .8 }, Mask: new(parts));
        var window = new GradeMaskPart("j", "rectangle", Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(0, 0), new(19, .2)] },
            Values: new Dictionary<string, double> { ["y"] = .125, ["width"] = .4, ["height"] = .25, ["feather"] = 0 });
        async Task<JsonElement> Ask(GradeDocument grade) => Assert.Single(await looks.AnswersAsync("auto", new { segments = new[] { new { segmentId = looks.First, grade = Node(grade), neutral = At(19, Grey), skin = At(19, Face) } } }));
        GradeDocument masked = new(1, 1, [Lift(window)]);
        var answer = await Ask(masked);
        Assert.Equal(["rosto", "auto"], answer.GetProperty("grade").GetProperty("layers").EnumerateArray().Select(layer => layer.GetProperty("id").GetString()));
        var (before, after) = (await ShownAsync(looks, looks.First, 19, JsonDocument.Parse(Grading.Write(masked)).RootElement), await ShownAsync(looks, looks.First, 19, answer.GetProperty("grade")));
        foreach (var (region, box) in answer.GetProperty("regions").EnumerateArray().Zip([Grey, Face]))
        {
            Foreseen(region.GetProperty("before"), before, box);
            Foreseen(region.GetProperty("after"), after, box);
        }
        Assert.DoesNotContain(answer.GetProperty("notes").EnumerateArray(), note => note.GetString()!.Contains("medida não"));

        var unsure = await Ask(new(1, 1, [Lift(new GradeMaskPart("p", "person"))]));
        Assert.Contains(unsure.GetProperty("notes").EnumerateArray(), note => note.GetString()!.Contains("não separa a pessoa do fundo. Com a máscara de pessoa (Clarear o rosto)"));
        Assert.True(unsure.GetProperty("confidence").GetDouble() <= .5);
        var soft = await Ask(new(1, 1, [Lift(new GradeMaskPart("f", "range", Values: new Dictionary<string, double> { ["lumaStart"] = .5, ["clean"] = 30 }))]));
        Assert.Contains(soft.GetProperty("notes").EnumerateArray(), note => note.GetString()!.Contains("não conta a limpeza"));
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task TheShiftOfTheSkinComesInItsMaskRightAfterTheWhite()
    {
        await using var looks = await LooksAsync();
        // Skin turned to green, compared with the same person before.
        GradeDocument sick = new(1, 1, [new("verde", "adjust", Curves: new Dictionary<string, GradePoint[]> { ["hueHue"] = [new(0, 9)] })]);
        var answer = Assert.Single(await looks.AnswersAsync("skin", new { segmentId = looks.First, grade = Node(sick), skin = At(10, Face), reference = new { segmentId = looks.First, skin = At(10, Face) } }));
        var shift = Assert.Single(answer.GetProperty("layers").EnumerateArray(), layer => layer.GetProperty("layer").GetProperty("id").GetString() == "pele");
        static string[] Texts(JsonElement list, string field) => [.. list.EnumerateArray().Select(entry => entry.GetProperty(field).GetString()!)];
        Assert.Equal(["range", "person"], Texts(shift.GetProperty("layer").GetProperty("mask").GetProperty("parts"), "type"));
        var turn = Assert.Single(shift.GetProperty("controls").EnumerateArray(), control => control.GetProperty("name").GetString() == "hueHue");
        Assert.InRange(turn.GetProperty("value").GetDouble(), -10, -1);
        // It is a turn of now in an old grade: the formulas of today for it, and the ones of before for what was there.
        Assert.Equal(new int?[] { null, 2 }, answer.GetProperty("grade").GetProperty("layers").EnumerateArray().Where(layer => layer.GetProperty("id").GetString() is "verde" or "pele")
            .Select(layer => layer.TryGetProperty("mathVersion", out var math) ? math.GetInt32() : (int?)null));
        double Hue(string side) => answer.GetProperty("skin").GetProperty(side).GetProperty("hue").GetDouble();
        Assert.InRange(Hue("before") - Hue("after"), 5, 10.5);
        Assert.NotEmpty(turn.GetProperty("reason").GetString()!);
        Assert.Contains(answer.GetProperty("notes").EnumerateArray(), note => note.GetString()!.Contains("Recorte a pessoa antes de ver a imagem"));
        Assert.Equal("proposed", answer.GetProperty("status").GetString());
        // Whatever was proposed is in the grade, in the same order, right after what was there.
        Assert.Equal(["verde", .. Texts(JsonSerializer.SerializeToElement(answer.GetProperty("layers").EnumerateArray().Select(entry => entry.GetProperty("layer"))), "id")], Texts(answer.GetProperty("grade").GetProperty("layers"), "id"));

        // With a window on the face nobody has to be cut out, so the screen already shows what was foreseen.
        var face = new { id = "rosto", type = "rectangle", values = new { x = .2, y = .125, width = .5, height = .26, feather = 0 } };
        async Task<JsonElement> Again(JsonNode grade) => Assert.Single(await looks.AnswersAsync("skin", new { segmentId = looks.First, grade, face, skin = At(10, Face), reference = new { segmentId = looks.First, skin = At(10, Face) } }));
        var inside = await Again(Node(sick));
        var made = inside.GetProperty("grade");
        Assert.Equal(["range", "rectangle"], Texts(made.GetProperty("layers").EnumerateArray().Last().GetProperty("mask").GetProperty("parts"), "type"));
        Assert.Contains(inside.GetProperty("notes").EnumerateArray(), note => note.GetString()!.Contains("Braços e mãos ficam de fora"));
        Foreseen(inside.GetProperty("regions")[0].GetProperty("after"), await ShownAsync(looks, looks.First, 10, made), Face);
        // Asked again over the answer, the old shift is not measured and nothing doubles.
        Assert.Equal(made.GetRawText(), (await Again(JsonNode.Parse(made.GetRawText())!)).GetProperty("grade").GetRawText());

        var nowhere = await looks.AskAsync("skin", new { segmentId = looks.First, person = false, skin = At(10, Face) });
        Assert.Equal(HttpStatusCode.BadRequest, nowhere.StatusCode);
        Assert.Contains("pessoa recortada ou de uma janela", await nowhere.Content.ReadAsStringAsync());
    }

    /// <summary>A segment of before the grade: it is seen as it is, and it does not get two colours at once.</summary>
    [Fact]
    public async Task TheOldControlsCountInTheReferenceAndAreNotMixedWithAProposal()
    {
        await using var looks = await LooksAsync();
        async Task<Looks> With(Guid segment) => looks with
        {
            Revision = (await looks.Sequences.AssembleAsync(looks.Project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), looks.Revision, "Antigo",
                [new SetVideoFinish(segment, new(Fit: "fill", Background: "black", Keys: new Dictionary<string, FinishKey[]> { ["brightness"] = [new(0, .2)], ["scaleX"] = [new(0, 1.2)] }))]), false, default)).Revision!.Id
        };
        double Reference(JsonElement answer) => answer.GetProperty("regions")[0].GetProperty("reference")[1].GetDouble();
        object ask = new { reference = new { segmentId = looks.First }, segments = new[] { new { segmentId = looks.Second, regions = new[] { new { name = "parede", subject = "same-thing", reference = At(10, Grey), shot = At(40, Grey) } } } } };
        var plain = Reference(Assert.Single(await looks.AnswersAsync("match", ask)));
        var old = await With(looks.First);
        Assert.InRange(Reference(Assert.Single(await old.AnswersAsync("match", ask))) - plain, 30, 70);

        var refused = Assert.Single(await old.AnswersAsync("auto", new { segments = new[] { new { segmentId = looks.First } } }));
        Assert.Equal("failed", refused.GetProperty("status").GetString());
        Assert.Contains("controles antigos", refused.GetProperty("problem").GetString());
        // With the grade that takes their place, the rest of the finish stays.
        var changed = Assert.Single(await old.AnswersAsync("auto", new { segments = new[] { new { segmentId = looks.First, grade = Node(Exposure(.1)), neutral = At(10, Grey) } } }));
        Assert.Equal(["scaleX"], changed.GetProperty("operation").GetProperty("settings").GetProperty("keys").EnumerateObject().Select(key => key.Name));
    }

    [Fact]
    public async Task AKeptFrameIsNeverUsedForAnotherRecordingAndARequestCanBeCancelled()
    {
        // The other recording is made while the first one is prepared.
        var another = Path.Combine(_root, "outra.mkv");
        var recording = _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", TwoLooks + ",eq=brightness=.1", "-f", "lavfi", "-i", "anullsrc=r=48000:d=2",
            "-c:v", "libx264", "-threads:v", "1", "-c:a", "pcm_s16le", another], default);
        await using var looks = await LooksAsync();
        async Task<(string Status, string Look)[]> Ask() => [.. (await looks.AnswersAsync("auto", new { })).Select(answer => (answer.GetProperty("status").GetString()!, answer.GetProperty("before").GetRawText()))];
        var first = await Ask();
        Assert.Equal(2, first.Length);
        Assert.Equal(first, await Ask());
        using var stop = new CancellationTokenSource();
        await stop.CancelAsync();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => looks.Services.GetRequiredService<SequenceColorMeasure>().ColorAutoAsync(looks.Document, new(), stop.Token));

        await recording;
        File.Move(another, looks.Source, overwrite: true);
        var other = await Ask();
        Assert.All(first.Zip(other), pair => Assert.NotEqual(pair.First.Look, pair.Second.Look));

        // One that cannot be read says so in its own place.
        await File.WriteAllBytesAsync(looks.Source, new byte[4096]);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await looks.AskAsync("auto", new { })).StatusCode);
    }

    [Fact]
    public async Task ARequestThatDoesNotFitTheVideoIsRefusedBeforeItIsRead()
    {
        await using var looks = await LooksAsync();
        File.Delete(looks.Source);
        async Task Refused(string route, object body, HttpStatusCode status, string message)
        {
            var answer = await looks.AskAsync(route, body);
            var text = JsonNode.Parse(await answer.Content.ReadAsStringAsync())!["error"]!.ToString();
            Assert.Equal((status, true), (answer.StatusCode, text.Contains(message)));
        }
        await Refused("auto", new { segments = new[] { new { segmentId = Guid.NewGuid() } } }, HttpStatusCode.NotFound, "Trecho não encontrado");
        await Refused("auto", new { segments = new[] { new { segmentId = looks.First, neutral = At(40, Grey) } } }, HttpStatusCode.BadRequest, "neutral");
        await Refused("match", new { reference = new { segmentId = looks.First }, segments = new[] { new { segmentId = looks.First } } }, HttpStatusCode.BadRequest, "a ele mesmo");
        await Refused("skin", new { segmentId = looks.First, skin = At(3, Face), reference = new { segmentId = looks.Second } }, HttpStatusCode.BadRequest, "reference.skin");
        await Refused("skin", new { segmentId = looks.First, skin = At(3, Face), layerId = "pele" }, HttpStatusCode.BadRequest, "precisam ser diferentes");
        await Refused("auto", new { }, HttpStatusCode.UnprocessableEntity, "não está mais no lugar");
    }
}

/// <summary>What the requests may say, without any video.</summary>
public sealed class ColorProposalRequestTests
{
    private const string Id = "7b0c5a0e-5f7e-4b0b-9d57-0d3a1b1f0001";
    private static JsonElement Body(string json) => JsonDocument.Parse(json).RootElement;
    private static GradeDocument Grade(params GradeLayer[] layers) => new(1, 1, layers);
    private static readonly GradeLayer Log = new("log", "log"), First = new("a", "adjust"), Style = new("estilo", "adjust"), Table = new("lut", "lut", Options: new Dictionary<string, string> { ["role"] = "creative" });

    [Theory]
    [InlineData("""{"segments":[{}]}""")]
    [InlineData("""{"trechos":[]}""")]
    [InlineData("""{"segments":[{"segmentId":"x"}]}""")]
    [InlineData("""{"segments":[{"segmentId":"7b0c5a0e-5f7e-4b0b-9d57-0d3a1b1f0001","neutral":{"x":0,"y":0,"width":1,"height":1}}]}""")]
    [InlineData("""{"segments":[],"segments":[]}""")]
    [InlineData("[]")]
    public void AFieldThatIsMissingExtraOrRepeatedIsRefused(string json) =>
        Assert.StartsWith("O pedido de cor tem um campo", Assert.Throws<ArgumentException>(() => ColorProposals.Read<ColorAutoRequest>(Body(json))).Message);

    [Theory]
    [InlineData(-.1, 0, .5, .5)]
    [InlineData(0, 0, 0, .5)]
    [InlineData(.6, 0, .5, .5)]
    [InlineData(0, .6, .5, .5)]
    [InlineData(double.NaN, 0, .5, .5)]
    public void ARegionOutsideThePictureIsRefused(double x, double y, double width, double height) =>
        Assert.Contains("dentro da imagem", Assert.Throws<ArgumentException>(() => ColorProposals.Check(new ColorRegion(0, x, y, width, height), "neutral")).Message);

    [Fact]
    public void ThereIsALimitOfSegmentsAndRegions()
    {
        Guid Same(Guid id) => id;
        Assert.Throws<ArgumentException>(() => ColorProposals.Check<Guid>([], Same, "segments"));
        Assert.Throws<ArgumentException>(() => ColorProposals.Check([Guid.Parse(Id), Guid.Parse(Id)], Same, "segments"));
        Assert.Throws<ArgumentException>(() => ColorProposals.Check([.. Enumerable.Range(0, SequenceAssembler.MaxSegments + 1).Select(_ => Guid.NewGuid())], Same, "segments"));
        ColorRegion region = new(0, 0, 0, 1, 1);
        ColorMatchPair Pair(string name, string subject = "same-thing") => new(name, subject, region, region);
        ColorProposals.Check([Pair("a"), Pair("b", "same-person")]);
        foreach (var wrong in new ColorMatchPair[][] { [Pair("a"), Pair("a")], [Pair("")], [Pair(new('a', 61))], [Pair("a", "gente")], [.. Enumerable.Range(0, 9).Select(i => Pair($"{i}"))] })
            Assert.Throws<ArgumentException>(() => ColorProposals.Check(wrong));
    }

    [Fact]
    public void TheProposalEntersAfterTheConversionAndBeforeTheStyleOrAtTheEnd()
    {
        Assert.Equal(new("auto", 2, false), ColorPlace.Of(Grade(Log, First, Table), "auto", null, last: false));
        Assert.Equal(new("igualar", 3, false), ColorPlace.Of(Grade(Log, First, Table), "igualar", null, last: true));
        Assert.Equal(new("auto", 1, false), ColorPlace.Of(Grade(Log, First), "auto", "a", last: false));
        Assert.Equal(new("a", 1, true), ColorPlace.Of(Grade(Log, First, Style), "a", null, last: true));
        var layer = new GradeLayer("a", "adjust", Values: new Dictionary<string, double> { ["exposure"] = .2 });
        Assert.Equal(["a", "estilo"], ColorPlace.Of(Grade(First, Style), "a", null, last: false).With(Grade(First, Style), layer).Layers.Select(entry => entry.Id));
        Assert.Throws<ArgumentException>(() => ColorPlace.Of(Grade(Log, First), "auto", "log", last: false));
        Assert.Throws<ArgumentException>(() => ColorPlace.Of(Grade(First), "auto", "nada", last: false));
        Assert.Throws<ArgumentException>(() => ColorPlace.Of(Grade(Log), "log", null, last: false));
        Assert.Throws<ArgumentException>(() => ColorPlace.Of(Grade(First, Style), "a", "estilo", last: false));
    }

    [Fact]
    public void TheOldestFramesLeaveTheMemoryFirst()
    {
        var kept = new ColorPictures(2 * 2 * 12);
        ColorPictureKey Key(long frame) => new("a.mp4", default, 1, new(0, 0, 90), 0, frame, 256, false, "", "");
        ColorPicture picture = new(2, 2, new ushort[12]);
        kept.Keep(Key(1), picture);
        kept.Keep(Key(2), picture);
        Assert.NotNull(kept.Find(Key(1)));
        kept.Keep(Key(3), picture);
        Assert.Equal((true, false, true), (kept.Find(Key(1)) is not null, kept.Find(Key(2)) is not null, kept.Find(Key(3)) is not null));
        Assert.Null(kept.Find(Key(1) with { Bytes = 2 }));
        Assert.Null(kept.Find(Key(1) with { Log = true }));
    }

    [Theory]
    [InlineData("P6 2 1 255\n......")]
    [InlineData("P6 2 1 65535\n.....")]
    [InlineData("P6 99999 1 65535\n")]
    [InlineData("")]
    public void AFrameInAnotherFormatIsRefused(string file) => Assert.Throws<InvalidDataException>(() => ColorPicture.Read(System.Text.Encoding.ASCII.GetBytes(file)));

    [Fact]
    public void SixteenBitsBecomeEightAsInFfmpeg()
    {
        var file = System.Text.Encoding.ASCII.GetBytes("P6\n2 1\n65535\n").Concat(new byte[] { 0xFF, 0, 0x80, 0, 0, 0, 0xFF, 0xFF, 0x7F, 0x80, 0x01, 0 }).ToArray();
        Assert.Equal([255, 128, 0, 255, 128, 1], ColorPicture.Read(file).Through(null, default).Rgb.ToArray());
    }
}
