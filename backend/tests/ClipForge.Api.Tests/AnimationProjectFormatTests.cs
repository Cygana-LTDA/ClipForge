using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Services.Animation;
using ClipForge.Core;
using ClipForge.Core.Animation;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;

namespace ClipForge.Api.Tests;

/// <summary>
/// The video format of a project (docs/index.html#formato-video): read from the current document, settled by the first
/// revision and followed by the GPT/Claude package.
/// </summary>
public sealed class AnimationProjectFormatTests
{
    [Fact]
    public async Task The_format_comes_from_the_current_document_and_never_goes_to_the_project_file()
    {
        using var sandbox = Sandbox();
        var empty = await sandbox.Store.CreateAsync("Vazia", default);
        var tall = await SavedAsync(sandbox, Vertical());
        // A BOM and 1920.0 are valid in the stored bytes and must not hide the size.
        var wide = await SavedAsync(sandbox, [0xEF, 0xBB, 0xBF,
            .. Encoding.UTF8.GetBytes(Encoding.UTF8.GetString(Horizontal()).Replace("\"width\": 1920", "\"width\": 1920.0"))]);
        Assert.Equal(("vertical", "vertical", "horizontal"), (empty.Format, tall.Format, wide.Format));
        Assert.DoesNotContain("format", File.ReadAllText(ProjectFile(sandbox, wide.Id)));

        // A new store, as after a restart: nothing but the documents says it.
        var listed = (await Reopened(sandbox).ListAsync(default)).ToDictionary(project => project.Id, project => project.Format);
        Assert.Equal(("vertical", "vertical", "horizontal"), (listed[empty.Id], listed[tall.Id], listed[wide.Id]));

        // One damaged document does not take the list down.
        File.WriteAllText(Path.Combine(ProjectFolder(sandbox, wide.Id), "revisions", wide.CurrentRevisionId!.Value.ToString("N"), "document.json"), "{");
        Assert.Equal("vertical", (await Reopened(sandbox).ListAsync(default)).Single(project => project.Id == wide.Id).Format);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task A_revision_of_the_other_format_is_refused_and_nothing_is_written(bool horizontal)
    {
        using var sandbox = Sandbox();
        var project = await SavedAsync(sandbox, horizontal ? Horizontal() : Vertical());
        var refused = await Assert.ThrowsAsync<AnimationFormatFixedException>(() =>
            sandbox.Store.SaveRevisionAsync(project.Id, horizontal ? Vertical() : Horizontal(), true, project.CurrentRevisionId, default));
        Assert.Equal(horizontal ? (FrameFormat.Horizontal, FrameFormat.Vertical) : (FrameFormat.Vertical, FrameFormat.Horizontal),
            (refused.Expected, refused.Actual));
        Assert.Single(await sandbox.Store.RevisionsAsync(project.Id, default));
        Assert.Equal(project, await sandbox.Store.RequireProjectAsync(project.Id, default));

        var (status, body) = await ExecuteAsync(AnimationEndpoints.Handle(() => throw refused));
        Assert.Equal((422, "animation.format_fixed"), (status, body["code"]!.GetValue<string>()));
        Assert.Contains("O formato não muda", body["error"]!.GetValue<string>());

        // Its own format goes on being accepted.
        Assert.True((await sandbox.Store.SaveRevisionAsync(project.Id, horizontal ? Horizontal(45) : Vertical(45), false, null, default)).Created);
    }

    [Fact]
    public async Task An_old_project_with_revisions_of_both_sizes_still_opens_and_moves_between_them()
    {
        using var sandbox = Sandbox();
        var project = await SavedAsync(sandbox, Vertical());
        var vertical = project.CurrentRevisionId!.Value;
        // Before the format was fixed the API took a second revision of the other size: written here as it did.
        var (horizontal, document) = (Guid.NewGuid(), Horizontal());
        var saved = await sandbox.Store.RequireRevisionAsync(project.Id, vertical, default);
        var folder = Path.Combine(ProjectFolder(sandbox, project.Id), "revisions", horizontal.ToString("N"));
        Directory.CreateDirectory(folder);
        File.WriteAllBytes(Path.Combine(folder, "document.json"), document);
        File.WriteAllText(Path.Combine(folder, "revision.json"), JsonSerializer.Serialize(
            saved with { Id = horizontal, Number = 2, DocumentSha256 = AnimationSandbox.Sha(document) }, JsonSerializerOptions.Web));

        Assert.Equal("horizontal", (await sandbox.Store.SetCurrentAsync(project.Id, horizontal, false, null, default)).Format);
        Assert.Equal(2, (await sandbox.Store.GetAsync(project.Id, default)).Revisions.Count);
        Assert.Equal(document, await sandbox.Store.ReadDocumentAsync(project.Id, horizontal, default));
        Assert.Equal("vertical", (await sandbox.Store.SetCurrentAsync(project.Id, vertical, false, null, default)).Format);
    }

    [Fact]
    public async Task An_import_of_the_other_format_is_refused_and_the_first_one_settles_it()
    {
        using var sandbox = Sandbox();
        var exchange = Exchange(sandbox);
        var project = await sandbox.Store.CreateAsync("Pacote", default);
        var first = await exchange.ApplyAsync(project.Id, Import(await PackageAsync(exchange, project.Id), Horizontal()), default);
        Assert.Equal((true, "horizontal"), (first.Created, first.Project.Format));

        var file = Import(await PackageAsync(exchange, project.Id), Vertical());
        var preview = await exchange.PreviewAsync(project.Id, file, default);
        Assert.False(preview.Valid);
        Assert.Equal((AnimationImportCodes.FormatMismatch, "/document/width"), (Assert.Single(preview.Issues).Code, preview.Issues[0].Path));
        var refused = await Assert.ThrowsAsync<AnimationFormatFixedException>(() => exchange.ApplyAsync(project.Id, file, default));
        var (status, body) = await ExecuteAsync(AnimationEndpoints.Handle(() => throw refused));
        Assert.Equal((422, "animation.format_fixed", "import.format_mismatch"),
            (status, body["code"]!.GetValue<string>(), body["issues"]![0]!["code"]!.GetValue<string>()));
        Assert.Single(await sandbox.Store.RevisionsAsync(project.Id, default));
    }

    [Fact]
    public async Task The_package_brings_the_measures_and_limits_of_the_project_format()
    {
        using var sandbox = Sandbox();
        var exchange = Exchange(sandbox);
        var wide = await PackageAsync(exchange, (await SavedAsync(sandbox, Horizontal())).Id);
        var format = wide["format"]!.AsObject();
        Assert.Equal((1920, 1080, 36_000, 800), (format["width"]!.GetValue<int>(), format["height"]!.GetValue<int>(),
            format["maxDurationFrames"]!.GetValue<int>(), wide["limits"]!["maxScenes"]!.GetValue<int>()));
        Assert.Equal(96, format["textArea"]!["left"]!.GetValue<int>());
        Assert.False(format.ContainsKey("horizontal") || format.ContainsKey("reelsWarningFrames"));
        Assert.Contains(wide["instructions"]!.AsArray(), line => line!.GetValue<string>().StartsWith("A peça é horizontal", StringComparison.Ordinal));
        Assert.DoesNotContain(wide["instructions"]!.AsArray(), line => line!.GetValue<string>().Contains("vertical", StringComparison.Ordinal));
        Assert.Null(wide["brief"]);

        // Same measures for the vertical and for the project not settled yet, but only the second still lets the brief choose.
        foreach (var (id, line) in new[]
        {
            ((await SavedAsync(sandbox, Vertical())).Id, "A peça é vertical (format.width × format.height) e o formato é fixo"),
            ((await sandbox.Store.CreateAsync("Vazia", default)).Id, "A peça é vertical (format.width × format.height), salvo se o brief pedir horizontal"),
        })
        {
            var tall = await PackageAsync(exchange, id);
            Assert.Equal(["documentContract", "documentVersion", "acceptedDocumentVersions", "width", "height", "fps", "maxDurationFrames",
                "reelsWarningFrames", "horizontal"], tall["format"]!.AsObject().Select(pair => pair.Key));
            Assert.Equal((1080, 5400, 120), (tall["format"]!["width"]!.GetValue<int>(), tall["format"]!["maxDurationFrames"]!.GetValue<int>(),
                tall["limits"]!["maxScenes"]!.GetValue<int>()));
            Assert.StartsWith(line, Assert.Single(tall["instructions"]!.AsArray(),
                item => item!.GetValue<string>().StartsWith("A peça é", StringComparison.Ordinal))!.GetValue<string>());
        }
    }

    private static AnimationSandbox Sandbox()
    {
        var sandbox = new AnimationSandbox();
        var path = Path.Combine(sandbox.RepositoryRoot, "animation", "dist", "animation.manifest.json");
        File.WriteAllText(path, File.ReadAllText(path).Replace("""{ "width": 1080, "height": 1920 }""",
            """{ "width": 1080, "height": 1920 }, { "width": 1920, "height": 1080 }"""));
        return sandbox;
    }

    private static AnimationStore Reopened(AnimationSandbox sandbox) =>
        new(sandbox.Paths, new AnimationContextBuilder(sandbox.Tools, sandbox.Narrations));

    private static AnimationExchange Exchange(AnimationSandbox sandbox) =>
        new(sandbox.Store, sandbox.Tools, new AnimationContextBuilder(sandbox.Tools, sandbox.Narrations), sandbox.Narrations);

    private static async Task<AnimationProject> SavedAsync(AnimationSandbox sandbox, byte[] document) =>
        (await sandbox.Store.SaveRevisionAsync((await sandbox.Store.CreateAsync("Peça", default)).Id, document, false, null, default)).Project;

    private static byte[] Vertical(int frames = 30) => AnimationSandbox.Document(frames);

    private static byte[] Horizontal(int frames = 30) => Encoding.UTF8.GetBytes(AnimationSandbox.DocumentText(frames)
        .Replace("\"version\": 1, \"width\": 1080, \"height\": 1920", "\"version\": 2, \"width\": 1920, \"height\": 1080"));

    private static async Task<JsonNode> PackageAsync(AnimationExchange exchange, Guid project) =>
        JsonNode.Parse(await exchange.ExportPackageAsync(project, new("pt-BR"), default))!;

    private static byte[] Import(JsonNode package, byte[] document) => Encoding.UTF8.GetBytes(
        "{ \"contract\": \"clipforge.animation-import\", \"version\": 1, \"basis\": " + package["basis"]!.ToJsonString() +
        ", \"document\": " + Encoding.UTF8.GetString(document) + " }");

    private static string ProjectFolder(AnimationSandbox sandbox, Guid id) =>
        Path.Combine(sandbox.Paths.Root, "animation", "projects", id.ToString("N"));

    private static string ProjectFile(AnimationSandbox sandbox, Guid id) => Path.Combine(ProjectFolder(sandbox, id), "project.json");

    private static async Task<(int Status, JsonObject Body)> ExecuteAsync(Task<IResult> pending)
    {
        var result = await pending;
        var context = new DefaultHttpContext { RequestServices = new ServiceCollection().AddLogging().BuildServiceProvider() };
        using var body = new MemoryStream();
        context.Response.Body = body;
        await result.ExecuteAsync(context);
        return (context.Response.StatusCode, JsonNode.Parse(Encoding.UTF8.GetString(body.ToArray()))!.AsObject());
    }
}
