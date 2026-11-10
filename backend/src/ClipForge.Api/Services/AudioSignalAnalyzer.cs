using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Services;

public sealed record AudioRangeSignals(
    double EnergyPercentile,
    double PeakPercentile,
    double BoundarySilenceRatio);

public sealed record AudioSignalTimeline(
    string Version,
    string SourceFingerprint,
    double WindowSeconds,
    IReadOnlyList<double> NormalizedRms)
{
    public AudioRangeSignals? Measure(TimestampRange range)
    {
        if (NormalizedRms.Count == 0 || WindowSeconds <= 0 || range.EndSeconds <= range.StartSeconds)
            return null;
        var start = Math.Clamp((int)Math.Floor(range.StartSeconds / WindowSeconds), 0, NormalizedRms.Count - 1);
        var end = Math.Clamp((int)Math.Ceiling(range.EndSeconds / WindowSeconds) - 1, start, NormalizedRms.Count - 1);
        var values = NormalizedRms.Skip(start).Take(end - start + 1).ToArray();
        if (values.Length == 0) return null;
        var boundaryWindowCount = Math.Max(1, (int)Math.Ceiling(0.5 / WindowSeconds));
        var boundary = values.Take(boundaryWindowCount).Concat(values.TakeLast(boundaryWindowCount)).ToArray();
        return new(values.Average(), values.Max(), boundary.Count(value => value <= 0.1) / (double)boundary.Length);
    }
}

public interface IAudioSignalAnalyzer
{
    Task<AudioSignalTimeline?> AnalyzeAsync(Project project, CancellationToken ct);
}

public sealed class FfmpegAudioSignalAnalyzer(
    IExternalProcessRunner runner,
    AppPaths paths,
    ILogger<FfmpegAudioSignalAnalyzer> logger) : IAudioSignalAnalyzer
{
    public const string CurrentVersion = "audio-rms-v1";
    private const int SampleRate = 8_000;
    private const int SamplesPerWindow = 800;
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public async Task<AudioSignalTimeline?> AnalyzeAsync(Project project, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(project);
        if (!project.HasAudio || string.IsNullOrWhiteSpace(project.SourcePath) || !File.Exists(project.SourcePath))
            return null;
        var projectDirectory = paths.Project(project.Id);
        var directory = paths.SafeUnderRoot(Path.Combine(projectDirectory, "analysis"));
        Directory.CreateDirectory(directory);
        var cachePath = paths.SafeUnderRoot(Path.Combine(directory, "audio-signals-v1.json"));
        var fingerprint = SourceFingerprint(project.SourcePath);
        var cached = await ReadCacheAsync(cachePath, fingerprint, ct);
        if (cached is not null) return cached;

        var rawPath = paths.SafeUnderRoot(Path.Combine(directory, $"audio-{Guid.NewGuid():N}.f32le"));
        try
        {
            await runner.RunAsync("ffmpeg",
            [
                "-y", "-v", "error", "-i", project.SourcePath, "-vn", "-ac", "1", "-ar",
                SampleRate.ToString(CultureInfo.InvariantCulture), "-c:a", "pcm_f32le", "-f", "f32le", rawPath
            ], ct, timeout: TimeSpan.FromHours(2));
            var rms = await CalculateRmsAsync(rawPath, ct);
            if (rms.Count == 0) return null;
            var normalized = NormalizeByPercentiles(rms);
            var timeline = new AudioSignalTimeline(CurrentVersion, fingerprint,
                SamplesPerWindow / (double)SampleRate, normalized);
            var temporary = cachePath + $".{Guid.NewGuid():N}.tmp";
            await File.WriteAllTextAsync(temporary, JsonSerializer.Serialize(timeline, JsonOptions), ct);
            File.Move(temporary, cachePath, true);
            return timeline;
        }
        finally
        {
            try { if (File.Exists(rawPath)) File.Delete(rawPath); }
            catch (Exception exception) { logger.LogDebug(exception, "Não foi possível remover o PCM temporário {Path}", rawPath); }
        }
    }

    private static async Task<AudioSignalTimeline?> ReadCacheAsync(
        string path,
        string sourceFingerprint,
        CancellationToken ct)
    {
        if (!File.Exists(path)) return null;
        try
        {
            await using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 64 * 1024, true);
            var cached = await JsonSerializer.DeserializeAsync<AudioSignalTimeline>(stream, JsonOptions, ct);
            return cached is not null && cached.Version == CurrentVersion &&
                cached.SourceFingerprint == sourceFingerprint ? cached : null;
        }
        catch (JsonException)
        {
            return null;
        }
    }

    private static async Task<List<double>> CalculateRmsAsync(string path, CancellationToken ct)
    {
        var values = new List<double>();
        await using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read,
            SamplesPerWindow * sizeof(float), true);
        var buffer = new byte[SamplesPerWindow * sizeof(float)];
        while (true)
        {
            var read = 0;
            while (read < buffer.Length)
            {
                var count = await stream.ReadAsync(buffer.AsMemory(read, buffer.Length - read), ct);
                if (count == 0) break;
                read += count;
            }
            if (read == 0) break;
            var sampleCount = read / sizeof(float);
            var sumSquares = 0d;
            for (var index = 0; index < sampleCount; index++)
            {
                var sample = BitConverter.ToSingle(buffer, index * sizeof(float));
                if (float.IsFinite(sample)) sumSquares += sample * sample;
            }
            values.Add(Math.Sqrt(sumSquares / Math.Max(1, sampleCount)));
            if (read < buffer.Length) break;
        }
        return values;
    }

    private static IReadOnlyList<double> NormalizeByPercentiles(IReadOnlyList<double> values)
    {
        var sorted = values.Order().ToArray();
        var floor = Percentile(sorted, 0.1);
        var ceiling = Percentile(sorted, 0.95);
        var span = Math.Max(ceiling - floor, 1e-9);
        return values.Select(value => Math.Round(Math.Clamp((value - floor) / span, 0, 1), 6)).ToArray();
    }

    private static double Percentile(IReadOnlyList<double> sorted, double percentile)
    {
        if (sorted.Count == 0) return 0;
        var position = percentile * (sorted.Count - 1);
        var lower = (int)Math.Floor(position);
        var upper = (int)Math.Ceiling(position);
        if (lower == upper) return sorted[lower];
        return sorted[lower] + (sorted[upper] - sorted[lower]) * (position - lower);
    }

    private static string SourceFingerprint(string path)
    {
        var info = new FileInfo(path);
        var value = $"{Path.GetFullPath(path)}\n{info.Length}\n{info.LastWriteTimeUtc.Ticks}";
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();
    }
}

public sealed class UnavailableAudioSignalAnalyzer : IAudioSignalAnalyzer
{
    public Task<AudioSignalTimeline?> AnalyzeAsync(Project project, CancellationToken ct) => Task.FromResult<AudioSignalTimeline?>(null);
}
