using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using ClipForge.Core.Animation;

namespace ClipForge.Api.Services.Animation;

/// <summary>
/// Machine-specific settings of the animation engine (<c>Animation:*</c> in the configuration). The defaults match
/// <c>scripts/setup-animation.ps1</c>: <c>node</c> and FFmpeg on PATH and the pinned headless-shell in the user cache.
/// </summary>
public sealed record AnimationToolsOptions
{
    public string Node { get; init; } = "node";
    /// <summary>Absolute path of <c>ffmpeg</c>; null searches PATH. The render input requires an absolute path.</summary>
    public string? Ffmpeg { get; init; }
    /// <summary>Absolute path of <c>ffprobe</c>; null uses the one beside FFmpeg, then PATH.</summary>
    public string? Ffprobe { get; init; }
    /// <summary>Cache of <c>@puppeteer/browsers</c>; null uses <c>CLIPFORGE_HEADLESS_SHELL_DIR</c> or the user cache.</summary>
    public string? BrowserCacheDirectory { get; init; }
    public string BrowserSha256 { get; init; } = AnimationTools.PinnedBrowserSha256;
    /// <summary><c>auto</c> (the discrete adapter read from DXGI, software when there is none), <c>gpu</c> or <c>software</c>.</summary>
    public string GpuMode { get; init; } = "auto";
    /// <summary>Substring of the adapter name to prefer, e.g. "RX 9060"; null lets the renderer tool pick the discrete GPU.</summary>
    public string? GpuNameHint { get; init; }
    /// <summary>False forces <c>libx264</c> (machines without AMF); the renderer still falls back on its own when AMF fails.</summary>
    public bool PreferHardwareEncoder { get; init; } = true;

    public static AnimationToolsOptions From(IConfiguration configuration)
    {
        var section = configuration.GetSection("Animation");
        var defaults = new AnimationToolsOptions();
        return new()
        {
            Node = section["Node"] ?? defaults.Node,
            Ffmpeg = section["Ffmpeg"],
            Ffprobe = section["Ffprobe"],
            BrowserCacheDirectory = section["BrowserCacheDirectory"],
            GpuMode = section["GpuMode"] ?? defaults.GpuMode,
            GpuNameHint = section["GpuNameHint"],
            PreferHardwareEncoder = section.GetValue("PreferHardwareEncoder", true),
        };
    }
}

/// <summary>
/// A missing or broken piece of the local installation (bundle not built, browser not downloaded, no FFmpeg...).
/// <see cref="Code"/> is stable for agents and <see cref="Hint"/> says what to run. The API answers 503: the request
/// was fine, the machine is not ready.
/// </summary>
public sealed class AnimationEnvironmentException(string code, string message, string hint, IReadOnlyList<AnimationIssue>? issues = null)
    : Exception(message)
{
    public string Code { get; } = code;
    public string Hint { get; } = hint;
    public IReadOnlyList<AnimationIssue>? Issues { get; } = issues;
}

/// <summary>The manifest as read from disk: the bytes are served to agents unchanged and the hash identifies them.</summary>
public sealed record AnimationManifestSnapshot(AnimationManifest Manifest, byte[] Bytes, string Sha256);

/// <summary>
/// The brand guides (<c>clipforge.animation-brand-guide</c> v1) as built by <c>npm run build:manifest</c>, checked against
/// <see cref="ManifestSha256"/>; <see cref="Guides"/> is keyed by brand id.
/// </summary>
public sealed record AnimationBrandGuidesSnapshot(IReadOnlyDictionary<string, JsonObject> Guides, string Sha256, string ManifestSha256);

/// <summary>Built runtime bundle: <see cref="BundleSha256"/> is the SHA-256 of <c>runtime.js</c>, as pinned in <c>build-info.json</c>.</summary>
public sealed record AnimationRuntimeBundle(string Directory, string Entry, string BundleSha256);

/// <summary>Everything outside the document that one render needs, resolved right before the renderer starts.</summary>
public sealed record AnimationRenderEnvironment(
    AnimationRuntimeBundle Runtime,
    AnimationRenderBrowser Browser,
    string Ffmpeg,
    string Ffprobe,
    IReadOnlyList<string> EncoderPreference);

public sealed record AnimationEnvironmentComponent(string Name, bool Ok, string? Code, string? Message, string? Hint, string? Detail);
public sealed record AnimationEnvironmentReport(bool Ready, IReadOnlyList<AnimationEnvironmentComponent> Components);

