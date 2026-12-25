using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Data;
using ClipForge.Api.Services.VisualAssets;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// The music a project may use (docs/index.html#musica-sequencia): only files the user sends, with their license and authorization.
/// Nothing is ever fetched. The bytes are kept as they came, under their own hash, and the record of each file is immutable.
/// </summary>
public sealed partial class SequenceMusicAssets(IDbContextFactory<AppDbContext> factory, AppPaths paths, IExternalProcessRunner runner,
    TimeProvider clock)
{
    internal const string Contract = "clipforge.sequence-music-asset";
    /// <summary>From the decoder to the samples of the sequence. The length is counted, and the render cuts, on this same sound.</summary>
    internal const string Sound = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=N/SR/TB";
    private const string InvalidFile = "Use uma música em WAV, FLAC, MP3 ou M4A, sem faixa de vídeo e sem erro de leitura. Se o arquivo toca em outros programas, exporte-o de novo em WAV.";
    private const double SilentLufs = -69;
    internal static readonly string[] Formats = ["wav", "flac", "mp3", "m4a"];
    private sealed record Entry(string Schema, int Version, SequenceMusicMedia Media, SequenceBrollCredit Credit);

    internal async Task<SequenceMusicAsset> ImportAsync(Guid projectId, HttpRequest request, CancellationToken ct)
    {
        await RequireProjectAsync(projectId, ct);
        var (input, file) = await VisualAssetEndpoints.ReadLocalUploadAsync(request, ct);
        VisualAssetValidation.ValidateLocal(input, clock.GetUtcNow());
        var staged = paths.SafeUnderRoot(Path.Combine(BlobRoot, "staging", $"{Guid.NewGuid():N}.upload"));
        Directory.CreateDirectory(Path.GetDirectoryName(staged)!);
        try
        {
            await using (var output = new FileStream(staged, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                await file.CopyToAsync(output, ct);
            var media = await MeasureAsync(staged, ct);
            await PublishAsync(staged, media, ct);
            return await RecordAsync(projectId, media, new(input.Title!, input.Creator!, input.License!, input.Authorization!, input.AccessedAt,
                input.SourceUrl, input.LicenseUrl, input.Restrictions, input.ReviewFlags ?? []), ct);
        }
        finally { File.Delete(staged); }
    }

    internal async Task<IReadOnlyList<SequenceMusicAsset>> ListAsync(Guid projectId, CancellationToken ct)
    {
        await RequireProjectAsync(projectId, ct);
        var folder = CatalogFolder(projectId);
        if (!Directory.Exists(folder)) return [];
        var assets = new List<SequenceMusicAsset>();
        foreach (var id in Directory.EnumerateFiles(folder, "*.json").Select(Path.GetFileNameWithoutExtension).Where(ValidId))
            assets.Add(await GetAsync(projectId, id!, ct));
        return assets.OrderBy(asset => asset.Credit.Title, StringComparer.OrdinalIgnoreCase).ThenBy(asset => asset.Id).ToArray();
    }

    internal async Task<SequenceMusicAsset> GetAsync(Guid projectId, string id, CancellationToken ct)
    {
        if (!ValidId(id)) throw new ArgumentException("Informe o identificador SHA-256 de uma música do acervo deste projeto.");
        try
        {
            var bytes = await File.ReadAllBytesAsync(CatalogPath(projectId, id), ct);
            if (Convert.ToHexStringLower(SHA256.HashData(bytes)) != id ||
                JsonSerializer.Deserialize<Entry>(bytes, SequenceReviewJson.Options) is not
                    { Schema: Contract, Version: 1, Media: not null, Credit: not null } entry)
                throw new SequenceMediaException("O registro da música foi alterado depois da autorização. Envie o arquivo de novo.");
            if (string.IsNullOrWhiteSpace(entry.Credit.License) || string.IsNullOrWhiteSpace(entry.Credit.Authorization))
                throw new SequenceMediaException("O registro da música não tem licença ou autorização. Envie o arquivo de novo com as duas.");
            return new(id, entry.Media, entry.Credit);
        }
        catch (Exception error) when (error is FileNotFoundException or DirectoryNotFoundException)
        {
            throw new KeyNotFoundException("Música não encontrada no acervo deste projeto.");
        }
        catch (JsonException) { throw new SequenceMediaException("O registro da música não pode ser lido. Envie o arquivo de novo."); }
    }

    internal async Task<(FileStream Stream, string ContentType)> OpenContentAsync(Guid projectId, string id, CancellationToken ct)
    {
        await RequireProjectAsync(projectId, ct);
        var media = (await GetAsync(projectId, id, ct)).Media;
        return (await OpenVerifiedAsync(media, ct), media.Extension switch
        {
            "wav" => "audio/wav", "flac" => "audio/flac", "mp3" => "audio/mpeg", _ => "audio/mp4"
        });
    }

    /// <summary>Opens the file after checking it against the hash that was authorized. The render holds the stream while it reads the path.</summary>
    internal Task<FileStream> OpenVerifiedAsync(SequenceMusicMedia media, CancellationToken ct) =>
        SequenceReviewService.OpenVerifiedFileAsync(BlobPath(media), media.Bytes, media.Sha256,
            "O arquivo da música não está no acervo ou mudou desde a autorização. Envie o arquivo de novo, ou retire a música da sequência.", ct);

    /// <summary>How FFmpeg opens a file of the catalog. The demuxer follows the signature seen on import, so that a playlist
    /// with another name never reaches the network or other files.</summary>
    internal static string[] InputArguments(string extension, string path) =>
        ["-protocol_whitelist", "file", "-f", extension switch
        {
            "wav" or "flac" or "mp3" => extension, "m4a" => "mov",
            _ => throw new InvalidOperationException("Extensão de música inválida.")
        }, .. extension == "m4a" ? new[] { "-enable_drefs", "0" } : [], "-i", path];

    private async Task<SequenceMusicMedia> MeasureAsync(string path, CancellationToken ct)
    {
        string extension, sha256;
        long bytes;
        await using (var stream = File.OpenRead(path))
        {
            var header = new byte[12];
            extension = await stream.ReadAtLeastAsync(header, header.Length, throwOnEndOfStream: false, ct) == header.Length
                ? Extension(header) : throw new ArgumentException(InvalidFile);
            stream.Position = 0;
            sha256 = Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct));
            bytes = stream.Length;
        }
        try
        {
            var input = InputArguments(extension, path);
            // «V» leaves the cover picture out: it is common in a music file and is not a video.
            var pictures = await runner.RunAsync("ffprobe", ["-v", "error", .. input[..^2], "-select_streams", "V",
                "-show_entries", "stream=codec_name", "-of", "csv=p=0", path], ct, timeout: TimeSpan.FromSeconds(30));
            if (!string.IsNullOrWhiteSpace(pictures.StandardOutput)) throw new ArgumentException(InvalidFile);
            // The render stops at the first decoding error, so a damaged file is refused here and not in the middle of a video.
            var log = (await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostdin", "-nostats", "-loglevel", "info", "-xerror",
                "-threads", "1", .. input, "-map", "0:a:0", "-af",
                $"{Sound},ebur128@music=framelog=quiet,astats@music=measure_perchannel=none:measure_overall=Number_of_samples",
                "-f", "null", "-"], ct, timeout: TimeSpan.FromMinutes(5))).StandardError;
            if (!long.TryParse(SampleCount().Match(log).Groups[1].Value, NumberStyles.None, CultureInfo.InvariantCulture, out var samples) ||
                samples < SequenceRenderPlan.SampleRate)
                throw new ArgumentException("A música precisa ter pelo menos 1 segundo de som.");
            return new(sha256, extension, bytes, samples,
                double.TryParse(Loudness().Match(log).Groups[1].Value, NumberStyles.Float, CultureInfo.InvariantCulture, out var lufs) &&
                double.IsFinite(lufs) && lufs > SilentLufs ? lufs : null);
        }
        catch (ProcessFailedException) { throw new ArgumentException(InvalidFile); }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested) { throw new ArgumentException(InvalidFile); }
    }

    private static string Extension(ReadOnlySpan<byte> header) =>
        header[..4].SequenceEqual("RIFF"u8) && header[8..12].SequenceEqual("WAVE"u8) ? "wav"
        : header[..4].SequenceEqual("fLaC"u8) ? "flac"
        : header[4..8].SequenceEqual("ftyp"u8) ? "m4a"
        : header[..3].SequenceEqual("ID3"u8) || header[0] == 0xFF && (header[1] & 0xE6) == 0xE2 ? "mp3"
        : throw new ArgumentException(InvalidFile);

    private async Task PublishAsync(string staged, SequenceMusicMedia media, CancellationToken ct)
    {
        var target = BlobPath(media);
        Directory.CreateDirectory(Path.GetDirectoryName(target)!);
        // The rename publishes complete bytes. The same music sent again finds them there, and they must still be the same.
        try { File.Move(staged, target); }
        catch (IOException) when (File.Exists(target)) { await using var existing = await OpenVerifiedAsync(media, ct); }
    }

    private async Task<SequenceMusicAsset> RecordAsync(Guid projectId, SequenceMusicMedia media, SequenceBrollCredit credit, CancellationToken ct)
    {
        var bytes = JsonSerializer.SerializeToUtf8Bytes(new Entry(Contract, 1, media, credit), SequenceReviewJson.Options);
        var id = Convert.ToHexStringLower(SHA256.HashData(bytes));
        var target = CatalogPath(projectId, id);
        Directory.CreateDirectory(Path.GetDirectoryName(target)!);
        var temporary = $"{target}.{Guid.NewGuid():N}.tmp";
        try
        {
            await File.WriteAllBytesAsync(temporary, bytes, ct);
            ct.ThrowIfCancellationRequested();
            // The name is the hash of the content: a record that is already there says the same, or was altered and is refused.
            try { File.Move(temporary, target); }
            catch (IOException) when (File.Exists(target)) { return await GetAsync(projectId, id, ct); }
        }
        finally { File.Delete(temporary); }
        return new(id, media, credit);
    }

    private async Task RequireProjectAsync(Guid projectId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        if (!await db.Projects.AnyAsync(project => project.Id == projectId, ct)) throw new KeyNotFoundException("Projeto não encontrado.");
    }

    private static bool ValidId(string? id) => id is { Length: 64 } && id.All(char.IsAsciiHexDigitLower);
    private string BlobRoot => Path.Combine(paths.Root, "production", "sequence-music");
    private string BlobPath(SequenceMusicMedia media) => ValidId(media.Sha256) && Formats.Contains(media.Extension)
        ? paths.SafeUnderRoot(Path.Combine(BlobRoot, "media", media.Sha256[..2], $"{media.Sha256}.{media.Extension}"))
        : throw new SequenceMediaException("O registro da música tem um hash ou formato inválido.");
    private string CatalogFolder(Guid projectId) => paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-music"));
    private string CatalogPath(Guid projectId, string id) => Path.Combine(CatalogFolder(projectId), $"{id}.json");

    // From the end: the log also prints the tags of the file, which anyone can write.
    [GeneratedRegex(@"\[astats@music\b[^\]]*\] Number of samples: (\d+)", RegexOptions.RightToLeft)] private static partial Regex SampleCount();
    [GeneratedRegex(@"\[ebur128@music\b[^\]]*\] Summary:\s+Integrated loudness:\s+I:\s+(\S+) LUFS", RegexOptions.RightToLeft)] private static partial Regex Loudness();
}
