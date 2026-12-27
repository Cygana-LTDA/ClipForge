using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Core.Animation;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

/// <summary>
/// A throwaway repository for the animation API: a built runtime bundle, a small manifest with a local font, a fake
/// headless-shell and fake FFmpeg paths, and a SQLite database. The renderer and ffprobe are simulated by
/// <see cref="FakeAnimationProcesses"/>, so nothing here needs Node, Chromium or FFmpeg.
/// </summary>
internal sealed class AnimationSandbox : IDisposable
{
    public string Folder { get; } = Directory.CreateTempSubdirectory("clipforge-animation-").FullName;
    public string RepositoryRoot => Path.Combine(Folder, "repo");
    public FakeAnimationProcesses Processes { get; } = new();
    public AppPaths Paths { get; }
    public AnimationTools Tools { get; }
    public FakeNarrationSource Narrations { get; } = new();
    public AnimationStore Store { get; }
    public DownloadProgressStore Progress { get; } = new();
    public TestDbFactory Factory { get; }
    public AnimationRendering Renderer { get; }

    /// <summary>Made once for the process: creating every table again was a good part of the time of each test.</summary>
    private static readonly Lazy<byte[]> EmptyDatabase = new(() =>
    {
        var folder = Directory.CreateTempSubdirectory("clipforge-animation-db-").FullName;
        try
        {
            var path = Path.Combine(folder, "empty.db");
            using (var db = new AppDbContext(new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={path};Pooling=False").Options)) db.Database.EnsureCreated();
            return File.ReadAllBytes(path);
        }
        finally { Directory.Delete(folder, true); }
    });

    public AnimationSandbox(Action<DbContextOptionsBuilder<AppDbContext>>? configure = null)
    {
        Directory.CreateDirectory(RepositoryRoot);
        Write("animation/render/cli.mjs", "// fake");
        Directory.CreateDirectory(Path.Combine(RepositoryRoot, "animation", "render", "node_modules", "puppeteer-core"));
        WriteRuntime("console.log('runtime');");
        Write("fonts/test.ttf", "font bytes");
        WriteManifest();
        WriteBrandGuides();
        var browser = Path.Combine(Folder, "browser", "chrome-headless-shell", $"win64-{AnimationTools.BrowserVersion}", "chrome-headless-shell-win64",
            "chrome-headless-shell.exe");
        Directory.CreateDirectory(Path.GetDirectoryName(browser)!);
        File.WriteAllText(browser, "browser");
        Directory.CreateDirectory(Path.Combine(Folder, "bin"));
        File.WriteAllText(Path.Combine(Folder, "bin", "ffmpeg.exe"), "ffmpeg");
        File.WriteAllText(Path.Combine(Folder, "bin", "ffprobe.exe"), "ffprobe");
        Paths = new AppPaths(Path.Combine(Folder, "data"));
        Tools = new AnimationTools(RepositoryRoot, new AnimationToolsOptions
        {
            Ffmpeg = Path.Combine(Folder, "bin", "ffmpeg.exe"),
            Ffprobe = Path.Combine(Folder, "bin", "ffprobe.exe"),
            BrowserCacheDirectory = Path.Combine(Folder, "browser"),
            BrowserSha256 = Sha(Encoding.UTF8.GetBytes("browser")),
            GpuMode = "software",
        }, Processes);
        Store = new AnimationStore(Paths, new AnimationContextBuilder(Tools, Narrations));
        var options = new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite("Data Source=" + Path.Combine(Folder, "test.db") + ";Pooling=False;Foreign Keys=False");
        configure?.Invoke(options);
        Factory = new TestDbFactory(options.Options);
        File.WriteAllBytes(Path.Combine(Folder, "test.db"), EmptyDatabase.Value);
        Renderer = new AnimationRendering(Store, Tools, Factory, Processes, Processes, Progress);
    }

    public void Write(string relative, string content)
    {
        var path = Path.Combine(RepositoryRoot, relative.Replace('/', Path.DirectorySeparatorChar));
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        File.WriteAllText(path, content);
    }

    /// <summary>Writes a runtime bundle whose build-info.json pins its hashes, as npm run build does.</summary>
    public void WriteRuntime(string script)
    {
        const string html = "<!doctype html><script src=\"./runtime.js\"></script>";
        Write("animation/dist/runtime/index.html", html);
        Write("animation/dist/runtime/runtime.js", script);
        Write("animation/dist/runtime/build-info.json", new JsonObject
        {
            ["runtimeContractVersion"] = 1,
            ["entry"] = "index.html",
            ["files"] = new JsonObject { ["index.html"] = Sha(Encoding.UTF8.GetBytes(html)), ["runtime.js"] = Sha(Encoding.UTF8.GetBytes(script)) },
        }.ToJsonString());
    }

    public void WriteManifest(int maxFrames = 900) => Write("animation/dist/animation.manifest.json", $$"""
        {
          "contract": "clipforge.animation-manifest", "version": 1,
          "package": { "name": "clipforge-animation", "version": "0.1.0" },
          "runtime": { "contractVersion": 1 },
          "brands": [{
            "id": "pixel", "name": "Pixel",
            "colors": { "bg": "#0A0A0A", "fg": "#FFFFFF", "accent": "#BE1622", "muted": "#AAAAAA" },
            "fonts": [
              { "token": "display", "family": "Test", "file": "fonts/test.ttf", "sha256": "{{Sha(Encoding.UTF8.GetBytes("font bytes"))}}", "weight": { "min": 100, "max": 900 }, "style": "normal" },
              { "token": "body", "family": "Test", "file": "fonts/test.ttf", "sha256": "{{Sha(Encoding.UTF8.GetBytes("font bytes"))}}", "weight": { "min": 100, "max": 900 }, "style": "normal" }
            ]
          }],
          "templates": [{
            "id": "basic.title-card", "version": 1, "name": "Cartão de título", "description": "Título sobre fundo.", "category": "basic",
            "durationRule": { "kind": "range", "minFrames": 15, "maxFrames": {{maxFrames}} },
            "constraints": { "sizes": [{ "width": 1080, "height": 1920 }], "alpha": false, "requiresGpu": false },
            "props": {
              "title": { "type": "text", "required": true, "maxChars": 80, "maxLines": 3 },
              "background": { "type": "color", "required": false, "default": "bg" }
            }
          }],
          "elements": [{
            "id": "basic.solid", "version": 1, "name": "Fundo", "description": "Cor.", "category": "background",
            "durationRule": { "kind": "range", "minFrames": 1, "maxFrames": 5400 },
            "constraints": { "sizes": [{ "width": 1080, "height": 1920 }], "alpha": false, "requiresGpu": false },
            "props": { "color": { "type": "color", "required": true } }
          }]
        }
        """);

    /// <summary>
    /// The brand guide of the sandbox manifest (<c>clipforge.animation-brand-guide</c> v1), as <c>npm run build:manifest</c>
    /// writes it: every color token of the brand has a usage line and every value matches the manifest.
    /// </summary>
    public void WriteBrandGuides() => Write("animation/dist/animation.brand-guides.json", """
        {
          "contract": "clipforge.animation-brand-guide", "version": 1,
          "brands": [{
            "brand": "pixel", "name": "Pixel", "summary": "Guia do sandbox.",
            "tone": ["Direto."], "do": ["Texto no quadro 0."], "dont": ["Sem dado inventado."], "pacing": ["Cenas de 3 a 5 s."],
            "colors": [
              { "token": "bg", "value": "#0A0A0A", "use": "fundo" }, { "token": "fg", "value": "#FFFFFF", "use": "texto" },
              { "token": "accent", "value": "#BE1622", "use": "formas" }, { "token": "muted", "value": "#AAAAAA", "use": "fonte" }
            ],
            "fonts": [{ "token": "display", "family": "Test", "weight": { "min": 100, "max": 900 }, "use": "títulos" }],
            "motion": [{ "token": "enterFrames", "value": 12, "use": "entradas" }],
            "templates": [{ "id": "basic.title-card", "versions": [1], "name": "Cartão de título", "use": "título" }],
            "sources": ["animation/src/brand/pixel.ts"]
          }]
        }
        """);

    /// <summary>A valid document: title-card scenes of the given lengths, named "Cena 1", "Cena 2"...</summary>
    public static byte[] Document(params int[] scenes) => Encoding.UTF8.GetBytes(DocumentText(scenes));

    public static string DocumentText(params int[] scenes) => $$"""
        {
          "contract": "clipforge.animation-document", "version": 1, "width": 1080, "height": 1920, "fps": 30, "brand": "pixel",
          "scenes": [{{string.Join(",", scenes.Select((frames, index) => $$"""
            { "id": "a0000000-0000-4000-8000-{{index + 1:000000000000}}", "name": "Cena {{index + 1}}", "kind": "template",
              "template": { "id": "basic.title-card", "version": 1 }, "timing": { "durationFrames": {{frames}} },
              "props": { "title": "Título {{index + 1}}" } }
            """))}}]
        }
        """;

    public static string Sha(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));

    /// <summary>A PNG header (signature + IHDR) with the given size; enough for the API's output check.</summary>
    public static byte[] Png(int width, int height)
    {
        var bytes = new byte[33];
        new byte[] { 0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0, 0, 0, 13, (byte)'I', (byte)'H', (byte)'D', (byte)'R' }.CopyTo(bytes, 0);
        BinaryPrimitives.WriteInt32BigEndian(bytes.AsSpan(16), width);
        BinaryPrimitives.WriteInt32BigEndian(bytes.AsSpan(20), height);
        return bytes;
    }

    public async Task<(AnimationProject Project, AnimationRevision Revision)> SavedAsync(params int[] scenes)
    {
        var project = await Store.CreateAsync("Teste", default);
        var saved = await Store.SaveRevisionAsync(project.Id, Document(scenes), false, null, default);
        return (saved.Project, saved.Revision);
    }

    public async Task SetStatusAsync(Guid id, string status)
    {
        await using var db = Factory.CreateDbContext();
        var job = await db.Jobs.SingleAsync(item => item.Id == id);
        job.Status = status;
        await db.SaveChangesAsync();
    }

    public void Dispose()
    {
        for (var attempt = 0; attempt < 5 && Directory.Exists(Folder); attempt++)
        {
            try { Directory.Delete(Folder, true); }
            catch (IOException) { Thread.Sleep(100); }
        }
    }

    internal sealed class TestDbFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }
}

