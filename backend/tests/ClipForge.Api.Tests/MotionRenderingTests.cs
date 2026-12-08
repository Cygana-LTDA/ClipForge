using System.Text;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Motion;
using ClipForge.Core;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>Runs the real Chromium renderer: a 4:5 feed carousel with a brand font, an SVG logo and per-scene cards.</summary>
public sealed class MotionRenderingTests
{
    private const string Logo = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect width="200" height="100" fill="#00ff00"/></svg>""";

    [RendererFact]
    public async Task Feed_carousel_renders_at_4x5_with_one_card_per_scene_and_a_frame_preview()
    {
        using var sandbox = new Sandbox();
        var store = sandbox.Store();
        var renderer = sandbox.Renderer(store);
        var project = await store.CreateAsync("Feed", Document([], []), default);
        var logo = await store.ImportAsync(project.Project.Id, File("logo.svg", Logo), default);
        Assert.Equal(("image", "image/png", "logo.svg"), (logo.Kind, logo.ContentType, logo.Name));

        var image = new MotionLayer(Guid.NewGuid(), "Logo", "image", 0, 30, 400, 200, "#000000", 0, 88, null, logo.Id, 0,
            [new(0, 340, 1000, 1, 1, "linear")]);
        var pill = new MotionLayer(Guid.NewGuid(), "Pílula", "pill", 0, 30, 1000, 300, "#be1622", 540, 90, "PEÇA C", null, 0,
            [new(0, 40, 525, 1, 1, "linear")], AnchorX: 0.5, AnchorY: 0.5, FontFamily: "Exo 2", FontWeight: 800,
            Align: "center", Color: "#ffffff");
        var saved = await store.SaveAsync(project.Project.Id, project.Project.RevisionId, Document([image, pill], []), default);

        var job = await renderer.CreateAsync(project.Project.Id, saved.Project.RevisionId, default);
        await renderer.ProcessAsync(job.Id, default);
        await sandbox.CompleteAsync(job.Id);

        var output = await renderer.GetOutputAsync(job.Id, default);
        var probe = await sandbox.Media.ProbeAsync(output!, default);
        Assert.Equal((1080, 1350, 60), (probe.Width, probe.Height, (int)Math.Round(probe.DurationSeconds * 30)));
        var cards = await renderer.GetCardsAsync(job.Id, default);
        Assert.Equal([(1, "Capa", 30), (2, "Resposta", 30)], cards!.Select(card => (card.Index, card.Name, card.DurationFrames)));
        foreach (var card in cards)
        {
            var file = await sandbox.Media.ProbeAsync((await renderer.GetCardFileAsync(job.Id, card.Index, false, default))!, default);
            Assert.Equal((1080, 1350, false), (file.Width, file.Height, file.HasAudio));
            Assert.Equal(1.0, file.DurationSeconds, 0.05);
            Assert.NotNull(await renderer.GetCardFileAsync(job.Id, card.Index, true, default));
        }
        Assert.Null(await renderer.GetCardFileAsync(job.Id, 3, false, default));

        // The second card enters with a slide in the full video but starts clean, on its own background.
        var cardStart = await sandbox.PixelAsync((await renderer.GetCardFileAsync(job.Id, 2, false, default))!, 0, 1075, 5);
        Assert.True(cardStart[2] > 200 && cardStart[0] < 40, $"card 2 must open on its own blue background ({string.Join(',', cardStart)})");
        var fullStart = await sandbox.PixelAsync(output!, 30, 1075, 5);
        Assert.True(fullStart[2] < 60, $"the full video still slides in from the previous card ({string.Join(',', fullStart)})");

        // The SVG logo and the pill keep their places on the native 4:5 frame.
        var green = await sandbox.PixelAsync(output!, 10, 540, 1100);
        Assert.True(green[1] > 200 && green[0] < 60, $"rasterized SVG logo ({string.Join(',', green)})");
        var red = await sandbox.PixelAsync(output!, 10, 540, 605); // top padding band of the pill, above the text
        Assert.True(red[0] > 150 && red[1] < 60, $"pill background centered by its anchor ({string.Join(',', red)})");

        Assert.Equal(job.Id, (await renderer.CreateAsync(project.Project.Id, saved.Project.RevisionId, default)).Id);
        var frame = await renderer.RenderFrameAsync(project.Project.Id, saved.Project.RevisionId, 10, default);
        var still = await sandbox.Media.ProbeAsync(frame, default);
        Assert.Equal((1080, 1350), (still.Width, still.Height));
        await Assert.ThrowsAsync<ArgumentException>(() => renderer.RenderFrameAsync(project.Project.Id, saved.Project.RevisionId, 60, default));

        // An export finished before cards existed is replaced instead of reused.
        Directory.Delete(Path.Combine(Path.GetDirectoryName(output!)!, "cards"), true);
        Assert.NotEqual(job.Id, (await renderer.CreateAsync(project.Project.Id, saved.Project.RevisionId, default)).Id);
    }

    [RendererFact]
    public async Task Invalid_svg_is_rejected_without_leaving_an_asset()
    {
        using var sandbox = new Sandbox();
        var store = sandbox.Store();
        var project = await store.CreateAsync("SVG", Document([], []), default);
        var error = await Assert.ThrowsAsync<ArgumentException>(() =>
            store.ImportAsync(project.Project.Id, File("sem-tamanho.svg", """<svg xmlns="http://www.w3.org/2000/svg"/>"""), default));
        Assert.Contains("SVG", error.Message);
        Assert.Empty(await store.AssetsAsync(project.Project.Id, default));
    }

    private static MotionDocument Document(MotionLayer[] first, MotionLayer[] second) => new(MotionDocument.ContractName, 2, 60, "#111111", [],
        [new(Guid.NewGuid(), "Capa", 30, "#202020", first, "cut", 0), new(Guid.NewGuid(), "Resposta", 30, "#0000ff", second, "slide", 8)],
        Width: 1080, Height: 1350);

    private static FormFile File(string name, string content)
    {
        var bytes = Encoding.UTF8.GetBytes(content);
        return new FormFile(new MemoryStream(bytes), 0, bytes.Length, "file", name);
    }

    private sealed class RendererFactAttribute : FactAttribute
    {
        public RendererFactAttribute()
        {
            if (Sandbox.Root() is not { } root || Sandbox.Chrome() is null ||
                !Directory.Exists(Path.Combine(root, "skills", "clipforge-vertical-ad", "renderer", "node_modules", "puppeteer-core")))
                Skip = "Requer Node, Chrome/Edge e puppeteer-core no renderer.";
        }
    }

    private sealed class Sandbox : IDisposable
    {
        private readonly string folder = Directory.CreateTempSubdirectory("clipforge-motion-render-").FullName;
        private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);
        private readonly Factory factory;
        public MediaService Media { get; }

        public Sandbox()
        {
            Media = new MediaService(runner);
            factory = new(new DbContextOptionsBuilder<AppDbContext>()
                .UseSqlite("Data Source=" + Path.Combine(folder, "test.db") + ";Pooling=False").Options);
            using var db = factory.CreateDbContext();
            db.Database.EnsureCreated();
        }

        public MotionStore Store() => new(new AppPaths(Path.Combine(folder, "data")), runner, new MotionTools(Root()!));
        public MotionRendering Renderer(MotionStore store) =>
            new(store, factory, runner, Media, new MotionTools(Root()!), new DownloadProgressStore());

        public async Task CompleteAsync(Guid id)
        {
            await using var db = factory.CreateDbContext();
            var job = await db.Jobs.SingleAsync(job => job.Id == id);
            job.Status = JobStatus.Completed;
            await db.SaveChangesAsync();
        }

        public async Task<byte[]> PixelAsync(string video, int frame, int x, int y)
        {
            // Convert before cropping: a 1×1 crop at an odd offset is invalid on subsampled yuv420p.
            var raw = Path.Combine(folder, Guid.NewGuid().ToString("N") + ".rgb");
            await runner.RunAsync("ffmpeg", ["-v", "error", "-i", video, "-vf", $"select=eq(n\\,{frame}),format=rgb24,crop=1:1:{x}:{y}",
                "-frames:v", "1", "-f", "rawvideo", raw], default);
            return await System.IO.File.ReadAllBytesAsync(raw);
        }

        public static string? Root()
        {
            for (var directory = new DirectoryInfo(AppContext.BaseDirectory); directory is not null; directory = directory.Parent)
                if (System.IO.File.Exists(Path.Combine(directory.FullName, "ClipForge.slnx"))) return directory.FullName;
            return null;
        }

        public static string? Chrome() => new[]
        {
            Environment.GetEnvironmentVariable("CHROME_PATH"),
            "C:/Program Files/Google/Chrome/Application/chrome.exe",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
            "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
            "/usr/bin/chromium", "/usr/bin/google-chrome",
        }.FirstOrDefault(path => path is not null && System.IO.File.Exists(path));

        public void Dispose()
        {
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
        }

        private sealed class Factory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
        {
            public AppDbContext CreateDbContext() => new(options);
        }
    }
}
