using System.Buffers.Binary;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using ClipForge.Api.Services.Audio;
using ClipForge.Core.Animation;
using ClipForge.Core.Audio;

namespace ClipForge.Api.Services.Animation;

/// <summary>What went into a render's audio and the loudness that came out (kept in <c>result.json</c>).</summary>
/// <param name="Normalization">
/// <c>linear</c> or <c>dynamic</c> (FFmpeg loudnorm's own choice in the second pass), or <c>skipped_silent</c> when the
/// mix measured below −70 LUFS (nothing to normalize).
/// </param>
public sealed record AnimationMixReport(IReadOnlyList<string> Sources, string Normalization, double? InputIntegratedLufs,
    double? InputTruePeakDb, double? OutputIntegratedLufs, double? OutputTruePeakDb);

public sealed record AnimationMixResult(AnimationRenderMix Mix, AnimationMixReport Report);

/// <summary>The inputs of one mix; paths are absolute. Pure data, so the FFmpeg arguments can be tested without FFmpeg.</summary>
public sealed record AnimationMixPlan(int Samples, string? NarrationPath, string? MusicPath, double MusicVolume, double MusicStartSeconds,
    string? DuckEnvelopePath, string? SonifyPath)
{
    public IReadOnlyList<string> Sources =>
        new[] { NarrationPath is null ? null : "narration", MusicPath is null ? null : DuckEnvelopePath is null ? "music" : "music-ducked",
            SonifyPath is null ? null : "sonify" }.OfType<string>().ToArray();
}

/// <summary>
/// Builds the final audio of a render (docs/index.html#animacao-audio) before the renderer
/// starts: narration + music (ducked under the narration words) + Sonify, at about −14 LUFS integrated and −1 dBTP,
/// as a 48 kHz stereo 16-bit WAV exactly as long as the document. The renderer only encodes it to AAC (128 kbps in the
/// draft, AAC-LC 320 kbps in the delivery) and muxes it.
/// </summary>
/// <remarks>
/// <para>Chain: each source is resampled to 48 kHz stereo float, padded and cut to the document length; music gets its
/// volume, a 50 ms fade-in, the ducking curve (<see cref="AnimationDucking"/>, multiplied with <c>amultiply</c>) and a
/// 1 s fade-out at the end; the sources are summed (<c>amix normalize=0</c>, so the document volumes are the real
/// ratios) and normalized with FFmpeg <c>loudnorm</c> in two passes (measure, then linear gain with the measured
/// values; loudnorm itself falls back to dynamic mode when a linear gain would break the true-peak limit).</para>
/// <para>FFmpeg output is untrusted: only exit codes, a bounded stderr tail, the loudnorm JSON (every number checked)
/// and the WAV header of the result (format, rate, channels and exact sample count) are used. Intermediate files
/// (Sonify WAV, ducking curve, partial mix) live in the job's audio folder, which the caller deletes after the render,
/// also on failure and cancellation.</para>
/// </remarks>
public sealed class AnimationAudioMixer(IExternalProcessRunner processes)
{
    public const double TargetIntegratedLufs = -14;
    public const double TargetTruePeakDb = -1;
    public const double TargetLoudnessRange = 11;
    /// <summary>Below this the mix is treated as silence and not normalized (loudnorm cannot raise silence).</summary>
    public const double SilenceLufs = -70;
    public const double MusicFadeInSeconds = 0.05;
    public const double MusicFadeOutSeconds = 1.0;
    public const string MixFileName = "mix.wav";
    private static readonly TimeSpan PassTimeout = TimeSpan.FromMinutes(10);

    public static bool HasAudio(AnimationComposition composition) =>
        composition.Narration is not null || composition.Music is not null || composition.Sonify is not null;

