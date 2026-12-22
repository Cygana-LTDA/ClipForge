using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Core.Animation;

namespace ClipForge.Api.Services.Animation;

/// <summary>
/// An imported file of an animation project (<c>asset</c> props reference <see cref="AssetId"/>). Immutable: the bytes
/// never change after import, so <see cref="Sha256"/> identifies them for the render input and the frame cache.
/// </summary>
/// <param name="FileName">The name the file was imported with (display only; the stored file is <c>content.&lt;ext&gt;</c>).</param>
/// <param name="Video">Width, height and duration read by ffprobe at import; only for <c>video</c>.</param>
/// <param name="Lottie">Size, rate and length read from the file at import; only for <c>lottie</c>.</param>
public sealed record AnimationAsset(Guid AssetId, Guid ProjectId, string Kind, string FileName, string Extension, string MediaType,
    long Bytes, string Sha256, DateTimeOffset CreatedAt, AnimationAssetVideo? Video = null, AnimationLottieInfo? Lottie = null);

public sealed record AnimationAssetVideo(int Width, int Height, double? DurationSeconds);

/// <summary>An asset with the absolute path of its file (never sent to clients: agents get the content route).</summary>
public sealed record AnimationAssetFile(AnimationAsset Asset, string Path);

/// <summary>The import result: <see cref="Created"/> is false when the project already had the same bytes.</summary>
public sealed record AnimationAssetImport(AnimationAsset Asset, bool Created);

/// <summary>
/// An import the API refuses: <see cref="Code"/> is stable for agents and <see cref="Status"/> is the HTTP status
/// (413 too large, 415 extension outside the whitelist, 422 content that is not what the extension says).
/// <see cref="Issues"/> lists what a refused Lottie has, with pointers inside the file.
/// </summary>
public sealed class AnimationAssetRefusedException(string code, string message, int status, IReadOnlyList<AnimationIssue>? issues = null) : Exception(message)
{
    public IReadOnlyList<AnimationIssue>? Issues { get; } = issues;
    public string Code { get; } = code;
    public int Status { get; } = status;
}

/// <summary>
/// The asset store of animation projects (docs/index.html, animation API: "Assets do projeto"). Imports are a raw
/// request body with the file name in the query; the kind comes from a whitelist of extensions and the content is
/// checked (image magic bytes; video and audio by ffprobe, whose output is untrusted and read only for the stream
/// types and the frame size; a Lottie by <see cref="AnimationLottie"/>, which refuses what the player would not draw).
/// </summary>
/// <remarks>
/// <para>Layout under the animation root: <c>projects/{project:N}/assets/{asset:N}/asset.json</c> (metadata) and
/// <c>content.&lt;ext&gt;</c> (the bytes as received), plus the Player's frame cache of a video
/// (<see cref="AnimationVideoFrameCache"/>) in the same folder. A folder is listed only with its <c>asset.json</c>.</para>
/// <para>Atomicity: the body is streamed to <c>assets/.incoming/</c> (same volume) while its SHA-256 is computed; the
/// file and its metadata are assembled in a staging folder there and the whole folder is moved into place in one
/// rename, so a reader sees a complete asset or none. Idempotency: per (project, SHA-256), checked under the store
/// lock, so sending the same bytes again returns the existing asset (also when two requests race). A cancelled or
/// refused import deletes its temporary file.</para>
/// </remarks>
public sealed class AnimationAssetStore(AppPaths paths, AnimationTools tools, IExternalProcessRunner processes)
{
    /// <summary>2 GiB: a few minutes of 1080p B-roll; the Kestrel-wide upload limit is larger.</summary>
    public const long MaxAssetBytes = 2L * 1024 * 1024 * 1024;
    public const int MaxFileNameLength = 200;
    private const int MaxReportedIssues = 50;
    private const string MetadataName = "asset.json";
    private const string IncomingName = ".incoming";

