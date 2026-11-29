using System.Globalization;
using System.Text;
using ClipForge.Core.Timeline;

namespace ClipForge.Api.Services.Timeline;

/// <summary>Compiles an already validated scene to the same intermediate for preview and final output.</summary>
internal static class NarrativeSceneComposition
{
    internal const int Width = TimelineDocument.Width;
    internal const int Height = TimelineDocument.Height;
    internal const int Fps = TimelineDocument.FramesPerSecond;
    internal const int SampleRate = TimelineDocument.NarrationSampleRate;
    internal const int SamplesPerFrame = SampleRate / Fps;
    internal const int FadeSamples = SampleRate * 4 / 1000;

    internal static async Task CompileAsync(IExternalProcessRunner ffmpeg, TimelineRenderScene scene,
        string font, string work, CancellationToken ct)
    {
        var visualArgs = scene.VisualKind == "image"
            ? new[] { "-loop", "1", "-pattern_type", "none", "-framerate", Fps.ToString(CultureInfo.InvariantCulture), "-f", "image2" }
            : new[] { "-ss", Number(scene.Settings.SourceInMilliseconds / 1000m), "-f", "mov", "-enable_drefs", "0" };
        var glyph = Path.Combine(work, "caption.ttf");
        File.Copy(font, glyph);
        var (caption, fontSize) = FitCaption(scene.Text);
        await File.WriteAllTextAsync(Path.Combine(work, "caption.txt"), caption, new UTF8Encoding(false), ct);
        var speechFrames = (scene.NarrationFrames + SamplesPerFrame - 1) / SamplesPerFrame;

        // Use a single textfile, with expansion disabled. Script text cannot become a filter expression.
        var visual = Filters(scene, fontSize, speechFrames);
        var audio = AudioFilters(scene);
        await ffmpeg.RunAsync("ffmpeg", Head.Concat([
            "-protocol_whitelist", "file", .. visualArgs, "-i", scene.Visual.AbsolutePath,
            "-protocol_whitelist", "file", "-f", "wav", "-i", scene.Narration.AbsolutePath,
            "-map", "0:v:0", "-an", "-vf", visual, "-frames:v", scene.FrameCount.ToString(CultureInfo.InvariantCulture),
            .. VideoEncoding, "scene.mp4",
            "-map", "1:a:0", "-vn", "-af", audio, "-f", "s16le", "-c:a", "pcm_s16le", "scene.pcm",
        ]), ct, work, timeout: TimeSpan.FromHours(1));
    }

    private static string Filters(TimelineRenderScene scene, int fontSize, long speechFrames)
    {
        var filter = new List<string> { "setpts=PTS-STARTPTS", $"fps={Fps}" };
        if (scene.Settings.Crop is { } crop)
        {
            filter.Add($"crop=w='max(2,trunc(iw*{Number(crop.Width)}/2)*2)':h='max(2,trunc(ih*{Number(crop.Height)}/2)*2)'"
                + $":x='min(iw-ow,iw*{Number(crop.X)})':y='min(ih-oh,ih*{Number(crop.Y)})'");
        }

        filter.Add($"scale={Width}:{Height}:force_original_aspect_ratio=increase:force_divisible_by=2");
        filter.Add($"crop={Width}:{Height}");
        var (zoom, x, y) = Camera(scene);
        if (zoom != "1")
        {
            // A larger sampling grid reduces one-pixel camera jumps after zoompan's integer crop.
            filter.Add($"scale={Width * 2}:{Height * 2}:flags=bicubic");
            filter.Add($"zoompan=z='{zoom}':x='max(0,min(iw-iw/zoom,iw*({x})-iw/(2*zoom)))'"
                + $":y='max(0,min(ih-ih/zoom,ih*({y})-ih/(2*zoom)))':d=1:s={Width}x{Height}:fps={Fps}");
        }

        // A short clip holds its last image through the remaining narration and pause.
        filter.Add($"tpad=stop_mode=clone:stop={scene.FrameCount}");
        filter.Add($"trim=end_frame={scene.FrameCount}");
        if (scene.Settings.Transition == "dip")
        {
            var frames = scene.Settings.TransitionFrames;
            filter.Add($"fade=t=in:s=0:n={frames}");
            filter.Add($"fade=t=out:s={scene.FrameCount - frames - 1}:n={frames}");
        }

        filter.Add("setsar=1");
        filter.Add("format=yuv420p");
        filter.Add($"drawtext=fontfile=caption.ttf:textfile=caption.txt:expansion=none:fontcolor=white:fontsize={fontSize}"
            + $":box=1:boxcolor=black@0.8:boxborderw=16:line_spacing=6:x=(w-text_w)/2:y=h-text_h-78:enable='lt(n,{speechFrames})'");
        return string.Join(',', filter);
    }