    /// <summary>Mixes the audio of a validated revision into <paramref name="folder"/>; null when the document has no audio.</summary>
    public async Task<AnimationMixResult?> MixAsync(AnimationValidatedRevision revision, string ffmpeg, string folder, CancellationToken ct)
    {
        var composition = revision.Composition;
        if (!HasAudio(composition)) return null;
        Directory.CreateDirectory(folder);
        var samples = checked(composition.DurationFrames * AnimationSonify.SamplesPerFrame);

        string? narration = null;
        if (composition.Narration is not null)
        {
            narration = revision.Context.NarrationAudio?.Path;
            if (narration is null || !File.Exists(narration))
                throw Failed("audio.source_missing", "O WAV da narração da revisão não está no armazenamento local.");
        }

        string? music = null;
        string? envelope = null;
        if (composition.Music is { } track)
        {
            music = revision.Context.MusicFile;
            if (music is null || !File.Exists(music))
                throw Failed("audio.source_missing", $"O arquivo da faixa \"{track.TrackId}\" não foi encontrado na pasta do catálogo de trilhas.");
            var regions = track.DuckUnderSpeech ? AnimationDucking.SpeechRegions(AnimationTiming.Spoken(composition.Words)) : [];
            if (regions.Count > 0)
            {
                envelope = Path.Combine(folder, "duck.wav");
                await WavFile.WriteWavAsync(envelope, WavFile.Float, 32, samples, (first, block) =>
                {
                    var gains = new float[block.Length / 4];
                    AnimationDucking.Fill(gains, first, regions, AnimationSonify.SampleRate);
                    for (var i = 0; i < gains.Length; i++) BinaryPrimitives.WriteSingleLittleEndian(block[(i * 4)..], gains[i]);
                }, ct);
            }
        }

        string? sonify = null;
        if (composition.Sonify is not null)
        {
            sonify = Path.Combine(folder, "sonify.wav");
            await WavFile.WritePcm16WavAsync(sonify, AnimationSonify.Synthesize(composition), ct);
        }

        var plan = new AnimationMixPlan(samples, narration, music, composition.Music?.Volume ?? 0, composition.Music?.StartSeconds ?? 0,
            envelope, sonify);
        var measure = await RunAsync(ffmpeg, Arguments(plan, LoudnormMeasure(), null), folder, "audio.loudness_failed", ct);
        var measured = FfmpegLoudness.ReadLoudnorm(measure.StandardError)
            ?? throw Failed("audio.loudness_failed", "O FFmpeg não devolveu a medição de loudness (loudnorm) do mix.", measure.StandardError);

        var silent = !double.IsFinite(measured.InputIntegrated) || measured.InputIntegrated < SilenceLufs;
        if (!silent && !(double.IsFinite(measured.InputTruePeak) && double.IsFinite(measured.InputRange) &&
                double.IsFinite(measured.InputThreshold) && double.IsFinite(measured.TargetOffset)))
            throw Failed("audio.loudness_failed", "A medição de loudness do FFmpeg veio com valores não finitos.", measure.StandardError);

        var partial = Path.Combine(folder, "mix.partial.wav");
        var final = Path.Combine(folder, MixFileName);
        var apply = await RunAsync(ffmpeg, Arguments(plan, silent ? null : LoudnormApply(measured), partial), folder, "audio.mix_failed", ct);
        if (!WavFile.IsExpectedWav(partial, samples))
            throw Failed("audio.mix_failed", "O FFmpeg não gravou um WAV 48 kHz estéreo de 16 bits com a duração exata do documento.", apply.StandardError);
        var output = silent ? null : FfmpegLoudness.ReadLoudnorm(apply.StandardError);
        File.Move(partial, final, true);

        var report = new AnimationMixReport(plan.Sources, silent ? "skipped_silent" : output?.NormalizationType ?? "unknown",
            Finite(measured.InputIntegrated), Finite(measured.InputTruePeak), Finite(output?.OutputIntegrated), Finite(output?.OutputTruePeak));
        return new(new AnimationRenderMix(final, await Sha256Async(final, ct), composition.DurationFrames / (double)AnimationTiming.Fps), report);
    }

