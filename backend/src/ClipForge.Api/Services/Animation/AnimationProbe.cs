using System.Globalization;
using System.Text.Json;

namespace ClipForge.Api.Services.Animation;

/// <summary>What ffprobe reported about a rendered MP4 (untrusted values, kept only to report them).</summary>
public sealed record AnimationProbeResult(
    string? VideoCodec, int Width, int Height, string? PixelFormat, string? FrameRate, string? AverageFrameRate, long? Frames,
    double DurationSeconds, string? ColorSpace, string? ColorPrimaries, string? ColorTransfer, string? ColorRange,
    int AudioStreams, string? AudioCodec, int? AudioSampleRate, int? AudioChannels);

/// <summary>
/// The API's own check of the renderer's partial MP4 before promotion (docs/index.html#animacao-render-input): H.264,
/// the profile size, 30 fps constant, the exact frame count, the duration within 0.05 s, BT.709 tags and AAC 48 kHz
/// stereo only when there is narration. The renderer also probes, but its output is never the authority.
/// </summary>
public static class AnimationProbe
{
    public const double DurationTolerance = 0.05;

    /// <summary>
    /// ffprobe arguments: <c>-count_packets</c> counts the video packets without decoding (one packet per frame for
    /// H.264 in MP4); the local-file protocol whitelist keeps a crafted container from opening other inputs.
    /// </summary>
    public static string[] Arguments(string file) =>
    [
        "-v", "error", "-protocol_whitelist", "file", "-count_packets",
        "-show_entries",
        "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,avg_frame_rate,nb_read_packets,color_space,color_primaries,color_transfer,color_range,sample_rate,channels:format=duration",
        "-of", "json", file,
    ];

    public static AnimationProbeResult Parse(string json)
    {
        using var document = JsonDocument.Parse(json, new JsonDocumentOptions { MaxDepth = 16 });
        var root = document.RootElement;
        var streams = root.TryGetProperty("streams", out var list) && list.ValueKind == JsonValueKind.Array ? list.EnumerateArray().ToArray() : [];
        var videos = streams.Where(stream => Text(stream, "codec_type") == "video").ToArray();
        var audios = streams.Where(stream => Text(stream, "codec_type") == "audio").ToArray();
        var video = videos.Length == 1 ? videos[0] : default;
        var audio = audios.Length == 1 ? audios[0] : default;
        var duration = root.TryGetProperty("format", out var format) ? Number(format, "duration") ?? 0 : 0;
        return new(
            videos.Length == 1 ? Text(video, "codec_name") : null,
            videos.Length == 1 ? (int)(Number(video, "width") ?? 0) : 0,
            videos.Length == 1 ? (int)(Number(video, "height") ?? 0) : 0,
            videos.Length == 1 ? Text(video, "pix_fmt") : null,
            videos.Length == 1 ? Text(video, "r_frame_rate") : null,
            videos.Length == 1 ? Text(video, "avg_frame_rate") : null,
            videos.Length == 1 && Number(video, "nb_read_packets") is { } frames ? (long)frames : null,
            duration,
            videos.Length == 1 ? Text(video, "color_space") : null,
            videos.Length == 1 ? Text(video, "color_primaries") : null,
            videos.Length == 1 ? Text(video, "color_transfer") : null,
            videos.Length == 1 ? Text(video, "color_range") : null,
            audios.Length,
            audios.Length == 1 ? Text(audio, "codec_name") : null,
            audios.Length == 1 && Number(audio, "sample_rate") is { } rate ? (int)rate : null,
            audios.Length == 1 && Number(audio, "channels") is { } channels ? (int)channels : null);
    }

