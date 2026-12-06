using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClipForge.Api.Services.Editing;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SequenceAudioDeliveryProfile(
    [property: JsonRequired] decimal TargetLufs,
    [property: JsonRequired] decimal ToleranceLufs,
    [property: JsonRequired] decimal MaxTruePeakDbtp)
{
    internal static SequenceAudioDeliveryProfile Default { get; } = new(-16, 1, -1.5m);

    internal static SequenceAudioDeliveryProfile Local(IConfiguration configuration) =>
        configuration.GetSection("SequenceAudio:DeliveryProfile").Get<SequenceAudioDeliveryProfile>() ?? Default;

    internal void Validate()
    {
        if (TargetLufs is < -36 or > -8 || ToleranceLufs is < .1m or > 6 || MaxTruePeakDbtp is < -9 or > -.1m)
            throw new ArgumentException("Use alvo de −36 a −8 LUFS, tolerância de 0,1 a 6 LU e teto de −9 a −0,1 dBTP.");
    }
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SequenceAudioLevelRequest(
    [property: JsonRequired] Guid ExportJobId, [property: JsonRequired] string Adjustment,
    decimal? GainDb = null, SequenceAudioDeliveryProfile? Profile = null)
{
    internal SequenceAudioLevelSpec Resolve(SequenceAudioDeliveryProfile localProfile)
    {
        if (ExportJobId == Guid.Empty || Adjustment is not ("measure" or "gain" or "normalize"))
            throw new ArgumentException("Informe o job de exportação MP4 e o ajuste measure, gain ou normalize.");
        if ((Adjustment == "gain") != GainDb.HasValue || GainDb is < -24 or > 24)
            throw new ArgumentException("O modo gain exige um ganho de −24 a 24 dB.");
        var profile = Profile ?? localProfile;
        profile.Validate();
        return new(ExportJobId, Adjustment, GainDb, profile);
    }
}

public sealed record SequenceAudioLevelSpec(Guid ExportJobId, string Adjustment, decimal? GainDb, SequenceAudioDeliveryProfile Profile);
public sealed record SequenceAudioLevelReading(decimal? IntegratedLufs, decimal? TruePeakDbtp);
public sealed record SequenceAudioLevelCheck(bool? WithinLoudness, bool? WithinPeak);
public sealed record SequenceAudioLevelReport(string Schema, int Version, Guid RevisionId, string Signature,
    Guid ExportJobId, string ExportSha256, string Method, SequenceAudioDeliveryProfile Profile, string Adjustment,
    long StartSample, long EndSample, int SampleRate, SequenceAudioLevelReading Before, SequenceAudioLevelCheck BeforeCheck,
    decimal? AppliedGainDb, SequenceAudioLevelReading? EstimatedAfter, SequenceAudioLevelReading? MeasuredAfter,
    SequenceAudioLevelCheck? AfterCheck, SequenceReviewArtifact? BeforeWave, SequenceReviewArtifact? AfterWave,
    SequenceReviewArtifact? AdjustedMovie);

public sealed partial class SequenceReviewRenderer
{
    internal const string AudioLevelRecipe = Recipe + "/mp4-audio-level-v1";
    internal const string AudioLevelSchema = "clipforge.sequence-audio-level";
    internal const string AudioLevelManifest = "nivel-de-audio.json";
    internal const string LevelBeforeWave = "nivel-antes.wav";
    internal const string LevelAfterWave = "nivel-depois.wav";
    internal const string LevelMovie = "sequencia-nivel-ajustado.mp4";
    private const string LevelMethod = "ffmpeg-loudnorm-input-ebu-r128";

    internal async Task<SequenceAudioLevelReport> ReviewAudioLevelAsync(SequenceReviewSpec spec, long duration,
        Guid revisionId, string signature, SequenceReviewReceipt export, string source, string work, string publish,
        Func<int, Task> progress, CancellationToken ct)
    {
        var level = spec.AudioLevel!;
        var movieSpec = spec with { StartFrame = 0, EndFrame = duration };
        ValidateMovie(movieSpec, await ProbeAsync(work, source, ct));
        var before = await MeasureLevelAsync(work, source, ct);
        var start = spec.StartFrame * SequenceRenderPlan.SamplesPerFrame;
        var end = spec.EndFrame * SequenceRenderPlan.SamplesPerFrame;
        var profile = level.Profile;
        var report = new SequenceAudioLevelReport(AudioLevelSchema, 1, revisionId, signature, level.ExportJobId,
            export.Artifact.Sha256, LevelMethod, profile, level.Adjustment, start, end, SequenceRenderPlan.SampleRate,
            before, Check(before, profile), null, null, null, null, null, null, null);
        if (level.Adjustment == "measure") return report;
        var gain = level.Adjustment == "gain" ? level.GainDb!.Value : NormalizationGain(before, profile);
        var adjusted = Path.Combine(publish, LevelMovie);
        await progress(40);
        if (gain == 0)
        {
            // A zero change must preserve the encoded streams and the comparison samples byte for byte.
            await using var input = File.OpenRead(source);
            await using var output = File.Create(adjusted);
            await input.CopyToAsync(output, ct);
        }
        else
        {
            var samples = duration * SequenceRenderPlan.SamplesPerFrame;
            var filter = FormattableString.Invariant($"volume={gain}dB,apad,atrim=end_sample={samples},asetpts=N/SR/TB");
            await RunAudioLevelAsync(["-i", source, "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-af", filter,
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", adjusted], work, ct);
        }
        ValidateMovie(movieSpec, await ProbeAsync(work, adjusted, ct));
        // The estimate is measured input plus linear gain. Delivery checks only use the
        // re-decoded AAC, whose intersample peaks can differ from the estimate.
        var measured = gain == 0 ? before : await MeasureLevelAsync(work, adjusted, ct);
        await progress(75);
        return report with
        {
            AppliedGainDb = gain,
            EstimatedAfter = new(before.IntegratedLufs + gain, before.TruePeakDbtp + gain),
            MeasuredAfter = measured,
            AfterCheck = Check(measured, profile),
            AdjustedMovie = await SequenceReviewService.DescribeArtifactAsync(adjusted, LevelMovie, "video/mp4", ct),
            BeforeWave = await ExtractLevelWaveAsync(source, LevelBeforeWave, spec, work, publish, ct),
            AfterWave = await ExtractLevelWaveAsync(adjusted, LevelAfterWave, spec, work, publish, ct)
        };
    }

    internal static decimal NormalizationGain(SequenceAudioLevelReading before, SequenceAudioDeliveryProfile profile)
    {
        if (before.IntegratedLufs is not decimal integrated || before.TruePeakDbtp is not decimal peak)
            throw new SequenceMediaException("O MP4 não contém sinal com loudness integrado mensurável para normalização.");
        // Leave room for AAC overshoot and preserve the original dynamics. A profile can
        // be infeasible with linear gain: the final reading reports each limit independently.
        var desired = profile.TargetLufs - integrated;
        var allowed = profile.MaxTruePeakDbtp - peak - .3m;
        return Math.Clamp(decimal.Floor(Math.Min(desired, allowed) * 100) / 100, -24, 24);
    }

    private static SequenceAudioLevelCheck Check(SequenceAudioLevelReading value, SequenceAudioDeliveryProfile profile) =>
        new(value.IntegratedLufs is { } integrated ? Math.Abs(integrated - profile.TargetLufs) <= profile.ToleranceLufs : null,
            value.TruePeakDbtp is { } peak ? peak <= profile.MaxTruePeakDbtp : null);

    private async Task<SequenceAudioLevelReading> MeasureLevelAsync(string work, string path, CancellationToken ct)
    {
        var result = await RunAudioLevelAsync(["-i", path, "-map", "0:a:0", "-af", "loudnorm=print_format=json", "-f", "null", "-"],
            work, ct, verbose: true);
        return ParseLevel(result.StandardError);
    }

    internal static SequenceAudioLevelReading ParseLevel(string log)
    {
        try
        {
            // Only the final filter JSON is accepted. Progress and stream metadata are not measurements.
            var end = log.LastIndexOf('}');
            var start = end >= 0 ? log.LastIndexOf('{', end) : -1;
            if (start < 0) throw new JsonException();
            using var json = JsonDocument.Parse(log[start..(end + 1)]);
            return new(Read("input_i", -70), Read("input_tp", -180));

            decimal? Read(string key, decimal minimum)
            {
                if (!json.RootElement.TryGetProperty(key, out var field) || field.ValueKind != JsonValueKind.String)
                    throw new JsonException();
                var value = field.GetString();
                if (value == "-inf") return null;
                if (!decimal.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out var number) ||
                    number < minimum || number > 20)
                    throw new JsonException();
                return number;
            }
        }
        catch (JsonException) { throw new SequenceMediaException("O FFmpeg não retornou loudness e pico verdadeiro válidos."); }
    }

    private async Task<SequenceReviewArtifact> ExtractLevelWaveAsync(string movie, string name, SequenceReviewSpec spec,
        string work, string publish, CancellationToken ct)
    {
        var start = spec.StartFrame * SequenceRenderPlan.SamplesPerFrame;
        var end = spec.EndFrame * SequenceRenderPlan.SamplesPerFrame;
        var path = Path.Combine(publish, name);
        var filter = FormattableString.Invariant($"apad,atrim=start_sample={start}:end_sample={end},asetpts=N/SR/TB");
        await RunAudioLevelAsync(["-i", movie, "-map", "0:a:0", "-af", filter, "-c:a", "pcm_s16le", path], work, ct);
        return await DescribeReviewWaveAsync(work, path, name, spec, ct);
    }

    private async Task<SequenceReviewArtifact> DescribeReviewWaveAsync(string work, string path, string name,
        SequenceReviewSpec spec, CancellationToken ct)
    {
        var streams = await ProbeAsync(work, path, ct);
        if (streams is not [{ Kind: "audio", Codec: "pcm_s16le", SampleRate: SequenceRenderPlan.SampleRate } stream] ||
            Math.Abs(stream.DurationSeconds - ExpectedSeconds(spec)) > .000001)
            throw new SequenceMediaException("O WAV não cobre as amostras solicitadas para a escuta.");
        return await SequenceReviewService.DescribeArtifactAsync(path, name, "audio/wav", ct);
    }

    private Task<ProcessResult> RunAudioLevelAsync(IEnumerable<string> args, string work, CancellationToken ct, bool verbose = false) =>
        runner.RunAsync("ffmpeg", new[] { "-hide_banner", "-loglevel", verbose ? "info" : "error", "-nostdin", "-nostats",
            "-n", "-filter_threads", "2", "-protocol_whitelist", "file" }.Concat(args), ct, work, TimeSpan.FromHours(4));
}
