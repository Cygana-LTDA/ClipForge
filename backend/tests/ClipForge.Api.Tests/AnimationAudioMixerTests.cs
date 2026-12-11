using System.Buffers.Binary;
using System.Globalization;
using System.Text.Json.Nodes;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Core.Animation;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The audio mix of a render (AnimationAudioMixer): FFmpeg arguments, the untrusted loudnorm JSON and WAV header, and
/// one real mix with FFmpeg (narration + ducked music + Sonify) measured against the −14 LUFS / −1 dBTP target.
/// </summary>
public sealed class AnimationAudioMixerTests
{
    private const int Samples = 90 * 1600;

    [Fact]
    public void Arguments_keep_paths_out_of_the_graph_and_sum_without_normalizing()
    {
        var plan = new AnimationMixPlan(Samples, @"C:\a\narração [1].wav", @"C:\a\trilha;x.wav", 0.3, 12.5, @"C:\a\duck.wav", @"C:\a\sonify.wav");
        Assert.Equal(["narration", "music-ducked", "sonify"], plan.Sources);

        var measure = AnimationAudioMixer.Arguments(plan, AnimationAudioMixer.LoudnormMeasure(), null);
        var graph = measure[measure.ToList().IndexOf("-filter_complex") + 1];
        // Paths with filter metacharacters are separate -i arguments, never inside the graph.
        Assert.DoesNotContain("narração", graph);
        Assert.DoesNotContain("trilha", graph);
        Assert.Equal(["-i", @"C:\a\narração [1].wav", "-ss", "12.5", "-i", @"C:\a\trilha;x.wav", "-i", @"C:\a\duck.wav", "-i", @"C:\a\sonify.wav"],
            measure.Skip(6).Take(10));
        Assert.Contains("amix=inputs=3:normalize=0:duration=longest:dropout_transition=0", graph);
        Assert.Contains("volume=0.3", graph);
        Assert.Contains("[music0][duck]amultiply[music]", graph);
        Assert.Contains("pan=stereo|c0=c0|c1=c0", graph);
        Assert.Contains($"apad=whole_len={Samples},atrim=end_sample={Samples}", graph);
        Assert.Contains("afade=t=out:st=2:d=1", graph);
        Assert.Contains("loudnorm=I=-14:TP=-1:LRA=11:print_format=json", graph);
        Assert.Equal(["-f", "null", "-"], measure.TakeLast(3));

        var measured = new AnimationLoudnorm(-20.5, -3.25, 4, -31, 0.4, null, null, null);
        var apply = AnimationAudioMixer.Arguments(plan with { MusicPath = null, DuckEnvelopePath = null, NarrationPath = null },
            AnimationAudioMixer.LoudnormApply(measured), @"C:\a\mix.partial.wav");
        var applyGraph = apply[apply.ToList().IndexOf("-filter_complex") + 1];
        Assert.Contains("[sonify]anull,", applyGraph);
        Assert.Contains("measured_I=-20.5:measured_TP=-3.25:measured_LRA=4:measured_thresh=-31:offset=0.4:linear=true", applyGraph);
        Assert.Equal(["-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", "-f", "wav", @"C:\a\mix.partial.wav"], apply.TakeLast(9));
        Assert.Throws<ArgumentException>(() => AnimationAudioMixer.Arguments(new(Samples, null, null, 0, 0, null, null), null, null));
    }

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
        var parsed = AnimationAudioMixer.ParseLoudnorm("lixo {\"a\":1}\n" + Measure)!;
        Assert.Equal((-23.41, -6.02, 2.10, -33.66, 0.02, -14.02, -1.00, "linear"),
            (parsed.InputIntegrated, parsed.InputTruePeak, parsed.InputRange, parsed.InputThreshold, parsed.TargetOffset,
                parsed.OutputIntegrated, parsed.OutputTruePeak, parsed.NormalizationType));

        var silent = AnimationAudioMixer.ParseLoudnorm(Measure.Replace("\"-23.41\"", "\"-inf\"", StringComparison.Ordinal))!;
        Assert.Equal(double.NegativeInfinity, silent.InputIntegrated);

