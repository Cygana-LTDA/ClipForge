using System.Buffers;
using System.Buffers.Binary;
using System.Globalization;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Timeline;
using static ClipForge.Api.Services.Publication.PublicationEditorial;

namespace ClipForge.Api.Services.Publication;

/// <summary>Creates immutable local archives from a validated render. The database owns receipts, not partially written bytes.</summary>
public sealed class PublicationArchive(AppPaths paths, IExternalProcessRunner processes)
{
    internal const string VideoName = "video.mp4";
    internal const string MetadataName = "metadata.json";
    internal const string ThumbnailName = "thumbnail.png";
    internal const string CreditsName = "provenance.json";
    internal const string ManifestName = "manifest.json";
    internal static readonly IReadOnlyList<string> EntryNames = [VideoName, MetadataName, ThumbnailName, CreditsName, ManifestName];
    private static readonly DateTimeOffset EntryTime = new(1980, 1, 1, 0, 0, 0, TimeSpan.Zero);

    private const int ThumbnailLongSide = 1280;

    /// <summary>The cover keeps the shape of the video, with 1280 px on the longer side: 1280 × 720 for 16:9, 720 × 1280 for 9:16.</summary>
    internal static (int Width, int Height) ThumbnailSize(int videoWidth, int videoHeight)
    {
        if (videoWidth < 1 || videoHeight < 1)
            throw Conflict("publication_thumbnail_frame_invalid", "O vídeo aprovado não informa um tamanho válido.");
        var scale = (double)ThumbnailLongSide / Math.Max(videoWidth, videoHeight);
        return (Math.Max(1, (int)Math.Round(videoWidth * scale)), Math.Max(1, (int)Math.Round(videoHeight * scale)));
    }

