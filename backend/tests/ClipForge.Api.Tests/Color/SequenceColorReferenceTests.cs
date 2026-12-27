using System.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.AspNetCore.Builder;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace ClipForge.Api.Tests;

/// <summary>Two cameras are two projects: the reference comes from another one, which is only read (docs/index.html#cor-outro-projeto).</summary>
public sealed partial class SequenceReviewTests
{
    // The seven things of TwoLooks, by a camera that sees them darker and colder.
    private const string OtherCamera = "color=c=0x8A8272:s=96x160:r=30:d=2,drawbox=x=0:y=0:w=40:h=40:c=0xB98E70:t=fill,drawbox=x=48:y=0:w=48:h=40:c=0xE0D8BC:t=fill," +
        "drawbox=x=0:y=48:w=40:h=40:c=0x2A2620:t=fill,drawbox=x=48:y=48:w=48:h=40:c=0x5C7A4A:t=fill,drawbox=x=0:y=96:w=40:h=60:c=0x405A8C:t=fill,colorchannelmixer=rr=.72:gg=.8:bb=.95";

    /// <summary>The project of another recording, with one segment and the colours it was given there.</summary>
    private async Task<Looks> BesideAsync(Looks looks, string video, GradeDocument? grade = null, GradeDocument? whole = null, Guid? segment = null)
    {
        var (project, first) = (Guid.NewGuid(), segment ?? Guid.NewGuid());
        var source = Path.Combine(_root, $"{project:N}.mkv");
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", video, "-f", "lavfi", "-i", "anullsrc=r=48000:d=2", "-c:v", "libx264", "-threads:v", "1", "-c:a", "pcm_s16le", source], default);
        await using var db = await ((WebApplication)looks.App).Services.GetRequiredService<IDbContextFactory<AppDbContext>>().CreateDbContextAsync();
        db.Projects.Add(new() { Id = project, Name = "Outra câmera", OriginalFileName = "outra.mkv", SourcePath = source, DurationSeconds = 2 });
        await db.SaveChangesAsync();
        var saved = await looks.Sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Outra", [new(first, null)]), default);
        var operations = new List<AssemblyOperation>();
        if (grade is not null) operations.Add(new SetVideoFinish(first, new(Fit: "fill", Background: "black", Grade: grade)));
        if (whole is not null) operations.Add(new SetSequenceGrade(whole));
        if (operations.Count > 0)
            saved = await looks.Sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), saved.Revision.Id, "Outra", [.. operations]), false, default) is { Revision: { } made } done
                ? new(made, done.Document) : throw new InvalidOperationException();
        return looks with { Project = project, Revision = saved.Revision.Id, Document = saved.Document, First = first, Second = first, Source = source };
    }

    private static object Of(Looks other, GradeDocument? grade = null, Dictionary<string, object>? skin = null) => new Dictionary<string, object?>
        { ["projectId"] = other.Project, ["revisionId"] = other.Revision, ["segmentId"] = other.First, ["grade"] = grade is null ? null : Node(grade), ["skin"] = skin };
    private static object Same(string name, Dictionary<string, object> box, long reference = 40, long shot = 10) => new { name, subject = "same-thing", reference = At(reference, box), shot = At(shot, box) };
    private static JsonElement Element(GradeDocument? segment, GradeDocument? sequence) => JsonSerializer.SerializeToElement(new { segment = segment is null ? null : Node(segment), sequence = sequence is null ? null : Node(sequence) });
    private static string[] NotesOf(JsonElement answer) => [.. answer.GetProperty("notes").EnumerateArray().Select(note => note.GetString()!)];

    [Fact]
    [Trait("Category", "Render")]
    public async Task TwoCamerasInTwoProjectsBecomeOneAndTheOtherProjectIsOnlyRead()
    {
        await using var looks = await LooksAsync(OtherCamera);
        // The same id in both projects is still two shots.
        var other = await BesideAsync(looks, TwoLooks.Replace(",colorchannelmixer=rr=.72:gg=.8:bb=.95:enable='gte(n,30)'", ""), Exposure(.2, .5), Exposure(-.2, .3), looks.First);
        var before = JsonSerializer.Serialize(await looks.Sequences.GetStateAsync(other.Project, default));
        var answer = Assert.Single(await looks.AnswersAsync("match", new { reference = Of(other), segments = new[] { new { segmentId = looks.First, regions = new[] { Same("parede", Grey), Same("camisa", White), Same("planta", Green) } } } }));
        Assert.Equal("proposed", answer.GetProperty("status").GetString());
        Assert.InRange(answer.GetProperty("difference").GetProperty("after").GetDouble(), 0, .4 * answer.GetProperty("difference").GetProperty("before").GetDouble());

        // The reference is what its own video shows there: with the colour of the segment and of the whole sequence, both on their clocks.
        var (saved, whole) = (other.Document.Assembly!.Segments[0].VideoFinish!.Settings.Grade, other.Document.Assembly.Grade);
        var (theirs, mine) = (await ShownAsync(other, other.First, 40, Element(saved, whole)), await ShownAsync(looks, looks.First, 10, answer.GetProperty("grade")));
        foreach (var (region, box) in answer.GetProperty("regions").EnumerateArray().Zip([Grey, White, Green]))
        {
            Foreseen(region.GetProperty("reference"), theirs, box);
            Foreseen(region.GetProperty("after"), mine, box);
        }
        Assert.Contains(NotesOf(answer), note => note.Contains("cor da sequência inteira do projeto dele"));
        Assert.Equal(before, JsonSerializer.Serialize(await looks.Sequences.GetStateAsync(other.Project, default)));

        // Without a list, every segment of this sequence, also the one with the id of the reference.
        Assert.Equal([looks.First, looks.Second], (await looks.AnswersAsync("match", new { reference = Of(other) })).Select(entry => entry.GetProperty("segmentId").GetGuid()));
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task AReferenceInHdrIsReadByTheMarksOfItsOwnFileAndWithItsOwnConversion()
    {
        await using var looks = await LooksAsync();
        var bare = await BesideAsync(looks, Hlg);
        var layer = Assert.Single((await looks.Services.GetRequiredService<SequenceColorService>().ColorSourceAsync(bare.Project, default)).Layers);
        GradeDocument converted = new(1, 1, [layer]);
        Dictionary<string, object> left = Box(.05, .1, .3, .3), right = Box(.6, .1, .3, .3);
        async Task<JsonElement> Ask(object reference) => Assert.Single(await looks.AnswersAsync("match", new { reference, segments = new[] { new { segmentId = looks.First, regions = new[] { Same("pele", left), Same("cinza", right) } } } }));
        var answer = await Ask(Of(bare, converted));
        var picture = await ShownAsync(bare, bare.First, 40, Element(converted, null));
        foreach (var (region, box) in answer.GetProperty("regions").EnumerateArray().Zip([left, right])) Foreseen(region.GetProperty("reference"), picture, box);
        Assert.False(answer.TryGetProperty("conversion", out _));
        // Saved there or sent here, it is the same reference.
        var kept = await BesideAsync(looks, Hlg, converted);
        Assert.Equal(answer.GetRawText(), (await Ask(Of(kept))).GetRawText());
    }

    /// <summary>A look that both sequences have comes over the proposal by itself.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheSameColourOverBothSequencesIsNotCountedTwice()
    {
        await using var looks = await LooksAsync(OtherCamera);
        var look = Exposure(.4);
        async Task<JsonElement> Ask(Looks from, Looks other) => Assert.Single(await from.AnswersAsync("match", new { reference = Of(other), segments = new[] { new { segmentId = looks.First, regions = new[] { Same("parede", Grey), Same("camisa", White), Same("planta", Green) } } } }));
        var (plain, dressed) = (await BesideAsync(looks, TwoLooks), await BesideAsync(looks, TwoLooks, whole: look));
        var mine = looks with { Revision = (await looks.Sequences.AssembleAsync(looks.Project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), looks.Revision, "Visual", [new SetSequenceGrade(look)]), false, default)).Revision!.Id };
        var (expected, both) = (await Ask(looks, plain), await Ask(mine, dressed));
        Assert.Equal(expected.GetProperty("grade").GetRawText(), both.GetProperty("grade").GetRawText());
        Assert.Contains(NotesOf(both), note => note.Contains("As duas sequências têm a mesma cor"));
        Assert.NotEqual(expected.GetProperty("grade").GetRawText(), (await Ask(looks, dressed)).GetProperty("grade").GetRawText());
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task TheSkinOfTheSamePersonMayBeInAnotherProject()
    {
        await using var looks = await LooksAsync();
        var other = await BesideAsync(looks, TwoLooks);
        GradeDocument sick = new(1, 1, [new("verde", "adjust", Curves: new Dictionary<string, GradePoint[]> { ["hueHue"] = [new(0, 9)] })]);
        async Task<JsonElement> Ask(object reference) => Assert.Single(await looks.AnswersAsync("skin", new { segmentId = looks.First, grade = Node(sick), skin = At(10, Face), reference }));
        var here = await Ask(new { segmentId = looks.First, skin = At(10, Face) });
        Assert.Equal("proposed", here.GetProperty("status").GetString());
        Assert.Equal(here.GetRawText(), (await Ask(Of(other, skin: At(10, Face)))).GetRawText());
    }

    [Fact]
    public async Task AReferenceThatIsNotThereIsRefusedInWords()
    {
        await using var looks = await LooksAsync();
        var other = await BesideAsync(looks, Hlg);
        Task Refused(object reference, HttpStatusCode status, string message, string route = "match", params object[] regions) => RefusedAsync(looks, reference, status, message, route, regions);
        await Refused(new { segmentId = other.First, projectId = other.Project }, HttpStatusCode.BadRequest, "projectId e revisionId juntos");
        await Refused(new { segmentId = looks.Second, projectId = looks.Project, revisionId = looks.Revision }, HttpStatusCode.BadRequest, "deste mesmo projeto");
        await Refused(new { segmentId = looks.Second, notLog = true }, HttpStatusCode.BadRequest, "notLog só vale para um trecho de outro projeto");
        await Refused(Of(other with { Project = Guid.NewGuid() }), HttpStatusCode.NotFound, "projeto da referência não foi encontrado");
        await Refused(Of(other with { Revision = looks.Revision }), HttpStatusCode.NotFound, "não foi encontrada no projeto da referência");
        await Refused(Of(other with { First = looks.First }), HttpStatusCode.NotFound, "trecho de referência não foi encontrado");
        await Refused(Of(other), HttpStatusCode.BadRequest, "regions, parede, reference", "match", Same("parede", Grey, reference: 60));
        await Refused(Of(other), HttpStatusCode.BadRequest, "reference.skin", "skin");
        File.Delete(other.Source);
        await Refused(Of(other), HttpStatusCode.UnprocessableEntity, "No projeto da referência: A gravação original não está mais no lugar");
    }

    [Fact]
    public async Task AReferenceThatIsNotConvertedIsRefusedInWords()
    {
        await using var looks = await LooksAsync();
        var other = await BesideAsync(looks, Hlg);
        Task Refused(object reference, HttpStatusCode status, string message, string route = "match") => RefusedAsync(looks, reference, status, message, route);
        foreach (var (route, skin) in new[] { ("match", (Dictionary<string, object>?)null), ("skin", At(3, Face)) })
            await Refused(Of(other, skin: skin), HttpStatusCode.BadRequest, "No projeto da referência: O arquivo declara HDR (HLG). Falta converter", route);
        // What the file declares is not a question of who filmed.
        await Refused(new { segmentId = other.First, projectId = other.Project, revisionId = other.Revision, notLog = true }, HttpStatusCode.BadRequest, "Falta converter");
    }

    /// <summary>Ten bits in wide colours without a curve is what most Log looks like.</summary>
    [Fact]
    public async Task AReferenceThatLooksLikeLogIsRefusedUntilSomebodySaysThatItIsNot()
    {
        await using var looks = await LooksAsync();
        var wide = await BesideAsync(looks, TwoLooks + ",format=yuv420p10le,setparams=color_primaries=bt2020:color_trc=unknown");
        await RefusedAsync(looks, Of(wide), HttpStatusCode.BadRequest, "não diz qual curva usou, mas declara cores largas (BT.2020), o que é comum em Log. Falta converter", "match");
        var ordinary = Assert.Single(await looks.AnswersAsync("match", new { reference = new { segmentId = wide.First, projectId = wide.Project, revisionId = wide.Revision, notLog = true }, segments = new[] { new { segmentId = looks.First } } }));
        Assert.NotEqual("failed", ordinary.GetProperty("status").GetString());
    }

    private static async Task RefusedAsync(Looks looks, object reference, HttpStatusCode status, string message, string route, params object[] regions)
    {
        object body = route == "match" ? new { reference, segments = new[] { new { segmentId = looks.First, regions } } } : new { segmentId = looks.First, skin = At(3, Face), reference };
        var answer = await looks.AskAsync(route, body);
        var text = JsonNode.Parse(await answer.Content.ReadAsStringAsync())!["error"]!.ToString();
        Assert.True((status, true) == (answer.StatusCode, text.Contains(message)), $"{answer.StatusCode}: {text}");
    }
}
