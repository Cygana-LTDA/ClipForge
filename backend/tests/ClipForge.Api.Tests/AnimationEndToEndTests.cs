using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The real path: Node renderer, chrome-headless-shell and FFmpeg render a 2.5 s <c>basic.title-card</c> draft, the API
/// probes and promotes it, and a second render of the same document must give identical frame hashes. Opt-in
/// (<c>CLIPFORGE_ANIMATION_E2E=1</c>): it uses the GPU and five browsers, which would disturb measurements running on the
/// machine. Skipped as well when the bundle, the renderer dependencies or the headless-shell are missing.
/// </summary>
public sealed class AnimationEndToEndTests
{
    [AnimationEndToEndFact]
    [Trait("Category", "Render")]
    public async Task A_title_card_draft_renders_probes_and_repeats_identically()
    {
        var root = AnimationEndToEndFactAttribute.Root()!;
        var folder = Directory.CreateTempSubdirectory("clipforge-animation-e2e-").FullName;
        try
        {
            var runner = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
            var tools = new AnimationTools(root, new AnimationToolsOptions(), runner);
            var paths = new AppPaths(Path.Combine(folder, "data"));
            var factory = new AnimationSandbox.TestDbFactory(new DbContextOptionsBuilder<AppDbContext>()
                .UseSqlite("Data Source=" + Path.Combine(folder, "e2e.db") + ";Pooling=False").Options);
            await using (var db = factory.CreateDbContext()) await db.Database.EnsureCreatedAsync();
            var store = new AnimationStore(paths, new AnimationContextBuilder(tools, new FakeNarrationSource()));
            var renderer = new AnimationRendering(store, tools, factory, runner, new AnimationRendererProcess(NullLogger<AnimationRendererProcess>.Instance),
                new DownloadProgressStore());
            var document = Encoding.UTF8.GetBytes("""
                {"contract":"clipforge.animation-document","version":1,"width":1080,"height":1920,"fps":30,"brand":"pixel",
                 "scenes":[{"id":"a0000000-0000-4000-8000-000000000001","name":"Título","kind":"template",
                   "template":{"id":"basic.title-card","version":1},"timing":{"durationFrames":75},
                   "props":{"title":"Teste de ponta a ponta"}}]}
                """);

            async Task<(Guid Job, Guid Project, Guid Revision)> RenderAsync()
            {
                var project = await store.CreateAsync("E2E", default);
                var revision = (await store.SaveRevisionAsync(project.Id, document, false, null, default)).Revision;
                var job = await renderer.CreateAsync(project.Id, revision.Id, "draft", default);
                await renderer.ProcessAsync(job.Id, default);
                await using var db = factory.CreateDbContext();
                (await db.Jobs.SingleAsync(item => item.Id == job.Id)).Status = JobStatus.Completed;
                await db.SaveChangesAsync();
                return (job.Id, project.Id, revision.Id);
            }

            var first = await RenderAsync();
            var status = (await renderer.GetStatusAsync(first.Job, default))!;
            var probe = status.Output!.Probe;
            Assert.Equal(("h264", 720, 1280, 75L, "30/1", 0), (probe.VideoCodec, probe.Width, probe.Height, probe.Frames, probe.FrameRate, probe.AudioStreams));
            Assert.Equal(2.5, probe.DurationSeconds, 0.05);
            Assert.Equal("bt709", probe.ColorPrimaries);

            var second = await RenderAsync();
            static JsonNode Frames(string file) => JsonNode.Parse(File.ReadAllText(file))!["frames"]!;
            Assert.True(JsonNode.DeepEquals(Frames((await renderer.GetFrameHashesAsync(first.Job, default))!),
                Frames((await renderer.GetFrameHashesAsync(second.Job, default))!)), "Os frame-hashes de dois renders da mesma revisão diferem.");

            var frames = await renderer.RenderFramesAsync(first.Project, first.Revision, [0, 37, 74], default);
            Assert.Equal(3, frames.Count);
            var (sheet, tiles) = await renderer.ContactSheetAsync(first.Project, first.Revision, 3, default);
            Assert.Equal([0, 37, 74], tiles.Select(tile => tile.Frame));
            Assert.True(new FileInfo(sheet).Length > 1000);
        }
        finally
        {
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            await AnimationRendering.DeleteDirectoryAsync(folder);
        }
    }
}

internal sealed class AnimationEndToEndFactAttribute : FactAttribute
{
    public AnimationEndToEndFactAttribute()
    {
        if (Environment.GetEnvironmentVariable("CLIPFORGE_ANIMATION_E2E") != "1")
            Skip = "Opt-in: defina CLIPFORGE_ANIMATION_E2E=1 (usa GPU e o chrome-headless-shell).";
        else if (Root() is not { } root ||
            !File.Exists(Path.Combine(root, "animation", "dist", "runtime", "index.html")) ||
            !Directory.Exists(Path.Combine(root, "animation", "render", "node_modules", "puppeteer-core")) ||
            !File.Exists(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".cache", "clipforge", "chrome-headless-shell",
                "chrome-headless-shell", $"win64-{AnimationTools.BrowserVersion}", "chrome-headless-shell-win64", "chrome-headless-shell.exe")))
            Skip = "Requer animation/dist, animation/render/node_modules e o chrome-headless-shell (scripts/setup-animation.ps1).";
    }

    public static string? Root()
    {
        for (var directory = new DirectoryInfo(AppContext.BaseDirectory); directory is not null; directory = directory.Parent)
            if (File.Exists(Path.Combine(directory.FullName, "ClipForge.slnx"))) return directory.FullName;
        return null;
    }
}
