using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core;

namespace ClipForge.Api.Services.Motion;

public sealed record MotionProject(Guid Id, string Name, Guid RevisionId, DateTimeOffset UpdatedAt);
public sealed record MotionWorkspace(MotionProject Project, MotionDocument Document, MotionAsset[] Assets, Guid? RenderJobId);
public sealed record MotionAsset(Guid Id, string Name, string Kind, string ContentType, int DurationFrames);

/// <summary>Motion projects store immutable revisions and assets under the configured data root.</summary>
public sealed class MotionStore(AppPaths paths, IExternalProcessRunner processes)
{
    internal static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        RespectNullableAnnotations = true
    };
    private readonly string _root = paths.SafeUnderRoot(Path.Combine(paths.Root, "motion"));
    private readonly SemaphoreSlim _writes = new(1, 1);
    internal const long MaxAssetBytes = 80L * 1024 * 1024;

    private string ProjectPath(Guid id) => Path.Combine(_root, "projects", id.ToString("N"));
    private string ProjectFile(Guid id) => Path.Combine(ProjectPath(id), "project.json");
    private string RevisionPath(Guid id, Guid revision) => Path.Combine(ProjectPath(id), "revisions", $"{revision:N}.json");
    private string AssetPath(Guid id, Guid asset) => Path.Combine(ProjectPath(id), "assets", asset.ToString("N"));
    internal string RenderPath(Guid id) => Path.Combine(_root, "renders", id.ToString("N"));
    internal string RenderPointer(Guid id, Guid revision) => Path.Combine(ProjectPath(id), "jobs", $"{revision:N}.json");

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
        if (document.Layers.Any(layer => layer.AssetId.HasValue))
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
        foreach (var layer in document.Layers.Where(layer => layer.AssetId.HasValue))
        {
            var asset = assets.FirstOrDefault(item => item.Id == layer.AssetId);
            if (asset is null || asset.Kind != layer.Kind ||
                (asset.Kind == "video" && (long)layer.SourceStartFrame + layer.EndFrame - layer.StartFrame > asset.DurationFrames))
                throw new ArgumentException($"Arquivo ausente, incompatível ou curto demais na camada “{layer.Name}”.");
        }
    }

    public async Task<MotionAsset> ImportAsync(Guid id, IFormFile input, CancellationToken ct)
    {
        await RequireProjectAsync(id, ct);
        if (input.Length <= 0 || input.Length > MaxAssetBytes)
            throw new ArgumentException("Selecione um arquivo local de até 80 MB.");
        (string Format, string Codec, string Mime, string Kind) type = Path.GetExtension(input.FileName).ToLowerInvariant() switch
        {
            ".png" => ("png_pipe", "png", "image/png", "image"),
            ".jpg" or ".jpeg" => ("jpeg_pipe", "mjpeg", "image/jpeg", "image"),
            ".mp4" => ("mov", "h264", "video/mp4", "video"),
            _ => throw new ArgumentException("Use um PNG, JPEG ou MP4 com vídeo H.264.")
        };
        var assetId = Guid.NewGuid();
        var folder = AssetPath(id, assetId);
        Directory.CreateDirectory(folder);
        var incoming = Path.Combine(folder, "upload");
        string? unpublished = null;
        try
        {
            await using (var stream = File.Create(incoming))
                await input.CopyToAsync(stream, ct);

            // Force a local demuxer and protocol so an uploaded playlist cannot open other inputs.
            var result = await processes.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file",
                "-f", type.Format, "-show_entries", "stream=codec_name,width,height:format=duration", "-select_streams",
                "v:0", "-of", "json", incoming], ct, timeout: TimeSpan.FromSeconds(30));
            using var probe = JsonDocument.Parse(result.StandardOutput);
            var streams = probe.RootElement.GetProperty("streams");
            if (streams.GetArrayLength() != 1 || streams[0].GetProperty("codec_name").GetString() != type.Codec ||
                streams[0].GetProperty("width").GetInt32() is < 1 or > 4096 ||
                streams[0].GetProperty("height").GetInt32() is < 1 or > 4096)
                throw new ArgumentException("O arquivo não tem uma trilha visual compatível de até 4096 pixels por lado.");
            var frames = type.Kind == "video" ? VideoFrames(probe.RootElement) : 0;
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
            throw new ArgumentException("O FFprobe não conseguiu ler o arquivo visual.");
        }
        finally
        {
            File.Delete(incoming);
            if (unpublished is not null) File.Delete(unpublished);
        }
    }

    private static int VideoFrames(JsonElement probe)
    {
        if (!probe.TryGetProperty("format", out var format) || !format.TryGetProperty("duration", out var value) ||
            !double.TryParse(value.GetString(), System.Globalization.CultureInfo.InvariantCulture, out var duration) ||
            !double.IsFinite(duration) || duration * MotionDocument.Fps < 1)
            throw new ArgumentException("A duração do vídeo é inválida.");
        return (int)Math.Min(int.MaxValue, Math.Floor(duration * MotionDocument.Fps + 0.000001));
    }

    internal string AssetFile(Guid project, MotionAsset asset) => Path.Combine(AssetPath(project, asset.Id), asset.ContentType switch
    {
        "image/png" => "source.png",
        "image/jpeg" => "source.jpg",
        "video/mp4" => "source.mp4",
        _ => throw new InvalidOperationException("Tipo do arquivo visual inválido.")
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
