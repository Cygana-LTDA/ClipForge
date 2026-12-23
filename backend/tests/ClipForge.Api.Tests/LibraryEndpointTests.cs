using System.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Library;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

/// <summary>The read-only routes of the library screen, with the answer of <c>python -m library app</c> written by the test.</summary>
public sealed class LibraryEndpointTests : IAsyncLifetime
{
    private readonly string root = Directory.CreateTempSubdirectory("clipforge-library-").FullName;
    private readonly FakeCommand command = new();
    private WebApplication app = null!;
    private HttpClient client = null!;

    public async Task InitializeAsync()
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = root, EnvironmentName = "Testing" });
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Logging.ClearProviders();
        builder.Configuration.AddInMemoryCollection(new Dictionary<string, string?> { ["Worker:PythonExecutable"] = "python" });
        builder.Services.AddSingleton(new AppPaths(Path.Combine(root, "data"))).AddSingleton<IExternalProcessRunner>(command).AddLibrary();
        app = builder.Build();
        app.MapLibrary();
        await app.StartAsync();
        client = new HttpClient { BaseAddress = new Uri(app.Urls.First()) };
    }

    public async Task DisposeAsync()
    {
        client.Dispose();
        await app.DisposeAsync();
        Directory.Delete(root, true);
    }

    [Fact]
    public async Task ListsTheItemsAndServesTheirPicturesWithoutShowingAnyPath()
    {
        var picture = Path.Combine(root, "balcao.png");
        await File.WriteAllBytesAsync(picture, [1, 2, 3]);
        command.Answer = Answer([Card("scene3d/object/balcao", "object", "livre"), Card("x/object/sem", "object", "livre")],
            new() { ["scene3d/object/balcao"] = picture }, new() { ["x/object/sem"] = "arquivo não instalado" });

        var text = await client.GetStringAsync("/api/library");
        Assert.DoesNotContain("balcao.png", text);
        using var body = JsonDocument.Parse(text);
        var items = body.RootElement.GetProperty("items");
        Assert.Equal([true, false], items.EnumerateArray().Select(item => item.GetProperty("hasPicture").GetBoolean()));
        Assert.Equal("arquivo não instalado", items[1].GetProperty("withoutPicture").GetString());
        Assert.Equal("objeto", body.RootElement.GetProperty("kinds").GetProperty("object").GetString());
        Assert.Equal("um aviso", body.RootElement.GetProperty("notices")[0].GetString());
        Assert.Equal(["-X", "utf8", "-m", "library", "app"], command.Arguments);

        var response = await client.GetAsync("/api/library/picture?id=scene3d%2Fobject%2Fbalcao");
        Assert.Equal("image/png", response.Content.Headers.ContentType!.MediaType);
        Assert.Equal([1, 2, 3], await response.Content.ReadAsByteArrayAsync());
        Assert.Contains("sandbox", string.Join(' ', response.Headers.GetValues("Content-Security-Policy")));
        foreach (var id in new[] { "x/object/sem", "nada", "../balcao.png", picture, "" })
            Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/api/library/picture?id=" + Uri.EscapeDataString(id))).StatusCode);
    }

    [Fact]
    public async Task TheUsersVoiceNeverShowsAPathNorAFile()
    {
        // Even an answer that broke the rule of the library: the card of the user's voice has no path, no picture and no audio.
        var secret = Path.Combine(root, "voz.png");
        await File.WriteAllBytesAsync(secret, [9]);
        var voice = Card("voices/voice/clone", "voice", LibraryCatalog.UserOwner);
        voice["source"] = "voices/pt-BR/minha-voz.wav";
        command.Answer = Answer([voice, Card("tracks/track/a", "track", "livre"), Card("x/object/audio", "object", "livre")],
            new() { ["voices/voice/clone"] = secret, ["tracks/track/a"] = secret, ["x/object/audio"] = Path.Combine(root, "minha-voz.wav") }, []);

        var text = await client.GetStringAsync("/api/library");
        Assert.DoesNotContain("minha-voz", text);
        Assert.DoesNotContain("\"hasPicture\":true", text);
        foreach (var id in new[] { "voices/voice/clone", "tracks/track/a", "x/object/audio" })
            Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/api/library/picture?id=" + Uri.EscapeDataString(id))).StatusCode);
    }

    [Fact]
    public async Task SearchPassesTheWordsAsOneArgumentAndKeepsTheOrder()
    {
        command.Answer = """{"ids":["b","a"],"only":"balcão","notice":""}""";
        using var body = JsonDocument.Parse(await client.GetStringAsync("/api/library/search?text=" + Uri.EscapeDataString(" --module balcão ")));
        Assert.Equal(["b", "a"], body.RootElement.GetProperty("ids").EnumerateArray().Select(id => id.GetString()));
        Assert.Equal("--search=--module balcão", command.Arguments[^1]);
        foreach (var text in new[] { "", new string('a', 201) })
            Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync("/api/library/search?text=" + text)).StatusCode);
    }

    [Fact]
    public async Task ABrokenCommandBecomesAMessageForTheUser()
    {
        foreach (var answer in new[] { "Traceback", """{"items":[{}]}""", "[]" })
        {
            command.Answer = answer;
            var response = await client.GetAsync("/api/library");
            Assert.Equal(HttpStatusCode.ServiceUnavailable, response.StatusCode);
            Assert.Contains("library_unavailable", await response.Content.ReadAsStringAsync());
        }
        command.Answer = null;
        using var body = JsonDocument.Parse(await (await client.GetAsync("/api/library")).Content.ReadAsStringAsync());
        var message = body.RootElement.GetProperty("error").GetString();
        Assert.Contains("No module named library", message);
        Assert.Contains("python -m library check", message);
    }

    private static JsonObject Card(string id, string kind, string owner) => new()
    {
        ["id"] = id, ["module"] = id.Split('/')[0], ["kind"] = kind, ["title"] = id, ["summary"] = "", ["tags"] = new JsonArray("a"), ["style"] = "",
        ["owner"] = owner, ["license"] = "CC0-1.0", ["version"] = "", ["source"] = "x.py", ["preview"] = "", ["approval"] = null,
    };

    private static string Answer(JsonObject[] cards, Dictionary<string, string> pictures, Dictionary<string, string> without) => new JsonObject
    {
        ["kinds"] = new JsonObject { ["object"] = "objeto" }, ["items"] = new JsonArray(cards), ["notices"] = new JsonArray("um aviso"),
        ["pictures"] = JsonSerializer.SerializeToNode(pictures), ["without"] = JsonSerializer.SerializeToNode(without),
    }.ToJsonString();

    private sealed class FakeCommand : IExternalProcessRunner
    {
        public string? Answer { get; set; }
        public string[] Arguments { get; private set; } = [];

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            Arguments = arguments.ToArray();
            return Answer is null ? throw new ProcessFailedException(executable, new(1, "", "No module named library")) : Task.FromResult(new ProcessResult(0, Answer, ""));
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) => throw new NotSupportedException();
    }
}