    /// <summary>Extension → (kind, media type). Images Chromium decodes; any video and audio FFmpeg reads.</summary>
    private static readonly IReadOnlyDictionary<string, (string Kind, string MediaType)> Types =
        new Dictionary<string, (string, string)>(StringComparer.OrdinalIgnoreCase)
        {
            [".jpg"] = ("image", "image/jpeg"), [".jpeg"] = ("image", "image/jpeg"), [".png"] = ("image", "image/png"), [".webp"] = ("image", "image/webp"),
            [".mp4"] = ("video", "video/mp4"), [".mov"] = ("video", "video/quicktime"), [".m4v"] = ("video", "video/x-m4v"),
            [".webm"] = ("video", "video/webm"), [".mkv"] = ("video", "video/x-matroska"),
            [".wav"] = ("audio", "audio/wav"), [".mp3"] = ("audio", "audio/mpeg"), [".m4a"] = ("audio", "audio/mp4"),
            [".flac"] = ("audio", "audio/flac"), [".ogg"] = ("audio", "audio/ogg"),
            [".json"] = ("lottie", "application/json"),
        };

    public static IReadOnlyCollection<string> Extensions => Types.Keys.ToArray();

    private readonly string _projects = paths.SafeUnderRoot(Path.Combine(paths.Root, "animation", "projects"));
    private readonly SemaphoreSlim _writes = new(1, 1);

    private string ProjectFolder(Guid project) => Path.Combine(_projects, project.ToString("N"));
    /// <summary>The project's assets folder: what the render input adds to <c>allowedRoots</c> when an asset is used.</summary>
    public string AssetsRoot(Guid project) => Path.Combine(ProjectFolder(project), "assets");
    public string AssetFolder(Guid project, Guid asset) => Path.Combine(AssetsRoot(project), asset.ToString("N"));
    public string ContentPath(AnimationAsset asset) => Path.Combine(AssetFolder(asset.ProjectId, asset.AssetId), "content" + asset.Extension);

    public async Task<IReadOnlyList<AnimationAsset>> ListAsync(Guid project, CancellationToken ct)
    {
        var root = AssetsRoot(project);
        if (!Directory.Exists(root)) return [];
        var assets = new List<AnimationAsset>();
        foreach (var folder in Directory.EnumerateDirectories(root))
        {
            var name = Path.GetFileName(folder);
            if (name.StartsWith('.') || !Guid.TryParseExact(name, "N", out var id)) continue;
            if (await AnimationStore.ReadAsync<AnimationAsset>(Path.Combine(folder, MetadataName), ct) is { } asset &&
                asset.AssetId == id && asset.ProjectId == project)
                assets.Add(asset);
        }
        return assets.OrderBy(asset => asset.CreatedAt).ThenBy(asset => asset.AssetId).ToArray();
    }

    /// <summary>The project's assets with their file paths (for the validation context and the render input).</summary>
    public async Task<IReadOnlyList<AnimationAssetFile>> FilesAsync(Guid project, CancellationToken ct) =>
        (await ListAsync(project, ct)).Select(asset => new AnimationAssetFile(asset, ContentPath(asset))).ToArray();

    public async Task<AnimationAsset> RequireAsync(Guid project, Guid asset, CancellationToken ct) =>
        await AnimationStore.ReadAsync<AnimationAsset>(Path.Combine(AssetFolder(project, asset), MetadataName), ct) is { } found &&
        found.AssetId == asset && found.ProjectId == project
            ? found
            : throw new KeyNotFoundException("Asset não encontrado neste projeto de animação.");

    /// <summary>
    /// Checks the stored file against its recorded size and SHA-256 (hash cached by length and write time) before it is
    /// handed to the renderer, which verifies the hash again in its preflight.
    /// </summary>
    public void Verify(AnimationAssetFile file)
    {
        var info = new FileInfo(file.Path);
        if (!info.Exists || info.Length != file.Asset.Bytes || tools.Sha256(info.FullName) != file.Asset.Sha256)
            throw new InvalidDataException($"O arquivo do asset {file.Asset.AssetId} não corresponde ao tamanho ou ao SHA-256 registrados na importação.");
    }

