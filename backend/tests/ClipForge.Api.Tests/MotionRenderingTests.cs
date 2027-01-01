using System.Text;
using System.Text.Json;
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

    [RepositoryFact]
    public void Brand_font_maps_cover_the_ordinal_and_name_what_they_lack()
    {
        var tools = new MotionTools(Sandbox.Root()!);
        var urbanist = MotionFontCoverage.Codepoints(tools.FontFile("Urbanist")!);
        var exo = MotionFontCoverage.Codepoints(tools.FontFile("Exo 2")!);
        // «º» exists in both fonts: in Urbanist it is drawn as a raised o without the underline.
        foreach (var code in new[] { 'º', 'ª', 'ç', 'Ã', '°', '•', '—', '“' })
        {
            Assert.Contains(code, urbanist);
            Assert.Contains(code, exo);
        }
        Assert.DoesNotContain(0x2116, urbanist); // №
        Assert.Contains(0x2116, exo);
    }

    [RepositoryFact]
    public void Urbanist_ordinals_drawn_as_plain_letters_block_the_render()
    {
        var tools = new MotionTools(Sandbox.Root()!);
        // «5º LUGAR» came out as «5o LUGAR» in the IRISAC carousel of 10/12/2026: the glyph exists but is an «o».
        var ranking = Document([Text("Ranking", "Urbanist", "5º LUGAR\n1ª vez")], []);
        Assert.Equal([("Ranking", "Urbanist", "º", "o"), ("Ranking", "Urbanist", "ª", "a")],
            MotionFontCoverage.Find(ranking, tools).Select(glyph => (glyph.Layer, glyph.Family, glyph.Character, glyph.DrawnAs)));
        var error = Assert.Throws<ArgumentException>(() => MotionFontCoverage.Require(ranking, tools));
        Assert.StartsWith("Render bloqueado: a camada “Ranking” usa «º» (U+00BA), «ª» (U+00AA), que a fonte “Urbanist” desenha como «o», «a» comum", error.Message);

        // Exo 2 draws real raised ordinals.
        Assert.Empty(MotionFontCoverage.Find(Document([Text("Ranking", "Exo 2", "5º LUGAR\n1ª vez")], []), tools));
    }

    [RepositoryFact]
    public async Task Missing_glyph_blocks_export_and_frame_before_any_job_or_chromium()
    {
        using var sandbox = new Sandbox();
        var store = sandbox.Store();
        var renderer = sandbox.Renderer(store);
        var tools = new MotionTools(Sandbox.Root()!);
        var ranking = Text("Ranking", "Urbanist", "QUINTO LUGAR\nTOP 1 · ç");
        var project = await store.CreateAsync("Glifos", Document([ranking], []), default);
        Assert.Empty(MotionFontCoverage.Find((await store.GetAsync(project.Project.Id, default)).Document, tools));

        // Urbanist has the arrow but not the numero sign; Exo 2 is the other way round. The rocket is in neither.
        var broken = Document([ranking, Text("Selo", "Urbanist", "№ 1 → 🚀"), Text("Título", "Exo 2", "№ 1 → topo")], []);
        var saved = await store.SaveAsync(project.Project.Id, project.Project.RevisionId, broken, default);
        Assert.Equal([("Selo", "Urbanist", "№"), ("Selo", "Urbanist", "🚀"), ("Título", "Exo 2", "→")],
            MotionFontCoverage.Find(broken, tools).Select(glyph => (glyph.Layer, glyph.Family, glyph.Character)));

        var error = await Assert.ThrowsAsync<ArgumentException>(() => renderer.CreateAsync(project.Project.Id, saved.Project.RevisionId, default));
        Assert.StartsWith("Render bloqueado: a camada “Selo” usa «№» (U+2116), «🚀» (U+1F680), que não existem na fonte “Urbanist”", error.Message);
        Assert.Contains("camada “Título” usa «→» (U+2192), que não existe na fonte “Exo 2”", error.Message);
        Assert.Equal(0, await sandbox.JobCountAsync());
        error = await Assert.ThrowsAsync<ArgumentException>(() => renderer.RenderFrameAsync(project.Project.Id, saved.Project.RevisionId, 0, default));
        Assert.Contains("«№»", error.Message);

        // Arial is the system font and is not checked: the browser draws it as before.
        var arial = Document([Text("Selo", null, "№ 1 → topo")], []);
        Assert.Empty(MotionFontCoverage.Find(arial, tools));
    }

    [RendererFact]
    public async Task Alpha_colors_inner_outlines_and_letter_spacing_paint_as_documented()
    {
        using var sandbox = new Sandbox();
        var store = sandbox.Store();
        var renderer = sandbox.Renderer(store);
        MotionLayer Pill(string name, int y, double? spacing) => new(Guid.NewGuid(), name, "pill", 0, 30, 1000, 200, "#be1622", 540, 60,
            "HHHH", null, 0, [new(0, 40, y, 1, 1, "linear")], FontFamily: "Exo 2", FontWeight: 800, Align: "center",
            Color: "#ffffff", Padding: 30, LetterSpacing: spacing);
        MotionLayer Shape(string name, int x, int size, int radius, string fill, string stroke, int width) =>
            new(Guid.NewGuid(), name, "shape", 0, 30, size, size, fill, radius, 48, null, null, 0, [new(0, x, 700, 1, 1, "linear")],
                StrokeColor: stroke, StrokeWidth: width);
        var layers = new[]
        {
            Pill("Sem espaço", 100, null), Pill("Espaçada", 300, 50),
            Shape("Vidro", 100, 400, 0, "#ff000080", "#00ff00", 20),
            Shape("Moldura", 600, 400, 200, "#ffffff", "#00ff00", 10),
        };
        var project = await store.CreateAsync("Estilos", Document([], []), default);
        var document = Document(layers, []);
        document.Scenes![0] = document.Scenes[0] with { Background = "#0000ff" };
        var saved = await store.SaveAsync(project.Project.Id, project.Project.RevisionId, document, default);
        var png = await renderer.RenderFrameAsync(project.Project.Id, saved.Project.RevisionId, 5, default);
        var rgb = await sandbox.RgbAsync(png);
        byte[] At(int x, int y) => rgb.AsSpan((y * 1080 + x) * 3, 3).ToArray();
        string Show(byte[] pixel) => string.Join(',', pixel);

        // Half-transparent red over the blue scene, and an opaque green band 20 px wide inside its edge.
        var glass = At(300, 900);
        Assert.True(Math.Abs(glass[0] - 128) <= 3 && glass[1] <= 3 && Math.Abs(glass[2] - 127) <= 3, $"blended fill ({Show(glass)})");
        Assert.Equal("0,255,0", Show(At(105, 900)));
        Assert.Equal("0,255,0", Show(At(118, 900)));
        var inner = At(125, 900);
        Assert.True(Math.Abs(inner[0] - 128) <= 3, $"fill after the outline ({Show(inner)})");
        Assert.Equal("0,0,255", Show(At(95, 900)));
        // The outline follows the corner radius: the corner itself stays background.
        Assert.Equal("0,0,255", Show(At(603, 703)));
        Assert.Equal("0,255,0", Show(At(604, 900)));
        Assert.Equal("0,255,0", Show(At(800, 705)));
        Assert.Equal("255,255,255", Show(At(800, 900)));

        // Each pill row: red extent of the pill and white extent of the text, on the middle of the capitals.
        (int Left, int Right, int InkLeft, int InkRight) Row(int y)
        {
            var red = Enumerable.Range(0, 1080).Where(x => At(x, y) is [> 150, < 80, < 80]).ToArray();
            var white = Enumerable.Range(0, 1080).Where(x => At(x, y) is [> 200, > 200, > 200]).ToArray();
            return (red.Min(), red.Max(), white.Min(), white.Max());
        }
        var plain = Row(200);
        var spaced = Row(400);
        // Four letters have three gaps: the pill grows by exactly 3 × 50 px, with no trailing gap.
        Assert.InRange(spaced.Right - spaced.Left - (plain.Right - plain.Left), 148, 152);
        Assert.InRange(spaced.InkRight - spaced.InkLeft - (plain.InkRight - plain.InkLeft), 148, 152);
        // The text stays centered on the pill as without spacing, and the pill stays centered in its box (540).
        int Offset((int Left, int Right, int InkLeft, int InkRight) row) => row.InkLeft - row.Left - (row.Right - row.InkRight);
        Assert.InRange(Offset(spaced) - Offset(plain), -2, 2);
        Assert.InRange(spaced.Left + spaced.Right - 1080, -3, 3);
    }

    /// <summary>A machine that pulled the module and did not install it: Node only says that a module was not found.</summary>
    [Fact]
    public async Task Without_the_installation_the_answer_is_the_command_that_installs_it()
    {
        using var sandbox = new Sandbox();
        var tools = new MotionTools(Path.Combine(sandbox.Folder, "machine"));
        Directory.CreateDirectory(Path.GetDirectoryName(tools.Renderer)!);
        foreach (var file in new[] { tools.Renderer, tools.Compositor, tools.SvgRasterizer }) await System.IO.File.WriteAllTextAsync(file, "");
        var store = sandbox.Store(tools);
        var saved = (await store.CreateAsync("Sem instalar", Document([Text("Título", null, "Oi")], []), default)).Project;
        const string command = "npm install --prefix carousel";
        Assert.EndsWith(command, (await Assert.ThrowsAsync<MotionNotInstalledException>(
            () => sandbox.Renderer(store, tools).RenderFrameAsync(saved.Id, saved.RevisionId, 0, default))).Message);
        Assert.EndsWith(command, (await Assert.ThrowsAsync<MotionNotInstalledException>(
            () => store.ImportAsync(saved.Id, File("selo.svg", "<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10'/>"), default))).Message);
    }

    [RendererFact]
    public async Task Documents_without_the_new_fields_paint_the_same_pixels_as_the_previous_painter()
    {
        using var sandbox = new Sandbox();
        var tools = new MotionTools(Sandbox.Root()!);
        var baseline = Path.Combine(tools.Root, "backend", "tests", "ClipForge.Api.Tests", "Fixtures", "motion-canvas-b0ac54a.mjs");
        var pill = new MotionLayer(Guid.NewGuid(), "Pílula", "pill", 0, 30, 1000, 300, "#be1622", 540, 90, "PEÇA C e uma linha longa que quebra", null, 0,
            [new(0, 40, 300, 0.4, 0, "linear"), new(20, 40, 300, 1, 1, "ease-out")], AnchorX: 0.5, AnchorY: 0.5, FontFamily: "Exo 2",
            FontWeight: 800, Align: "center", Color: "#ffffff", Padding: 40);
        var title = new MotionLayer(Guid.NewGuid(), "Título", "text", 0, 30, 900, 400, "#f5f5f5", 0, 96, "5º LUGAR\nNº 1 da região", null, 0,
            [new(0, 90, 700, 1, 1, "linear")], FontFamily: "Urbanist", FontWeight: 900, Align: "center");
        var right = new MotionLayer(Guid.NewGuid(), "Nota", "text", 0, 30, 500, 300, "#ffd400", 12, 44, "Texto em Arial à direita com quebra", null, 0,
            [new(0, 500, 1100, 1, 0.7, "linear")], Align: "right");
        var card = new MotionLayer(Guid.NewGuid(), "Cartão", "shape", 0, 30, 800, 500, "#14204c", 48, 48, null, null, 0,
            [new(0, 140, 650, 0.9, 1, "ease-in-out")], AnchorX: 0.5, AnchorY: 0.5);
        var document = Document([card, title, pill], [right, card with { Id = Guid.NewGuid() }]) with { Width = null, Height = null };
        var input = Path.Combine(sandbox.Folder, "input.json");
        await MotionStore.WriteAsync(input, new MotionRenderInput(document, [],
            [new("Exo 2", tools.FontFile("Exo 2")!), new("Urbanist", tools.FontFile("Urbanist")!)]), default);

        async Task<string> Paint(string painter, string name)
        {
            var output = Path.Combine(sandbox.Folder, name);
            await sandbox.Runner.RunAsync("node", [tools.Renderer, painter, input, output, "--frames", "10,25,33,45"], default, tools.Root);
            return output;
        }
        var before = await Paint(baseline, "antes");
        var after = await Paint(tools.Compositor, "depois");
        foreach (var frame in new[] { 10, 25, 33, 45 })
        {
            var old = await sandbox.RgbAsync(Path.Combine(before, $"frame-{frame}.png"));
            var current = await sandbox.RgbAsync(Path.Combine(after, $"frame-{frame}.png"));
            Assert.True(old.Length == 1080 * 1920 * 3 && old.AsSpan().SequenceEqual(current), $"frame {frame} changed");
        }
    }

    [Theory, AsksAgain(JobKinds.MotionRender)]
    public async Task A_video_that_was_given_up_can_be_asked_again(string kind)
    {
        using var sandbox = new Sandbox();
        var store = sandbox.Store();
        var project = (await store.CreateAsync("Desistiu", Document([], []), default)).Project;
        var renderer = sandbox.Renderer(store);
        await JobTestSupport.AskAgainAsync(kind, sandbox.Factory, async () => (await renderer.CreateAsync(project.Id, project.RevisionId, default)).Id);
    }

    private static MotionLayer Text(string name, string? family, string text) => new(Guid.NewGuid(), name, "text", 0, 30, 900, 300,
        "#ffffff", 0, 96, text, null, 0, [new(0, 90, 300, 1, 1, "linear")], FontFamily: family);

    private static MotionDocument Document(MotionLayer[] first, MotionLayer[] second) => new(MotionDocument.ContractName, 2, 60, "#111111", [],
        [new(Guid.NewGuid(), "Capa", 30, "#202020", first, "cut", 0), new(Guid.NewGuid(), "Resposta", 30, "#0000ff", second, "slide", 8)],
        Width: 1080, Height: 1350);

    private static FormFile File(string name, string content)
    {
        var bytes = Encoding.UTF8.GetBytes(content);
        return new FormFile(new MemoryStream(bytes), 0, bytes.Length, "file", name);
    }

    /// <summary>Needs the brand-kit fonts of the repository, but neither Chromium nor Node.</summary>
    private sealed class RepositoryFactAttribute : FactAttribute
    {
        public RepositoryFactAttribute()
        {
            if (Sandbox.Root() is null) Skip = "Requer a raiz do repositório com os kits de marca.";
        }
    }

    private sealed class RendererFactAttribute : FactAttribute
    {
        public RendererFactAttribute()
        {
            if (Sandbox.Root() is not { } root || Sandbox.Chrome(root) is null ||
                !Directory.Exists(Path.Combine(root, "carousel", "node_modules", "puppeteer-core")))
                Skip = "Requer Node, Chrome/Edge e puppeteer-core em carousel/.";
        }
    }

    private sealed class Sandbox : IDisposable
    {
        private readonly string folder = Directory.CreateTempSubdirectory("clipforge-motion-render-").FullName;
        private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);
        private readonly TestDatabase factory;
        public IDbContextFactory<AppDbContext> Factory => factory;
        public MediaService Media { get; }
        public ProcessRunner Runner => runner;
        public string Folder => folder;

        public Sandbox()
        {
            Media = new MediaService(runner);
            factory = TestDatabase.New(Path.Combine(folder, "test.db"));
        }

        public MotionStore Store(MotionTools? tools = null) => new(new AppPaths(Path.Combine(folder, "data")), runner, tools ?? new MotionTools(Root()!));
        public MotionRendering Renderer(MotionStore store, MotionTools? tools = null) =>
            new(store, factory, runner, Media, tools ?? new MotionTools(Root()!), new DownloadProgressStore());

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

        public async Task<int> JobCountAsync()
        {
            await using var db = factory.CreateDbContext();
            return await db.Jobs.CountAsync();
        }

        /// <summary>Raw RGB bytes of a PNG, row by row.</summary>
        public async Task<byte[]> RgbAsync(string image)
        {
            var raw = Path.Combine(folder, Guid.NewGuid().ToString("N") + ".rgb");
            await runner.RunAsync("ffmpeg", ["-v", "error", "-i", image, "-f", "rawvideo", "-pix_fmt", "rgb24", raw], default);
            return await System.IO.File.ReadAllBytesAsync(raw);
        }

        public static string? Root() => RepositoryRoot.Find();

        /// <summary>The browser motion.cjs would open, by the same list.</summary>
        public static string? Chrome(string root)
        {
            using var list = JsonDocument.Parse(System.IO.File.ReadAllText(Path.Combine(root, "media", "browsers.json")));
            return list.RootElement.GetProperty("paths").EnumerateArray().Select(path => path.GetString())
                .Prepend(Environment.GetEnvironmentVariable("CHROME_PATH"))
                .FirstOrDefault(path => path is not null && System.IO.File.Exists(path));
        }

        public void Dispose()
        {
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
        }
    }
}
