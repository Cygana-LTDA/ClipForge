using System.Net;
using System.Net.Http.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using static ClipForge.Api.Tests.SequenceReviewTests;

namespace ClipForge.Api.Tests;

/// <summary>What the API refuses about colours, in words and in the data that the screen reads. Nothing here changes a project, so all the tests ask the same
/// ones. The recordings are real: FFmpeg makes them once, and reads them again at each request that measures.</summary>
public sealed class SequenceColorRefusalTests(SequenceColorRefusalTests.Projects projects) : IClassFixture<SequenceColorRefusalTests.Projects>
{
    /// <summary>A sequence, and the two of another camera that cannot be its reference: one in HDR and one that looks like Log.</summary>
    public sealed class Projects : IAsyncLifetime
    {
        private readonly MigratedDatabase migrated = new();
        private SequenceReviewTests? maker;
        internal Looks Looks { get; private set; } = null!;
        internal Looks Hdr { get; private set; } = null!;
        internal Looks Wide { get; private set; } = null!;

        public async Task InitializeAsync()
        {
            await migrated.InitializeAsync();
            maker = new(migrated, null!);
            await maker.InitializeAsync();
            Looks = await maker.LooksAsync();
            Hdr = await maker.BesideAsync(Looks, Hlg);
            // Ten bits in wide colours without a curve is what most Log looks like.
            Wide = await maker.BesideAsync(Looks, TwoLooks + ",format=yuv420p10le,setparams=color_primaries=bt2020:color_trc=unknown");
        }

        public async Task DisposeAsync()
        {
            if (Looks is not null) await Looks.DisposeAsync();
            if (maker is not null) await maker.DisposeAsync();
            await migrated.DisposeAsync();
        }
    }

    private readonly Looks looks = projects.Looks, other = projects.Hdr, wide = projects.Wide;

    [Fact]
    public async Task AReferenceThatIsNotThereIsRefusedInWords()
    {
        await RefusedAsync(new { segmentId = other.First, projectId = other.Project }, HttpStatusCode.BadRequest, "projectId e revisionId juntos");
        await RefusedAsync(new { segmentId = looks.Second, projectId = looks.Project, revisionId = looks.Revision }, HttpStatusCode.BadRequest, "deste mesmo projeto");
        await RefusedAsync(new { segmentId = looks.Second, notLog = true }, HttpStatusCode.BadRequest, "notLog só vale para um trecho de outro projeto");
        await RefusedAsync(Of(other with { Project = Guid.NewGuid() }), HttpStatusCode.NotFound, "projeto da referência não foi encontrado");
        await RefusedAsync(Of(other with { Revision = looks.Revision }), HttpStatusCode.NotFound, "não foi encontrada no projeto da referência");
        await RefusedAsync(Of(other with { First = looks.First }), HttpStatusCode.NotFound, "trecho de referência não foi encontrado");
        await RefusedAsync(Of(other), HttpStatusCode.BadRequest, "regions, parede, reference", "match", Same("parede", Grey, reference: 60));
        await RefusedAsync(Of(other), HttpStatusCode.BadRequest, "reference.skin", "skin");
        var away = other.Source + ".fora";
        File.Move(other.Source, away);
        try { await RefusedAsync(Of(other), HttpStatusCode.UnprocessableEntity, "No projeto da referência: A gravação original não está mais no lugar"); }
        finally { File.Move(away, other.Source); }
    }

    [Fact]
    public async Task AReferenceThatIsNotConvertedIsRefusedInWords()
    {
        foreach (var (route, skin) in new[] { ("match", (Dictionary<string, object>?)null), ("skin", At(3, Face)) })
            await RefusedAsync(Of(other, skin: skin), HttpStatusCode.BadRequest, "No projeto da referência: O arquivo declara HDR (HLG). Falta converter", route);
        // What the file declares is not a question of who filmed.
        await RefusedAsync(new { segmentId = other.First, projectId = other.Project, revisionId = other.Revision, notLog = true }, HttpStatusCode.BadRequest, "Falta converter");
    }

