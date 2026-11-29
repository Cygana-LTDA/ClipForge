using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Timeline;

public sealed partial class TimelineService
{
    internal const long MaximumMusicBytes = 96 * 1024 * 1024;

    public async Task<TimelineMusicAssetDetail> ImportMusicAsync(Guid id, ImportTimelineMusicRequest input, Stream file, string key, CancellationToken ct)
    {
        ValidateMusic(input);
        ProductionProjectService.ValidateActor(input.Actor);
        if (!ProductionProjectService.IsIdentifier(key))
            throw BadRequest("invalid_idempotency_key", "Informe um único Idempotency-Key válido de até 128 caracteres.");
        await InTransactionAsync(false, async (db, token) => { await RequireActiveProjectAsync(db, id, token); return true; }, ct);

        var stage = paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "timeline", "music", $"{Guid.NewGuid():N}.part.wav"));
        Directory.CreateDirectory(Path.GetDirectoryName(stage)!);
        try
        {
            var hash = await StageMusicAsync(stage, file, ct);
            return await MutateAsync(id, "import_timeline_music", new { input.Title, input.Creator, input.License, input.Authorization, input.SourceUrl, hash },
                key, input.Actor, async (db, now, token) =>
                {
                    await RequireActiveProjectAsync(db, id, token);
                    await VerifyMusicAsync(stage, token);
                    var destination = MusicPath(hash);
                    if (!File.Exists(destination))
                        File.Move(stage, destination);
                    else if (await FileHashAsync(destination, token) != hash)
                        throw Conflict("timeline_music_changed", "Uma cópia local da música difere do arquivo importado. Verifique o armazenamento.");
                    var row = new TimelineMusicAsset
                    {
                        Id = Guid.NewGuid(), ProductionProjectId = id, Title = input.Title!, Creator = input.Creator!, License = input.License!,
                        Authorization = input.Authorization!, SourceUrl = input.SourceUrl, Sha256 = hash, CreatedAt = now,
                    };
                    db.Set<TimelineMusicAsset>().Add(row);
                    return new ReceiptTarget(MusicId: row.Id);
                }, async (db, target, token) => MusicDetail(await db.Set<TimelineMusicAsset>().AsNoTracking()
                    .SingleAsync(row => row.Id == target.MusicId, token)), ct, true);
        }
        finally { File.Delete(stage); }
    }

    private static void ValidateMusic(ImportTimelineMusicRequest input)
    {
        static bool Valid(string? value, int length) => !string.IsNullOrWhiteSpace(value) && value.Length <= length && !value.Any(char.IsControl);
        if (!input.Authorized || !Valid(input.Title, 200) || !Valid(input.Creator, 200) || !Valid(input.License, 500)
            || !Valid(input.Authorization, 1000))
            throw BadRequest("licensed_music_required", "Informe título, autoria e licença da música e confirme sua autorização de uso.");
        if (input.SourceUrl is { } url && (!Valid(url, 2048) || !Uri.TryCreate(url, UriKind.Absolute, out var uri)
            || uri.Scheme is not ("http" or "https") || uri.UserInfo.Length != 0 || uri.Host.Length == 0))
            throw BadRequest("invalid_music_source", "A origem da música precisa ser uma URL HTTP(S) sem credenciais.");
    }

    private static async Task<string> StageMusicAsync(string path, Stream file, CancellationToken ct)
    {
        var header = new byte[12];
        if (await file.ReadAtLeastAsync(header, header.Length, false, ct) != header.Length
            || !header.AsSpan(0, 4).SequenceEqual("RIFF"u8) || !header.AsSpan(8, 4).SequenceEqual("WAVE"u8))
            throw BadRequest("invalid_music_media", "Use um arquivo WAV PCM local.");

        await using var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None, 81920, FileOptions.Asynchronous);
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        await output.WriteAsync(header, ct);
        digest.AppendData(header);
        var buffer = new byte[81920];
        long length = header.Length;
        int count;
        while ((count = await file.ReadAsync(buffer, ct)) > 0)
        {
            if ((length += count) > MaximumMusicBytes)
                throw new ProductionRequestException(413, "music_file_too_large", "O arquivo musical não pode exceder 96 MiB.");
            await output.WriteAsync(buffer.AsMemory(0, count), ct);
            digest.AppendData(buffer, 0, count);
        }
        return Convert.ToHexStringLower(digest.GetHashAndReset());
    }

    private async Task VerifyMusicAsync(string path, CancellationToken ct)
    {
        try
        {
            var probe = await processes.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-f", "wav", "-show_entries",
                "stream=codec_type,codec_name,channels,sample_rate,duration", "-of", "json", path], ct, timeout: TimeSpan.FromSeconds(30));
            using var document = JsonDocument.Parse(probe.StandardOutput);
            var stream = document.RootElement.GetProperty("streams").EnumerateArray().Single();
            if (stream.GetProperty("codec_type").GetString() != "audio"
                || stream.GetProperty("codec_name").GetString() is not ("pcm_s16le" or "pcm_s24le" or "pcm_s32le" or "pcm_f32le")
                || stream.GetProperty("channels").GetInt32() is < 1 or > 2
                || !int.TryParse(stream.GetProperty("sample_rate").GetString(), out var rate) || rate is < 16000 or > 96000
                || !double.TryParse(stream.GetProperty("duration").GetString(), System.Globalization.CultureInfo.InvariantCulture, out var duration)
                || !double.IsFinite(duration) || duration is < 0.1 or > 3600)
                throw new InvalidDataException("Formato WAV incompatível.");
        }
        catch (Exception error) when (error is JsonException or KeyNotFoundException or InvalidOperationException or ProcessFailedException or InvalidDataException
            || error is OperationCanceledException && !ct.IsCancellationRequested)
        {
            throw BadRequest("invalid_music_media", "Use um WAV PCM de 0,1 segundo a uma hora, com um ou dois canais e amostragem de 16 a 96 kHz.");
        }
    }

    private string MusicPath(string hash)
    {
        if (hash.Length != 64 || hash.Any(value => !char.IsAsciiHexDigitLower(value)))
            throw new InvalidOperationException("Hash de música inválido.");
        return paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "timeline", "music", hash + ".wav"));
    }
}
