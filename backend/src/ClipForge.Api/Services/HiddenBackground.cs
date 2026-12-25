using System.ComponentModel;
using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services;

/// <summary>The size of the original as FFmpeg hands it to the filters, after its rotation. Exists only for a file whose picture is
/// opaque and keeps one size and one shape in the stretch that is going to be drawn.</summary>
public sealed record SourcePicture(int Width, int Height)
{
    /// <summary>Below this many frames the blur costs less than looking at the file.</summary>
    internal const int WorthFrames = 30;

    // Both change size only on a keyframe, so the keyframes answer for the whole stretch. VP9 and AV1 may change on any frame.
    private static readonly string[] Codecs = ["h264", "hevc"];
    // No alpha: a see-through original lets the background show wherever it is placed.
    private static readonly string[] Opaque = ["yuv420p", "yuvj420p", "yuv420p10le"];

    /// <summary>Null whenever something about the file is not known for certain, and then the background is drawn as always.</summary>
    /// <param name="stream">An FFprobe stream selector.</param>
    /// <param name="stretches">In seconds of the original.</param>
    internal static async Task<SourcePicture?> ReadAsync(IExternalProcessRunner runner, string path, string stream,
        IEnumerable<(double Start, double End)> stretches, CancellationToken ct)
    {
        // The filters receive frames from the keyframe before the cut. The margins also cover a file whose clock does not start at zero.
        var intervals = string.Join(',', stretches.Select(part =>
            $"{Seconds(Math.Max(0, part.Start - 4))}%{Seconds(part.End + 4)}"));
        if (intervals.Length == 0) return null;
        try
        {
            var probe = await runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-select_streams", stream,
                "-skip_frame", "nokey", "-read_intervals", intervals, "-show_entries",
                "format=start_time:stream=codec_name:stream_side_data=side_data_type,rotation:" +
                "frame=width,height,pix_fmt,sample_aspect_ratio:frame_side_data=side_data_type,rotation",
                "-of", "json", path], ct, timeout: TimeSpan.FromSeconds(30));
            return Parse(probe.StandardOutput);
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested) { return null; }
        catch (Exception error) when (error is ProcessFailedException or Win32Exception) { return null; }
    }

    internal static SourcePicture? Parse(string json)
    {
        try
        {
            using var document = JsonDocument.Parse(json);
            var root = document.RootElement;
            if (root.GetProperty("streams").EnumerateArray().ToArray() is not [var stream] ||
                !Codecs.Contains(Text(stream, "codec_name")) ||
                !double.TryParse(Text(root.GetProperty("format"), "start_time"), CultureInfo.InvariantCulture, out var origin) ||
                Math.Abs(origin) > 1 || Turns(stream) is not { } turned)
                return null;
            var sizes = root.GetProperty("frames").EnumerateArray().Select(frame => (
                Width: frame.GetProperty("width").GetInt32(), Height: frame.GetProperty("height").GetInt32(),
                Format: Text(frame, "pix_fmt"), Aspect: Text(frame, "sample_aspect_ratio"), Turned: Turns(frame, turned))).Distinct().ToArray();
            if (sizes is not [{ Width: > 0, Height: > 0 } size] || size.Turned != turned || !Opaque.Contains(size.Format) ||
                size.Aspect is not (null or "1:1" or "0:1" or "N/A"))
                return null;
            return turned ? new(size.Height, size.Width) : new(size.Width, size.Height);
        }
        catch (Exception error) when (error is JsonException or KeyNotFoundException or InvalidOperationException or FormatException)
        {
            return null;
        }
    }

    // Whether width and height change places. Null: an angle or a crop that FFmpeg solves in a way this does not follow.
    private static bool? Turns(JsonElement element, bool fallback = false)
    {
        if (!element.TryGetProperty("side_data_list", out var list)) return fallback;
        bool? turned = null;
        foreach (var data in list.EnumerateArray())
        {
            if (Text(data, "side_data_type")?.Contains("crop", StringComparison.OrdinalIgnoreCase) == true) return null;
            if (Text(data, "rotation") is not { } text) continue;
            if (turned is not null || !double.TryParse(text, CultureInfo.InvariantCulture, out var angle) || angle % 90 != 0) return null;
            turned = angle % 180 != 0;
        }
        return turned ?? fallback;
    }

    private static string? Text(JsonElement element, string name) =>
        element.TryGetProperty(name, out var value) ? value.ToString() : null;

    private static string Seconds(double value) => value.ToString("0.######", CultureInfo.InvariantCulture);
}