    /// <summary>
    /// Imports <paramref name="body"/> as an asset of <paramref name="project"/> (which the caller has checked exists).
    /// The kind comes from the extension of <paramref name="fileName"/>; the content must match it.
    /// </summary>
    public async Task<AnimationAssetImport> ImportAsync(Guid project, string? fileName, Stream body, long? contentLength, CancellationToken ct)
    {
        var name = fileName?.Trim() ?? "";
        if (name.Length is 0 or > MaxFileNameLength || name != Path.GetFileName(name) || name.Any(char.IsControl) ||
            name.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)
            throw new ArgumentException($"Informe fileName (1 a {MaxFileNameLength} caracteres, só o nome do arquivo, com extensão).");
        var extension = Path.GetExtension(name).ToLowerInvariant();
        if (!Types.TryGetValue(extension, out var type))
            throw new AnimationAssetRefusedException("animation.asset_unsupported",
                $"A extensão \"{extension}\" não é aceita. Aceitas: {string.Join(", ", Types.Keys)}.", StatusCodes.Status415UnsupportedMediaType);
        // A Lottie is read whole into memory to be validated, so its limit is the validator's (plus a UTF-8 BOM).
        var limit = type.Kind == "lottie" ? AnimationLottie.MaxBytes + 3 : MaxAssetBytes;
        if (contentLength > limit) throw TooLarge(limit);

        var incoming = Path.Combine(AssetsRoot(project), IncomingName);
        Directory.CreateDirectory(incoming);
        var temporary = Path.Combine(incoming, Guid.NewGuid().ToString("N") + ".part");
        string? staging = null;
        try
        {
            var (bytes, sha) = await CopyAsync(body, temporary, limit, ct);
            if (bytes == 0) throw new AnimationAssetRefusedException("animation.asset_invalid", "O arquivo está vazio.", StatusCodes.Status422UnprocessableEntity);
            var (video, lottie) = type.Kind == "lottie"
                ? ((AnimationAssetVideo?)null, InspectLottie(await File.ReadAllBytesAsync(temporary, ct)))
                : (await InspectAsync(temporary, type.Kind, ct), null);

            await _writes.WaitAsync(ct);
            try
            {
                // Idempotent per (project, SHA-256): the same bytes are the same asset, whatever the file name.
                if ((await ListAsync(project, ct)).FirstOrDefault(asset => asset.Sha256 == sha) is { } existing)
                    return new(existing, false);
                var asset = new AnimationAsset(Guid.NewGuid(), project, type.Kind, name, extension, type.MediaType, bytes, sha,
                    DateTimeOffset.UtcNow, video, lottie);
                staging = Path.Combine(incoming, asset.AssetId.ToString("N"));
                Directory.CreateDirectory(staging);
                File.Move(temporary, Path.Combine(staging, "content" + extension));
                await AnimationStore.WriteAsync(Path.Combine(staging, MetadataName), asset, ct);
                ct.ThrowIfCancellationRequested();
                // One rename publishes the complete folder (file + metadata).
                Directory.Move(staging, AssetFolder(project, asset.AssetId));
                staging = null;
                return new(asset, true);
            }
            finally { _writes.Release(); }
        }
        finally
        {
            TryDelete(temporary);
            if (staging is not null) await AnimationRendering.DeleteDirectoryAsync(staging);
        }
    }

    private static AnimationAssetRefusedException TooLarge(long limit) => new("animation.asset_too_large",
        limit == MaxAssetBytes ? $"O arquivo passa de {MaxAssetBytes / (1024 * 1024 * 1024)} GiB."
            : $"O Lottie passa de {AnimationLottie.MaxBytes / (1024 * 1024)} MiB: reduza as imagens embutidas.",
        StatusCodes.Status413PayloadTooLarge);

    /// <summary>Streams the body to <paramref name="file"/>, hashing as it goes and stopping at the size limit.</summary>
    private static async Task<(long Bytes, string Sha256)> CopyAsync(Stream body, string file, long limit, CancellationToken ct)
    {
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var buffer = new byte[1 << 16];
        long total = 0;
        await using (var output = new FileStream(file, FileMode.CreateNew, FileAccess.Write, FileShare.None, 1 << 16, useAsync: true))
        {
            int read;
            while ((read = await ReadAsync(body, buffer, limit, ct)) > 0)
            {
                total += read;
                if (total > limit) throw TooLarge(limit);
                hash.AppendData(buffer, 0, read);
                await output.WriteAsync(buffer.AsMemory(0, read), ct);
            }
        }
        return (total, Convert.ToHexStringLower(hash.GetHashAndReset()));
    }

    /// <summary>Kestrel enforces the endpoint's body limit by throwing on read; that is the same refusal as our own count.</summary>
    private static async Task<int> ReadAsync(Stream body, byte[] buffer, long limit, CancellationToken ct)
    {
        try { return await body.ReadAsync(buffer, ct); }
        catch (BadHttpRequestException error) when (error.StatusCode == StatusCodes.Status413PayloadTooLarge) { throw TooLarge(limit); }
    }