        Assert.Null(AnimationAudioMixer.ParseLoudnorm("sem json"));
        Assert.Null(AnimationAudioMixer.ParseLoudnorm(Measure.Replace("\"-6.02\"", "\"1e999\"", StringComparison.Ordinal)));
        Assert.Null(AnimationAudioMixer.ParseLoudnorm(Measure.Replace("\"-6.02\"", "\"-6000\"", StringComparison.Ordinal)));
        Assert.Null(AnimationAudioMixer.ParseLoudnorm(Measure.Replace("\"-6.02\"", "-6.02", StringComparison.Ordinal)));
        Assert.Null(AnimationAudioMixer.ParseLoudnorm(Measure.Replace("\"target_offset\" : \"0.02\"", "\"x\" : \"0\"", StringComparison.Ordinal)));
        Assert.Null(AnimationAudioMixer.ParseLoudnorm("{ \"input_i\" : "));
        // An unexpected normalization type is dropped, not echoed to agents.
        Assert.Null(AnimationAudioMixer.ParseLoudnorm(Measure.Replace("\"linear\"", "\"<script>\"", StringComparison.Ordinal))!.NormalizationType);
    }

    [Fact]
    public async Task Wav_header_must_match_the_document_exactly()
    {
        var folder = Directory.CreateTempSubdirectory("clipforge-mix-wav-").FullName;
        try
        {
            var good = Path.Combine(folder, "good.wav");
            await File.WriteAllBytesAsync(good, Wav(2, 48000, 16, 1, Samples));
            Assert.True(AnimationAudioMixer.IsExpectedWav(good, Samples));
            Assert.False(AnimationAudioMixer.IsExpectedWav(good, Samples + 1));

            foreach (var (name, bytes) in new[]
                     {
                         ("mono.wav", Wav(1, 48000, 16, 1, Samples)), ("44k.wav", Wav(2, 44100, 16, 1, Samples)),
                         ("float.wav", Wav(2, 48000, 32, 3, Samples)), ("short.wav", Wav(2, 48000, 16, 1, Samples)[..^4]),
                         ("text.wav", "not a wav"u8.ToArray()),
                     })
            {
                var path = Path.Combine(folder, name);
                await File.WriteAllBytesAsync(path, bytes);
                Assert.False(AnimationAudioMixer.IsExpectedWav(path, Samples), name);
            }

            Assert.False(AnimationAudioMixer.IsExpectedWav(Path.Combine(folder, "none.wav"), Samples));

            // The writers produce the mono inputs of the mix (Sonify 16-bit, ducking curve float).
            var pcm = Path.Combine(folder, "sonify.wav");
            await AnimationAudioMixer.WritePcm16WavAsync(pcm, [0, 1, -1, short.MaxValue], default);
            var bytesPcm = await File.ReadAllBytesAsync(pcm);
            Assert.Equal(44 + 8, bytesPcm.Length);
            Assert.Equal((1, 1, 48000, 16), (BinaryPrimitives.ReadUInt16LittleEndian(bytesPcm.AsSpan(20)), BinaryPrimitives.ReadUInt16LittleEndian(bytesPcm.AsSpan(22)),
                BinaryPrimitives.ReadInt32LittleEndian(bytesPcm.AsSpan(24)), BinaryPrimitives.ReadUInt16LittleEndian(bytesPcm.AsSpan(34))));
            var curve = Path.Combine(folder, "duck.wav");
            await AnimationAudioMixer.WriteFloatWavAsync(curve, [1f, 0.25f], default);
            var bytesCurve = await File.ReadAllBytesAsync(curve);
            Assert.Equal((3, 32), (BinaryPrimitives.ReadUInt16LittleEndian(bytesCurve.AsSpan(20)), BinaryPrimitives.ReadUInt16LittleEndian(bytesCurve.AsSpan(34))));
            Assert.Equal(0.25f, BinaryPrimitives.ReadSingleLittleEndian(bytesCurve.AsSpan(48)));
        }
        finally
        {
            Directory.Delete(folder, true);
        }
    }

    /// <summary>
    /// Real FFmpeg (the API tests already require it on PATH): a 3 s narration with two words, a louder music track that
    /// must duck under them, and Sonify. The result is the exact length, normalized to about −14 LUFS, and the music is
    /// quieter during the words than between them.
    /// </summary>
    [Fact]
    public async Task Real_mix_reaches_the_loudness_target_and_ducks_the_music()
    {
        var folder = Directory.CreateTempSubdirectory("clipforge-mix-real-").FullName;
        try
        {
            var runner = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
            var narration = Path.Combine(folder, "narration.wav");
            var music = Path.Combine(folder, "music.wav");
            // Narration: 300 Hz bursts at 0.5–1.0 s and 1.5–2.0 s (the two words below); music: 5 s of 1 kHz.
            await runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i",
                "aevalsrc=0.3*sin(2*PI*300*t)*(between(t\\,0.5\\,1)+between(t\\,1.5\\,2)):s=24000:d=3", "-c:a", "pcm_s16le", narration], default);
            await runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i",
                "sine=frequency=1000:sample_rate=44100:duration=5", "-ac", "2", "-c:a", "pcm_s16le", music], default);

            var composition = new AnimationComposition("clipforge.animation-document", 2, null, new string('0', 64), new string('0', 64), 1080, 1920,
                30, 90, "pixel", new(Guid.NewGuid().ToString(), Guid.NewGuid().ToString(), new string('0', 64)),
                [new(0, "um", 15, 30), new(1, "dois", 45, 60)], [], [],
                new AnimationCompositionMusic("trilha", 0.5, true, 1), new AnimationCompositionSonify("pitch", "series", "sine", 220, 880, 0.5));
            var revision = new AnimationValidatedRevision(null!, null!, composition,
                new AnimationBuiltContext(null!, null!, new string('0', 64), new(narration, new string('0', 64), 3), music));

            var mixer = new AnimationAudioMixer(runner);
            var audio = Path.Combine(folder, "audio");
            var result = (await mixer.MixAsync(revision, "ffmpeg", audio, default))!;

            Assert.Equal(["narration", "music-ducked", "sonify"], result.Report.Sources);
            Assert.Equal(Path.Combine(audio, AnimationAudioMixer.MixFileName), result.Mix.Path);
            Assert.Equal(3, result.Mix.DurationSeconds);
            Assert.True(AnimationAudioMixer.IsExpectedWav(result.Mix.Path, Samples));
            Assert.False(File.Exists(Path.Combine(audio, "mix.partial.wav")));
            Assert.Matches("^[0-9a-f]{64}$", result.Mix.Sha256);
            Assert.Contains(result.Report.Normalization, new[] { "linear", "dynamic" });

            // Independent measurement of the result with ebur128 (short file: integrated within 1.5 LU of the target).
            var ebur = await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostats", "-i", result.Mix.Path, "-af", "ebur128=peak=true", "-f", "null", "-"], default);
            var (integrated, truePeak) = Ebur128Summary(ebur.StandardError);
            Assert.InRange(integrated, -15.5, -12.5);
            Assert.True(truePeak <= -0.5, $"true peak {truePeak} dBTP");

            // Ducking (−12 dB): 1 kHz before the attack of the first word (0.12–0.32 s) is about 4× its level during the
            // word (0.65–0.85 s).
            var pcm = await File.ReadAllBytesAsync(result.Mix.Path);
            var during = Tone(pcm, 0.65, 0.85, 1000);
            var before = Tone(pcm, 0.12, 0.32, 1000);
            Assert.True(before > during * 3, $"1 kHz durante a fala {during:F1}, antes dela {before:F1}");
        }
        finally
        {
            Directory.Delete(folder, true);
        }
    }

    [Fact]
    public async Task Missing_sources_fail_before_ffmpeg_runs()
    {
        var composition = new AnimationComposition("clipforge.animation-document", 2, null, new string('0', 64), new string('0', 64), 1080, 1920,
            30, 90, "pixel", null, null, [], [], new AnimationCompositionMusic("trilha", 0.2, true, 0));
        var revision = new AnimationValidatedRevision(null!, null!, composition,
            new AnimationBuiltContext(null!, null!, new string('0', 64), null, Path.Combine(Path.GetTempPath(), Guid.NewGuid() + ".wav")));
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-mix-missing-" + Guid.NewGuid());
        try
        {
            var error = await Assert.ThrowsAsync<AnimationRenderFailedException>(() =>
                new AnimationAudioMixer(new ThrowingRunner()).MixAsync(revision, "ffmpeg", folder, default));
            Assert.Equal("audio.source_missing", error.Failure.Code);
            Assert.Null(await new AnimationAudioMixer(new ThrowingRunner()).MixAsync(
                revision with { Composition = composition with { Music = null } }, "ffmpeg", folder, default));
        }
        finally
        {
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
        }
    }

    private static (double Integrated, double TruePeak) Ebur128Summary(string stderr)
    {
        var summary = stderr[stderr.LastIndexOf("Summary:", StringComparison.Ordinal)..];
        static double After(string text, string label)
        {
            var at = text.IndexOf(label, StringComparison.Ordinal) + label.Length;
            var number = new string(text[at..].TrimStart().TakeWhile(c => c is '-' or '.' or (>= '0' and <= '9')).ToArray());
            return double.Parse(number, CultureInfo.InvariantCulture);
        }

        return (After(summary, "I:"), After(summary[summary.IndexOf("True peak:", StringComparison.Ordinal)..], "Peak:"));
    }

    /// <summary>Goertzel magnitude of <paramref name="hz"/> on the left channel between two times.</summary>
    private static double Tone(byte[] wav, double from, double to, double hz)
    {
        var data = 44;
        var coefficient = 2 * Math.Cos(2 * Math.PI * hz / 48000);
        double previous = 0, before = 0;
        for (var i = (int)(from * 48000); i < (int)(to * 48000); i++)
        {
            var sample = BinaryPrimitives.ReadInt16LittleEndian(wav.AsSpan(data + i * 4)) / 32768.0;
            var current = sample + coefficient * previous - before;
            before = previous;
            previous = current;
        }

        return Math.Sqrt(previous * previous + before * before - coefficient * previous * before);
    }

    private static byte[] Wav(ushort channels, int rate, ushort bits, ushort format, int frames)
    {
        var dataSize = frames * channels * bits / 8;
        var bytes = new byte[44 + dataSize];
        "RIFF"u8.CopyTo(bytes);
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(4), 36 + dataSize);
        "WAVEfmt "u8.CopyTo(bytes.AsSpan(8));
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(16), 16);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(20), format);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(22), channels);
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(24), rate);
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(28), rate * channels * bits / 8);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(32), (ushort)(channels * bits / 8));
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(34), bits);
        "data"u8.CopyTo(bytes.AsSpan(36));
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(40), dataSize);
        return bytes;
    }

    private sealed class ThrowingRunner : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null,
            TimeSpan? timeout = null) => throw new InvalidOperationException("O FFmpeg não deveria ser chamado.");

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            throw new InvalidOperationException("O FFmpeg não deveria ser chamado.");
    }
}
