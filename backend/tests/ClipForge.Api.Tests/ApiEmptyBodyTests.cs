using System.Collections.Concurrent;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Models;
using ClipForge.Core;

namespace ClipForge.Api.Tests;

/// <summary>
/// Nothing and <c>{}</c>, to every route that writes. What the address names exists where it can be made without a program, so what is refused is the body: the answer says
/// what it lacks, and is never a failure of the API (docs/index.html#api-erros). The list is the official one, so a new route is asked too. Each area has its test, and
/// a change in it calls only that one; what is of none of them is in <see cref="Every_other_route"/>, which takes an area that nobody put here.
/// </summary>
[Collection(LocalApi.Name)]
public sealed partial class ApiEmptyBodyTests(LocalApi api)
{
    private const int NoEngine = 503;      // the manifest of the animation engine, which this API does not have, says what a document may have
    private static readonly Dictionary<string, int> Others = new()
    {
        // Nothing to send: the address says it all.
        ["/api/clips/{id:guid}/render POST"] = 202,
        // Nothing sent is the whole video, with the names already kept.
        ["/api/projects/{id:guid}/transcribe POST"] = 202,
        ["/api/animation/validate POST"] = NoEngine,
        ["/api/animation/projects/{project:guid}/revisions POST"] = NoEngine,
        ["/api/animation/projects/{project:guid}/player-assets POST"] = NoEngine,
        ["/api/animation/projects/{project:guid}/imports/preview POST"] = NoEngine,
    };

    private const string NarrationRoutes = "/narration", MotionRoutes = "^/api/motion/", OpportunityRoutes = "^/api/opportunities/", RadarRoutes = "^/api/radar/",
        SourceRoutes = "/source-pieces/|^/api/projects/local$", TimelineRoutes = "/timeline/", PublicationRoutes = "/publication/";
    private static readonly string[] Areas = [NarrationRoutes, MotionRoutes, OpportunityRoutes, RadarRoutes, SourceRoutes, TimelineRoutes, PublicationRoutes];

    [Fact] public Task The_narration() => CheckAsync(NarrationRoutes);
    [Fact] public Task The_carousel() => CheckAsync(MotionRoutes);
    [Fact] public Task The_opportunities() => CheckAsync(OpportunityRoutes);
    [Fact] public Task The_radar() => CheckAsync(RadarRoutes);
    [Fact] public Task The_source_of_a_project() => CheckAsync(SourceRoutes);
    [Fact] public Task The_timeline() => CheckAsync(TimelineRoutes);
    [Fact] public Task The_publication() => CheckAsync(PublicationRoutes);
    [Fact] public Task Every_other_route() => CheckAsync(null);

    private async Task CheckAsync(string? area)
    {
        var writes = ApiPipelineTests.Routes().Where(route => route.Method is "POST" or "PUT").ToArray();
        var asked = writes.Where(route => area is null ? !Areas.Any(other => Regex.IsMatch(route.Address, other)) : Regex.IsMatch(route.Address, area)).ToArray();
        Assert.True(asked.Length > 0, $"nenhuma rota em «{area}»: o endereço dela mudou?");
        var known = new List<(string Under, string Id)>();
        foreach (var (under, makeAsync) in Makers())
            if (asked.Any(route => route.Address.StartsWith(under + '{', StringComparison.Ordinal))) known.Add((under, await makeAsync()));
        var wrong = new ConcurrentBag<string>();
        foreach (var empty in new[] { null, "{}" })
            await ApiPipelineTests.AskAsync(api, asked, empty, Fill, (route, status, text) =>
            {
                if (Others.TryGetValue(route, out var expected) ? status == expected
                    : status is >= 400 and < 500 && ApiPipelineTests.ReadError(text) is ({ Length: > 0 }, { Length: > 0 } error) && !(empty is null ? English() : SaysNothing()).IsMatch(error)) return;
                wrong.Add($"{status} {route} com {empty ?? "nada"}: {text[..Math.Min(text.Length, 200)]}");
            });
        foreach (var left in Others.Keys.Except(writes.Select(route => $"{route.Address} {route.Method}"))) wrong.Add($"{left}: está na lista deste teste e não é mais uma rota que grava.");
        Assert.True(wrong.Count == 0, $"Com o corpo vazio, não dizem o que falta (docs/index.html#api-erros):\n{string.Join('\n', wrong.Order())}");

        // The first identifier is of what the address is under; the ones after it are of things that do not exist.
        string Fill(string address) => known.Find(one => address.StartsWith(one.Under + '{', StringComparison.Ordinal)) is { Under: { } under, Id: var id }
            ? under + id + ApiPipelineTests.Filled(address[(address.IndexOf('}') + 1)..]) : ApiPipelineTests.Filled(address);
    }

