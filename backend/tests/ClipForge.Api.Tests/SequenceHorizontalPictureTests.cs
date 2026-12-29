using System.Net.Http.Json;
using System.Text.Json;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Configuration;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    public void TheHorizontalStartsAtFourteenLufsAndTheVerticalStays()
    {
        static SequenceDocument Document(string? format) => SequenceProjection.Build(Guid.NewGuid(), "Aula", new(Guid.NewGuid(), "aula.mp4", new string('a', 64), 0,
            60_000_000, [new(0, "video", new(1, 30), 0, 1800, null)]), [new(Guid.NewGuid(), null, null, "Aula", 0, 60, null, [])], format);
        var level = Request("audio-level") with { AudioLevel = new(Guid.NewGuid(), "measure") };
        Assert.Equal(-14, level.Resolve(Document("horizontal"), null).AudioLevel!.Profile!.TargetLufs);
        Assert.Equal(-16, level.Resolve(Document(null), null).AudioLevel!.Profile!.TargetLufs);
        // The profile of the machine for the vertical does not move the horizontal, which has its own.
        var machine = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            { ["SequenceAudio:DeliveryProfile:TargetLufs"] = "-18", ["SequenceAudio:DeliveryProfile:ToleranceLufs"] = "1", ["SequenceAudio:DeliveryProfile:MaxTruePeakDbtp"] = "-1" }).Build();
        Assert.Equal((-18, -14), (SequenceAudioDeliveryProfile.Local(machine).TargetLufs, SequenceAudioDeliveryProfile.Local(machine, "horizontal").TargetLufs));
    }

    [Fact]
    public void TheCapabilitiesSayWhatChangesWithTheScreen()
    {
        var formats = JsonSerializer.SerializeToElement(SequenceAssemblyContract.Capabilities(), SequenceAssemblyContract.Json).GetProperty("formats");
        var screens = formats.GetProperty("screens");
        Assert.Equal((1080, 1920), (screens.GetProperty("vertical").GetProperty("video").GetProperty("x").GetProperty("max").GetInt32(),
            screens.GetProperty("horizontal").GetProperty("video").GetProperty("x").GetProperty("max").GetInt32()));
        Assert.Equal(-14, screens.GetProperty("horizontal").GetProperty("audioLevel").GetProperty("targetLufs").GetDecimal());
    }

    /// <summary>The screen fills its fields from here, so what it offers is what the request is held to.</summary>
    [Fact]
    public void TheCapabilitiesSayWhereTheCameraStartsAndHowFarItGoes()
    {
        static JsonElement Formats(PictureShape? recording) => JsonSerializer.SerializeToElement(SequenceAssemblyContract.Capabilities(recording: recording),
            SequenceAssemblyContract.Json).GetProperty("formats");
        var person = Formats(null).GetProperty("personFraming");
        Assert.False(person.GetProperty("size").TryGetProperty("default", out _));
        var start = person.EnumerateObject().Where(field => field.Value.ValueKind == JsonValueKind.Object && field.Value.TryGetProperty("default", out _))
            .ToDictionary(field => field.Name, field => field.Value.GetProperty("default").GetDouble());
        Assert.Equal(SequenceHorizontalPerson.Require("horizontal", true, true, new(.5)),
            new(.5, start["amount"], start["slack"], start["speed"], start["headroom"], start["lookRoom"]));
        foreach (var field in person.EnumerateObject().Where(field => field.Value.ValueKind == JsonValueKind.Object))
            foreach (var (value, taken) in new[] { ("min", true), ("max", true), ("min", false), ("max", false) })
            {
                var asked = field.Value.GetProperty(value).GetDouble() + (taken ? 0 : value == "min" ? -.01 : .01);
                var options = new PersonFramingOptions(.5);
                options = field.Name switch
                {
                    "size" => options with { Size = asked }, "amount" => options with { Amount = asked }, "slack" => options with { Slack = asked },
                    "speed" => options with { Speed = asked }, "headroom" => options with { Headroom = asked }, _ => options with { LookRoom = asked }
                };
                var refused = Record.Exception(() => SequenceHorizontalPerson.Require("horizontal", true, true, options));
                Assert.True(taken == refused is null, $"{field.Name} {value} {asked}: {refused?.Message}");
            }

        // Null, and not "it asks nothing", when the file could not be read.
        Assert.Equal(JsonValueKind.Null, Formats(null).GetProperty("original").GetProperty("recording").ValueKind);
        Assert.True(Formats(new(1080, 1920)).GetProperty("original").GetProperty("recording").GetProperty("asks").GetBoolean());
        Assert.False(Formats(new(1920, 1088)).GetProperty("original").GetProperty("recording").GetProperty("asks").GetBoolean());
    }

    /// <summary>What a request leaves out has to be known after the reading, when the record already has the values of the vertical.</summary>
    [Fact]
    public void ARequestSaysWhichFieldsOfTheFinishItLeftOut()
    {
        static IReadOnlyCollection<string>? Unsaid(string settings) => ((SetVideoFinish)SequenceAssemblyContract.Parse(JsonDocument.Parse($$"""
            {"contract":"{{SequenceAssemblyContract.Name}}","version":1,"requestId":"{{Guid.NewGuid()}}","expectedCurrentRevisionId":"{{Guid.NewGuid()}}","name":"A",
             "operations":[{"op":"finish-video","segmentId":"{{Guid.NewGuid()}}","settings":{{settings}}}]}
            """).RootElement).Operations[0]).Unsaid;
        Assert.Equal(["fit", "background"], Unsaid("{}"));
        Assert.Equal(["background", "framing.aspect"], Unsaid("""{"fit":"fill","framing":{"points":[{"frame":0,"x":0.5,"y":0.5}]}}"""));
        Assert.Null(Unsaid("""{"fit":"fill","background":"black"}"""));
        Assert.Null(Unsaid("null"));
        Assert.DoesNotContain("nsaid", JsonSerializer.Serialize<AssemblyOperation>(new SetVideoFinish(Guid.NewGuid(), new()) { Unsaid = ["fit"] }, SequenceAssemblyContract.Json));
    }

    /// <summary>The four colours and the white border say at once whether the picture was cropped, stretched or left with bars.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task APhoneVideoIsShownWholeOrFillsTheScreenAsChosen()
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false, LyingPicture);
        var phone = Path.Combine(_root, "celular.mp4");
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-display_rotation", "90", "-i", source, "-map", "0:v", "-c", "copy", phone], default);
        await using (var db = factory.CreateDbContext())
            await Microsoft.EntityFrameworkCore.EntityFrameworkQueryableExtensions.ExecuteUpdateAsync(db.Projects, change => change.SetProperty(row => row.SourcePath, phone));
        // Stored lying and shown standing: the capabilities say it as it is seen.
        Assert.Equal((180, 320), await sequences.ReadRecordingAsync(project, default) is { } seen ? (seen.Width, seen.Height) : default);
        Assert.Null(await sequences.ReadRecordingAsync(Guid.NewGuid(), default));
        var whole = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Inteiro", [new(Guid.NewGuid(), null)], "horizontal", new("fit", "black")), default);
        var at = await PictureAsync(whole.Revision.Id);
        // 180 × 320 on a height of 1080 is 608 wide: 656 to 1264.
        Assert.All([at(20, 540), at(640, 540), at(1280, 540), at(1900, 540)], side => Assert.True(side is { R: < 20, G: < 20, B: < 20 }, $"{side}"));
        Assert.All([at(662, 540), at(1257, 540), at(960, 6), at(960, 1073)], edge => Assert.True(edge is { R: > 180, G: > 180, B: > 180 }, $"{edge}"));

        var filled = await sequences.SaveAsync(project, new(Guid.NewGuid(), whole.Revision.Id, "Cheio", [new(Guid.NewGuid(), null)], null, new("fill")), default);
        at = await PictureAsync(filled.Revision.Id);
        Assert.All([at(8, 540), at(1911, 540)], edge => Assert.True(edge is { R: > 180, G: > 180, B: > 180 }, $"{edge}"));
        Assert.All([at(960, 6), at(960, 1073)], edge => Assert.False(edge is { R: > 180, G: > 180, B: > 180 } or { R: < 20, G: < 20, B: < 20 }, $"{edge}"));

        async Task<Func<int, int, (int R, int G, int B)>> PictureAsync(Guid revision)
        {
            var reviews = Service(factory, paths);
            return Pixels(await PixelBytesAsync(await SaveAsync(reviews, project, revision, await RunAsync(reviews, factory, project, revision, Request("frame", 3)), $"{revision:N}.png"), null, "1920:1080"));
        }
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task PixelsThatAreNotSquareComeOutAtTheSizeTheyAreShown()
    {
        // A square of 90 × 90 on the screen of 320 × 180, stored 240 wide.
        var (project, _, factory, paths, sequences) = await SetupAsync(false, "color=c=black:s=320x180:r=30:d=0.2,drawbox=x=115:y=45:w=90:h=90:c=white:t=fill,scale=240:180,setsar=4/3", "anullsrc=r=48000:d=0.2", .2);
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Antigo", [new(Guid.NewGuid(), null)], "horizontal"), default);
        Assert.Equal(new SequenceOriginal(320, 180, 1.333333), saved.Document.Original);
        var reviews = Service(factory, paths);
        var at = Pixels(await PixelBytesAsync(await SaveAsync(reviews, project, saved.Revision.Id, await RunAsync(reviews, factory, project, saved.Revision.Id, Request("frame", 2)), "quadrado.png"), null, "1920:1080"));
        var (across, down) = (Enumerable.Range(0, 1920).Count(x => at(x, 540).G > 128), Enumerable.Range(0, 1080).Count(y => at(960, y).G > 128));
        Assert.InRange(across, 530, 550);
        Assert.InRange(down, 530, 550);
    }

    /// <summary>A standing B-roll recorded by a phone: the catalogue says lying, and only the file says how it is shown.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task ABrollOfAnotherShapeIsAskedForAndShownWhole()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, "color=c=blue:s=320x180:r=30:d=1.2");
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Base", [new(Guid.NewGuid(), null)], "horizontal"), default);
        var (plain, phone) = (Path.Combine(_root, "plano.mp4"), Path.Combine(_root, "em-pe.mp4"));
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "color=c=red:s=320x180:r=30:d=0.5", "-c:v", "libx264", "-threads:v", "1", plain], default);
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-display_rotation", "90", "-i", plain, "-c", "copy", phone], default);
        await using var app = await StartContextApiAsync(factory, paths, sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        using var form = new MultipartFormDataContent
        {
            { new ByteArrayContent(await File.ReadAllBytesAsync(phone)), "file", "em-pe.mp4" },
            { new StringContent(JsonSerializer.Serialize(new { title = "Em pé", creator = "Teste", license = "Uso autorizado", authorization = "Material sintético criado no teste.",
                authorized = true, accessedAt = DateOnly.FromDateTime(DateTime.UtcNow) })), "metadata" }
        };
        using var response = await client.PostAsync($"/api/projects/{project}/sequence/broll-assets", form);
        Assert.True(response.IsSuccessStatusCode, await response.Content.ReadAsStringAsync());
        var asset = (await response.Content.ReadFromJsonAsync<SequenceBrollAsset>())!;
        Assert.Equal((320, 180), (asset.Media.Width, asset.Media.Height));
        var put = new PutBroll(Guid.NewGuid(), asset.Id, 5, 15, true);
        var refused = await Assert.ThrowsAsync<AssemblyOperationException>(() => sequences.AssembleAsync(project, Batch(saved.Revision.Id, "B-roll", put), true, default));
        Assert.Contains("Este B-roll tem 180 × 320", refused.Message);
        // Whoever wrote the request finds the field and the values in the body of the refusal, and not in the sentence.
        using var answer = await client.PostAsJsonAsync($"/api/projects/{project}/sequence/operations/preview", new { contract = SequenceAssemblyContract.Name, version = 1,
            requestId = Guid.NewGuid(), expectedCurrentRevisionId = saved.Revision.Id, name = "B-roll", operations = new[] { new { op = "put-broll", id = Guid.NewGuid(), assetId = asset.Id, startFrame = 5, endFrame = 15, creditsConfirmed = true } } });
        var body = await answer.Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal(("invalid_operation", "picture", "picture-fit-missing", 3), (body.GetProperty("code").GetString(), body.GetProperty("field").GetString(),
            body.GetProperty("reason").GetString(), body.GetProperty("accepts").GetArrayLength()));
        Assert.Equal("blur", body.GetProperty("accepts")[1].GetProperty("background").GetString());
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, answer.StatusCode);
        using var review = await client.PostAsJsonAsync($"/api/projects/{project}/sequence/revisions/{saved.Revision.Id}/reviews",
            new { schema = SequenceReviewRequest.Contract, version = 1, requestId = Guid.NewGuid(), mode = "reframing", startFrame = 0, endFrame = 6, followPerson = true });
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, review.StatusCode);
        body = await review.Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal(("invalid_choice", "personFraming.size", "person-framing-missing"), (body.GetProperty("code").GetString(), body.GetProperty("field").GetString(), body.GetProperty("reason").GetString()));
        var placed = await sequences.AssembleAsync(project, Batch(saved.Revision.Id, "B-roll", put with { Picture = new("fit", "black") }), false, default);
        var reviews = Service(factory, paths);
        var at = Pixels(await PixelBytesAsync(await SaveAsync(reviews, project, placed.Revision!.Id, await RunAsync(reviews, factory, project, placed.Revision.Id, Request("frame", 8)), "broll.png"), null, "1920:1080"));
        Assert.True(at(960, 540) is { R: > 200, G: < 40, B: < 40 } && at(670, 20).R > 200 && at(640, 540) is { R: < 20, G: < 20, B: < 20 } && at(1280, 540) is { R: < 20, B: < 20 });
    }

    private static Func<int, int, (int R, int G, int B)> Pixels(byte[] rgb) => (x, y) => (rgb[(y * 1920 + x) * 3], rgb[(y * 1920 + x) * 3 + 1], rgb[(y * 1920 + x) * 3 + 2]);
}
