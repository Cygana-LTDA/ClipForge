using System.Buffers;
using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using static ClipForge.Api.Services.VisualAssets.VisualAssetValidation;

namespace ClipForge.Api.Services.VisualAssets;

public sealed class VisualAssetStorage(AppPaths paths, IExternalProcessRunner processes)
{
    internal const long MaximumBytes = 256L * 1024 * 1024;
    private const string Root = "production/visual-assets";

    internal async Task<StagedVisualAsset> StageAsync(Stream source, CancellationToken ct)
    {
        var temporary = paths.SafeUnderRoot(Path.Combine(paths.Root, Root, "staging", $"{Guid.NewGuid():N}.upload"));
        Directory.CreateDirectory(Path.GetDirectoryName(temporary)!);
        try
        {
            var bytes = await CopyAsync(source, temporary, ct);
            var inspected = await ProbeAsync(temporary, bytes, ct);
            return new StagedVisualAsset(temporary, bytes.Sha256, bytes.Length, inspected);
        }
        catch
        {
            File.Delete(temporary);
            throw;
        }
    }

    internal async Task PublishAsync(StagedVisualAsset asset, CancellationToken ct)
    {
        var path = PathFor(asset.Sha256, asset.Media.Extension);
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        try
        {
            // The rename publishes complete bytes and allows concurrent acquisitions of the same asset.
            File.Move(asset.TemporaryPath, path);
        }
        catch (IOException) when (File.Exists(path))
        {
            await using var existing = File.OpenRead(path);
            var hash = Convert.ToHexStringLower(await SHA256.HashDataAsync(existing, ct));
            if (!string.Equals(hash, asset.Sha256, StringComparison.Ordinal))
                throw Error(409, "visual_blob_invalid", "O arquivo local no endereço do hash foi alterado.");
        }
    }

    internal string PathFor(string sha256, string extension)
    {
        if (sha256.Length != 64 || !sha256.All(char.IsAsciiHexDigitLower) || extension is not ("jpg" or "png" or "webp" or "mp4"))
            throw new InvalidOperationException("Metadados persistidos contêm um caminho de asset inválido.");
        return paths.SafeUnderRoot(Path.Combine(paths.Root, Root, "media", sha256[..2], $"{sha256}.{extension}"));
    }

    internal static string ContentType(string extension) => extension switch
    {
        "jpg" => "image/jpeg",
        "png" => "image/png",
        "webp" => "image/webp",
        "mp4" => "video/mp4",
        _ => throw new InvalidOperationException("Extensão de asset inválida."),
    };

    private static async Task<StagedBytes> CopyAsync(Stream source, string path, CancellationToken ct)
    {
        await using var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None, 81920, FileOptions.Asynchronous);
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var header = new byte[16];
        var headerBytes = 0;
        var buffer = ArrayPool<byte>.Shared.Rent(81920);
        long length = 0;
        try
        {
            int count;
            while ((count = await source.ReadAsync(buffer, ct)) > 0)
            {
                length += count;
                if (length > MaximumBytes)
                    throw Error(413, "asset_too_large", "O asset excede 256 MiB.");
                if (headerBytes < header.Length)
                {
                    var copied = Math.Min(header.Length - headerBytes, count);
                    Buffer.BlockCopy(buffer, 0, header, headerBytes, copied);
                    headerBytes += copied;
                }
                hash.AppendData(buffer, 0, count);
                await output.WriteAsync(buffer.AsMemory(0, count), ct);
            }
        }
        finally { ArrayPool<byte>.Shared.Return(buffer); }

        if (headerBytes < header.Length)
            throw InvalidMedia();
        return new StagedBytes(Convert.ToHexStringLower(hash.GetHashAndReset()), length, header);
    }

    private async Task<VisualMediaInspection> ProbeAsync(string path, StagedBytes bytes, CancellationToken ct)
    {
        var type = ReadType(bytes.Header);
        try
        {
            // Match a known signature to an explicit demuxer. In particular, arbitrary playlists
            // must not make ffprobe fetch network URLs or open other files from the machine.
            var arguments = new List<string> { "-v", "error", "-protocol_whitelist", "file", "-f", type.Demuxer };
            if (type.Kind == "video")
                arguments.AddRange(["-enable_drefs", "0"]);
            arguments.AddRange(["-select_streams", "V:0", "-show_entries", "stream=codec_name,width,height,duration:format=duration", "-of", "json", path]);
            var result = await processes.RunAsync("ffprobe", arguments, ct, timeout: TimeSpan.FromSeconds(30));
            using var payload = JsonDocument.Parse(result.StandardOutput);
            var stream = payload.RootElement.GetProperty("streams").EnumerateArray().Single();
            var width = stream.GetProperty("width").GetInt32();
            var height = stream.GetProperty("height").GetInt32();
            var codec = stream.GetProperty("codec_name").GetString();
            if (width is < 1 or > 16384 || height is < 1 or > 16384 || codec != type.Codec)
                throw InvalidMedia();
            double duration = 0;
            if (type.Kind == "video" && (!payload.RootElement.GetProperty("format").TryGetProperty("duration", out var observed)
                || !double.TryParse(observed.GetString(), NumberStyles.Float, CultureInfo.InvariantCulture, out duration)
                || !double.IsFinite(duration) || duration <= 0d))
                throw InvalidMedia();
            // An audio stream can outlast its video. Editing limits insertions to the video duration.
            double? videoDuration = stream.TryGetProperty("duration", out var visual) &&
                double.TryParse(visual.GetString(), NumberStyles.Float, CultureInfo.InvariantCulture, out var seconds) &&
                double.IsFinite(seconds) && seconds > 0 ? seconds : null;
            return new VisualMediaInspection(type.Kind, type.Extension, width, height, type.Kind == "video" ? duration : null, videoDuration);
        }
        catch (Exception error) when (error is JsonException or KeyNotFoundException or InvalidOperationException
            or ProcessFailedException or FormatException || error is OperationCanceledException && !ct.IsCancellationRequested)
        {
            throw InvalidMedia();
        }
    }

    private static (string Kind, string Extension, string Demuxer, string Codec) ReadType(ReadOnlySpan<byte> header)
    {
        if (header.StartsWith(new byte[] { 0xff, 0xd8, 0xff }))
            return ("image", "jpg", "jpeg_pipe", "mjpeg");
        if (header.StartsWith(new byte[] { 0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a }))
            return ("image", "png", "png_pipe", "png");
        if (header[..4].SequenceEqual("RIFF"u8) && header[8..12].SequenceEqual("WEBP"u8))
            return ("image", "webp", "webp_pipe", "webp");
        if (header[4..8].SequenceEqual("ftyp"u8))
            return ("video", "mp4", "mov", "h264");
        throw InvalidMedia();
    }

    private static Production.ProductionRequestException InvalidMedia() =>
        Error(400, "invalid_visual_media", "Use JPEG, PNG, WebP ou MP4 com vídeo H.264 válido.");

    private sealed record StagedBytes(string Sha256, long Length, byte[] Header);
}

internal sealed record VisualMediaInspection(string Kind, string Extension, int Width, int Height, double? DurationSeconds,
    double? VideoDurationSeconds);

internal sealed record StagedVisualAsset(string TemporaryPath, string Sha256, long ByteLength, VisualMediaInspection Media) : IDisposable
{
    public void Dispose() => File.Delete(TemporaryPath);
}