    /// <summary>What .NET writes, and not the API.</summary>
    [GeneratedRegex(@"\(Parameter '|required properties|JSON value")]
    private static partial Regex English();

    /// <summary><c>{}</c> is a good JSON: who says that it is not, or that something in it is wrong, does not say that it is empty.</summary>
    [GeneratedRegex(@"\(Parameter '|required properties|JSON value|JSON (?:é )?inválido|JSON válido|inválidos ou repetidos|Documento de composição inválido")]
    private static partial Regex SaysNothing();

    /// <summary>One of each thing that the addresses name and that can be made without a program, by the beginning of its address.</summary>
    private IEnumerable<(string Under, Func<Task<string>> MakeAsync)> Makers()
    {
        yield return ("/api/projects/", async () =>
        {
            var project = new Project { Id = Guid.NewGuid(), Name = "Vazio", HasAudio = true, DurationSeconds = 60, SourcePath = "não existe.mp4" };
            await SaveAsync(project);
            return project.Id.ToString();
        });
        yield return ("/api/clips/", async () =>
        {
            var project = new Project { Id = Guid.NewGuid(), Name = "Vazio", DurationSeconds = 60 };
            var clip = new Clip { Id = Guid.NewGuid(), ProjectId = project.Id, SequenceNumber = 1, Title = "Corte", EndSeconds = 5 };
            await SaveAsync(project, clip);
            return clip.Id.ToString();
        });
        yield return ("/api/production-projects/", () => MadeAsync("/api/production-projects", new { brief = new { title = "Vazio", language = "pt-BR", audience = "a", format = "16:9", targetDurationSeconds = 60 } }));
        yield return ("/api/animation/projects/", () => MadeAsync("/api/animation/projects", new { name = "Vazio" }));
        yield return ("/api/motion/projects/", () => MadeAsync("/api/motion/projects",
            new { name = "Vazio", document = new { contract = MotionDocument.ContractName, version = 1, durationFrames = 30, background = "#111111", layers = Array.Empty<object>() } }));
        yield return ("/api/opportunities/", () => MadeAsync("/api/opportunities", new { term = "Vazio", region = "BR", language = "pt-BR" }));
        yield return ("/api/video-plans/", () => MadeAsync("/api/video-plans", new { document = new { title = "Vazio", theme = "Vazio" } }));
    }

    private async Task SaveAsync(params object[] rows)
    {
        await using var db = api.Database.CreateDbContext();
        db.AddRange(rows);
        await db.SaveChangesAsync();
    }

    private async Task<string> MadeAsync(string address, object body)
    {
        using var content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "application/json");
        using var answer = await ApiPipelineTests.SendAsync(api, "POST", address, null, content);
        var text = await answer.Content.ReadAsStringAsync();
        Assert.True(answer.IsSuccessStatusCode, $"{address}: {text}");
        using var made = JsonDocument.Parse(text);
        var root = made.RootElement;
        foreach (var inside in new[] { "project", "opportunity", "plan" }) if (root.TryGetProperty(inside, out var thing)) root = thing;
        return root.GetProperty("id").GetString()!;
    }
}