/// <summary>
/// Says when the picture in front covers the whole screen on every frame, so that nobody sees the blurred background behind it
/// (docs/index.html#fundo-coberto). It repeats the arithmetic of the filters, and where FFmpeg could round two ways it asks for
/// both: a wrong yes changes the video, a wrong no only costs time.
/// </summary>
internal static class HiddenBackground
{
    /// <summary>The filter of the background. Without passes it copies the picture, and the rest of the graph, with the formats
    /// FFmpeg chooses for it, stays as it was.</summary>
    internal static string Blur(bool hidden) => $"boxblur=20:{(hidden ? 0 : 10)}";

    /// <summary>The classic cut: crop, whole picture inside the screen, then the scale and the position of the edit.</summary>
    /// <param name="layout">With the numbers as they are written in the filter, not as they were saved.</param>
    /// <param name="x">Horizontal distance from the centre, in pixels, as written in the filter.</param>
    /// <param name="y">Vertical distance from the centre, in pixels, as written in the filter.</param>
    /// <param name="even">Whether the scaled size is cut down to an even number, as the sequence does.</param>
    internal static bool ByLayout(SourcePicture? picture, EditLayout layout, double x, double y, bool even, int width, int height)
    {
        if (picture is null) return false;
        return Cropped(picture.Width * layout.CropWidth).All(w => Cropped(picture.Height * layout.CropHeight).All(h =>
        {
            if (w <= 0 || h <= 0) return false;
            var (fitWidth, fitHeight) = Fit(w, h, width, height, 1);
            return Reaches(fitWidth, layout.Scale, x, even, width) && Reaches(fitHeight, layout.Scale, y, even, height);
        }));
    }

    /// <summary>A finishing. One that moves, turns or resizes the picture on the canvas keeps its background: the edge is then
    /// drawn between pixels, and half a pixel of transparency already shows what is behind.</summary>
    internal static bool ByFinish(SourcePicture? picture, VideoFinish finish, int width, int height)
    {
        if (picture is null || finish.Live is not null || finish.Keys?.Keys.Any(SequenceFinishing.Geometry.Contains) == true) return false;
        if (finish.Fit == "fill") return true;
        if (finish.Framing is { } framing) return framing.Aspect == (double)width / height;
        var crop = finish.Crop ?? new FinishCrop();
        return new[] { 1, 2 }.All(step => Fit(Even(picture.Width * Written(1 - crop.Left - crop.Right)),
            Even(picture.Height * Written(1 - crop.Top - crop.Bottom)), width, height, step) == (width, height));

        static long Even(double size) => (long)Math.Max(2, Math.Floor(size / 2) * 2);
        static double Written(double value) => Math.Round(value, 9);
    }

    // crop rounds to the nearest whole number and, when the format shares colour between pixels, down to an even one.
    private static IEnumerable<long> Cropped(double size)
    {
        foreach (var value in new[] { size - Doubt, size + Doubt })
        {
            var whole = (long)Math.Round(value);
            yield return whole;
            yield return whole & ~1L;
        }
    }

    // scale with force_original_aspect_ratio=decrease: each side comes from the other, to the nearest multiple of step.
    private static (long Width, long Height) Fit(long w, long h, int width, int height, int step) =>
        (Math.Min(Nearest(height * w, h * step) * step, width), Math.Min(Nearest(width * h, w * step) * step, height));

    private static long Nearest(long value, long divisor) => (2 * value + divisor) / (2 * divisor);

    // overlay cuts the position towards zero and then down to an even number.
    private static bool Reaches(long fit, double scale, double shift, bool even, int screen) =>
        // Without a scale the product is exact, and doubting it would cut a perfect fit down to the even number below.
        new[] { -1, 1 }.Select(side => fit * scale + (scale == 1 ? 0 : side * Doubt)).All(scaled =>
        {
            var size = even ? (long)(scaled / 2) * 2 : (long)scaled;
            return new[] { -Doubt, Doubt }.All(doubt =>
            {
                var start = (long)((screen - size) / 2d + shift + doubt) & ~1L;
                return start <= 0 && start + size >= screen;
            });
        });

    private const double Doubt = 1e-6;
}