    private static string AudioFilters(TimelineRenderScene scene)
    {
        var fade = Math.Min(FadeSamples, scene.NarrationFrames / 2);
        var endFade = scene.NarrationFrames - fade;
        var total = (long)scene.FrameCount * SamplesPerFrame;
        var fades = fade > 0 ? $"afade=t=in:ss=0:ns={fade},afade=t=out:ss={endFade}:ns={fade}," : "";
        return $"aformat=sample_rates={SampleRate}:channel_layouts=mono,{fades}apad=whole_len={total},atrim=end_sample={total},asetpts=N/SR/TB";
    }

    private static (string Zoom, string X, string Y) Camera(TimelineRenderScene scene)
    {
        var keys = scene.Settings.Keyframes;
        if (keys.Length > 0)
        {
            return (Interpolate(keys.Select(key => (key.Frame, key.Scale)).ToArray()),
                Interpolate(keys.Select(key => (key.Frame, key.X)).ToArray()),
                Interpolate(keys.Select(key => (key.Frame, key.Y)).ToArray()));
        }

        var end = Math.Max(1, scene.FrameCount - 1);
        return scene.Settings.ImageMotion switch
        {
            "zoom-in" => ($"1+0.14*on/{end}", "0.5", "0.5"),
            "zoom-out" => ($"1.14-0.14*on/{end}", "0.5", "0.5"),
            "pan-left" => ("1.14", $"0.55-0.10*on/{end}", "0.5"),
            "pan-right" => ("1.14", $"0.45+0.10*on/{end}", "0.5"),
            _ => ("1", "0.5", "0.5"),
        };
    }

    private static string Interpolate((int Frame, decimal Value)[] keys)
    {
        var expression = Number(keys[^1].Value);
        for (var index = keys.Length - 2; index >= 0; index--)
        {
            var left = keys[index];
            var right = keys[index + 1];
            expression = $"if(lt(on,{right.Frame}),{Number(left.Value)}+({Number(right.Value - left.Value)})*"
                + $"(on-{left.Frame})/{right.Frame - left.Frame},{expression})";
        }
        return expression;
    }

    private static (string Text, int FontSize) FitCaption(string text)
    {
        // Whole-paragraph cues use the measurable speech interval. Keep every word and reduce the type only
        // when a single approved paragraph exceeds the usual subtitle safe area.
        var words = text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
        for (var size = 54; size >= 12; size -= 3)
        {
            var lineLimit = (int)((Width - 256) / (size * 0.86));
            var lines = Wrap(words, lineLimit);
            if (lines.Count * (size + 6) <= Height - 180 || size == 12)
                return (string.Join('\n', lines), size);
        }
        throw new InvalidOperationException("Não foi possível diagramar a legenda aprovada.");
    }

    private static List<string> Wrap(IEnumerable<string> words, int limit)
    {
        var lines = new List<string>();
        var line = new StringBuilder();
        foreach (var word in words)
        {
            if (line.Length > 0 && line.Length + word.Length + 1 > limit)
            {
                lines.Add(line.ToString());
                line.Clear();
            }
            if (line.Length > 0)
                line.Append(' ');
            var remaining = word.AsSpan();
            while (remaining.Length > limit)
            {
                // Surrogate pairs represent one glyph and must not be split at a line boundary.
                var split = char.IsHighSurrogate(remaining[limit - 1]) ? limit - 1 : limit;
                lines.Add(remaining[..split].ToString());
                remaining = remaining[split..];
            }
            line.Append(remaining);
        }
        if (line.Length > 0)
            lines.Add(line.ToString());
        return lines;
    }

    internal static string Number<T>(T value) where T : IFormattable => value.ToString(null, CultureInfo.InvariantCulture);

    internal static readonly string[] Head = ["-hide_banner", "-loglevel", "error", "-xerror", "-nostdin", "-n", "-filter_threads", "1", "-filter_complex_threads", "1"];

    internal static readonly string[] VideoEncoding = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-threads", "2", "-preset", "veryfast", "-crf", "20",
        "-g", "60", "-keyint_min", "60", "-sc_threshold", "0", "-bf", "0", "-video_track_timescale", "48000", "-movie_timescale", "48000"];
}