    /// <summary>
    /// FFmpeg arguments of one pass. <paramref name="loudnorm"/> null skips normalization; <paramref name="output"/> null is
    /// the measuring pass (<c>-f null</c>). Paths are separate arguments, never part of the filter graph.
    /// </summary>
    public static IReadOnlyList<string> Arguments(AnimationMixPlan plan, string? loudnorm, string? output)
    {
        var arguments = new List<string> { "-hide_banner", "-nostdin", "-nostats", "-v", "info", "-y" };
        var graph = new StringBuilder();
        var labels = new List<string>();
        var input = 0;
        var n = plan.Samples.ToString(CultureInfo.InvariantCulture);
        var fit = $"apad=whole_len={n},atrim=end_sample={n}";
        const string Stereo = "aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo";

        if (plan.NarrationPath is { } narration)
        {
            arguments.AddRange(["-i", narration]);
            graph.Append(CultureInfo.InvariantCulture, $"[{input++}:a]{Stereo},{fit}[narration];");
            labels.Add("[narration]");
        }

        if (plan.MusicPath is { } music)
        {
            // Input seeking: the decoder discards up to startSeconds, so the offset is sample-accurate.
            if (plan.MusicStartSeconds > 0) arguments.AddRange(["-ss", Number(plan.MusicStartSeconds)]);
            arguments.AddRange(["-i", music]);
            var seconds = plan.Samples / (double)AnimationSonify.SampleRate;
            var fadeOut = Math.Min(MusicFadeOutSeconds, seconds);
            var musicIndex = input++;
            graph.Append(CultureInfo.InvariantCulture, $"[{musicIndex}:a]{Stereo},volume={Number(plan.MusicVolume)},")
                .Append(CultureInfo.InvariantCulture, $"afade=t=in:d={Number(MusicFadeInSeconds)},{fit},")
                .Append(CultureInfo.InvariantCulture, $"afade=t=out:st={Number(seconds - fadeOut)}:d={Number(fadeOut)}");
            if (plan.DuckEnvelopePath is { } envelope)
            {
                arguments.AddRange(["-i", envelope]);
                var duckIndex = input++;
                // The curve is mono and must stay a gain of exactly 1 outside speech: duplicated with pan, never upmixed.
                graph.Append(CultureInfo.InvariantCulture,
                        $"[music0];[{duckIndex}:a]pan=stereo|c0=c0|c1=c0,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,{fit}[duck];")
                    .Append("[music0][duck]amultiply[music];");
            }
            else
            {
                graph.Append("[music];");
            }

            labels.Add("[music]");
        }

        if (plan.SonifyPath is { } sonify)
        {
            arguments.AddRange(["-i", sonify]);
            graph.Append(CultureInfo.InvariantCulture, $"[{input++}:a]{Stereo},{fit}[sonify];");
            labels.Add("[sonify]");
        }

        if (labels.Count == 0) throw new ArgumentException("O mix precisa de pelo menos uma fonte.", nameof(plan));
        graph.Append(string.Concat(labels));
        graph.Append(labels.Count == 1 ? "anull" : $"amix=inputs={labels.Count}:normalize=0:duration=longest:dropout_transition=0");
        graph.Append(',').Append(fit);
        if (loudnorm is not null)
        {
            // loudnorm works at 192 kHz; the result is brought back to 48 kHz and cut to the exact sample count again.
            graph.Append(',').Append(loudnorm).Append(",aresample=48000,").Append(fit);
        }

        graph.Append("[out]");
        arguments.AddRange(["-filter_complex", graph.ToString(), "-map", "[out]"]);
        if (output is null)
            arguments.AddRange(["-f", "null", "-"]);
        else
            arguments.AddRange(["-map_metadata", "-1", "-fflags", "+bitexact", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", "-f", "wav", output]);
        return arguments;
    }

    public static string LoudnormMeasure() =>
        $"loudnorm=I={Number(TargetIntegratedLufs)}:TP={Number(TargetTruePeakDb)}:LRA={Number(TargetLoudnessRange)}:print_format=json";

    public static string LoudnormApply(AnimationLoudnorm measured) =>
        $"loudnorm=I={Number(TargetIntegratedLufs)}:TP={Number(TargetTruePeakDb)}:LRA={Number(TargetLoudnessRange)}" +
        $":measured_I={Number(measured.InputIntegrated)}:measured_TP={Number(measured.InputTruePeak)}" +
        $":measured_LRA={Number(measured.InputRange)}:measured_thresh={Number(measured.InputThreshold)}" +
        $":offset={Number(measured.TargetOffset)}:linear=true:print_format=json";

    private async Task<ProcessResult> RunAsync(string ffmpeg, IReadOnlyList<string> arguments, string folder, string code, CancellationToken ct)
    {
        try
        {
            return await processes.RunAsync(ffmpeg, arguments, ct, folder, PassTimeout);
        }
        catch (ProcessFailedException error)
        {
            throw Failed(code, $"O FFmpeg falhou ao montar o áudio (código {error.Result.ExitCode}).", error.Result.StandardError, error.Result.ExitCode);
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            throw Failed("audio.timeout", $"O FFmpeg passou de {PassTimeout.TotalMinutes:0} minutos montando o áudio e foi encerrado.");
        }
    }

    private static AnimationRenderFailedException Failed(string code, string message, string? stderr = null, int? exitCode = null)
    {
        // stderr is untrusted process output: only the last lines, without control characters, reach agents.
        var tail = (stderr ?? "").Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .TakeLast(12).Select(line => AnimationRendererProtocol.Bounded(line, 300)).ToArray();
        return new(new(code, message, exitCode, null, tail, 0, [], [], DateTimeOffset.UtcNow));
    }

    private static async Task<string> Sha256Async(string file, CancellationToken ct)
    {
        await using var stream = File.OpenRead(file);
        return Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct));
    }

    private static double? Finite(double? value) => value is { } number && double.IsFinite(number) ? number : null;

    private static string Number(double value) => value.ToString("0.######", CultureInfo.InvariantCulture);
}