    /// <summary>Every mismatch with the expected output, in Portuguese; empty when the file can be promoted.</summary>
    public static IReadOnlyList<string> Problems(AnimationProbeResult probe, int width, int height, int durationFrames, bool audio)
    {
        var problems = new List<string>();
        if (probe.VideoCodec != "h264") problems.Add($"codec de vídeo {probe.VideoCodec ?? "ausente"}, esperado h264");
        if (probe.Width != width || probe.Height != height) problems.Add($"tamanho {probe.Width}×{probe.Height}, esperado {width}×{height}");
        if (probe.PixelFormat != "yuv420p") problems.Add($"pix_fmt {probe.PixelFormat ?? "ausente"}, esperado yuv420p");
        if (probe.FrameRate != "30/1" || probe.AverageFrameRate != "30/1")
            problems.Add($"taxa {probe.FrameRate ?? "?"} (média {probe.AverageFrameRate ?? "?"}), esperado 30/1 constante");
        if (probe.Frames != durationFrames) problems.Add($"{probe.Frames?.ToString(CultureInfo.InvariantCulture) ?? "?"} quadros, esperado {durationFrames}");
        var expected = durationFrames / 30d;
        if (Math.Abs(probe.DurationSeconds - expected) > DurationTolerance)
            problems.Add($"duração {probe.DurationSeconds.ToString("0.###", CultureInfo.InvariantCulture)} s, esperado {expected.ToString("0.###", CultureInfo.InvariantCulture)} s ± {DurationTolerance.ToString(CultureInfo.InvariantCulture)}");
        if (probe.ColorSpace != "bt709" || probe.ColorPrimaries != "bt709" || probe.ColorTransfer != "bt709")
            problems.Add($"tags de cor {probe.ColorSpace ?? "?"}/{probe.ColorPrimaries ?? "?"}/{probe.ColorTransfer ?? "?"}, esperado bt709");
        // audio: the render input carries a mix (narration, music or Sonify); the MP4 must then have exactly one AAC track.
        if (audio)
        {
            if (probe.AudioStreams != 1 || probe.AudioCodec != "aac" || probe.AudioSampleRate != 48000 || probe.AudioChannels != 2)
                problems.Add($"áudio {probe.AudioStreams} faixa(s) {probe.AudioCodec ?? "?"} {probe.AudioSampleRate?.ToString(CultureInfo.InvariantCulture) ?? "?"} Hz {probe.AudioChannels?.ToString(CultureInfo.InvariantCulture) ?? "?"} canais, esperado AAC 48 kHz estéreo");
        }
        else if (probe.AudioStreams != 0) problems.Add("faixa de áudio presente num documento sem áudio");
        return problems;
    }

    /// <summary>
    /// The overlay MOV (render-input v3, profile <c>overlay</c>): one PNG stream with straight alpha (<c>rgba</c>), the size of
    /// the capture, 30 fps constant, exactly <paramref name="frames"/> frames and no audio. PNG frames carry no colour tags: they are
    /// sRGB and the sequence converts them with the BT.709 matrix when composing.
    /// </summary>
    public static IReadOnlyList<string> OverlayProblems(AnimationProbeResult probe, int width, int height, int frames)
    {
        var problems = new List<string>();
        if (probe.VideoCodec != "png") problems.Add($"codec de vídeo {probe.VideoCodec ?? "ausente"}, esperado png");
        if (probe.Width != width || probe.Height != height) problems.Add($"tamanho {probe.Width}×{probe.Height}, esperado {width}×{height}");
        if (probe.PixelFormat != "rgba") problems.Add($"pix_fmt {probe.PixelFormat ?? "ausente"}, esperado rgba (alpha)");
        if (probe.FrameRate != "30/1" || probe.AverageFrameRate != "30/1")
            problems.Add($"taxa {probe.FrameRate ?? "?"} (média {probe.AverageFrameRate ?? "?"}), esperado 30/1 constante");
        if (probe.Frames != frames) problems.Add($"{probe.Frames?.ToString(CultureInfo.InvariantCulture) ?? "?"} quadros, esperado {frames}");
        var expected = frames / 30d;
        if (Math.Abs(probe.DurationSeconds - expected) > DurationTolerance)
            problems.Add($"duração {probe.DurationSeconds.ToString("0.###", CultureInfo.InvariantCulture)} s, esperado {expected.ToString("0.###", CultureInfo.InvariantCulture)} s");
        if (probe.AudioStreams != 0) problems.Add("faixa de áudio presente num overlay");
        return problems;
    }

    private static string? Text(JsonElement element, string name) =>
        element.ValueKind == JsonValueKind.Object && element.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String
            ? value.GetString() : null;

    /// <summary>ffprobe writes some numbers as strings ("duration", "sample_rate", "nb_read_packets") and others as numbers.</summary>
    private static double? Number(JsonElement element, string name)
    {
        if (element.ValueKind != JsonValueKind.Object || !element.TryGetProperty(name, out var value)) return null;
        if (value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out var number) && double.IsFinite(number)) return number;
        if (value.ValueKind == JsonValueKind.String &&
            double.TryParse(value.GetString(), NumberStyles.Float, CultureInfo.InvariantCulture, out number) && double.IsFinite(number))
            return number;
        return null;
    }
}
