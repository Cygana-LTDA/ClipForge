using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>What the API offers around a grade: the marks of the recording, the imported tables, the saved styles, the file for other programs.</summary>
public sealed partial class SequenceReviewTests
{
    private const string Invert = "TITLE \"Inverte\"\nLUT_3D_SIZE 2\n1 1 1\n0 1 1\n1 0 1\n0 0 1\n1 1 0\n0 1 0\n1 0 0\n0 0 0\n";

    private static MultipartFormDataContent LutUpload(byte[] bytes, string name = "inverte.cube", Action<JsonObject>? change = null, string? metadata = null)
    {
        var fields = JsonSerializer.SerializeToNode(new { title = "Inverte", creator = "Teste", license = "Feita no teste", authorization = "A pessoa informou que pode usar",
            authorized = true, accessedAt = "2026-12-26", role = "creative", expects = "bt709", produces = "bt709" })!.AsObject();
        change?.Invoke(fields);
        return new() { { new StringContent(metadata ?? fields.ToJsonString(), Encoding.UTF8, "application/json"), "metadata" }, { new ByteArrayContent(bytes), "file", name } };
    }

    private static GradeDocument Table(string sha256) => new(1, 1, [new("estilo", "lut", Options: new Dictionary<string, string> { ["table"] = sha256, ["role"] = "creative" })]);