    [Fact]
    public async Task AReferenceThatLooksLikeLogIsRefusedUntilSomebodySaysThatItIsNot()
    {
        await RefusedAsync(Of(wide), HttpStatusCode.BadRequest, "não diz qual curva usou, mas declara cores largas (BT.2020), o que é comum em Log. Falta converter");
        var ordinary = Assert.Single(await looks.AnswersAsync("match", new { reference = new { segmentId = wide.First, projectId = wide.Project, revisionId = wide.Revision, notLog = true }, segments = new[] { new { segmentId = looks.First } } }));
        Assert.NotEqual("failed", ordinary.GetProperty("status").GetString());
    }

    public static TheoryData<string> Cases => [.. RefusalCases.All.Where(one => (string)one["on"]! == RefusalCases.Request).Select(RefusalCases.NameOf)];

    /// <summary>The refusals that Core does not make. The others are in its own tests.</summary>
    [Theory]
    [MemberData(nameof(Cases))]
    public async Task ARefusalOfARequestHasTheDataOfTheFile(string name)
    {
        var color = $"/api/projects/{looks.Project}/sequence/color";
        var masked = new GradeDocument(1, 1, [new("a", "adjust", Values: new Dictionary<string, double> { ["exposure"] = 1 }, Mask: new([new("p", GradeMasks.Person)]))]);
        var one = RefusalCases.All.Single(entry => RefusalCases.NameOf(entry) == name);
        switch (name)
        {
            case "request-field: um campo do pedido": await SaysAsync(looks.Client.PostAsync($"{color}/table?frame=-1", Body(masked))); break;
            case "lut-license: uma LUT importada no arquivo .cube":
                var lut = await (await looks.Client.PostAsync("/api/color/luts", LutUpload(System.Text.Encoding.ASCII.GetBytes(Invert)))).EnsureSuccessStatusCode().Content.ReadFromJsonAsync<ColorLut>();
                await SaysAsync(looks.Client.PostAsync($"{color}/cube", Body(Table(lut!.Sha256))));
                break;
            // Only a recording with a certain matrix asks for it, and what it asks is this.
            case "log-under-mask: a prévia de um Log": RefusalCases.Same(one, Record.Exception(() => SequenceColorPreview.Tables(masked, 0, null, default, reread: true))); break;
            case "person-missing: a pessoa sem recorte": await SaysAsync(looks.Client.PostAsync($"{looks.Root}/segments/{looks.First}/color/mask?frame=3&layer=a", Body(masked))); break;
            case "reference-unconverted: a referência em HDR": await SaysAsync(AskAsync(Of(other), "match")); break;
            case "reference-unconverted: a referência que parece Log": await SaysAsync(AskAsync(Of(wide), "match")); break;
            default: Assert.Fail($"{name}: falta dizer aqui que pedido recebe esta recusa."); break;
        }

        async Task SaysAsync(Task<HttpResponseMessage> answer) => RefusalCases.Same(one, JsonNode.Parse(await (await answer).Content.ReadAsStringAsync())!["refusal"]);
        static StringContent Body(GradeDocument grade) => new(Grading.Write(grade), System.Text.Encoding.UTF8, "application/json");
    }

    private Task<HttpResponseMessage> AskAsync(object reference, string route, params object[] regions) => looks.AskAsync(route,
        route == "match" ? new { reference, segments = new[] { new { segmentId = looks.First, regions } } } : new { segmentId = looks.First, skin = At(3, Face), reference });

    private async Task RefusedAsync(object reference, HttpStatusCode status, string message, string route = "match", params object[] regions)
    {
        var answer = await AskAsync(reference, route, regions);
        var text = JsonNode.Parse(await answer.Content.ReadAsStringAsync())!["error"]!.ToString();
        Assert.True((status, true) == (answer.StatusCode, text.Contains(message)), $"{answer.StatusCode}: {text}");
    }
}
