using System.Reflection;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Routing;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

/// <summary>Every route of the API with its method and the shape of what goes in and out, as it was on 29/12/2026.</summary>
/// <remarks>
/// Moving code between folders never changes what the record says: do not record it again to make such a change pass. A route or a field
/// that is wanted (docs/index.html#api) is recorded with the commands of <see cref="HowToRecord"/>, which a failure shows, and its
/// difference is reviewed with the change.
/// </remarks>
public sealed partial class RouteRecordTests
{
    private const string RecordVariable = "CLIPFORGE_ROUTE_RECORD_DIR";
    private const string FileName = "api-routes.txt";
    private const string Health = "app.MapGet(\"/api/health\", () => Results.Ok(new { status = \"ok\" }))";
    private const string OpenApi = "app.MapOpenApi();";
    private const string Copy = $"""
          Copy-Item "$env:{RecordVariable}\{FileName}" backend\tests\ClipForge.Api.Tests\Fixtures\{FileName}
          Remove-Item Env:{RecordVariable}
        """;
    private const string NotForAMove = "Se você só mudou código de pasta ou de classe, isto é um defeito da mudança: conserte o código e não grave de novo.";
    private const string HowToRecord = $"""
        {NotForAMove}
        Se quis mudar a rota ou o formato, grave de novo, na raiz do repositório, em PowerShell. A rodada do meio reprova de propósito, depois de gravar numa pasta nova e vazia:
          $env:{RecordVariable} = (New-Item -ItemType Directory "$env:TEMP\rotas-$(Get-Random)").FullName
          python scripts/run_tests.py api -- --filter "FullyQualifiedName~RouteRecord"
        {Copy}
        Depois leia a diferença de {FileName} no Git: ela entra na revisão, junto com a mudança.
        """;

    [Fact]
    public async Task The_routes_and_the_shape_of_what_they_take_and_answer_are_the_recorded_ones()
    {
        await using var app = Build(builder => builder.Services.AddClipForgeServices(builder.Configuration, builder.Environment.ContentRootPath));
        var start = File.ReadAllText(RepositoryRoot.PathOf("backend", "src", "ClipForge.Api", "Program.cs"));
        Assert.Contains(Health, start);
        var direct = OutOfAnArea(start);
        Assert.True(direct.Length == 0, $"Rota escrita direto no Program.cs, que este registro não vê. Ponha-a no Map… da área dela:\n{string.Join('\n', direct)}");
        // The program is read, so an area it stops calling is a lost route here too.
        foreach (var area in Areas().Matches(start).Select(match => match.Groups[1].Value).Where(area => $"app.{area}();" != OpenApi)) Map(app, area);
        var now = RouteRecord.Of(app);
        var silent = now.Split("\n\n").Where(block => block.StartsWith("/api/", StringComparison.Ordinal) && !block.Contains($"\n  {RouteRecord.Purpose}", StringComparison.Ordinal)).Select(block => block.Split('\n')[0]).ToArray();
        Assert.True(silent.Length == 0, $"Rota que não diz para que serve. Ponha .WithSummary(\"…\") nela: uma frase curta, em português, com o que ela faz e o que não faz quando o nome engana:\n{string.Join('\n', silent)}");

        if (Environment.GetEnvironmentVariable(RecordVariable) is { Length: > 0 } folder)
        {
            File.WriteAllText(Path.Combine(folder, FileName), now);
            Assert.Fail($"Gravado em {Path.Combine(folder, FileName)}. Esta rodada só grava, por isso reprova.\n{NotForAMove}\nSe quis mudar a rota ou o formato, copie na raiz do repositório, em PowerShell, e rode o teste outra vez:\n{Copy}");
        }
        var recorded = File.ReadAllText(RepositoryRoot.PathOf("backend", "tests", "ClipForge.Api.Tests", "Fixtures", FileName)).ReplaceLineEndings("\n");
        var problems = Differences(recorded, now);
        Assert.True(problems.Length == 0, $"As rotas da API não são mais as do registro (- é o registro, + é o código de agora):\n{string.Join('\n', problems)}\n\n{HowToRecord}");
    }