    internal async Task<PreparedArchive> CreateAsync(TimelineApprovedOutput output, Guid projectId, PublicationRevisionDetail revision,
        PublicationProvenance provenance, int thumbnailFrame, CancellationToken ct)
    {
        var temporary = StagingPath(".zip");
        try
        {
            PublicationPackageManifest manifest;
            await using (var rendered = OpenVideo(output))
            {
                var thumbnail = await CaptureThumbnailAsync(output, thumbnailFrame, ct);
                using var zip = new ZipArchive(new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None,
                    128 * 1024, FileOptions.Asynchronous), ZipArchiveMode.Create);
                var video = await WriteVideoAsync(zip, rendered, output.VideoSha256, ct);
                var document = revision.Document;
                var selected = document.Thumbnails[document.SelectedThumbnail];
                var chapters = PublicationChapters.Resolve(output, document);
                var metadata = await WriteBytesAsync(zip, MetadataName, "application/json", Json(new PublicationMetadata(
                    document.Language, document.Titles[document.SelectedTitle], document.Descriptions[document.SelectedDescription],
                    document.Keywords, document.Disclosure, selected, document,
                    chapters.Count == 0 ? null : chapters, chapters.Count == 0 ? null : PublicationChapters.Text(chapters))), ct);
                var thumb = await WriteBytesAsync(zip, ThumbnailName, "image/png", thumbnail, ct);
                var credits = await WriteBytesAsync(zip, CreditsName, "application/json", Json(provenance), ct);
                manifest = new PublicationPackageManifest(projectId, revision.Id, revision.DocumentSha256,
                    provenance.BriefRevisionId, provenance.ResearchRevisionId, output.ScriptRevisionId, output.NarrationRevisionId,
                    output.TimelineRevisionId, output.Id, output.DocumentSha256, output.Width, output.Height, output.FramesPerSecond,
                    output.DurationFrames, thumbnailFrame, selected.ParagraphId, output.ReviewedAt, revision.Review!,
                    [video, metadata, thumb, credits]);
                await WriteBytesAsync(zip, ManifestName, "application/json", Json(manifest), ct);
            }
            await using var inspect = File.OpenRead(temporary);
            return new PreparedArchive(temporary, await HashAsync(inspect, ct), inspect.Length, manifest);
        }
        catch
        {
            File.Delete(temporary);
            throw;
        }
    }

    internal async Task<byte[]> GetThumbnailAsync(TimelineApprovedOutput output, int frame, CancellationToken ct)
    {
        await using var video = OpenVideo(output);
        if (await HashAsync(video, ct) != output.VideoSha256)
            throw Conflict("publication_video_hash_mismatch", "O MP4 local não corresponde à saída de vídeo aprovada.");
        return await CaptureThumbnailAsync(output, frame, ct);
    }

    private async Task<byte[]> CaptureThumbnailAsync(TimelineApprovedOutput output, int frame, CancellationToken ct)
    {
        if (output.FramesPerSecond < 1 || frame < 0 || frame >= output.DurationFrames)
            throw Conflict("publication_thumbnail_frame_invalid", "A proposta não aponta para um frame válido do vídeo aprovado.");
        var (width, height) = ThumbnailSize(output.Width, output.Height);
        var temporary = StagingPath(".png");
        try
        {
            // Seek just before the desired presentation timestamp. Accurate seek then discards earlier decoded frames.
            var timestamp = (Math.Max(0m, frame - 0.05m) / output.FramesPerSecond).ToString("0.000000", CultureInfo.InvariantCulture);
            await processes.RunAsync("ffmpeg", ["-hide_banner", "-v", "error", "-nostdin", "-n", "-protocol_whitelist", "file",
                "-ss", timestamp, "-i", paths.SafeUnderRoot(output.AbsolutePath), "-map", "0:v:0", "-an", "-sn", "-frames:v", "1",
                "-vf", string.Create(CultureInfo.InvariantCulture, $"scale={width}:{height}:flags=lanczos"), "-threads:v", "1", "-c:v", "png", "-update", "1", temporary], ct,
                timeout: TimeSpan.FromSeconds(30));
            var info = new FileInfo(temporary);
            if (!info.Exists || info.Length is < 33 or > 8 * 1024 * 1024)
                throw Conflict("publication_thumbnail_invalid", "O FFmpeg não produziu a thumbnail esperada.");
            var image = await File.ReadAllBytesAsync(temporary, ct);
            if (!IsThumbnail(image, width, height))
                throw Conflict("publication_thumbnail_invalid", $"O FFmpeg não produziu um PNG válido de {width} × {height}.");
            return image;
        }
        catch (ProcessFailedException)
        {
            throw Conflict("publication_thumbnail_failed", "Não foi possível extrair o frame com FFmpeg.");
        }
        finally { File.Delete(temporary); }
    }

    private static bool IsThumbnail(byte[] bytes, int width, int height) => bytes.AsSpan(0, 8).SequenceEqual(new byte[] { 137, 80, 78, 71, 13, 10, 26, 10 })
        && bytes.AsSpan(12, 4).SequenceEqual("IHDR"u8) && BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(16, 4)) == width
        && BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(20, 4)) == height && bytes.AsSpan(bytes.Length - 8, 4).SequenceEqual("IEND"u8);

    internal async Task PublishAsync(PreparedArchive stage, CancellationToken ct)
    {
        var destination = PackagePath(stage.Sha256);
        Directory.CreateDirectory(Path.GetDirectoryName(destination)!);
        if (File.Exists(destination))
        {
            await using var verified = await OpenPackageAsync(stage.Sha256, stage.Length, ct);
            return;
        }
        // Publishing verified bytes while holding the SQLite writer lock excludes competing commits for the same hash.
        // A failure committing the receipt may leave a complete blob that the next attempt safely verifies and reuses.
        ct.ThrowIfCancellationRequested();
        File.Move(stage.Path, destination);
    }

    internal async Task<FileStream> OpenPackageAsync(string hash, long length, CancellationToken ct)
    {
        var path = PackagePath(hash);
        var stream = OpenExisting(path, "publication_archive_missing", "O ZIP deste pacote não está disponível no armazenamento local.");
        try
        {
            if (stream.Length != length || await HashAsync(stream, ct) != hash)
                throw Conflict("publication_archive_invalid", "O ZIP deste pacote não corresponde ao hash registrado.");
            stream.Position = 0;
            return stream;
        }
        catch { await stream.DisposeAsync(); throw; }
    }

    private FileStream OpenVideo(TimelineApprovedOutput output) => OpenExisting(paths.SafeUnderRoot(output.AbsolutePath),
        "publication_video_missing", "O MP4 local da saída aprovada não está disponível.");

    private static FileStream OpenExisting(string path, string code, string message)
    {
        try { return new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 128 * 1024, FileOptions.Asynchronous); }
        catch (FileNotFoundException) { throw Conflict(code, message); }
        catch (DirectoryNotFoundException) { throw Conflict(code, message); }
    }

    private string PackagePath(string hash)
    {
        if (hash.Length != 64 || !hash.All(char.IsAsciiHexDigitLower))
            throw new InvalidDataException("Hash inválido do pacote editorial.");
        return paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "publication", "packages", hash + ".zip"));
    }

    private string StagingPath(string extension)
    {
        var directory = paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "publication", "staging"));
        Directory.CreateDirectory(directory);
        return Path.Combine(directory, Guid.NewGuid().ToString("N") + extension);
    }

    private static async Task<PublicationManifestEntry> WriteVideoAsync(ZipArchive zip, FileStream source, string expectedSha256,
        CancellationToken ct)
    {
        var entry = CreateEntry(zip, VideoName);
        await using var destination = entry.Open();
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var buffer = ArrayPool<byte>.Shared.Rent(128 * 1024);
        long length = 0;
        try
        {
            int count;
            while ((count = await source.ReadAsync(buffer, ct)) > 0)
            {
                hash.AppendData(buffer, 0, count);
                await destination.WriteAsync(buffer.AsMemory(0, count), ct);
                length += count;
            }
        }
        finally { ArrayPool<byte>.Shared.Return(buffer); }
        var observed = Convert.ToHexStringLower(hash.GetHashAndReset());
        if (length == 0 || observed != expectedSha256)
            throw Conflict("publication_video_hash_mismatch", "O MP4 local não corresponde à saída de vídeo aprovada.");
        return new PublicationManifestEntry(VideoName, "video/mp4", length, observed);
    }

    private static async Task<PublicationManifestEntry> WriteBytesAsync(ZipArchive zip, string name, string contentType,
        byte[] bytes, CancellationToken ct)
    {
        var entry = CreateEntry(zip, name);
        await using var output = entry.Open();
        await output.WriteAsync(bytes, ct);
        return new PublicationManifestEntry(name, contentType, bytes.Length, Convert.ToHexStringLower(SHA256.HashData(bytes)));
    }

    private static ZipArchiveEntry CreateEntry(ZipArchive zip, string name)
    {
        // Entry order, name, timestamp and storage mode are stable for byte-for-byte repeats of the same approved inputs.
        var entry = zip.CreateEntry(name, CompressionLevel.NoCompression);
        entry.LastWriteTime = EntryTime;
        return entry;
    }

    private static byte[] Json<T>(T value) => JsonSerializer.SerializeToUtf8Bytes(value, ProductionJson.Options);
    private static async Task<string> HashAsync(Stream stream, CancellationToken ct) => Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct));
    internal static string HashText(string text) => Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(text)));

    /// <summary>The upload text of the package. <c>chapterText</c> is ready to paste at the end of the description.</summary>
    private sealed record PublicationMetadata(string Language, string Title, string Description, IReadOnlyList<string> Keywords,
        string? Disclosure, PublicationThumbnailProposal Thumbnail, PublicationEditorialDocument Variants,
        [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<PublicationTimedChapter>? Chapters,
        [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? ChapterText);

    internal sealed record PreparedArchive(string Path, string Sha256, long Length, PublicationPackageManifest Manifest) : IDisposable
    {
        public void Dispose() => File.Delete(Path);
    }
}
