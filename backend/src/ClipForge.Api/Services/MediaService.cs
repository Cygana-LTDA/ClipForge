using System.Globalization;
using System.Text.Json;
using ClipForge.Api.Services.Editing;

namespace ClipForge.Api.Services;

public sealed class MediaService(IExternalProcessRunner runner)
{
    // libass maps SRT cues onto its 384x288 script canvas. These values render at
    // roughly 55 px on a 1080x1920 frame, with 90 px side gutters and a 420 px
    // bottom safe area for short-form player chrome.
    private const string BurnedCaptionStyle =
        "FontName=Arial,FontSize=8.25,Bold=-1,PrimaryColour=&H00FFFFFF,OutlineColour=&H20000000," +
        "BorderStyle=1,Outline=0.55,Shadow=0.25,Alignment=2,MarginL=32,MarginR=32,MarginV=63";

    public async Task<MediaProbe> ProbeAsync(string path, CancellationToken ct)
    {
        var inspection = await InspectAsync(path, ct);
        return new(inspection.HasVideo, inspection.HasAudio, inspection.DurationSeconds,
            inspection.Width, inspection.Height, inspection.Fps, inspection.VideoCodec ?? "", inspection.AudioCodec);
    }

    public async Task<MediaInspection> InspectAsync(string path, CancellationToken ct)
    {
        var result = await runner.RunAsync("ffprobe", ["-v", "error", "-show_streams", "-show_format", "-of", "json", path], ct, timeout: TimeSpan.FromMinutes(2));
        using var document = JsonDocument.Parse(result.StandardOutput);
        var root = document.RootElement;
        var streams = root.GetProperty("streams").EnumerateArray().ToArray();
        var video = streams.FirstOrDefault(s => s.TryGetProperty("codec_type", out var t) && t.GetString() == "video");
        var audio = streams.FirstOrDefault(s => s.TryGetProperty("codec_type", out var t) && t.GetString() == "audio");
        var duration = 0d;
        if (root.TryGetProperty("format", out var format) && format.TryGetProperty("duration", out var d))
            double.TryParse(d.GetString(), NumberStyles.Float, CultureInfo.InvariantCulture, out duration);
        var hasVideo = video.ValueKind != JsonValueKind.Undefined;
        var hasAudio = audio.ValueKind != JsonValueKind.Undefined;
        var fps = hasVideo && video.TryGetProperty("avg_frame_rate", out var rate) ? ParseRate(rate.GetString()) : 0;
        var channels = hasAudio && audio.TryGetProperty("channels", out var channelValue) ? channelValue.GetInt32() : (int?)null;
        int? sampleRate = null;
        if (hasAudio && audio.TryGetProperty("sample_rate", out var sampleRateValue))
        {
            if (sampleRateValue.ValueKind == JsonValueKind.String && int.TryParse(sampleRateValue.GetString(), out var parsed)) sampleRate = parsed;
            else if (sampleRateValue.TryGetInt32(out parsed)) sampleRate = parsed;
        }
        return new(hasVideo, hasAudio, duration,
            hasVideo ? video.GetProperty("width").GetInt32() : 0,
            hasVideo ? video.GetProperty("height").GetInt32() : 0,
            fps,
            hasVideo ? video.GetProperty("codec_name").GetString() : null,
            hasAudio ? audio.GetProperty("codec_name").GetString() : null,
            channels,
            sampleRate);
    }

    /// <summary>What lets a cut skip a background nobody sees. Null (nothing to gain, or a file that is not known for certain) draws
    /// it as always.</summary>
    public Task<SourcePicture?> ReadPictureAsync(string source, double start, double end, ClipAppearance? appearance, CancellationToken ct) =>
        appearance is { FillsScreen: true } ? Task.FromResult<SourcePicture?>(null)
            : SourcePicture.ReadAsync(runner, source, "v:0", [(start, end)], ct);