    /// <summary>
    /// Checks that the content is what the extension says. Images: the magic bytes of JPEG, PNG or WebP. Video and audio:
    /// ffprobe must find a stream of that type (a video also needs a positive frame size). ffprobe output is untrusted:
    /// bounded, parsed as JSON and read only for those fields; any failure is a refusal, never a guess.
    /// </summary>
    private async Task<AnimationAssetVideo?> InspectAsync(string file, string kind, CancellationToken ct)
    {
        if (kind == "image")
        {
            var header = new byte[12];
            int read;
            await using (var stream = File.OpenRead(file)) read = await stream.ReadAtLeastAsync(header, 12, throwOnEndOfStream: false, ct);
            var ok = read >= 12 && (header.AsSpan(0, 3).SequenceEqual((byte[])[0xFF, 0xD8, 0xFF]) ||
                header.AsSpan(0, 8).SequenceEqual((byte[])[0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A]) ||
                header.AsSpan(0, 4).SequenceEqual("RIFF"u8) && header.AsSpan(8, 4).SequenceEqual("WEBP"u8));
            return ok ? null : throw Invalid("O conteúdo não é uma imagem JPEG, PNG ou WebP.");
        }
        ProcessResult result;
        try
        {
            result = await processes.RunAsync(tools.RequireFfprobe(),
                ["-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", file], ct, timeout: TimeSpan.FromMinutes(1));
        }
        catch (ProcessFailedException) { throw Invalid($"O ffprobe não conseguiu ler o arquivo como {kind}."); }
        if (result.StandardOutput.Length > 1_000_000) throw Invalid("A saída do ffprobe é grande demais para ser lida.");
        try
        {
            using var json = JsonDocument.Parse(result.StandardOutput);
            var streams = json.RootElement.TryGetProperty("streams", out var list) && list.ValueKind == JsonValueKind.Array
                ? list.EnumerateArray().Where(item => item.ValueKind == JsonValueKind.Object).ToArray() : [];
            static string? Text(JsonElement item, string name) =>
                item.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String ? value.GetString() : null;
            static int Int(JsonElement item, string name) =>
                item.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out var number) ? number : 0;
            if (kind == "audio")
                return streams.Any(item => Text(item, "codec_type") == "audio") ? null : throw Invalid("O arquivo não tem faixa de áudio.");
            var video = streams.FirstOrDefault(item => Text(item, "codec_type") == "video" && Int(item, "width") > 0 && Int(item, "height") > 0);
            if (video.ValueKind != JsonValueKind.Object) throw Invalid("O arquivo não tem faixa de vídeo.");
            double? duration = json.RootElement.TryGetProperty("format", out var format) && format.ValueKind == JsonValueKind.Object &&
                Text(format, "duration") is { } text && double.TryParse(text, System.Globalization.NumberStyles.Float,
                    System.Globalization.CultureInfo.InvariantCulture, out var seconds) && double.IsFinite(seconds) && seconds >= 0
                ? seconds : null;
            return new(Int(video, "width"), Int(video, "height"), duration);
        }
        catch (JsonException) { throw Invalid("A saída do ffprobe não é JSON."); }
    }

    /// <summary>
    /// The renderer runs the TypeScript twin of this check again before drawing; refusing here tells the author what to
    /// change in the export while the file is at hand.
    /// </summary>
    private static AnimationLottieInfo InspectLottie(byte[] bytes)
    {
        var result = AnimationLottie.Validate(bytes);
        if (result.Info is { } info) return info;
        var first = result.Issues[0];
        var more = result.Issues.Count > 1 ? $" (e mais {result.Issues.Count - 1})" : "";
        throw new AnimationAssetRefusedException("animation.asset_invalid", $"O Lottie não é aceito: \"{first.Path}\": {first.Message}{more}",
            StatusCodes.Status422UnprocessableEntity, result.Issues.Take(MaxReportedIssues).ToArray());
    }

    private static AnimationAssetRefusedException Invalid(string message) =>
        new("animation.asset_invalid", message, StatusCodes.Status422UnprocessableEntity);

    private static void TryDelete(string file)
    {
        try { File.Delete(file); }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { } // best effort; .incoming is ours
    }
}
