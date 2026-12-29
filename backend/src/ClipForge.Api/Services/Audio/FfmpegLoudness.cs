using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClipForge.Api.Services.Audio;

/// <summary>The loudnorm measurement FFmpeg prints as JSON; every value is untrusted and checked before use.</summary>
public sealed record AnimationLoudnorm(double InputIntegrated, double InputTruePeak, double InputRange, double InputThreshold, double TargetOffset,
    double? OutputIntegrated, double? OutputTruePeak, string? NormalizationType);

public sealed record SequenceAudioLevelReading(decimal? IntegratedLufs, decimal? TruePeakDbtp);

/// <summary>
/// What FFmpeg says about a volume, in the text that it prints. The one place that reads it: the animation, the delivery of a sequence,
/// its voice and its music ask here. The text is untrusted, and every number is checked before use.
/// </summary>
internal static class FfmpegLoudness
{
    // A meter without a single full block answers −70.
    private const double SilentLufs = -69;

    /// <summary>
    /// The last measurement of <c>loudnorm</c>, or null. Only the known keys are read; a value is a decimal string,
    /// <c>-inf</c> (silence) or <c>inf</c>; anything else makes the whole measurement unusable.
    /// </summary>
    internal static AnimationLoudnorm? ReadLoudnorm(string log)
    {
        if (LastLoudnorm(log) is not { } json || Read("input_i") is not { } inputI || Read("input_tp") is not { } inputTp ||
            Read("input_lra") is not { } inputLra || Read("input_thresh") is not { } inputThresh || Read("target_offset") is not { } offset)
            return null;
        var type = Text(json, "normalization_type") is { Length: <= 32 } text && text.All(char.IsAsciiLetterLower) ? text : null;
        return new(inputI, inputTp, inputLra, inputThresh, offset, Read("output_i"), Read("output_tp"), type);

        double? Read(string key)
        {
            var raw = Text(json, key)?.Trim();
            if (raw == "-inf") return double.NegativeInfinity;
            if (raw == "inf") return double.PositiveInfinity;
            return double.TryParse(raw, NumberStyles.Float, CultureInfo.InvariantCulture, out var number) && double.IsFinite(number) &&
                Math.Abs(number) < 1000 ? number : null;
        }
    }

    /// <summary>The loudness and the peak that <c>loudnorm</c> measured, for a report: decimals, so that it keeps the digits FFmpeg wrote.</summary>
    internal static SequenceAudioLevelReading ReadLevel(string log)
    {
        if (LastLoudnorm(log) is not { } json) throw Invalid();
        return new(Read("input_i", -70), Read("input_tp", -180));

        decimal? Read(string key, decimal minimum)
        {
            var value = Text(json, key);
            if (value == "-inf") return null;
            return decimal.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out var number) && number >= minimum && number <= 20
                ? number : throw Invalid();
        }

        static SequenceMediaException Invalid() => new("O FFmpeg não retornou loudness e pico verdadeiro válidos.");
    }

    /// <summary>The integrated loudness that the filter <c>ebur128@meter</c> measured. False when it says nothing; null when there was no sound to measure.</summary>
    internal static bool TryEbur128(string log, string meter, out double? lufs)
    {
        // From the end: the log also prints the tags of the file, which anyone can write.
        var match = Regex.Match(log, $@"\[ebur128@{meter}\b[^\]]*\] Summary:\s+Integrated loudness:\s+I:\s+(\S+) LUFS", RegexOptions.RightToLeft);
        lufs = double.TryParse(match.Groups[1].Value, NumberStyles.Float, CultureInfo.InvariantCulture, out var value) &&
            double.IsFinite(value) && value > SilentLufs ? value : null;
        return match.Success;
    }

    /// <summary>The last JSON object of the log. What comes before it, like progress and the tags of the file, is not a measurement.</summary>
    private static JsonElement? LastLoudnorm(string log)
    {
        var text = log.Length > 65536 ? log[^65536..] : log;
        var end = text.LastIndexOf('}');
        var start = end < 0 ? -1 : text.LastIndexOf('{', end);
        if (start < 0) return null;
        try
        {
            using var json = JsonDocument.Parse(text[start..(end + 1)]);
            return json.RootElement.Clone();
        }
        catch (JsonException) { return null; }
    }

    private static string? Text(JsonElement json, string key) =>
        json.TryGetProperty(key, out var field) && field.ValueKind == JsonValueKind.String ? field.GetString() : null;
}
