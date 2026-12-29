using ClipForge.Api.Services;
using ClipForge.Api.Services.Audio;

namespace ClipForge.Api.Tests;

/// <summary>How the text that FFmpeg prints about a volume is read, without FFmpeg.</summary>
public sealed class FfmpegLoudnessTests
{
    [Fact]
    public void Loudnorm_json_is_read_defensively()
    {
        const string Measure = """
            [Parsed_loudnorm_0 @ 000001]
            {
            	"input_i" : "-23.41",
            	"input_tp" : "-6.02",
            	"input_lra" : "2.10",
            	"input_thresh" : "-33.66",
            	"output_i" : "-14.02",
            	"output_tp" : "-1.00",
            	"output_lra" : "1.90",
            	"output_thresh" : "-24.20",
            	"normalization_type" : "linear",
            	"target_offset" : "0.02"
            }
            """;
        var parsed = FfmpegLoudness.ReadLoudnorm("lixo {\"a\":1}\n" + Measure)!;
        Assert.Equal((-23.41, -6.02, 2.10, -33.66, 0.02, -14.02, -1.00, "linear"),
            (parsed.InputIntegrated, parsed.InputTruePeak, parsed.InputRange, parsed.InputThreshold, parsed.TargetOffset,
                parsed.OutputIntegrated, parsed.OutputTruePeak, parsed.NormalizationType));

        var silent = FfmpegLoudness.ReadLoudnorm(Measure.Replace("\"-23.41\"", "\"-inf\"", StringComparison.Ordinal))!;
        Assert.Equal(double.NegativeInfinity, silent.InputIntegrated);

        Assert.Null(FfmpegLoudness.ReadLoudnorm("sem json"));
        Assert.Null(FfmpegLoudness.ReadLoudnorm(Measure.Replace("\"-6.02\"", "\"1e999\"", StringComparison.Ordinal)));
        Assert.Null(FfmpegLoudness.ReadLoudnorm(Measure.Replace("\"-6.02\"", "\"-6000\"", StringComparison.Ordinal)));
        Assert.Null(FfmpegLoudness.ReadLoudnorm(Measure.Replace("\"-6.02\"", "-6.02", StringComparison.Ordinal)));
        Assert.Null(FfmpegLoudness.ReadLoudnorm(Measure.Replace("\"target_offset\" : \"0.02\"", "\"x\" : \"0\"", StringComparison.Ordinal)));
        Assert.Null(FfmpegLoudness.ReadLoudnorm("{ \"input_i\" : "));
        // An unexpected normalization type is dropped, not echoed to agents.
        Assert.Null(FfmpegLoudness.ReadLoudnorm(Measure.Replace("\"linear\"", "\"<script>\"", StringComparison.Ordinal))!.NormalizationType);
    }

    [Fact]
    public void A_report_keeps_the_digits_and_the_last_measurement_wins()
    {
        const string Measure = "{ \"input_i\" : \"-16.10\", \"input_tp\" : \"-1.50\" }";
        var level = FfmpegLoudness.ReadLevel("title : {\"input_i\":\"-1\"}\n" + Measure);
        Assert.Equal(("-16.10", "-1.50"), (level.IntegratedLufs?.ToString(System.Globalization.CultureInfo.InvariantCulture),
            level.TruePeakDbtp?.ToString(System.Globalization.CultureInfo.InvariantCulture)));
        foreach (var bad in new[] { "sem json", "{ \"input_i\" : ", Measure.Replace("-16.10", "21"), Measure.Replace("-16.10", "-70.1"), Measure.Replace("\"-16.10\"", "-16.10"),
                     Measure.Replace("input_tp", "x") })
            Assert.Throws<SequenceMediaException>(() => FfmpegLoudness.ReadLevel(bad));

        static string Meter(string name, string value) => $"[ebur128@{name} @ 000001] Summary:\n\n  Integrated loudness:\n    I:         {value} LUFS\n    Threshold: -30.0 LUFS\n";
        var log = $"    title : {Meter("middle", "-1.0")}{Meter("middle", "-23.4")}{Meter("end", "-70.0")}";
        Assert.True(FfmpegLoudness.TryEbur128(log, "middle", out var middle));
        Assert.Equal(-23.4, middle);
        // There was a meter, and nothing to hear.
        Assert.True(FfmpegLoudness.TryEbur128(log, "end", out var end));
        Assert.Null(end);
        Assert.False(FfmpegLoudness.TryEbur128(log, "voice", out _));
    }
}