/// <summary>
/// Locates what the animation engine runs: the Node renderer CLI (<c>animation/render/cli.mjs</c>), the runtime bundle
/// and the manifest built by <c>npm run build</c> in <c>animation/</c>, the brand font files the manifest names, the
/// pinned <c>chrome-headless-shell</c>, FFmpeg/ffprobe and the GPU adapter LUID. Every failure is an
/// <see cref="AnimationEnvironmentException"/> with the command that fixes it.
/// </summary>
/// <remarks>
/// The manifest is parsed once and parsed again only when its length or write time changes, so a rebuild of the
/// package is picked up without restarting the API. File hashes are cached the same way. The GPU LUID is never cached:
/// Windows assigns new LUIDs at every boot (F0 decision log, docs/index.html#animacao-renderer).
/// </remarks>
public sealed partial class AnimationTools
{
    public const string BrowserVersion = "159.0.8154.59";
    /// <summary>SHA-256 of <c>chrome-headless-shell.exe</c> 159.0.8154.59 win64 recorded in F0 (also pinned by the renderer).</summary>
    public const string PinnedBrowserSha256 = "27323491c002802d135d847f02f240c1b6f666aa12a0067f6631ff4e7787adc4";
    private const string SetupHint = "Rode powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-animation.ps1 na raiz do repositório.";
    private const string BuildHint = "Rode npm ci e npm run build em animation/ (ou scripts/setup-animation.ps1) para gerar animation/dist.";

    private readonly AnimationToolsOptions options;
    private readonly IExternalProcessRunner processes;
    private readonly Lock manifestLock = new();
    private readonly Lock hashLock = new();
    private readonly Dictionary<string, (long Length, DateTime WriteTime, string Sha256)> hashes = new(StringComparer.OrdinalIgnoreCase);
    private (long Length, DateTime WriteTime, AnimationManifestSnapshot Snapshot)? manifest;
    private (long Length, DateTime WriteTime, AnimationBrandGuidesSnapshot Snapshot)? guides;
    private (long Files, long Length, DateTime WriteTime, string Sha256)? sources;

    public AnimationTools(string root, AnimationToolsOptions options, IExternalProcessRunner processes)
    {
        Root = Path.GetFullPath(root);
        this.options = options;
        this.processes = processes;
    }

    public static AnimationTools From(IWebHostEnvironment environment, IConfiguration configuration, IExternalProcessRunner processes) =>
        new(Path.Combine(environment.ContentRootPath, "../../.."), AnimationToolsOptions.From(configuration), processes);

    public string Root { get; }
    public AnimationToolsOptions Options => options;
    public string RendererDirectory => Path.Combine(Root, "animation", "render");
    public string RendererCli => Path.Combine(RendererDirectory, "cli.mjs");
    public string RuntimeDirectory => Path.Combine(Root, "animation", "dist", "runtime");
    public string ManifestPath => Path.Combine(Root, "animation", "dist", "animation.manifest.json");
    /// <summary>Per-kit brand and motion guides, written next to the manifest by the same build.</summary>
    public string BrandGuidesPath => Path.Combine(Root, "animation", "dist", "animation.brand-guides.json");
    /// <summary>What <c>animation/dist</c> was built from, written by the two builds (animation/scripts/lib/source-stamp.ts).</summary>
    public string SourceStampPath => Path.Combine(Root, "animation", "dist", "animation.sources.json");
    private string SourceDirectory => Path.Combine(Root, "animation", "src");
    private string GpuAdapterTool => Path.Combine(RendererDirectory, "tools", "gpu-adapter.mjs");

    /// <summary>The current manifest; parsed again only when the file changed on disk.</summary>
    public AnimationManifestSnapshot GetManifest()
    {
        FileInfo file = new(ManifestPath);
        if (!file.Exists)
            throw new AnimationEnvironmentException("environment.manifest_missing",
                "O manifesto do motor (animation/dist/animation.manifest.json) não existe.", BuildHint);
        lock (manifestLock)
        {
            if (manifest is { } cached && cached.Length == file.Length && cached.WriteTime == file.LastWriteTimeUtc)
                return cached.Snapshot;
            var bytes = File.ReadAllBytes(file.FullName);
            var result = AnimationManifestParser.Parse(bytes);
            if (!result.Valid || result.Manifest is null)
                throw new AnimationEnvironmentException("environment.manifest_invalid",
                    "O manifesto gerado pelo pacote animation/ não passou na validação do Core.", BuildHint, result.Issues);
            var snapshot = new AnimationManifestSnapshot(result.Manifest, bytes, result.Manifest.Sha256);
            manifest = (file.Length, file.LastWriteTimeUtc, snapshot);
            return snapshot;
        }
    }