/// <summary>Narration lookups served from memory.</summary>
internal sealed class FakeNarrationSource : IAnimationNarrationSource
{
    public Dictionary<Guid, AnimationNarrationLookup> Narrations { get; } = [];
    public Dictionary<Guid, AnimationTranscriptRevision> Transcripts { get; } = [];

    public Task<AnimationNarrationLookup?> FindNarrationAsync(Guid narrationRevisionId, Guid? declaredTranscriptRevisionId, CancellationToken ct) =>
        Task.FromResult(Narrations.GetValueOrDefault(narrationRevisionId));

    public Task<AnimationTranscriptRevision?> FindTranscriptAsync(Guid transcriptRevisionId, CancellationToken ct) =>
        Task.FromResult(Transcripts.GetValueOrDefault(transcriptRevisionId));
}

/// <summary>
/// Simulates <c>node animation/render/cli.mjs</c> and ffprobe. By default the renderer writes the partial MP4 (or the
/// PNGs), the frame hashes and a final <c>result</c> event, and ffprobe describes a file that passes the API's probe.
/// </summary>
internal sealed class FakeAnimationProcesses : IExternalProcessRunner, IAnimationRendererProcess
{
    public delegate Task<int> RendererBehavior(JsonObject input, Action<string> stdout, Action<string> stderr, CancellationToken ct);