    private async Task<(HttpClient Client, IAsyncDisposable App, Guid Project, Guid Revision, SequenceDocument Document, SequenceService Sequences, SequenceReviewService Reviews, Factory Factory)> LibraryAsync()
    {
        var (project, revision, document, factory, reviews, sequences, _) = await GradedAsync(Exposure(.5));
        var app = await StartContextApiAsync(factory, new(Path.Combine(_root, "data")), sequences);
        return (new() { BaseAddress = new(app.Urls.Single()) }, app, project, revision, document, sequences, reviews, factory);
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task AnImportedTableServesTheVideoAndASavedStyleAndLeavesTheListWithoutLeavingTheVideo()
    {
        var (client, app, project, revision, document, sequences, reviews, factory) = await LibraryAsync();
        await using var _ = app;
        using var __ = client;
        var bytes = Encoding.ASCII.GetBytes(Invert);
        var lut = (await (await client.PostAsync("/api/color/luts", LutUpload(bytes))).EnsureSuccessStatusCode().Content.ReadFromJsonAsync<ColorLut>())!;
        Assert.Equal((CubeLut.Read(bytes).Sha256, "creative", "bt709", 2, "inverte.cube", false), (lut.Sha256, lut.Role, lut.Expects, lut.Size, lut.FileName, lut.Retired));
        Assert.Equal(lut.Sha256, Assert.Single((await client.GetFromJsonAsync<ColorLut[]>("/api/color/luts"))!).Sha256);

        // In the video, in the live table and in the file for other programs.
        SetVideoFinish Finish(GradeDocument grade) => new(document.Segments[0].Id, new(Fit: "fill", Background: "black", Grade: grade));
        var saved = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), revision, "LUT", [Finish(Table(lut.Sha256))]), false, default);
        var frame = await SaveAsync(reviews, project, saved.Revision!.Id, await RunAsync(reviews, factory, project, saved.Revision.Id, Request("frame", 3)), "lut.png");
        int[] inverted = [.. Plain.Select(value => 255 - value)];
        Near(inverted, await PixelBytesAsync(frame, null));
        var color = $"/api/projects/{project}/sequence/color";
        Near(inverted, await PictureAsync(await client.PostAsync($"/api/projects/{project}/sequence/revisions/{revision}/segments/{document.Segments[0].Id}/color/frame?frame=8",
            Json(Grading.Write(Table(lut.Sha256))))));
        var tables = await client.PostAsync($"{color}/table", Json(Grading.Write(Table(lut.Sha256))));
        Assert.Equal($"{SequenceGrades.Size(Table(lut.Sha256))}", tables.Headers.GetValues(SequenceColorPreview.TableSizeHeader).Single());

        // The dropper sees the point as it leaves the imported table: orange becomes blue, and blue asks for warmth.
        var dropper = new GradeDocument(1, 1, [.. Table(lut.Sha256).Layers, new("ajuste", "adjust")]);
        var white = await client.PostAsync($"{color}/white", Json($$"""{"grade":{{Grading.Write(dropper)}},"layer":"ajuste","pixels":[[140,130,120]]}"""));
        Assert.True(white.IsSuccessStatusCode, await white.Content.ReadAsStringAsync());
        Assert.InRange((await white.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("temperature").GetDouble(), 5, 99);

        var refused = await client.PostAsync($"{color}/cube", Json(Grading.Write(Table(lut.Sha256))));
        Assert.Equal(HttpStatusCode.BadRequest, refused.StatusCode);
        Assert.Contains("licenseConfirmed", await refused.Content.ReadAsStringAsync());
        var cube = CubeLut.Read(await (await client.PostAsync($"{color}/cube?size=17&licenseConfirmed=true", Json(Grading.Write(Table(lut.Sha256))))).EnsureSuccessStatusCode().Content.ReadAsByteArrayAsync());
        Assert.Equal(17, cube.Size);
        var middle = cube.Sample(new(.25, .5, .75));
        Assert.Equal((.75, .5, .25), (Math.Round(middle.R, 3), Math.Round(middle.G, 3), Math.Round(middle.B, 3)));
        var notices = (await (await client.PostAsync($"{color}/notices", Json(Grading.Write(Table(lut.Sha256))))).EnsureSuccessStatusCode().Content.ReadFromJsonAsync<SequenceColorNotices>())!;
        Assert.NotEmpty(notices.Export);

        // A style: made, repeated, renamed, refused under a name in use, taken away.
        var id = Guid.NewGuid();
        Task<HttpResponseMessage> Put(Guid style, string body) => client.PutAsync($"/api/color/styles/{style}", Json(body));
        var body = $$"""{"name":"Meu estilo","grade":{{Grading.Write(Table(lut.Sha256))}}}""";
        var made = await (await Put(id, body)).EnsureSuccessStatusCode().Content.ReadAsStringAsync();
        Assert.Equal(made, await (await Put(id, body)).Content.ReadAsStringAsync());
        Assert.Equal(HttpStatusCode.Conflict, (await Put(Guid.NewGuid(), body.Replace("Meu", "MEU"))).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await Put(Guid.NewGuid(), body.Replace("Meu", "Outro").Replace(lut.Sha256, new string('b', 64)))).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await Put(Guid.NewGuid(), """{"name":"Sem cor"}""")).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await Put(id, """{"nome":"x"}""")).StatusCode);
        (await Put(id, """{"name":"Outro nome"}""")).EnsureSuccessStatusCode();
        var listed = Assert.Single((await client.GetFromJsonAsync<JsonElement[]>("/api/color/styles"))!);
        Assert.Equal("Outro nome", listed.GetProperty("name").GetString());
        Assert.Equal(Grading.Write(Table(lut.Sha256)), Grading.Write(SequenceColorPreview.Read(listed.GetProperty("grade"))));
        Assert.Empty(listed.GetProperty("missingTables").EnumerateArray());
        (await client.DeleteAsync($"/api/color/styles/{id}")).EnsureSuccessStatusCode();
        Assert.Empty((await client.GetFromJsonAsync<JsonElement[]>("/api/color/styles"))!);

        // Halation and grain are a look by themselves. Off, they are nothing to keep.
        var film = await (await Put(Guid.NewGuid(), """{"name":"Só filme","grade":{"version":1,"mathVersion":1,"layers":[],"halation":{},"grain":{"values":{"amount":30}}}}""")).EnsureSuccessStatusCode().Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal(30, film.GetProperty("grade").GetProperty("grain").GetProperty("values").GetProperty("amount").GetDouble());
        var nothing = await Put(Guid.NewGuid(), """{"name":"Nada","grade":{"version":1,"mathVersion":1,"layers":[],"grain":{"enabled":false}}}""");
        Assert.Equal(HttpStatusCode.BadRequest, nothing.StatusCode);
        Assert.Contains("grão ligado", await nothing.Content.ReadAsStringAsync());

        // Out of the list, and still in the video that uses it.
        (await client.DeleteAsync($"/api/color/luts/{lut.Sha256}")).EnsureSuccessStatusCode();
        Assert.Empty((await client.GetFromJsonAsync<ColorLut[]>("/api/color/luts"))!);
        Near(inverted, await PixelBytesAsync(await SaveAsync(reviews, project, saved.Revision.Id, await RunAsync(reviews, factory, project, saved.Revision.Id, Request("frame", 5)), "depois.png"), null));

        // The file is gone: the video says which one it needs, and does not come out without its colour. The segment stays editable.
        File.Delete(Assert.Single(Directory.GetFiles(Path.Combine(_root, "data", "production", "color-luts", "files"))));
        var absent = await Assert.ThrowsAsync<SequenceMediaException>(() => RunAsync(Service(factory, new(Path.Combine(_root, "data"))), factory, project, saved.Revision.Id, Request("frame", 7)));
        Assert.Contains("«Inverte» (inverte.cube) não está neste computador", absent.Message);
        await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), saved.Revision.Id, "Mais", [Finish(Table(lut.Sha256))]), true, default);
        var unknown = await Assert.ThrowsAsync<AssemblyOperationException>(() => sequences.AssembleAsync(project,
            new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), saved.Revision.Id, "Outra", [new SetSequenceGrade(Table(new string('c', 64)))]), true, default));
        Assert.Contains("Importe o arquivo antes", unknown.Message);
    }

    /// <summary>The boards of what is still not saved are drawn with the imported table, on the two sides.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task ABoardOfAProposalHasTheImportedTable()
    {
        var (client, app, _, _, document, _, reviews, _) = await LibraryAsync();
        await using var closing = app;
        using var used = client;
        var lut = (await (await client.PostAsync("/api/color/luts", LutUpload(Encoding.ASCII.GetBytes(Invert)))).EnsureSuccessStatusCode().Content.ReadFromJsonAsync<ColorLut>())!;
        var inverted = document with { Assembly = document.Assembly! with { Segments = [document.Assembly.Segments[0] with { VideoFinish = new(new(Fit: "fill", Background: "black", Grade: Table(lut.Sha256))) }] } };
        var board = Path.Combine(_root, "proposta.png");
        foreach (var (basis, proposed, side) in new[] { (inverted, document, 16), (document, inverted, 48) })
        {
            await File.WriteAllBytesAsync(board, await reviews.RenderCaptionPreviewAsync(basis, proposed, 5, default));
            var pixels = await PixelBytesAsync(board, null, "64:56");
            Assert.All(Plain.Zip(pixels.Skip(3 * (28 * 64 + side)).Take(3)), pair => Assert.InRange(pair.First + pair.Second, 252, 258));
        }
    }

    /// <summary>The panel shows the original of a video that lost its imported table: it is there that the layer is taken away or changed.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheOriginalIsShownWhenTheTableOfTheVideoIsNotHere()
    {
        var (_, _, document, factory, reviews, _, _) = await GradedAsync(Exposure(.5));
        var colors = Colors(factory, new(Path.Combine(_root, "data")), reviews);
        var segment = document.Assembly!.Segments[0];
        var absent = Table(new string('b', 64));
        var lost = document with { Assembly = document.Assembly with { Grade = absent, Segments = [segment with { VideoFinish = segment.VideoFinish! with { Settings = segment.VideoFinish.Settings with { Grade = absent } } }] } };
        Near(Plain, await FrameAsync(null));
        Near(Expected(Exposure(-1), 5), await FrameAsync(Exposure(-1)));
        // The table that is asked for is still refused by name.
        await Assert.ThrowsAsync<SequenceMediaException>(() => FrameAsync(absent));

        async Task<byte[]> FrameAsync(GradeDocument? grade)
        {
            var path = Path.Combine(_root, $"{Guid.NewGuid():N}.png");
            await File.WriteAllBytesAsync(path, await colors.ColorFrameAsync(lost, segment.Input.Id, 5, grade, null, default));
            return await PixelBytesAsync(path, null);
        }
    }

    /// <summary>An HLG recording of ten bits, asked for as an agent does: read, converted with the layer of the answer, seen and exported.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task AnHdrRecordingIsConvertedAlikeInTheImageOfTheScreenAndInTheExport()
    {
        const string hlg = "color=c=0x9A7048:s=96x160:r=30:d=1.2,scale=out_color_matrix=bt2020nc:out_range=tv,format=yuv420p10le,setparams=color_trc=arib-std-b67:color_primaries=bt2020:colorspace=bt2020nc:range=tv";
        var (project, source, factory, paths, sequences) = await SetupAsync(false, hlg, "anullsrc=r=48000:d=1.2");
        var segment = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "HDR", [new(segment, null)]), default);
        await using var app = await StartContextApiAsync(factory, paths, sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var root = $"/api/projects/{project}/sequence";
        var layer = Assert.Single((await client.GetFromJsonAsync<SequenceColorSource>($"{root}/color/source"))!.Layers);
        var grade = new GradeDocument(1, 1, [layer]);
        var frame = $"{root}/revisions/{initial.Revision.Id}/segments/{segment}/color/frame?frame=8";
        // From the ten bits of the file: one level of an image of eight becomes three after the conversion.
        var coded = System.Runtime.InteropServices.MemoryMarshal.Cast<byte, ushort>(await DecodeAsync(source, "dez.raw", ["-frames:v", "1", "-pix_fmt", "yuv420p10le", "-f", "rawvideo"]));
        var (light, blueward, redward) = ((coded[0] - 64) / 876d, (coded[96 * 160] - 512) / 896d, (coded[96 * 160 * 5 / 4] - 512) / 896d);
        var (red, blue) = (light + 1.4746 * redward, light + 1.8814 * blueward);
        var exact = Grading.Compile(grade)(new(red, (light - .2627 * red - .0593 * blue) / .678, blue));
        var expected = new[] { exact.R, exact.G, exact.B }.Select(value => (int)Math.Round(255 * Math.Clamp(value, 0, 1))).ToArray();

        var image = await client.PostAsync(frame, Json(Grading.Write(grade)));
        Near(expected, await PictureAsync(image));
        var table = await client.PostAsync($"{root}/color/table", Json(Grading.Write(grade)));
        Assert.Equal("129", table.Headers.GetValues(SequenceColorPreview.TableSizeHeader).Single());
        Assert.Equal(12 * 129 * 129 * 129, (await table.Content.ReadAsByteArrayAsync()).Length);
        // While the hand moves the conversion: the same colours at the points of the smaller table.
        var draft = await client.PostAsync($"{root}/color/table?draft=true", Json(Grading.Write(grade)));
        Assert.Equal("33", draft.Headers.GetValues(SequenceColorPreview.TableSizeHeader).Single());
        Assert.Equal(12 * 33 * 33 * 33, (await draft.Content.ReadAsByteArrayAsync()).Length);

        var saved = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), initial.Revision.Id, "HDR",
            [new SetVideoFinish(segment, new(Fit: "fill", Background: "black", Grade: grade))]), false, default);
        var reviews = Service(factory, paths);
        var export = await SaveAsync(reviews, project, saved.Revision!.Id, await RunAsync(reviews, factory, project, saved.Revision.Id, Request("export")), "hdr.mp4");
        // Read by way of sixteen bits: straight to eight, FFmpeg itself takes off up to three levels.
        Near(expected, await DecodeAsync(export, "hdr.raw", ["-vf", "select=eq(n\\,8),scale=32:56,scale=flags=bicubic,format=gbrp16le,format=rgb24", "-frames:v", "1", "-f", "rawvideo"]));
        // The video says it is ordinary: with the marks of the recording, a player would convert it again.
        Assert.Equal("tv,bt709", (await _runner.RunAsync("ffprobe", ["-v", "error", "-select_streams", "v", "-show_entries", "stream=color_range,color_space", "-of", "csv=p=0", export], default)).StandardOutput.Trim());

        var moving = Grading.Write(new(1, 1, [layer with { Keys = new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(10, 1)] } }]));
        var refused = await client.PostAsync($"{root}/color/table", Json(moving));
        Assert.Equal(HttpStatusCode.BadRequest, refused.StatusCode);
        Assert.Contains("anime um ajuste depois dela", JsonNode.Parse(await refused.Content.ReadAsStringAsync())!["error"]!.ToString());
    }

    /// <summary>Full of thin lines and strong colours, where a shortcut on the way to RGB shows: what the screen does with the picture and the table is what
    /// FFmpeg does with the recording.</summary>
    [Theory]
    [Trait("Category", "Render")]
    [InlineData(false)]
    [InlineData(true)]
    public async Task ThePictureWithoutTheGradeAndItsTableGiveTheOneWithTheGrade(bool hdr)
    {
        var (matrix, transfer, depth) = hdr ? ("bt2020nc", "arib-std-b67", "10le") : ("bt709", "bt709", "");
        var (project, _, factory, paths, sequences) = await SetupAsync(false, $"testsrc2=s=270x480:r=30:d=0.4,scale=flags=bicubic:out_color_matrix={matrix}:out_range=tv," +
            $"format=yuv420p{depth},setparams=color_trc={transfer}:color_primaries={(hdr ? "bt2020" : "bt709")}:colorspace={matrix}:range=tv", "anullsrc=r=48000:d=0.4", .4);
        var segment = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Linhas", [new(segment, null)]), default);
        var reviews = Service(factory, paths);
        var colors = Colors(factory, paths, reviews);
        GradeLayer light = new("luz", "adjust", Values: new Dictionary<string, double> { ["exposure"] = .3, ["temperature"] = .2 });
        GradeDocument grade = new(1, 1, hdr ? [new("hdr", "hdr", Options: new Dictionary<string, string> { ["transfer"] = "hlg" }), light] : [light]);
        async Task<byte[]> Frame(GradeDocument? chosen)
        {
            var path = Path.Combine(_root, $"{Guid.NewGuid():N}.png");
            await File.WriteAllBytesAsync(path, await colors.ColorFrameAsync(initial.Document, segment, 4, chosen, null, default));
            return await PixelBytesAsync(path, null, "270:480");
        }
        var (plain, graded) = (await Frame(null), await Frame(grade));
        var tables = SequenceGrades.Stages(grade, null).Select(stage => GradeTable.Bake(stage.Part, stage.Size)).ToArray();
        var screen = new byte[plain.Length];
        for (var place = 0; place < plain.Length; place += 3)
        {
            var colour = tables.Aggregate(new Rgb(plain[place] / 255d, plain[place + 1] / 255d, plain[place + 2] / 255d), (now, table) => table.Sample(new(Math.Clamp(now.R, 0, 1), Math.Clamp(now.G, 0, 1), Math.Clamp(now.B, 0, 1))));
            (screen[place], screen[place + 1], screen[place + 2]) = (Level(colour.R), Level(colour.G), Level(colour.B));
        }
        // The picture that goes to the screen has eight bits, and a conversion stretches their steps.
        Alike(screen, graded, 99, hdr ? 8 : 3);

        // A video loses the colour of a thin line. In blocks of sixteen it has to be the same colour.
        var item = initial.Document.Tracks.Single(track => track.Id == "video").Items.Single();
        var video = await SaveAsync(reviews, project, initial.Revision.Id, await RunAsync(reviews, factory, project, initial.Revision.Id, Request("color-source") with { TrackId = "video", ItemId = item.Id }), "leve.mp4");
        var decoded = await DecodeAsync(video, "leve.raw", ["-vf", "select=eq(n\\,4),scale=flags=bicubic,format=gbrp16le,format=rgb24", "-frames:v", "1", "-f", "rawvideo"]);
        Alike(Blocks(plain), Blocks(decoded), 97, 8);

        static byte[] Blocks(byte[] image) => [.. from top in Enumerable.Range(0, 30) from left in Enumerable.Range(0, 16) from channel in Enumerable.Range(0, 3)
            select Level(Enumerable.Range(0, 256).Average(at => image[3 * ((16 * top + at / 16) * 270 + 16 * left + at % 16) + channel]) / 255)];
        static byte Level(double value) => (byte)Math.Round(255 * Math.Clamp(value, 0, 1));
        static void Alike(byte[] first, byte[] second, double percent, int most)
        {
            Assert.Equal(first.Length, second.Length);
            var off = first.Zip(second, (one, other) => Math.Abs(one - other)).ToArray();
            var close = 100d * off.Count(value => value <= 2) / off.Length;
            Assert.True(close >= percent && off.Max() <= most, $"{close:F1}% até 2 níveis, o maior {off.Max()}");
        }
    }

    /// <summary>S-Log3 as an Alpha writes it, with no word about the matrix. FFmpeg would read BT.601, and only a Log grade changes that.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task ALogRecordingThatNamesNoMatrixIsReadAsBt709InTheTableInTheImageAndInTheExport()
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false, "color=c=0xA07858:s=96x160:r=30:d=0.4,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p10le," +
            "setparams=colorspace=unknown:color_primaries=unknown:color_trc=unknown:range=tv", "anullsrc=r=48000:d=0.4", .4);
        var coded = System.Runtime.InteropServices.MemoryMarshal.Cast<byte, ushort>(await DecodeAsync(source, "dez.raw", ["-frames:v", "1", "-pix_fmt", "yuv420p10le", "-f", "rawvideo"]));
        var (light, blueward, redward) = ((coded[0] - 64) / 876d, (coded[96 * 160] - 512) / 896d, (coded[96 * 160 * 5 / 4] - 512) / 896d);
        var grade = new GradeDocument(1, 1, [new("log", "log", Options: new Dictionary<string, string> { ["profile"] = "s-log3-cine" })]);
        var exact = Grading.Compile(grade)(new(light + 1.5748 * redward, light - (.2126 * 1.5748 * redward + .0722 * 1.8556 * blueward) / .7152, light + 1.8556 * blueward));
        int[] expected = [.. new[] { exact.R, exact.G, exact.B }.Select(value => (int)Math.Round(255 * Math.Clamp(value, 0, 1)))];

        var segment = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Log", [new(segment, null)]), default);
        var saved = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), initial.Revision.Id, "Log",
            [new SetVideoFinish(segment, new(Fit: "fill", Background: "black", Grade: grade))]), false, default);
        var reviews = Service(factory, paths);
        var colors = Colors(factory, paths, reviews);
        async Task<byte[]> Frame(GradeDocument? chosen)
        {
            var path = Path.Combine(_root, $"{Guid.NewGuid():N}.png");
            await File.WriteAllBytesAsync(path, await colors.ColorFrameAsync(initial.Document, segment, 4, chosen, null, default));
            return await PixelBytesAsync(path, null);
        }
        Near(expected, await Frame(grade));
        var (sizes, values) = await colors.ColorTablesAsync(project, grade, 0, default);
        var table = System.Runtime.InteropServices.MemoryMarshal.Cast<byte, float>(values).ToArray();
        var plain = (await Frame(null)).Skip(3 * (28 * 32 + 16)).Take(3).Select(value => (int)Math.Round(value / 255d * (sizes[0] - 1))).ToArray();
        // The nearest point of the table is near enough: two levels of the picture apart.
        var point = 3 * (plain[0] + sizes[0] * (plain[1] + sizes[0] * plain[2]));
        Assert.All(expected.Zip(table[point..(point + 3)]), pair => Assert.InRange(pair.Second * 255 - pair.First, -5, 5));

        var job = await RunAsync(reviews, factory, project, saved.Revision!.Id, Request("export"));
        Assert.EndsWith(SequenceGrades.LogRecipe, job.Result!.Inputs.Recipe);
        Near(expected, await DecodeAsync(await SaveAsync(reviews, project, saved.Revision.Id, job, "log.mp4"), "log.raw",
            ["-vf", "select=eq(n\\,4),scale=32:56,scale=flags=bicubic,format=gbrp16le,format=rgb24", "-frames:v", "1", "-f", "rawvideo"]));

        // Any other grade of the same file is read as it always was.
        var ordinary = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), saved.Revision.Id, "Comum",
            [new SetVideoFinish(segment, new(Fit: "fill", Background: "black", Grade: Exposure(.2)))]), false, default);
        Assert.EndsWith(SequenceGrades.Recipe, (await RunAsync(reviews, factory, project, ordinary.Revision!.Id, Request("frame", 2))).Result!.Inputs.Recipe);
    }

    [Fact]
    public async Task ABadTableIsRefusedWithAMessageAndLeavesNothingBehind()
    {
        var (_, _, factory, paths, sequences) = await SetupAsync(false, Flat, "anullsrc=r=48000:d=1.2");
        await using var app = await StartContextApiAsync(factory, paths, sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var good = Encoding.ASCII.GetBytes(Invert);
        foreach (var (upload, status, message) in new (MultipartFormDataContent, HttpStatusCode, string)[]
        {
            (LutUpload([.. good, .. new byte[CubeLut.MaxBytes]]), HttpStatusCode.RequestEntityTooLarge, "lut_too_large"),
            (LutUpload([0x4d, 0x5a, 0, 1, 2, 3, 0xff, 0xfe]), HttpStatusCode.BadRequest, ""),
            (LutUpload(Encoding.ASCII.GetBytes(Invert.Replace("1 0 0\n0 0 0", "NaN 0 0\n0 0 0"))), HttpStatusCode.BadRequest, ""),
            (LutUpload(Encoding.ASCII.GetBytes("LUT_3D_SIZE 100000\n0 0 0\n")), HttpStatusCode.BadRequest, ""),
            (LutUpload(good, "..\\..\\fora.cube"), HttpStatusCode.BadRequest, "nome simples"),
            (LutUpload(good, "a/b.cube"), HttpStatusCode.BadRequest, "nome simples"),
            (LutUpload(good, "tabela.exe"), HttpStatusCode.BadRequest, ".cube"),
            (LutUpload(good, change: fields => fields.Remove("role")), HttpStatusCode.BadRequest, "técnica"),
            (LutUpload(good, change: fields => fields["role"] = "outro"), HttpStatusCode.BadRequest, "role"),
            (LutUpload(good, change: fields => fields.Remove("expects")), HttpStatusCode.BadRequest, "expects"),
            (LutUpload(good, change: fields => fields["produces"] = "qualquer"), HttpStatusCode.BadRequest, "produces"),
            (LutUpload(good, change: fields => fields["authorized"] = false), HttpStatusCode.BadRequest, ""),
            (LutUpload(good, change: fields => fields["path"] = "C:/fora"), HttpStatusCode.BadRequest, ""),
            (LutUpload(good, metadata: """{"role":"creative","role":"technical"}"""), HttpStatusCode.BadRequest, "repetido"),
        })
        {
            var answer = await client.PostAsync("/api/color/luts", upload);
            var text = await answer.Content.ReadAsStringAsync();
            Assert.True(status == answer.StatusCode, $"{answer.StatusCode}: {text}");
            Assert.Contains(message, JsonNode.Parse(text)!.ToJsonString(new(JsonSerializerDefaults.Web) { Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }));
        }
        Assert.False(Directory.Exists(Path.Combine(paths.Root, "production", "color-luts")));
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync($"/api/color/luts/{new string('a', 64)}")).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync("/api/color/luts/fora")).StatusCode);
    }

    [Fact]
    public void TheMarksOfARecordingAreReadAsTheFileGivesThem()
    {
        var phone = ColorFrames.ReadColor("""
            {"frames":[{"side_data_list":[{"side_data_type":"Content light level metadata","max_content":1200,"max_average":300},{"side_data_type":"Mastering display metadata","max_luminance":"10000000/10000"}]}],
             "streams":[{"pix_fmt":"yuv420p10le","color_range":"tv","color_space":"bt2020nc","color_transfer":"smpte2084","color_primaries":"bt2020","tags":{"handler_name":"x"}}],
             "format":{"tags":{"com.apple.quicktime.make":"Apple","com.apple.quicktime.model":"iPhone"}}}
            """);
        Assert.Equal(new GradeSource("smpte2084", "bt2020", "bt2020nc", "tv", 10, "Apple", "iPhone", 1200, 1000), phone);
        Assert.Equal("hdr", GradeSources.Detect(phone)!.Type);
        // An Alpha names itself only by the format of its file.
        var alpha = ColorFrames.ReadColor("""{"streams":[{"pix_fmt":"yuv422p10le","color_range":"pc","color_space":"unknown"}],"format":{"tags":{"major_brand":"XAVC"}}}""");
        Assert.Equal("XAVC", alpha.Brand);
        Assert.Contains("s-log3-cine", GradeSources.Detect(alpha)!.Profiles);
        // Nothing said, or said wrongly, is not known: it is not ordinary colour either.
        Assert.Equal(new GradeSource(null, null, null, null, 8, null, null, null, null), ColorFrames.ReadColor(
            """{"streams":[{"pix_fmt":"yuv420p","color_space":"unknown","side_data_list":[{"max_content":"1/0"},{"max_luminance":"muita"}]}]}"""));
        Assert.Null(ColorFrames.ReadColor("{}").BitDepth);
    }

    [Fact]
    public async Task ARecordingIsReadWhenSomebodyAsksAndAnswersWithTheLayersReady()
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false, Flat, "anullsrc=r=48000:d=1.2");
        await using var app = await StartContextApiAsync(factory, paths, sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        async Task<SequenceColorSource> AskAsync(params string[] output)
        {
            if (output.Length > 0)
                await _runner.RunAsync("ffmpeg", ["-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=64x64:d=0.04", "-frames:v", "1", "-pix_fmt", "yuv420p10le", .. output, source], default);
            return (await client.GetFromJsonAsync<SequenceColorSource>($"/api/projects/{project}/sequence/color/source"))!;
        }
        // One segment does not have to exist yet, and the answer follows the file.
        var plain = await AskAsync();
        Assert.Equal((8, null, 0), (plain.Source.BitDepth, plain.Hint, plain.Layers.Count));
        var hdr = await AskAsync("-vf", "setparams=color_trc=arib-std-b67:color_primaries=bt2020:colorspace=bt2020nc:range=tv", "-c:v", "libx264");
        Assert.Equal(("hdr", true, "hlg"), (hdr.Hint!.Type, hdr.Hint.Certain, Assert.Single(hdr.Layers).Options!["transfer"]));
        var log = await AskAsync("-metadata", "make=Sony", "-c:v", "libx264");
        Assert.Equal(("log", false), (log.Hint!.Type, log.Hint.Certain));
        Assert.Contains("Sony", log.Hint.Reason);
        Assert.Equal(new[] { "s-log3-cine", "s-log3" }, log.Layers.Select(layer => layer.Options!["profile"]));
        // The person may know the camera when the file does not tell: every profile with a formula is ready, with the levels this file asks for.
        Assert.Equal(GradeLogProfiles.All.Where(profile => profile.Decode is not null).Select(profile => profile.Name), plain.LogLayers.Select(layer => layer.Options!["profile"]));
        Assert.Equal(log.Layers.Select(layer => layer.Options), log.LogLayers.Where(layer => layer.Options!["profile"].StartsWith("s-log3")).Select(layer => layer.Options).Reverse());
        foreach (var layer in hdr.Layers.Concat(log.Layers).Concat(hdr.LogLayers)) Grading.Validate(new(1, 1, [layer]));
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync($"/api/projects/{Guid.NewGuid()}/sequence/color/source")).StatusCode);
        File.Delete(source);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await client.GetAsync($"/api/projects/{project}/sequence/color/source")).StatusCode);
    }
}