    /// <summary>
    /// The brand guides, checked by the Core against the current manifest (every token, value, font family and template
    /// they cite must still be in it). Parsed again when the file or the manifest changes; a guide that does not match is
    /// an environment problem (the build is stale), never served as is.
    /// </summary>
    public AnimationBrandGuidesSnapshot GetBrandGuides()
    {
        var current = GetManifest();
        FileInfo file = new(BrandGuidesPath);
        if (!file.Exists)
            throw new AnimationEnvironmentException("environment.brand_guides_missing",
                "Os guias de marca (animation/dist/animation.brand-guides.json) não existem.", BuildHint);
        lock (manifestLock)
        {
            if (guides is { } cached && cached.Length == file.Length && cached.WriteTime == file.LastWriteTimeUtc &&
                cached.Snapshot.ManifestSha256 == current.Sha256)
                return cached.Snapshot;
            var result = AnimationBrandGuideParser.Parse(File.ReadAllBytes(file.FullName), current.Manifest);
            if (!result.Valid)
                throw new AnimationEnvironmentException("environment.brand_guides_invalid",
                    "Os guias de marca não batem com o manifesto atual (token, valor, fonte ou template).", BuildHint, result.Issues);
            var snapshot = new AnimationBrandGuidesSnapshot(result.Guides, result.Sha256, current.Sha256);
            guides = (file.Length, file.LastWriteTimeUtc, snapshot);
            return snapshot;
        }
    }

    /// <summary>
    /// The parts of <c>animation/dist</c> (<c>manifest</c>, <c>runtime</c>) built from other sources than the ones in
    /// <c>animation/src</c> now. Never an error: the old build still draws the old documents, but it refuses as unknown
    /// what the code already has. Empty when there are no sources to compare.
    /// </summary>
    public IReadOnlyList<string> StaleBuild()
    {
        if (!Directory.Exists(SourceDirectory)) return [];
        JsonObject? built = null;
        try { built = File.Exists(SourceStampPath) ? JsonNode.Parse(File.ReadAllText(SourceStampPath)) as JsonObject : null; }
        catch (JsonException) { /* half written: the same as no record. */ }
        var current = SourceStamp();
        return new[] { "manifest", "runtime" }
            .Where(part => !(built?[part] is JsonValue value && value.TryGetValue<string>(out var sha) && sha == current)).ToArray();
    }

    /// <summary>The warning for people and agents, or null when <c>animation/dist</c> is up to date.</summary>
    public string? BuildNotice() => StaleBuild() is { Count: > 0 } parts
        ? $"animation/dist está atrás do código ({string.Join(" e ", parts)}): um elemento, uma versão ou uma prop que já existe em animation/src pode sair como desconhecido. {BuildHint}"
        : null;