    /// <summary>The record only protects what it notices.</summary>
    [Fact]
    public void A_changed_route_method_or_field_is_noticed_and_a_new_folder_is_not()
    {
        var recorded = Text(app => app.MapGet("/api/coisas/{id}", (int id) => Results.Ok(new Before.Thing(id, "a"))));

        Assert.Empty(Differences(recorded, Text(app => app.MapGet("/api/coisas/{id}", (int id) => Results.Ok(new Elsewhere.Thing(id, "a"))))));
        var other = Differences(recorded, Text(app => app.MapGet("/api/coisa/{id}", (int id) => Results.Ok(new Before.Thing(id, "a")))));
        Assert.Contains("- /api/coisas/{id} GET", other);
        Assert.Contains("+ /api/coisa/{id} GET", other);
        Assert.Contains("+ /api/coisas/{id} POST", Differences(recorded, Text(app => app.MapPost("/api/coisas/{id}", (int id) => Results.Ok(new Before.Thing(id, "a"))))));
        Assert.Equal(["- Thing { id: int; name: string }", "+ Thing { id: int; name: string; extra: bool }"],
            Differences(recorded, Text(app => app.MapGet("/api/coisas/{id}", (int id) => Results.Ok(new Larger.Thing(id, "a", true))))));
        // Inside a helper with a type of its own, in an async lambda, as most handlers are.
        Assert.Equal(["+ /api/coisas/{id} GET › responde Conflict { error: string? }"],
            Differences(recorded, Text(app => app.MapGet("/api/coisas/{id}", (int id) => Guarded(async () => { await Task.Yield(); return new Before.Thing(id, "a"); })))));
        Assert.Contains("+ /api/coisas/{id} PUT › corpo input: Thing",
            Differences(recorded, Text(app => app.MapPut("/api/coisas/{id}", (int id, Before.Thing input) => Results.Ok(input)))));
    }

    /// <summary>What many routes answer through one helper is written once, and says the same as if it were written in each.</summary>
    [Fact]
    public void A_helper_of_many_routes_is_written_once_and_a_change_in_it_is_noticed()
    {
        static string Two(Delegate first, Delegate second) => Text(app => { app.MapGet("/api/a", first); app.MapGet("/api/b", second); });
        var recorded = Two(() => Before.Kept(1), () => Before.Kept("b"));

        Assert.Equal("""
            /api/a GET
              usa Before.Kept
              responde Ok int

            /api/b GET
              usa Before.Kept
              responde Ok string

            ---- ajudantes ----

            Before.Kept
              responde Conflict { error: string? }
              responde NotFound

            ---- tipos ----



            """.ReplaceLineEndings("\n"), recorded);
        Assert.Equal("""
            /api/a GET
              responde Conflict { error: string? }
              responde NotFound
              responde Ok int

            /api/b GET
              responde Conflict { error: string? }
              responde NotFound
              responde Ok string

            ---- tipos ----



            """.ReplaceLineEndings("\n"), RouteRecord.Open(recorded));
        Assert.Empty(Differences(recorded, Two(() => Elsewhere.Kept(1), () => Elsewhere.Kept("b"))));
        Assert.Equal(["+ Before.Kept › responde NoContent"], Differences(recorded, Two(() => Larger.Before.Kept(1), () => Larger.Before.Kept("b"))));
        // Out of the helper, the route says by itself what it still answers.
        Assert.Contains("- /api/b GET › usa Before.Kept", Differences(recorded, Two(() => Before.Kept(1), () => Results.Ok("b"))));
    }

    /// <summary>A route written in the program itself is out of the record.</summary>
    [Fact]
    public void A_route_out_of_an_area_is_noticed()
    {
        Assert.Empty(OutOfAnArea($"{OpenApi}\r\n{Health}\r\napp.MapRadar();\r\napp.Run();"));
        string[] direct = ["app.MapPost(\"/api/x\", () => 1);", "app.MapRadar(); app.MapGet(\"/api/x\", () => 1);", "routes.MapGroup(\"/api\")", ".MapFallback(() => 1);", "app.MapHub<Hub>(\"/x\");"];
        Assert.Equal(direct, OutOfAnArea($"{Health}\napp.MapRadar();\n{string.Join("\n    ", direct)}"));
    }

