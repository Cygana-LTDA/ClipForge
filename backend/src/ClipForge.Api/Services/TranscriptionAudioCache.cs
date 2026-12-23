using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

public sealed record TranscriptionAudioCacheResult(
    string AudioPath,
    string SourceFingerprint,
    bool Reused,
    TimeSpan FingerprintDuration,
    TimeSpan ExtractionDuration,
    TimeSpan ValidationDuration);

public sealed class TranscriptionAudioCache(MediaService media, AppPaths paths, ILogger<TranscriptionAudioCache> logger)
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web) { WriteIndented = true };

    public async Task<TranscriptionAudioCacheResult> GetOrCreateAsync(Project project, CancellationToken ct)
    {
        if (!File.Exists(project.SourcePath)) throw new FileNotFoundException("Vídeo-fonte não encontrado.", project.SourcePath);
        var fingerprintTimer = PipelineTimings.Start();
        var kept = Sources.KeptSource.Of(project);
        var fingerprint = kept?.Source.Sha256 ?? await Sha256Async(project.SourcePath, ct);
        var fingerprintDuration = fingerprintTimer.Elapsed;
        var root = Path.Combine(paths.Project(project.Id), "cache", "whisper-audio");
        Directory.CreateDirectory(root);
        var audio = Path.Combine(root, fingerprint + ".wav");
        var manifest = Path.Combine(root, fingerprint + ".json");

        var validationTimer = PipelineTimings.Start();
        if (await IsValidAsync(audio, manifest, fingerprint, ct))
            return new(audio, fingerprint, true, fingerprintDuration, TimeSpan.Zero, validationTimer.Elapsed);
        validationTimer.Stop();
        if (kept is not null)
            throw new InvalidOperationException("O original deste projeto foi liberado e só os trechos ficaram, então não há áudio inteiro para transcrever. A transcrição que já existe continua valendo.");

        TryDelete(audio);
        TryDelete(manifest);
        var temporaryAudio = Path.Combine(root, $"{fingerprint}.{Guid.NewGuid():N}.tmp.wav");
        var extractionTimer = PipelineTimings.Start();
        try
        {
            await media.ExtractAudioAsync(project.SourcePath, temporaryAudio, ct);
            var fingerprintAfterExtraction = await Sha256Async(project.SourcePath, ct);
            if (!string.Equals(fingerprint, fingerprintAfterExtraction, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("O vídeo-fonte mudou durante a extração do áudio; tente novamente com a fonte estável.");
            var inspection = await media.InspectAsync(temporaryAudio, ct);
            ValidateWhisperAudio(inspection);
            var audioHash = await Sha256Async(temporaryAudio, ct);
            File.Move(temporaryAudio, audio, true);
            var cacheManifest = new AudioCacheManifest(
                1,
                fingerprint,
                audioHash,
                "pcm_s16le",
                1,
                16000,
                new FileInfo(project.SourcePath).Length,
                DateTimeOffset.UtcNow);
            var temporaryManifest = manifest + ".tmp";
            await File.WriteAllTextAsync(temporaryManifest, JsonSerializer.Serialize(cacheManifest, JsonOptions), ct);
            File.Move(temporaryManifest, manifest, true);
            CleanupOtherFingerprints(root, fingerprint);
            return new(audio, fingerprint, false, fingerprintDuration, extractionTimer.Elapsed, validationTimer.Elapsed);
        }
        catch
        {
            TryDelete(temporaryAudio);
            throw;
        }
    }

    private async Task<bool> IsValidAsync(string audio, string manifest, string sourceFingerprint, CancellationToken ct)
    {
        if (!File.Exists(audio) || !File.Exists(manifest) || new FileInfo(audio).Length == 0) return false;
        try
        {
            var cacheManifest = JsonSerializer.Deserialize<AudioCacheManifest>(await File.ReadAllTextAsync(manifest, ct), JsonOptions);
            if (cacheManifest is null || cacheManifest.SchemaVersion != 1 ||
                !string.Equals(cacheManifest.SourceSha256, sourceFingerprint, StringComparison.OrdinalIgnoreCase) ||
                !string.Equals(cacheManifest.AudioSha256, await Sha256Async(audio, ct), StringComparison.OrdinalIgnoreCase))
                return false;
            ValidateWhisperAudio(await media.InspectAsync(audio, ct));
            return true;
        }
        catch (Exception exception) when (exception is IOException or JsonException or ProcessFailedException or InvalidOperationException)
        {
            logger.LogWarning(exception, "Cache de áudio inválido em {AudioPath}; o áudio será extraído novamente.", audio);
            return false;
        }
    }

    private static void ValidateWhisperAudio(MediaInspection inspection)
    {
        if (!inspection.HasAudio || inspection.HasVideo || inspection.DurationSeconds <= 0 ||
            !string.Equals(inspection.AudioCodec, "pcm_s16le", StringComparison.OrdinalIgnoreCase) ||
            inspection.AudioChannels != 1 || inspection.AudioSampleRate != 16000)
            throw new InvalidOperationException("O cache do Whisper deve ser PCM s16le mono a 16 kHz com duração válida.");
    }

    private static async Task<string> Sha256Async(string path, CancellationToken ct)
    {
        await using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read,
            1024 * 1024, FileOptions.Asynchronous | FileOptions.SequentialScan);
        var hash = await SHA256.HashDataAsync(stream, ct);
        return Convert.ToHexStringLower(hash);
    }

    private static void CleanupOtherFingerprints(string root, string currentFingerprint)
    {
        foreach (var file in Directory.EnumerateFiles(root))
        {
            var name = Path.GetFileName(file);
            if (name.StartsWith(currentFingerprint + ".", StringComparison.OrdinalIgnoreCase)) continue;
            TryDelete(file);
        }
    }

    private static void TryDelete(string path)
    {
        try { if (File.Exists(path)) File.Delete(path); }
        catch { }
    }

    private sealed record AudioCacheManifest(
        int SchemaVersion,
        string SourceSha256,
        string AudioSha256,
        string Codec,
        int Channels,
        int SampleRate,
        long SourceLength,
        DateTimeOffset CreatedAt);
}