    public RendererBehavior Renderer { get; set; } = CompleteAsync;
    public Func<JsonObject?, string> Probe { get; set; } = input => ProbeJson(input);
    public int RendererCalls { get; private set; }
    public int ProbeCalls { get; private set; }
    public List<string> Inputs { get; } = [];
    /// <summary>What each call got in <c>--resume-dir</c> (null without it) and its time limit.</summary>
    public List<(string? ResumeDir, TimeSpan Timeout)> Limits { get; } = [];
    /// <summary>Last render input seen by the renderer (the probe uses it to describe a matching file).</summary>
    public JsonObject? LastInput { get; private set; }

    public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null,
        TimeSpan? timeout = null) => RunStreamingAsync(executable, arguments, null, null, ct, workingDirectory, timeout);

    public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
        Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
    {
        var list = arguments.ToArray();
        if (Path.GetFileNameWithoutExtension(executable) == "ffprobe")
        {
            ProbeCalls++;
            return Task.FromResult(new ProcessResult(0, Probe(LastInput), ""));
        }
        throw new InvalidOperationException($"Processo inesperado no teste: {executable} {string.Join(' ', list)}");
    }

    /// <summary>Simulates <c>node cli.mjs --input &lt;file&gt; --watch-stdin [--resume-dir &lt;folder&gt;]</c>; a cancelled behavior throws like the real runner.</summary>
    public async Task<int> RunAsync(string executable, IReadOnlyList<string> arguments, string workingDirectory, Action<string> stdout,
        Action<string> stderr, TimeSpan timeout, CancellationToken ct)
    {
        if (executable != "node" || arguments.Count is not (4 or 6) || !arguments[0].EndsWith("cli.mjs", StringComparison.Ordinal) ||
            arguments[1] != "--input" || arguments[3] != "--watch-stdin" ||
            arguments.Count == 6 && arguments[4] != "--resume-dir")
            throw new InvalidOperationException($"Renderer chamado com argumentos inesperados: {string.Join(' ', arguments)}");
        RendererCalls++;
        Inputs.Add(arguments[2]);
        Limits.Add((arguments.Count == 6 ? arguments[5] : null, timeout));
        var input = (JsonObject)JsonNode.Parse(await File.ReadAllTextAsync(arguments[2], ct))!;
        LastInput = input;
        return await Renderer(input, stdout, stderr, ct);
    }

    /// <summary>The renderer's happy path: writes only inside workDir, as the contract requires.</summary>
    public static async Task<int> CompleteAsync(JsonObject input, Action<string> stdout, Action<string> stderr, CancellationToken ct)
    {
        var output = input["output"]!.AsObject();
        var profile = input["profile"]!.GetValue<string>();
        stdout("{\"event\":\"started\",\"profile\":\"" + profile + "\",\"captureMethod\":\"beginFrame\",\"encoder\":\"libx264\",\"environment\":{}}");
        if (profile == "lint") await WriteLintAsync(input, stdout, "[]", ct); // a clean lint by default
        else if (profile == "frame")
        {
            var folder = output["framesDir"]!.GetValue<string>();
            Directory.CreateDirectory(folder);
            var count = 0;
            foreach (var frame in input["frames"]!.AsArray().Select(node => node!.GetValue<int>()))
            {
                await File.WriteAllBytesAsync(Path.Combine(folder, $"frame-{frame}.png"), AnimationSandbox.Png(
                    input["capture"]!["outputWidth"]!.GetValue<int>(), input["capture"]!["outputHeight"]!.GetValue<int>()), ct);
                stdout((++count).ToString(System.Globalization.CultureInfo.InvariantCulture));
            }
        }
        else
        {
            var duration = input["composition"]!["durationFrames"]!.GetValue<int>();
            stdout("{\"event\":\"phase\",\"phase\":\"capture\"}");
            stdout((duration / 2).ToString(System.Globalization.CultureInfo.InvariantCulture));
            stdout(duration.ToString(System.Globalization.CultureInfo.InvariantCulture));
            await File.WriteAllTextAsync(output["partialPath"]!.GetValue<string>(), "mp4", ct);
            stdout("{\"event\":\"phase\",\"phase\":\"mux\"}");
        }
        await File.WriteAllTextAsync(output["frameHashesPath"]!.GetValue<string>(), "{\"frames\":[]}", ct);
        stdout("{\"event\":\"result\",\"status\":\"completed\",\"profile\":\"" + profile +
            "\",\"encoder\":\"libx264\",\"captureMethod\":\"beginFrame\",\"elapsedMs\":42,\"environment\":{\"renderer\":\"0.1.0\"}}");
        return 0;
    }

    /// <summary>What the lint profile writes: progress, then <c>output.lintPath</c> with the given issues (a JSON array).</summary>
    public static async Task WriteLintAsync(JsonObject input, Action<string> stdout, string issues, CancellationToken ct)
    {
        var composition = input["composition"]!;
        var layout = input["frames"]!.AsArray();
        stdout((layout.Count + composition["durationFrames"]!.GetValue<int>()).ToString(System.Globalization.CultureInfo.InvariantCulture));
        await File.WriteAllTextAsync(input["output"]!["lintPath"]!.GetValue<string>(), new JsonObject
        {
            ["revisionId"] = input["revisionId"]!.GetValue<string>(),
            ["documentSha256"] = composition["documentSha256"]!.GetValue<string>(),
            ["profile"] = "lint",
            ["environment"] = new JsonObject(),
            ["layoutFrames"] = layout.DeepClone(),
            ["motion"] = new JsonObject { ["frames"] = composition["durationFrames"]!.GetValue<int>() },
            ["summary"] = new JsonObject(),
            ["issues"] = JsonNode.Parse(issues),
        }.ToJsonString(), ct);
    }

    /// <summary>ffprobe JSON of a file that matches the render input (profile size, frame count, tags).</summary>
    public static string ProbeJson(JsonObject? input, string fps = "30/1", int? frames = null, string colorSpace = "bt709")
    {
        var capture = input?["capture"];
        var width = capture?["outputWidth"]?.GetValue<int>() ?? 720;
        var height = capture?["outputHeight"]?.GetValue<int>() ?? 1280;
        var count = frames ?? input?["composition"]?["durationFrames"]?.GetValue<int>() ?? 0;
        var duration = (count / 30d).ToString("0.000000", System.Globalization.CultureInfo.InvariantCulture);
        return $$"""
            {"streams":[{"codec_name":"h264","codec_type":"video","width":{{width}},"height":{{height}},"pix_fmt":"yuv420p",
              "color_range":"tv","color_space":"{{colorSpace}}","color_transfer":"bt709","color_primaries":"bt709",
              "r_frame_rate":"{{fps}}","avg_frame_rate":"{{fps}}","nb_read_packets":"{{count}}"}],
             "format":{"duration":"{{duration}}"} }
            """;
    }
}