    private static async Task<IResult> Guarded<T>(Func<Task<T>> read)
    {
        try { return Results.Ok(await read()); }
        catch (InvalidOperationException error) { return Results.Conflict(new { error = error.Message }); }
    }

    private static string Text(Action<WebApplication> map)
    {
        var app = Build(_ => { });
        map(app);
        return RouteRecord.Of(app);
    }

    /// <summary>Nothing here is started: no server, no background work and no database.</summary>
    private static WebApplication Build(Action<WebApplicationBuilder> add)
    {
        var root = Directory.CreateDirectory(Path.Combine(SchedulerTestEnvironment.Root, "routes")).FullName;
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = root, EnvironmentName = "Testing" });
        builder.Logging.ClearProviders();
        add(builder);
        return builder.Build();
    }

    private static void Map(WebApplication app, string area)
    {
        var map = typeof(ClipForgeServices).Assembly.GetTypes().Where(type => type is { IsAbstract: true, IsSealed: true })
            .SelectMany(type => type.GetMethods(BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic))
            .Single(method => method.Name == area && method.GetParameters() is [var only] && only.ParameterType.IsAssignableFrom(typeof(WebApplication)));
        map.Invoke(null, [app]);
    }

    /// <summary>The lines of the program that map something and are neither an area nor the known one.</summary>
    private static string[] OutOfAnArea(string program) =>
        [.. program.Split('\n').Select(line => line.Trim()).Where(line => AnyMap().IsMatch(line) && !Areas().IsMatch(line) && line != Health)];

    /// <summary>The lines that left and the ones that came, each with its route; a repeated line counts as many times as it is there.</summary>
    private static string[] Differences(string recorded, string now)
    {
        static string[] Lines(string text) => [.. text.Split("\n\n").SelectMany(block => block.Split("\n  ") is [var route, .. var rest] ? rest.Select(line => $"{route} › {line}").Prepend(route) : [])
            .SelectMany(line => line.Split('\n'))];
        static IEnumerable<string> Without(string[] lines, string[] other)
        {
            var left = other.CountBy(line => line).ToDictionary();
            return lines.Where(line => (left[line] = left.GetValueOrDefault(line) - 1) < 0);
        }
        // A helper with another name, or cut in two, answers the same.
        if (RouteRecord.Open(recorded) == RouteRecord.Open(now)) return [];
        var (was, isNow) = (Lines(recorded), Lines(now));
        return [.. Without(was, isNow).Select(line => "- " + line), .. Without(isNow, was).Select(line => "+ " + line)];
    }

    [GeneratedRegex(@"^ *app\.(Map\w+)\(\);\r?$", RegexOptions.Multiline)]
    private static partial Regex Areas();

    [GeneratedRegex(@"\.\s*Map\w*\s*[(<]")]
    private static partial Regex AnyMap();

    private static class Before
    {
        internal sealed record Thing(int Id, string Name);
        internal static IResult Kept<T>(T value) => value is null ? Results.NotFound() : value is "" ? Results.Conflict(new { error = "a" }) : Results.Ok(value);
    }

    private static class Elsewhere
    {
        internal sealed record Thing(int Id, string Name);
        internal static IResult Kept<T>(T value) => value is null ? Results.NotFound() : value is "" ? Results.Conflict(new { error = "a" }) : Results.Ok(value);
    }

    private static class Larger
    {
        internal sealed record Thing(int Id, string Name, bool Extra);

        internal static class Before
        {
            internal static IResult Kept<T>(T value) => value is 0 ? Results.NoContent() : value is null ? Results.NotFound() : value is "" ? Results.Conflict(new { error = "a" }) : Results.Ok(value);
        }
    }
}