    public Task ExtractAudioAsync(string source, string output, CancellationToken ct) => runner.RunAsync("ffmpeg",
        ["-y", "-v", "error", "-i", source, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", output], ct).AsTask();

    public async Task RenderVerticalAsync(string source, string output, double start, double end, string? subtitlesPath, CancellationToken ct,
        ClipAppearance? appearance = null, SourcePicture? picture = null, Func<double, Task>? onProgress = null)
    {
        var duration = (end - start).ToString("0.###", CultureInfo.InvariantCulture);
        var filter = appearance is { FillsScreen: true }
            ? "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[composed]"
            : "[0:v]split=2[base][front];[base]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920," +
                     $"{HiddenBackground.Blur(HiddenBackground.ByLayout(picture, new(), 0, 0, even: false, 1080, 1920))}[bg];" +
                     "[front]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[composed]";
        var outputLabel = "composed";
        if (subtitlesPath is not null)
        {
            var escaped = EscapeFilterPath(subtitlesPath);
            var style = Path.GetExtension(subtitlesPath).Equals(".ass", StringComparison.OrdinalIgnoreCase)
                ? "" : $":force_style='{BurnedCaptionStyle}'";
            filter += $";[composed]subtitles='{escaped}'{style}[final]";
            outputLabel = "final";
        }
        var args = new List<string> { "-y", "-v", "error", "-ss", start.ToString("0.###", CultureInfo.InvariantCulture), "-i", source, "-t", duration,
            "-filter_complex", filter, "-map", $"[{outputLabel}]", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-r", "60", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", output };
        await DrawAsync(args, end - start, onProgress, ct);
    }

    public async Task RenderEditAsync(
        string source,
        string output,
        EditDocument edit,
        string? subtitlesPath,
        bool hasAudio,
        CancellationToken ct,
        SourcePicture? picture = null,
        Func<double, Task>? onProgress = null)
    {
        var durationValue = edit.EndSeconds - edit.StartSeconds;
        var duration = Number(durationValue);
        var scale = Number(edit.Layout.Scale);
        var x = Number(edit.Layout.PositionX * 540);
        var y = Number(edit.Layout.PositionY * 960);
        var cropWidth = Number(edit.Layout.CropWidth);
        var cropHeight = Number(edit.Layout.CropHeight);
        var cropX = Number(edit.Layout.CropX);
        var cropY = Number(edit.Layout.CropY);
        // Full screen covers the canvas before the scale and the position, like the sequence's fill/black finishing. The black
        // base comes from the source itself, so its clock and length are the ones of the picture; without setsar the stretch
        // would leave a non-square pixel aspect in the MP4, which players show lying down.
        var fills = edit.Appearance is { FillsScreen: true };
        var background = fills ? "scale=1080:1920,setsar=1,drawbox=color=black:t=fill"
            : "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920," + HiddenBackground.Blur(HiddenBackground.ByLayout(picture,
                new(Written(scale), CropWidth: Written(cropWidth), CropHeight: Written(cropHeight)), Written(x), Written(y), even: false, 1080, 1920));
        var fit = fills ? "increase,crop=1080:1920" : "decrease";
        var filter = "[0:v]split=2[base][front];" +
                     $"[base]{background}[bg];" +
                     $"[front]crop=iw*{cropWidth}:ih*{cropHeight}:iw*{cropX}:ih*{cropY},scale=1080:1920:force_original_aspect_ratio={fit},scale=iw*{scale}:ih*{scale}[fg];" +
                     $"[bg][fg]overlay=(W-w)/2+{x}:(H-h)/2+{y}[composed]";
        var videoLabel = "composed";
        if (subtitlesPath is not null)
        {
            var escaped = EscapeFilterPath(subtitlesPath);
            var style = Path.GetExtension(subtitlesPath).Equals(".ass", StringComparison.OrdinalIgnoreCase)
                ? "" : $":force_style='{BurnedCaptionStyle}'";
            filter += $";[{videoLabel}]subtitles='{escaped}'{style}[captioned]";
            videoLabel = "captioned";
        }
        var videoEffects = new List<string>();
        if (edit.Audio.FadeInSeconds > 0) videoEffects.Add($"fade=t=in:st=0:d={Number(edit.Audio.FadeInSeconds)}");
        if (edit.Audio.FadeOutSeconds > 0) videoEffects.Add($"fade=t=out:st={Number(durationValue - edit.Audio.FadeOutSeconds)}:d={Number(edit.Audio.FadeOutSeconds)}");
        if (videoEffects.Count > 0)
        {
            filter += $";[{videoLabel}]{string.Join(',', videoEffects)}[video]";
            videoLabel = "video";
        }

        var audioLabel = "";
        if (hasAudio)
        {
            var audioEffects = new List<string> { $"volume={Number(edit.Audio.Volume)}" };
            if (edit.Audio.FadeInSeconds > 0) audioEffects.Add($"afade=t=in:st=0:d={Number(edit.Audio.FadeInSeconds)}");
            if (edit.Audio.FadeOutSeconds > 0) audioEffects.Add($"afade=t=out:st={Number(durationValue - edit.Audio.FadeOutSeconds)}:d={Number(edit.Audio.FadeOutSeconds)}");
            filter += $";[0:a]{string.Join(',', audioEffects)}[audio]";
            audioLabel = "audio";
        }

        var args = new List<string>
        {
            "-y", "-v", "error", "-ss", Number(edit.StartSeconds), "-i", source, "-t", duration,
            "-filter_complex", filter, "-map", $"[{videoLabel}]"
        };
        if (hasAudio) args.AddRange(["-map", $"[{audioLabel}]", "-c:a", "aac", "-b:a", "192k"]);
        args.AddRange(["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "60", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", output]);
        await DrawAsync(args, durationValue, onProgress, ct);
    }

    /// <summary>The video of a cut, at the 60 frames a second that both commands ask for. <paramref name="onProgress"/> receives the share already drawn.</summary>
    private async Task DrawAsync(List<string> args, double seconds, Func<double, Task>? onProgress, CancellationToken ct)
    {
        var timeout = TimeSpan.FromHours(4);
        if (onProgress is null) await runner.RunAsync("ffmpeg", args, ct, timeout: timeout);
        else await FfmpegProgress.RunAsync(runner, args, new((long)Math.Ceiling(seconds * 60), Sound: false, onProgress), null, timeout, ct);
    }

    public Task VerifyDecodableAsync(string path, CancellationToken ct) => runner.RunAsync("ffmpeg",
        ["-v", "error", "-i", path, "-map", "0:v:0", "-map", "0:a:0?", "-f", "null", "-"],
        ct, timeout: TimeSpan.FromHours(1)).AsTask();

    public Task GenerateWaveformAsync(string source, string output, CancellationToken ct) => runner.RunAsync("ffmpeg",
        ["-y", "-v", "error", "-i", source, "-filter_complex", "aformat=channel_layouts=mono,showwavespic=s=1600x160:colors=0xb8ff3d", "-frames:v", "1", output],
        ct, timeout: TimeSpan.FromMinutes(10)).AsTask();

    private static string EscapeFilterPath(string path) => Path.GetFullPath(path).Replace("\\", "/").Replace(":", "\\:").Replace("'", "\\'");
    private static string Number(double value) => value.ToString("0.###", CultureInfo.InvariantCulture);
    private static double Written(string number) => double.Parse(number, CultureInfo.InvariantCulture);
    private static double ParseRate(string? value)
    {
        if (string.IsNullOrWhiteSpace(value)) return 0;
        var parts = value.Split('/');
        return parts.Length == 2 && double.TryParse(parts[0], NumberStyles.Float, CultureInfo.InvariantCulture, out var n) && double.TryParse(parts[1], NumberStyles.Float, CultureInfo.InvariantCulture, out var d) && d != 0 ? n / d : 0;
    }
}

public sealed record MediaProbe(bool HasVideo, bool HasAudio, double DurationSeconds, int Width, int Height, double Fps, string VideoCodec, string? AudioCodec);
public sealed record MediaInspection(bool HasVideo, bool HasAudio, double DurationSeconds, int Width, int Height, double Fps,
    string? VideoCodec, string? AudioCodec, int? AudioChannels, int? AudioSampleRate);

file static class TaskExtensions
{
    public static async Task AsTask(this Task<ProcessResult> task) => await task;
}
