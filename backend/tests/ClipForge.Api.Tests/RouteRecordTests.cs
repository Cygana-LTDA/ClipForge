using System.Reflection;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Routing;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

/// <summary>Every route of the API with its method and the shape of what goes in and out, as it was on 29/12/2026.</summary>
/// <remarks>
/// Moving code between folders never changes a line of the record: do not record it again to make such a change pass. A route or a field
/// that is wanted (docs/index.html#api) is recorded with <see cref="RecordVariable"/> pointing at an empty folder; the text is then copied
/// to <c>Fixtures/api-routes.txt</c>, and its difference is reviewed with the change.
/// </remarks>
public sealed partial class RouteRecordTests
{
    private const string RecordVariable = "CLIPFORGE_ROUTE_RECORD_DIR";
    private const string FileName = "api-routes.txt";

    [Fact]
    public async Task The_routes_and_the_shape_of_what_they_take_and_answer_are_the_recorded_ones()
    {
        await using var app = Build(builder => builder.Services.AddClipForgeServices(builder.Configuration, builder.Environment.ContentRootPath));
        var start = File.ReadAllText(RepositoryRoot.PathOf("backend", "src", "ClipForge.Api", "Program.cs"));
        Assert.Contains("app.MapGet(\"/api/health\", () => Results.Ok(new { status = \"ok\" }));", start);
        // The program is read, so an area it stops calling is a lost route here too.
        foreach (var area in Areas().Matches(start).Select(match => match.Groups[1].Value)) Map(app, area);
        var now = RouteRecord.Of(app);

        if (Environment.GetEnvironmentVariable(RecordVariable) is { Length: > 0 } folder)
        {
            File.WriteAllText(Path.Combine(folder, FileName), now);
            Assert.Fail($"Gravado em {folder}. Tire {RecordVariable} para conferir.");
        }
        var recorded = File.ReadAllText(RepositoryRoot.PathOf("backend", "tests", "ClipForge.Api.Tests", "Fixtures", FileName)).ReplaceLineEndings("\n");
        var problems = Differences(recorded, now);
        Assert.True(problems.Length == 0, $"As rotas da API não são mais as do registro:\n{string.Join('\n', problems)}");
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
        var (was, isNow) = (Lines(recorded), Lines(now));
        return [.. Without(was, isNow).Select(line => "- " + line), .. Without(isNow, was).Select(line => "+ " + line)];
    }

    [GeneratedRegex(@"^app\.(Map\w+)\(\);", RegexOptions.Multiline)]
    private static partial Regex Areas();

    private static class Before { internal sealed record Thing(int Id, string Name); }
    private static class Elsewhere { internal sealed record Thing(int Id, string Name); }
    private static class Larger { internal sealed record Thing(int Id, string Name, bool Extra); }
}