    /// <summary>The same hash as animation/scripts/lib/source-stamp.ts; made again only when a file of the folder changed.</summary>
    private string SourceStamp()
    {
        var files = new DirectoryInfo(SourceDirectory).GetFiles("*", SearchOption.AllDirectories);
        var (length, written) = (files.Sum(file => file.Length), files.Max(file => file.LastWriteTimeUtc));
        lock (hashLock)
        {
            if (sources is { } cached && cached.Files == files.Length && cached.Length == length && cached.WriteTime == written) return cached.Sha256;
        }
        var lines = files.Select(file => (Path: Path.GetRelativePath(SourceDirectory, file.FullName).Replace('\\', '/'), File: file))
            .OrderBy(item => item.Path, StringComparer.Ordinal)
            .Select(item => $"{item.Path}\n{Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(item.File.FullName).Where(value => value != (byte)'\r').ToArray()))}\n");
        var sha = Convert.ToHexStringLower(SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(string.Concat(lines))));
        lock (hashLock) sources = (files.Length, length, written, sha);
        return sha;
    }

    /// <summary>
    /// Absolute path of a repository file named by the manifest (<c>/</c>-separated, relative to the root). A path that
    /// escapes the repository is refused, so a tampered manifest cannot point the renderer elsewhere.
    /// </summary>
    public string RepositoryFile(string relative)
    {
        if (!AnimationFormats.IsRelativeFilePath(relative))
            throw new InvalidDataException($"Caminho de arquivo inválido no manifesto: {relative}");
        var full = Path.GetFullPath(Path.Combine(Root, relative.Replace('/', Path.DirectorySeparatorChar)));
        var prefix = Root.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        if (!full.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException($"O arquivo {relative} fica fora do repositório.");
        return full;
    }

    /// <summary>Brand font files of the manifest that exist on disk, with the SHA-256 of their bytes (the Core compares it).</summary>
    public IReadOnlyList<AnimationFontFile> FontFiles(AnimationManifest current)
    {
        var files = new List<AnimationFontFile>();
        foreach (var relative in current.Brands.SelectMany(brand => brand.Fonts).Select(font => font.File).Distinct(StringComparer.Ordinal))
        {
            string path;
            try { path = RepositoryFile(relative); }
            catch (InvalidDataException) { continue; } // absent from the context: the Core reports brand.font_missing.
            if (File.Exists(path)) files.Add(new(relative, Sha256(path)));
        }
        return files;
    }

    /// <summary>The runtime bundle, checked against the hashes that <c>build-info.json</c> recorded at build time.</summary>
    public AnimationRuntimeBundle RequireRuntime()
    {
        var entry = Path.Combine(RuntimeDirectory, "index.html");
        var script = Path.Combine(RuntimeDirectory, "runtime.js");
        var info = Path.Combine(RuntimeDirectory, "build-info.json");
        if (!File.Exists(entry) || !File.Exists(script) || !File.Exists(info))
            throw new AnimationEnvironmentException("environment.runtime_missing",
                "O runtime empacotado (animation/dist/runtime) não foi gerado.", BuildHint);
        string? recordedScript, recordedEntry;
        int? contract;
        try
        {
            var build = JsonNode.Parse(File.ReadAllBytes(info)) as JsonObject;
            recordedScript = (build?["files"] as JsonObject)?["runtime.js"]?.GetValue<string>();
            recordedEntry = (build?["files"] as JsonObject)?["index.html"]?.GetValue<string>();
            contract = build?["runtimeContractVersion"]?.GetValue<int>();
        }
        catch (Exception error) when (error is JsonException or InvalidOperationException or FormatException)
        {
            throw new AnimationEnvironmentException("environment.runtime_invalid", "build-info.json do runtime é ilegível.", BuildHint);
        }
        var scriptSha = Sha256(script);
        // A partial copy or a hand-edited bundle would render something no revision was validated against.
        if (!string.Equals(recordedScript, scriptSha, StringComparison.OrdinalIgnoreCase) ||
            !string.Equals(recordedEntry, Sha256(entry), StringComparison.OrdinalIgnoreCase))
            throw new AnimationEnvironmentException("environment.runtime_stale",
                "Os arquivos de animation/dist/runtime não correspondem aos hashes de build-info.json.", BuildHint);
        if (contract != 1)
            throw new AnimationEnvironmentException("environment.runtime_invalid",
                $"O runtime implementa o contrato window.__clipforge {contract?.ToString() ?? "desconhecido"}; a API usa o 1.", BuildHint);
        return new(RuntimeDirectory, entry, scriptSha);
    }

    /// <summary>The pinned headless-shell; another version or hash is refused instead of being used silently.</summary>
    public AnimationRenderBrowser RequireBrowser(AnimationRenderGpu gpu)
    {
        var cache = options.BrowserCacheDirectory ?? Environment.GetEnvironmentVariable("CLIPFORGE_HEADLESS_SHELL_DIR") ??
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".cache", "clipforge", "chrome-headless-shell");
        // Same layout as @puppeteer/browsers computeExecutablePath (animation/render/tools/install-browser.mjs).
        var executable = Path.Combine(cache, "chrome-headless-shell", $"win64-{BrowserVersion}", "chrome-headless-shell-win64", "chrome-headless-shell.exe");
        if (!File.Exists(executable))
            throw new AnimationEnvironmentException("environment.browser_missing",
                $"O chrome-headless-shell {BrowserVersion} não está instalado em {executable}.", SetupHint);
        var sha = Sha256(executable);
        if (!string.Equals(sha, options.BrowserSha256, StringComparison.OrdinalIgnoreCase))
            throw new AnimationEnvironmentException("environment.browser_mismatch",
                $"O chrome-headless-shell em {executable} tem SHA-256 {sha}, esperado {options.BrowserSha256}.",
                "Apague a pasta do navegador indicada e rode scripts/setup-animation.ps1 de novo.");
        return new(executable, BrowserVersion, sha, gpu);
    }

    public string RequireFfmpeg() => options.Ffmpeg is { } configured
        ? RequireExecutable(configured, "ffmpeg")
        : FindOnPath("ffmpeg") ?? throw MissingFfmpeg("ffmpeg");

    public string RequireFfprobe()
    {
        if (options.Ffprobe is { } configured) return RequireExecutable(configured, "ffprobe");
        var beside = Path.Combine(Path.GetDirectoryName(RequireFfmpeg())!, OperatingSystem.IsWindows() ? "ffprobe.exe" : "ffprobe");
        return File.Exists(beside) ? beside : FindOnPath("ffprobe") ?? throw MissingFfmpeg("ffprobe");
    }

    /// <summary>Checks that the renderer and its dependencies (<c>npm ci</c> in <c>animation/render</c>) are installed.</summary>
    public void RequireRenderer()
    {
        if (!File.Exists(RendererCli))
            throw new AnimationEnvironmentException("environment.renderer_missing", "animation/render/cli.mjs não existe nesta instalação.", SetupHint);
        if (!Directory.Exists(Path.Combine(RendererDirectory, "node_modules", "puppeteer-core")))
            throw new AnimationEnvironmentException("environment.renderer_not_installed",
                "As dependências do renderer (puppeteer-core) não estão instaladas em animation/render/node_modules.", SetupHint);
    }

    /// <summary>
    /// GPU settings for one render. The LUID is read from DXGI every time (it changes at every boot) and passed in
    /// decimal "High,Low": in hexadecimal Chromium disables the GPU without any error (F0).
    /// </summary>
    public async Task<AnimationRenderGpu> ReadGpuAsync(CancellationToken ct)
    {
        var mode = options.GpuMode.Trim().ToLowerInvariant();
        if (mode == "software" || (mode == "auto" && !OperatingSystem.IsWindows()))
            return new("software", null, null);
        if (mode is not ("auto" or "gpu"))
            throw new AnimationEnvironmentException("environment.gpu_mode_invalid",
                $"Animation:GpuMode \"{options.GpuMode}\" não é auto, gpu nem software.", "Corrija Animation:GpuMode no appsettings.");
        string? luid = null, adapter = null;
        try
        {
            string[] arguments = options.GpuNameHint is { } hint ? [GpuAdapterTool, hint] : [GpuAdapterTool];
            var result = await processes.RunAsync(options.Node, arguments, ct, Root, TimeSpan.FromSeconds(30));
            // Process output is untrusted: only a decimal LUID and a bounded adapter name are accepted.
            if (JsonNode.Parse(result.StandardOutput) is JsonObject selected)
            {
                luid = selected["adapterLuid"] is JsonValue luidValue && luidValue.TryGetValue<string>(out var text) ? text : null;
                adapter = selected["expectedAdapter"] is JsonValue adapterValue && adapterValue.TryGetValue<string>(out var name) ? name : null;
            }
        }
        // A timeout of the probe surfaces as a cancellation the caller did not ask for.
        catch (Exception error) when (error is ProcessFailedException or JsonException or InvalidOperationException ||
            (error is OperationCanceledException && !ct.IsCancellationRequested))
        {
            if (mode == "gpu")
                throw new AnimationEnvironmentException("environment.gpu_unavailable",
                    "Não foi possível ler os adaptadores DXGI com animation/render/tools/gpu-adapter.mjs.", SetupHint);
        }
        if (luid is not null && DecimalLuid().IsMatch(luid) && adapter is { Length: > 0 and <= 200 })
            return new("gpu", luid, adapter);
        if (mode == "gpu")
            throw new AnimationEnvironmentException("environment.gpu_unavailable",
                "Nenhum adaptador de GPU utilizável foi encontrado.",
                "Use Animation:GpuMode = software ou confira os drivers com node animation/render/tools/gpu-adapter.mjs.");
        return new("software", null, null);
    }

    /// <summary>Resolves the whole environment of a video or frame render; throws the first missing piece.</summary>
    public async Task<AnimationRenderEnvironment> ResolveAsync(CancellationToken ct)
    {
        RequireRenderer();
        var runtime = RequireRuntime();
        var ffmpeg = RequireFfmpeg();
        var ffprobe = RequireFfprobe();
        var browser = RequireBrowser(await ReadGpuAsync(ct));
        IReadOnlyList<string> encoders = options.PreferHardwareEncoder ? ["h264_amf", "libx264"] : ["libx264"];
        return new(runtime, browser, ffmpeg, ffprobe, encoders);
    }

    /// <summary>Readiness of each component, for agents to check the machine before authoring.</summary>
    public async Task<AnimationEnvironmentReport> ReportAsync(CancellationToken ct)
    {
        var components = new List<AnimationEnvironmentComponent>();
        async Task Check(string name, Func<Task<string?>> probe)
        {
            try { components.Add(new(name, true, null, null, null, await probe())); }
            catch (AnimationEnvironmentException error) { components.Add(new(name, false, error.Code, error.Message, error.Hint, null)); }
        }
        await Check("manifest", () => Task.FromResult<string?>("sha256 " + GetManifest().Sha256));
        await Check("runtime", () => Task.FromResult<string?>("bundleSha256 " + RequireRuntime().BundleSha256));
        await Check("renderer", () => { RequireRenderer(); return Task.FromResult<string?>(RendererCli); });
        await Check("fonts", () =>
        {
            var current = GetManifest().Manifest;
            var present = FontFiles(current);
            var missing = current.Brands.SelectMany(brand => brand.Fonts)
                .Where(font => !present.Any(file => file.File == font.File && string.Equals(file.Sha256, font.Sha256, StringComparison.OrdinalIgnoreCase)))
                .Select(font => font.File).Distinct().ToArray();
            if (missing.Length > 0)
                throw new AnimationEnvironmentException("environment.font_missing",
                    "Fontes de marca ausentes ou com outro hash: " + string.Join(", ", missing), "Restaure os arquivos de fonte dos kits de marca pelo Git.");
            return Task.FromResult<string?>(present.Count + " arquivo(s)");
        });
        await Check("ffmpeg", () => Task.FromResult<string?>(RequireFfmpeg() + " | " + RequireFfprobe()));
        await Check("browser", () => Task.FromResult<string?>(RequireBrowser(new("software", null, null)).ExecutablePath));
        await Check("gpu", async () =>
        {
            var gpu = await ReadGpuAsync(ct);
            return gpu.Mode == "gpu" ? $"gpu {gpu.ExpectedAdapter} (LUID {gpu.AdapterLuid})" : "software";
        });
        // Ready all the same: a build behind the code is a warning (StaleBuild).
        foreach (var part in StaleBuild())
        {
            var at = components.FindIndex(component => component.Name == part && component.Ok);
            if (at >= 0) components[at] = components[at] with { Code = "environment.build_stale", Message = $"animation/dist ({part}) está atrás do código de animation/src.", Hint = BuildHint };
        }
        return new(components.All(component => component.Ok), components);
    }

    /// <summary>SHA-256 of a file, cached by length and write time.</summary>
    public string Sha256(string path)
    {
        FileInfo file = new(path);
        lock (hashLock)
        {
            if (hashes.TryGetValue(file.FullName, out var cached) && cached.Length == file.Length && cached.WriteTime == file.LastWriteTimeUtc)
                return cached.Sha256;
        }
        string sha;
        using (var stream = File.OpenRead(file.FullName)) sha = Convert.ToHexStringLower(SHA256.HashData(stream));
        lock (hashLock) hashes[file.FullName] = (file.Length, file.LastWriteTimeUtc, sha);
        return sha;
    }

    private static string RequireExecutable(string path, string name) => Path.IsPathFullyQualified(path) && File.Exists(path)
        ? path
        : throw MissingFfmpeg(name);

    private static AnimationEnvironmentException MissingFfmpeg(string name) => new("environment.ffmpeg_missing",
        $"{name} não foi encontrado (PATH ou Animation:{(name == "ffmpeg" ? "Ffmpeg" : "Ffprobe")}).",
        "Instale o FFmpeg com libx264 (e h264_amf na máquina AMD) e ponha a pasta bin no PATH.");

    private static string? FindOnPath(string name)
    {
        var file = OperatingSystem.IsWindows() ? name + ".exe" : name;
        foreach (var folder in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries))
        {
            try
            {
                var candidate = Path.Combine(folder.Trim('"'), file);
                if (Path.IsPathFullyQualified(candidate) && File.Exists(candidate)) return Path.GetFullPath(candidate);
            }
            catch (ArgumentException) { } // malformed PATH entry
        }
        return null;
    }

    [GeneratedRegex("^[0-9]+,[0-9]+$")]
    private static partial Regex DecimalLuid();
}
