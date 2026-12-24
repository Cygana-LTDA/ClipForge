using System.ComponentModel;
using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

public sealed class SequenceSourceReader(IExternalProcessRunner runner)
{
    private const long MaxSafeJsonInteger = 9_007_199_254_740_991L;

    public async Task<SequenceSource> ReadAsync(Project project, CancellationToken ct)
    {
        if (Sources.KeptSource.Of(project) is { } kept) return await ReadKeptAsync(project, kept, ct);
        try
        {
            // Keep the same local file open for both hashing and probing, with write sharing disabled.
            await using var file = File.OpenRead(project.SourcePath);
            var result = await runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file",
                "-show_entries", "format=start_time,duration:stream=index,codec_type,time_base,start_pts,duration_ts,sample_rate:stream_disposition=attached_pic",
                "-of", "json", project.SourcePath], ct, timeout: TimeSpan.FromMinutes(2));
            using var json = JsonDocument.Parse(result.StandardOutput);
            var root = json.RootElement;
            var format = root.GetProperty("format");
            var origin = ReadMicroseconds(format, "start_time") ?? 0;
            var duration = ReadMicroseconds(format, "duration");
            if (duration is not > 0) throw new InvalidDataException();

            var streams = root.GetProperty("streams").EnumerateArray().ToArray();
            var video = streams.FirstOrDefault(item => GetText(item, "codec_type") == "video" && !IsCover(item));
            if (video.ValueKind == JsonValueKind.Undefined) throw new InvalidDataException();
            var audio = streams.FirstOrDefault(item => GetText(item, "codec_type") == "audio");
            var clocks = new List<SequenceSourceStream> { ReadStream(video, "video") };
            if (audio.ValueKind != JsonValueKind.Undefined) clocks.Add(ReadStream(audio, "audio"));
            foreach (var stream in clocks)
            {
                var tickRate = new SequenceRate(stream.TimeBase.Denominator, stream.TimeBase.Numerator);
                CheckSafe(tickRate.CeilingUnitsAt(origin / 1_000_000m));
                CheckSafe(tickRate.CeilingUnitsAt((origin + duration.Value) / 1_000_000m));
            }

            var hash = Convert.ToHexStringLower(await SHA256.HashDataAsync(file, ct));
            return new(project.Id, project.OriginalFileName, hash, origin, duration.Value, clocks);
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            throw new SequenceMediaException("A inspeção do original excedeu o tempo limite.");
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or ProcessFailedException
            or JsonException or InvalidOperationException or KeyNotFoundException or FormatException or OverflowException
            or Win32Exception or InvalidDataException)
        {
            throw new SequenceMediaException("Não foi possível ler os tempos do vídeo original. Confira o arquivo e o ffprobe.");
        }
    }

    /// <summary>Refuses an original that would be cropped, stretched or left with bars on the horizontal screen. The size is that of
    /// the picture as it is shown: a phone writes a standing video as a lying one with a rotation.</summary>
    /// <exception cref="ArgumentException">The message says what the original is.</exception>
    internal async Task RequireHorizontalAsync(Project project, CancellationToken ct)
    {
        string? problem;
        try
        {
            var result = await runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-select_streams", "V:0",
                "-show_entries", "stream=width,height,sample_aspect_ratio:stream_side_data=rotation", "-of", "json", project.SourcePath],
                ct, timeout: TimeSpan.FromMinutes(2));
            using var json = JsonDocument.Parse(result.StandardOutput);
            var stream = json.RootElement.GetProperty("streams").EnumerateArray().First();
            var (width, height) = (stream.GetProperty("width").GetInt32(), stream.GetProperty("height").GetInt32());
            var turned = stream.TryGetProperty("side_data_list", out var data) && data.EnumerateArray().Any(item =>
                double.TryParse(GetText(item, "rotation"), CultureInfo.InvariantCulture, out var angle) && Math.Abs(angle) % 180 is > 45 and < 135);
            // Absent or 0:1 means that the file does not say, which players take as square.
            var square = GetText(stream, "sample_aspect_ratio") is null or "1:1" or "0:1" or "N/A";
            problem = SequenceHorizontalPicture.SourceProblem(turned ? height : width, turned ? width : height, square);
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            throw new SequenceMediaException("A inspeção do original excedeu o tempo limite.");
        }
        catch (Exception error) when (error is ProcessFailedException or JsonException or InvalidOperationException or KeyNotFoundException
            or FormatException or Win32Exception)
        {
            throw new SequenceMediaException("Não foi possível ler o tamanho da imagem do original. Confira o arquivo e o ffprobe.");
        }
        if (problem is not null) throw new ArgumentException(problem);
    }

    // The original was released. Its identity is what the sequences were cut from, and the kept file stands for it only while
    // its own bytes are the ones that were checked.
    private static async Task<SequenceSource> ReadKeptAsync(Project project, Sources.KeptSource kept, CancellationToken ct)
    {
        try
        {
            await using var file = File.OpenRead(project.SourcePath);
            if (Convert.ToHexStringLower(await SHA256.HashDataAsync(file, ct)) == kept.FileSha256) return kept.Source;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        throw new SequenceMediaException("O arquivo com os trechos guardados está ausente ou foi alterado.");
    }

    private static SequenceSourceStream ReadStream(JsonElement element, string kind)
    {
        var ratio = GetText(element, "time_base")?.Split('/');
        if (ratio is not [var numerator, var denominator] ||
            !int.TryParse(numerator, out var n) || !int.TryParse(denominator, out var d) || n <= 0 || d <= 0)
            throw new InvalidDataException();
        var start = ReadTicks(element, "start_pts");
        var duration = ReadTicks(element, "duration_ts");
        var index = element.GetProperty("index").GetInt32();
        var rate = kind == "audio" && int.TryParse(GetText(element, "sample_rate"), out var samples) ? samples : (int?)null;
        if (index < 0 || duration is < 0 || rate is <= 0 || (kind == "audio" && rate is null))
            throw new InvalidDataException();
        return new(index, kind, new(n, d), start, duration, rate);
    }

    private static bool IsCover(JsonElement stream) => stream.TryGetProperty("disposition", out var disposition)
        && disposition.TryGetProperty("attached_pic", out var cover) && cover.GetInt32() == 1;

    private static string? GetText(JsonElement element, string property) =>
        element.TryGetProperty(property, out var value) ? value.ToString() : null;

    private static long? ReadTicks(JsonElement element, string property)
    {
        var value = GetText(element, property);
        return value is null or "N/A" ? null : CheckSafe(long.Parse(value, CultureInfo.InvariantCulture));
    }

    private static long? ReadMicroseconds(JsonElement element, string property)
    {
        var value = GetText(element, property);
        if (value is null or "N/A") return null;
        var micros = decimal.Parse(value, NumberStyles.Float, CultureInfo.InvariantCulture) * 1_000_000;
        if (micros != decimal.Truncate(micros)) throw new InvalidDataException();
        return CheckSafe((long)micros);
    }

    private static long CheckSafe(long value) => value is >= -MaxSafeJsonInteger and <= MaxSafeJsonInteger
        ? value : throw new InvalidDataException();
}

public sealed class SequenceMediaException(string message) : Exception(message);
