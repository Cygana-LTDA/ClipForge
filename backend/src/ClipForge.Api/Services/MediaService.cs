using System.Globalization;
using System.Text.Json;

namespace ClipForge.Api.Services;

public sealed class MediaService(IExternalProcessRunner runner)
{
    public async Task<MediaProbe> ProbeAsync(string path, CancellationToken ct)
    {
        var result = await runner.RunAsync("ffprobe", ["-v", "error", "-show_streams", "-show_format", "-of", "json", path], ct, timeout: TimeSpan.FromMinutes(2));
        using var document = JsonDocument.Parse(result.StandardOutput);
        var root = document.RootElement;
        var streams = root.GetProperty("streams").EnumerateArray().ToArray();
        var video = streams.FirstOrDefault(s => s.TryGetProperty("codec_type", out var t) && t.GetString() == "video");
        var audio = streams.FirstOrDefault(s => s.TryGetProperty("codec_type", out var t) && t.GetString() == "audio");
        if (video.ValueKind == JsonValueKind.Undefined) return new(false, false, 0, 0, 0, 0, "", null);
        var duration = 0d;
        if (root.TryGetProperty("format", out var format) && format.TryGetProperty("duration", out var d))
            double.TryParse(d.GetString(), NumberStyles.Float, CultureInfo.InvariantCulture, out duration);
        var fps = ParseRate(video.TryGetProperty("avg_frame_rate", out var rate) ? rate.GetString() : null);
        return new MediaProbe(true, audio.ValueKind != JsonValueKind.Undefined, duration,
            video.GetProperty("width").GetInt32(), video.GetProperty("height").GetInt32(), fps,
            video.GetProperty("codec_name").GetString() ?? "unknown",
            audio.ValueKind == JsonValueKind.Undefined ? null : audio.GetProperty("codec_name").GetString());
    }

    public Task ExtractAudioAsync(string source, string output, CancellationToken ct) => runner.RunAsync("ffmpeg",
        ["-y", "-v", "error", "-i", source, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", output], ct).AsTask();

    public async Task RenderVerticalAsync(string source, string output, double start, double end, string? subtitlesPath, CancellationToken ct)
    {
        var duration = (end - start).ToString("0.###", CultureInfo.InvariantCulture);
        var filter = "[0:v]split=2[base][front];[base]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:10[bg];" +
                     "[front]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[composed]";
        var outputLabel = "composed";
        if (subtitlesPath is not null)
        {
            var escaped = EscapeFilterPath(subtitlesPath);
            filter += $";[composed]subtitles='{escaped}':force_style='FontName=Arial,FontSize=12,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=110'[final]";
            outputLabel = "final";
        }
        var args = new List<string> { "-y", "-v", "error", "-ss", start.ToString("0.###", CultureInfo.InvariantCulture), "-i", source, "-t", duration,
            "-filter_complex", filter, "-map", $"[{outputLabel}]", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", output };
        await runner.RunAsync("ffmpeg", args, ct, timeout: TimeSpan.FromHours(4));
    }

    private static string EscapeFilterPath(string path) => Path.GetFullPath(path).Replace("\\", "/").Replace(":", "\\:").Replace("'", "\\'");
    private static double ParseRate(string? value)
    {
        if (string.IsNullOrWhiteSpace(value)) return 0;
        var parts = value.Split('/');
        return parts.Length == 2 && double.TryParse(parts[0], NumberStyles.Float, CultureInfo.InvariantCulture, out var n) && double.TryParse(parts[1], NumberStyles.Float, CultureInfo.InvariantCulture, out var d) && d != 0 ? n / d : 0;
    }
}

public sealed record MediaProbe(bool HasVideo, bool HasAudio, double DurationSeconds, int Width, int Height, double Fps, string VideoCodec, string? AudioCodec);

file static class TaskExtensions
{
    public static async Task AsTask(this Task<ProcessResult> task) => await task;
}
