using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core;

namespace ClipForge.Api.Services.Motion;

public sealed record MotionProject(Guid Id, string Name, Guid RevisionId, DateTimeOffset UpdatedAt);
public sealed record MotionWorkspace(MotionProject Project, MotionDocument Document, MotionAsset[] Assets, Guid? RenderJobId);
public sealed record MotionAsset(Guid Id, string Name, string Kind, string ContentType, int DurationFrames);

/// <summary>Motion projects store immutable revisions and assets under the configured data root.</summary>
public sealed class MotionStore(AppPaths paths, IExternalProcessRunner processes, MotionTools? tools = null)
{
    internal static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        RespectNullableAnnotations = true
    };
    private readonly string _root = paths.SafeUnderRoot(Path.Combine(paths.Root, "motion"));
    private readonly SemaphoreSlim _writes = new(1, 1);
    internal const long MaxAssetBytes = 80L * 1024 * 1024;
    internal const long MaxSvgBytes = 5L * 1024 * 1024;
    // Longest side of a rasterized SVG: sharp for a logo even when it is scaled up on a 1080 px frame.
    internal const int SvgRasterSide = 2048;

    private string ProjectPath(Guid id) => Path.Combine(_root, "projects", id.ToString("N"));
    private string ProjectFile(Guid id) => Path.Combine(ProjectPath(id), "project.json");
    private string RevisionPath(Guid id, Guid revision) => Path.Combine(ProjectPath(id), "revisions", $"{revision:N}.json");
    private string AssetPath(Guid id, Guid asset) => Path.Combine(ProjectPath(id), "assets", asset.ToString("N"));
    internal string RenderPath(Guid id) => Path.Combine(_root, "renders", id.ToString("N"));
    internal string RenderPointer(Guid id, Guid revision) => Path.Combine(ProjectPath(id), "jobs", $"{revision:N}.json");
    // Revisions are immutable, so a painted preview frame stays valid for as long as its revision exists.
    internal string FramePreview(Guid id, Guid revision, int frame) =>
        Path.Combine(ProjectPath(id), "previews", revision.ToString("N"), $"frame-{frame}.png");

    public async Task<IReadOnlyList<MotionProject>> ListAsync(CancellationToken ct)
    {
        var root = Path.Combine(_root, "projects");
        if (!Directory.Exists(root)) return [];
        var projects = new List<MotionProject>();
        foreach (var path in Directory.EnumerateDirectories(root))
        {
            var project = await ReadAsync<MotionProject>(Path.Combine(path, "project.json"), ct);
            if (project is not null) projects.Add(project);
        }
        return projects.OrderByDescending(project => project.UpdatedAt).ToArray();
    }

    public async Task<MotionWorkspace> CreateAsync(string? name, MotionDocument document, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(name) || name.Trim().Length > 100)
            throw new ArgumentException("Informe um nome de até 100 caracteres.");
        MotionValidation.Validate(document);
        if (document.Audio is not null || document.AllLayers().Any(layer => layer.AssetId.HasValue))
            throw new ArgumentException("Importe os arquivos depois de criar a composição.");

        var project = new MotionProject(Guid.NewGuid(), name.Trim(), Guid.NewGuid(), DateTimeOffset.UtcNow);
        await WriteAsync(RevisionPath(project.Id, project.RevisionId), document, ct);
        await WriteAsync(ProjectFile(project.Id), project, ct);
        return new(project, document, [], null);
    }

    public async Task<MotionWorkspace> GetAsync(Guid id, CancellationToken ct)
    {
        var project = await RequireProjectAsync(id, ct);
        var document = await RequireRevisionAsync(id, project.RevisionId, ct);
        var render = await ReadAsync<MotionRenderPointer>(RenderPointer(id, project.RevisionId), ct);
        return new(project, document, await AssetsAsync(id, ct), render?.JobId);
    }

    public async Task<MotionWorkspace> SaveAsync(Guid id, Guid expected, MotionDocument document, CancellationToken ct)
    {
        MotionValidation.Validate(document);
        await _writes.WaitAsync(ct);
        try
        {
            var project = await RequireProjectAsync(id, ct);
            if (project.RevisionId != expected)
                throw new MotionConflictException("A composição mudou em outra janela. Reabra a versão salva.");
            var assets = await AssetsAsync(id, ct);
            ValidateAssets(document, assets);
            var next = project with { RevisionId = Guid.NewGuid(), UpdatedAt = DateTimeOffset.UtcNow };
            // The pointer is published last, so readers always see a complete immutable revision.
            await WriteAsync(RevisionPath(id, next.RevisionId), document, ct);
            await WriteAsync(ProjectFile(id), next, ct);
            return new(next, document, assets, null);
        }
        finally { _writes.Release(); }
    }

    internal async Task<MotionProject> RequireProjectAsync(Guid id, CancellationToken ct) =>
        await ReadAsync<MotionProject>(ProjectFile(id), ct) ?? throw new KeyNotFoundException("Composição não encontrada.");

    internal async Task<MotionDocument> RequireRevisionAsync(Guid id, Guid revision, CancellationToken ct)
    {
        var document = await ReadAsync<MotionDocument>(RevisionPath(id, revision), ct) ??
            throw new KeyNotFoundException("Revisão da composição não encontrada.");
        MotionValidation.Validate(document);
        return document;
    }

    internal async Task<MotionAsset[]> AssetsAsync(Guid id, CancellationToken ct)
    {
        var folder = Path.Combine(ProjectPath(id), "assets");
        if (!Directory.Exists(folder)) return [];
        var assets = new List<MotionAsset>();
        foreach (var path in Directory.EnumerateDirectories(folder))
        {
            var asset = await ReadAsync<MotionAsset>(Path.Combine(path, "asset.json"), ct);
            if (asset is not null) assets.Add(asset);
        }
        return assets.ToArray();
    }

    internal static void ValidateAssets(MotionDocument document, MotionAsset[] assets)
    {
        foreach (var layer in document.AllLayers().Where(layer => layer.AssetId.HasValue))
        {
            var asset = assets.FirstOrDefault(item => item.Id == layer.AssetId);
            if (asset is null || asset.Kind != layer.Kind ||
                (asset.Kind == "video" && (long)layer.SourceStartFrame + layer.EndFrame - layer.StartFrame > asset.DurationFrames))
                throw new ArgumentException($"Arquivo ausente, incompatível ou curto demais na camada “{layer.Name}”.");
        }

        if (document.Audio is { } audio)
        {
            var asset = assets.FirstOrDefault(item => item.Id == audio.AssetId);
            if (asset?.Kind != "audio" || (long)audio.SourceStartFrame + audio.EndFrame - audio.StartFrame > asset.DurationFrames)
                throw new ArgumentException("Arquivo de áudio ausente, incompatível ou curto demais para o trecho.");
        }
    }

    public async Task<MotionAsset> ImportAsync(Guid id, IFormFile input, CancellationToken ct)
    {
        await RequireProjectAsync(id, ct);
        if (input.Length <= 0 || input.Length > MaxAssetBytes)
            throw new ArgumentException("Selecione um arquivo local de até 80 MB.");
        var extension = Path.GetExtension(input.FileName).ToLowerInvariant();
        var svg = extension == ".svg";
        if (svg && input.Length > MaxSvgBytes)
            throw new ArgumentException("Selecione um SVG de até 5 MB.");
        (string Format, string Codec, string Mime, string Kind) type = extension switch
        {
            // An SVG is stored as the PNG rasterized on upload; preview and export never parse SVG.
            ".png" or ".svg" => ("png_pipe", "png", "image/png", "image"),
            ".jpg" or ".jpeg" => ("jpeg_pipe", "mjpeg", "image/jpeg", "image"),
            ".mp4" => ("mov", "h264", "video/mp4", "video"),
            ".mp3" => ("mp3", "mp3", "audio/mpeg", "audio"),
            ".wav" => ("wav", "", "audio/wav", "audio"),
            ".m4a" => ("mov", "aac", "audio/mp4", "audio"),
            _ => throw new ArgumentException("Use PNG, JPEG, SVG, MP4 com H.264, MP3, WAV PCM ou M4A AAC.")
        };
        var assetId = Guid.NewGuid();
        var folder = AssetPath(id, assetId);
        Directory.CreateDirectory(folder);
        var incoming = Path.Combine(folder, "upload");
        var raster = Path.Combine(folder, "raster.png");
        string? unpublished = null;
        try
        {
            await using (var upload = File.Create(incoming))
                await input.CopyToAsync(upload, ct);
            if (svg) await RasterizeAsync(incoming, raster, ct);

            // Force a local demuxer and protocol so an uploaded playlist cannot open other inputs.
            var audio = type.Kind == "audio";
            var result = await processes.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file",
                "-f", type.Format, "-show_entries", "stream=codec_name,width,height,duration:format=duration", "-select_streams",
                audio ? "a:0" : "v:0", "-of", "json", incoming], ct, timeout: TimeSpan.FromSeconds(30));
            using var probe = JsonDocument.Parse(result.StandardOutput);
            var streams = probe.RootElement.GetProperty("streams");
            if (streams.GetArrayLength() != 1)
                throw new ArgumentException("O arquivo não contém uma trilha compatível.");
            var stream = streams[0];
            var codec = stream.GetProperty("codec_name").GetString();
            if (type.Codec.Length == 0 ? codec?.StartsWith("pcm_", StringComparison.Ordinal) != true : codec != type.Codec)
                throw new ArgumentException("O codec do arquivo não corresponde ao formato selecionado.");
            if (!audio && (stream.GetProperty("width").GetInt32() is < 1 or > 4096 ||
                stream.GetProperty("height").GetInt32() is < 1 or > 4096))
                throw new ArgumentException("O arquivo não tem uma trilha visual compatível de até 4096 pixels por lado.");
            var frames = type.Kind == "image" ? 0 : MediaFrames(probe.RootElement, stream, audio);
            var name = Path.GetFileName(input.FileName);
            var asset = new MotionAsset(assetId, name.Length <= 120 ? name : name[..120], type.Kind, type.Mime, frames);
            var destination = AssetFile(id, asset);
            File.Move(incoming, destination, false);
            unpublished = destination;
            await WriteAsync(Path.Combine(folder, "asset.json"), asset, ct);
            unpublished = null;
            return asset;
        }
        catch (ProcessFailedException)
        {
            throw new ArgumentException("O FFprobe não conseguiu ler o arquivo local.");
        }
        finally
        {
            File.Delete(incoming);
            File.Delete(raster);
            if (unpublished is not null) File.Delete(unpublished);
        }
    }

    private async Task RasterizeAsync(string source, string raster, CancellationToken ct)
    {
        if (tools is null || !File.Exists(tools.SvgRasterizer))
            throw new ArgumentException("A conversão de SVG não está disponível nesta instalação.");
        try
        {
            await processes.RunAsync("node", [tools.SvgRasterizer, source, raster, SvgRasterSide.ToString(System.Globalization.CultureInfo.InvariantCulture)],
                ct, tools.Root, TimeSpan.FromMinutes(1));
        }
        catch (ProcessFailedException)
        {
            throw new ArgumentException("Não foi possível converter o SVG em PNG. Confira se o arquivo tem width/height ou viewBox.");
        }
        // The PNG replaces the upload and then goes through the same FFprobe checks as any PNG.
        File.Move(raster, source, true);
    }

    private static int MediaFrames(JsonElement probe, JsonElement stream, bool audio)
    {
        // The track duration avoids accepting an audio interval covered only by a longer container.
        if (!audio || !stream.TryGetProperty("duration", out var value) || value.GetString() is null or "N/A")
            value = probe.TryGetProperty("format", out var format) && format.TryGetProperty("duration", out var duration)
                ? duration : default;
        if (value.ValueKind != JsonValueKind.String ||
            !double.TryParse(value.GetString(), System.Globalization.CultureInfo.InvariantCulture, out var seconds) ||
            !double.IsFinite(seconds) || seconds * MotionDocument.Fps < 1)
            throw new ArgumentException("A duração da trilha é inválida.");
        return (int)Math.Min(int.MaxValue, Math.Floor(seconds * MotionDocument.Fps + 0.000001));
    }

    internal string AssetFile(Guid project, MotionAsset asset) => Path.Combine(AssetPath(project, asset.Id), asset.ContentType switch
    {
        "image/png" => "source.png",
        "image/jpeg" => "source.jpg",
        "video/mp4" => "source.mp4",
        "audio/mpeg" => "source.mp3",
        "audio/wav" => "source.wav",
        "audio/mp4" => "source.m4a",
        _ => throw new InvalidOperationException("Tipo de mídia inválido.")
    });

    internal static async Task<T?> ReadAsync<T>(string file, CancellationToken ct) where T : class
    {
        try
        {
            await using var stream = File.OpenRead(file);
            return await JsonSerializer.DeserializeAsync<T>(stream, Json, ct);
        }
        catch (FileNotFoundException) { return null; }
        catch (DirectoryNotFoundException) { return null; }
    }

    internal static async Task WriteAsync<T>(string file, T document, CancellationToken ct)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        var temporary = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            await using (var stream = File.Create(temporary))
                await JsonSerializer.SerializeAsync(stream, document, Json, ct);
            ct.ThrowIfCancellationRequested();
            File.Move(temporary, file, true);
        }
        finally { File.Delete(temporary); }
    }
}

internal sealed record MotionRenderPointer(Guid JobId);
internal sealed class MotionConflictException(string message) : Exception(message);
