using System.Globalization;
using System.Text.Json;
using static ClipForge.Api.Services.Timeline.NarrativeSceneComposition;

namespace ClipForge.Api.Services.Timeline;

internal sealed class NarrativeRenderVerification(IExternalProcessRunner processes)
{
    private async Task<JsonDocument> ProbeAsync(string path, CancellationToken ct)
    {
        var result = await processes.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-show_streams", "-show_format", "-of", "json", path],
            ct, timeout: TimeSpan.FromMinutes(2));
        try { return JsonDocument.Parse(result.StandardOutput); }
        catch (JsonException error) { throw new InvalidDataException("O ffprobe não retornou metadados válidos.", error); }
    }

    internal async Task VerifyNarrationAsync(TimelineRenderScene scene, CancellationToken ct)
    {
        using var probe = await ProbeAsync(scene.Narration.AbsolutePath, ct);
        var streams = Streams(probe);
        if (streams.Length != 1 || String(streams[0], "codec_type") != "audio" || String(streams[0], "codec_name") != "pcm_s16le"
            || Integer(streams[0], "channels") != 1 || Integer(streams[0], "sample_rate") != SampleRate
            || String(streams[0], "time_base") != $"1/{SampleRate}" || Integer(streams[0], "duration_ts") != scene.NarrationFrames)
            throw new InvalidDataException("O WAV da narração não corresponde ao perfil PCM e às amostras aprovadas.");
    }

    internal async Task VerifyVideoAsync(string path, int frames, int width, int height, bool withAudio, CancellationToken ct)
    {
        if (!File.Exists(path) || new FileInfo(path).Length < 512)
            throw Invalid();
        using var probe = await ProbeAsync(path, ct);
        var streams = Streams(probe);
        var video = streams.FirstOrDefault(stream => String(stream, "codec_type") == "video");
        var seconds = (decimal)frames / Fps;
        var tolerance = 1m / Fps;
        if (streams.Length != (withAudio ? 2 : 1)
            || String(video, "codec_name") != "h264" || String(video, "pix_fmt") != "yuv420p"
            || Integer(video, "width") != width || Integer(video, "height") != height
            || Math.Abs(Rate(String(video, "avg_frame_rate")) - Fps) > 0.0001m || Integer(video, "nb_frames") != frames
            || Math.Abs(Decimal(video, "duration") - seconds) > tolerance
            || Math.Abs(Decimal(video, "start_time")) > tolerance)
            throw Invalid();
        if (!withAudio)
            return;

        var audio = streams.FirstOrDefault(stream => String(stream, "codec_type") == "audio");
        if (String(audio, "codec_name") != "aac" || Integer(audio, "sample_rate") != 48000
            || Integer(audio, "channels") != 2 || Math.Abs(Decimal(audio, "duration") - seconds) > tolerance
            || Math.Abs(Decimal(audio, "start_time")) > tolerance)
            throw Invalid();
        await processes.RunAsync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-xerror", "-nostdin", "-threads", "2", "-protocol_whitelist", "file",
            "-f", "mov", "-enable_drefs", "0", "-i", path, "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], ct,
            timeout: TimeSpan.FromHours(1));
    }

    private static JsonElement[] Streams(JsonDocument value) => value.RootElement.ValueKind == JsonValueKind.Object
        && value.RootElement.TryGetProperty("streams", out var streams) && streams.ValueKind == JsonValueKind.Array
        ? streams.EnumerateArray().ToArray() : [];

    private static string? String(JsonElement value, string key) => value.ValueKind == JsonValueKind.Object
        && value.TryGetProperty(key, out var property) && property.ValueKind is JsonValueKind.String or JsonValueKind.Number
        ? property.ToString() : null;

    private static long Integer(JsonElement value, string key) =>
        long.TryParse(String(value, key), NumberStyles.None, CultureInfo.InvariantCulture, out var number) ? number : -1;

    private static decimal Decimal(JsonElement value, string key) => decimal.TryParse(String(value, key), NumberStyles.AllowLeadingSign |
        NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out var number) ? number : throw Invalid();

    private static decimal Rate(string? value)
    {
        var pieces = value?.Split('/');
        if (pieces is not { Length: 2 } || !long.TryParse(pieces[0], NumberStyles.None, CultureInfo.InvariantCulture, out var top)
            || !long.TryParse(pieces[1], NumberStyles.None, CultureInfo.InvariantCulture, out var bottom) || bottom < 1)
            return -1;
        return (decimal)top / bottom;
    }

    private static InvalidDataException Invalid() =>
        new("O MP4 não atende à resolução, duração, codecs ou sincronização esperados pela timeline.");
}
