using System.Buffers.Binary;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>The treatment of the voice in the sound that comes out: in place, continuous across a cut and the same in every window.</summary>
public sealed partial class SequenceVoiceRenderTests : IDisposable
{
    private const int Rate = SequenceRenderPlan.SampleRate;
    private const double Seconds = 2.4;
    private static readonly VoiceFinish All = new(60, 60, 60, 60, 60, 60);
    // A buzz with the rhythm of syllables over a noise that falls towards the highs, and three clicks too round to be taken for an «s»: near the start, in the middle and
    // in the last samples of the 2 s that the tests use from 0.3 s on.
    private static readonly double[] Clicks = [.35, 1.3, 2.29];
    private readonly string folder = Directory.CreateTempSubdirectory("clipforge-voice-").FullName;
    private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);
    private readonly SequenceReviewRenderer renderer;
    private int sourceRate = Rate;

    public SequenceVoiceRenderTests() => renderer = new(runner);

    [Fact]
    public async Task TheNoiseFilterOfThisFfmpegHoldsBackTheDelayTheRenderDiscounts()
    {
        var output = Path.Combine(folder, "delay.f32");
        var level = new VoiceLevel(0, 0, SequenceVoiceFilters.NoiseBands.Select(_ => -70d).ToArray());
        var voice = SequenceVoice.Resolve(All);
        Assert.Equal(1200, SequenceVoiceFilters.Delay(voice, level));
        await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "aevalsrc=0.5*eq(n\\,9000):s=48000:d=0.5",
            "-af", SequenceVoiceFilters.Noise(voice, level)!, "-ac", "1", "-f", "f32le", output], default);
        var samples = Floats(await File.ReadAllBytesAsync(output));
        var delay = Peak(samples, 0, samples.Length) - 9000;
        Assert.True(delay == SequenceVoiceFilters.NoiseDelay, $"O afftdn deste FFmpeg atrasa {delay} amostras, e o render desconta " +
            $"{SequenceVoiceFilters.NoiseDelay}: a voz sairia fora do lugar. Meça de novo e ajuste SequenceVoiceFilters.NoiseDelay.");
    }

    [Fact]
    public async Task EveryFilterAloneAndAllTogetherKeepTheClicksInPlaceAndTheLevelOfTheVoice()
    {
        VoiceFinish?[] treatments = [null, new(LowCut: 100), new(Noise: 100), new(Body: 100), new(Clarity: 100), new(DeEss: 100),
            new(Compress: 100), All];
        var source = await SourceAsync(48_000, 2);
        // One sequence with the same two seconds once per treatment: one render shows them all.
        var plan = Plan(treatments.Select((voice, i) => (.3m, 2.3m, i * 60L, voice)).ToArray());
        var pcm = await SoundAsync(plan, source, 0, treatments.Length * 60);
        Assert.Equal(treatments.Length * 2 * Rate, pcm.Length);
        var plain = pcm[..(2 * Rate)];
        for (var i = 0; i < treatments.Length; i++)
        {
            var part = pcm[(i * 2 * Rate)..((i + 1) * 2 * Rate)];
            foreach (var click in Clicks)
            {
                var expected = (int)Math.Round((click - .3) * Rate);
                Assert.InRange(Peak(part, Math.Max(0, expected - 900), Math.Min(part.Length, expected + 900)), expected - 1, expected + 1);
            }
            // The buzz, away from the clicks. Turning a treatment on is not a change of volume.
            Assert.InRange(Db(Rms(part, 40_000, 46_000) / Rms(plain, 40_000, 46_000)), -3, 3);
        }
        // The gap between syllables, where only the noise is heard.
        Assert.InRange(Db(Rms(pcm, 2 * 2 * Rate + 60_500, 2 * 2 * Rate + 69_000) / Rms(plain, 60_500, 69_000)), -20, -9);
    }

    [Theory]
    [InlineData(48_000, 2)]
    [InlineData(44_100, 1)]
    public async Task ASpeechSplitInTwoSoundsLikeTheWholeAndAWindowIsAPieceOfIt(int rate, int channels)
    {
        var source = await SourceAsync(rate, channels);
        var whole = Plan((.3m, 2.3m, 0, All));
        var segment = whole.Document.Segments[0].Id;
        // Cuts at whole tenths of a second. In a third of a frame the sequence itself, treated or not, rounds the original up one sample.
        var split = Plan([(.3m, 2.3m, 0, All)], new SplitSegment(segment, Guid.NewGuid(), 24), new SplitSegment(segment, Guid.NewGuid(), 9));
        Assert.Equal(3, split.Document.Segments.Count);
        Assert.Single(split.Voices());
        var expected = await SoundAsync(whole, source, 0, 60);
        var actual = await SoundAsync(split, source, 0, 60);
        Assert.Equal(expected.Length, actual.Length);
        Assert.True(Rms(expected, 0, expected.Length) > .01);
        var worst = Enumerable.Range(0, 60).Max(frame => Db(Rms(expected.Zip(actual, (a, b) => a - b).ToArray(), frame * 1600, (frame + 1) * 1600) /
            Rms(expected, frame * 1600, (frame + 1) * 1600)));
        Assert.True(worst < -50, $"A emenda muda o som em {worst:0.0} dB.");
        Assert.Equal(actual[(5 * 1600)..(31 * 1600)], await SoundAsync(split, source, 5, 31));
    }

    [Fact]
    public async Task TheFirstInstantOfTheFileAndASegmentOfAFewFramesKeepTheirLengthAndTheirVoice()
    {
        var source = await SourceAsync(44_100, 1);
        (decimal, decimal, long, VoiceFinish?)[] pieces = [(0, .4m, 0, null), (0, .4m, 12, All), (.7m, .8m, 24, null), (.7m, .8m, 27, All)];
        var plan = Plan(pieces);
        var pcm = await SoundAsync(plan, source, 0, 30);
        Assert.Equal(48_000, pcm.Length);
        Assert.InRange(Db(Rms(pcm, 12 * 1600, 24 * 1600) / Rms(pcm, 0, 12 * 1600)), -4, 4);
        Assert.InRange(Db(Rms(pcm, 27 * 1600, 30 * 1600) / Rms(pcm, 24 * 1600, 27 * 1600)), -4, 4);
        // Alone, three frames have no silence to learn the noise from: what is around them does.
        var alone = Plan((.7m, .8m, 0, All));
        var level = (await renderer.MeasureVoicesAsync(alone, 0, 3, null, null, source, folder, default)).VoiceLevels!.Values.Single();
        Assert.NotNull(level.NoiseDb);
        Assert.True(level.NoiseDb[2] > level.NoiseDb[11]);
    }

    /// <summary>A video of twenty minutes has more stretches than one command of FFmpeg takes.</summary>
    [Fact]
    public async Task AVoiceWithMoreStretchesThanACommandTakesIsMeasuredInSeveralRunsWithTheSameResult()
    {
        var source = await SourceAsync(48_000, 2);
        var plan = Plan((.3m, .9m, 0, All), (1.5m, 2.1m, 18, All), (.1m, .7m, 36, All));
        var several = new SequenceReviewRenderer(runner) { VoiceParts = 2 };
        var expected = (await MeasuredAsync(plan, source, 54)).VoiceLevels!.Values.Single();
        var actual = (await several.MeasureVoicesAsync(plan, 0, 54, null, null, source, folder, default)).VoiceLevels!.Values.Single();
        Assert.Equal((expected.InputGainDb, expected.OutputGainDb), (actual.InputGainDb, actual.OutputGainDb));
        Assert.Equal(expected.NoiseDb, actual.NoiseDb);
        Assert.Empty(Directory.GetFiles(folder, "*.f32"));
    }

    [Fact]
    public async Task WithoutASoundToTreatNothingChangesInTheGraphOrInTheRecipe()
    {
        var plain = Plan((.3m, 2.3m, 0, null));
        var id = plain.Document.Segments[0].Id;
        SequenceRenderPlan[] silent =
        [
            Plan([(.3m, 2.3m, 0, new VoiceFinish())], new SetTrackMix("audio", new(Voice: All))),
            Plan([(.3m, 2.3m, 0, All)], new SetTrackMix("audio", new(Muted: true)))
        ];
        var spec = new SequenceReviewSpec("audio", 0, 60, [], null, null, null);
        foreach (var plan in silent)
        {
            Assert.Empty(plan.Voices());
            Assert.Same(plan, await renderer.MeasureVoicesAsync(plan, 0, 60, null, null, "fonte.mov", folder, default));
            Assert.DoesNotContain("highpass", plan.Compile("fonte.mov", spec, "a.wav", false, true, false, false, true).Graph);
        }
        var treated = Plan((.3m, 2.3m, 0, All));
        Assert.Throws<InvalidOperationException>(() => treated.Compile("fonte.mov", spec, "a.wav", false, true, false, false, true));
        // The picture has no sound to wait for.
        Assert.NotEmpty(treated.Compile("fonte.mov", spec with { Mode = "frame", EndFrame = 1 }, "a.png", true, false, false, true, false).Graph);
        // A source without sound has nothing to treat, even with the treatment on the track.
        var mute = Document(Rate, [(.3m, 2.3m, 0, null)], sound: false, new SetTrackMix("audio", new(Voice: All)));
        Assert.Empty(new SequenceRenderPlan(mute, new Dictionary<Guid, EditDocument>()).Voices());
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task InTheExportedMovieTheClicksStayWithTheirFlashes()
    {
        var source = await SourceAsync(48_000, 2);
        var plan = await MeasuredAsync(Plan((.3m, 2.3m, 0, All)), source, 60);
        var (name, _) = await renderer.RenderAsync(plan, null, new("export", 0, 60, [], null, null, null), source, folder, _ => Task.CompletedTask, default);
        var movie = Path.Combine(folder, name);
        var pcm = await DecodeAsync(movie);
        var pixels = Path.Combine(folder, "flash.raw");
        await runner.RunAsync("ffmpeg", ["-v", "error", "-i", movie, "-vf", "crop=200:200,scale=1:1", "-pix_fmt", "gray", "-f", "rawvideo", pixels], default);
        var light = await File.ReadAllBytesAsync(pixels);
        Assert.Equal(60, light.Length);
        foreach (var click in Clicks)
        {
            var expected = (int)Math.Round((click - .3) * Rate);
            Assert.InRange(Peak(pcm, Math.Max(0, expected - 900), Math.Min(pcm.Length, expected + 900)), expected - 48, expected + 48);
            Assert.True(light[expected / 1600] > 180, $"O clarão de {click} s não está no quadro {expected / 1600}.");
        }
        Assert.Equal(Clicks.Length, light.Count(value => value > 180));
    }

    private async Task<string> SourceAsync(int rate, int channels)
    {
        var path = Path.Combine(folder, "fonte.mov");
        sourceRate = rate;
        var clicks = string.Join('+', Clicks.Select(second => FormattableString.Invariant($"exp(-pow((n-{Math.Round(second * rate)})/4\\,2))")));
        var flashes = string.Join('+', Clicks.Select(second => FormattableString.Invariant($"eq(n\\,{Math.Floor(second * 30 + 1e-6)})")));
        const string voice = "0.12*gt(sin(2*PI*1.6*t+0.6)\\,-0.2)*(sin(2*PI*160*t)+0.6*sin(2*PI*640*t)+0.4*sin(2*PI*1900*t)+0.25*sin(2*PI*6100*t))";
        await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", FormattableString.Invariant(
                $"color=c=black:s=36x64:r=30:d={Seconds},drawbox=c=white:t=fill:enable='{flashes}'"),
            "-f", "lavfi", "-i", FormattableString.Invariant($"aevalsrc={voice}:s={rate}:d={Seconds}"),
            "-f", "lavfi", "-i", FormattableString.Invariant($"anoisesrc=c=pink:a=0.06:seed=7:r={rate}:d={Seconds}"),
            "-f", "lavfi", "-i", FormattableString.Invariant($"aevalsrc=0.8*({clicks}):s={rate}:d={Seconds}"),
            "-filter_complex", $"[2:a]highpass=f=100[noise];[1:a][noise][3:a]amix=inputs=3:normalize=0,aformat=channel_layouts={(channels == 1 ? "mono" : "stereo")}[a]",
            "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-threads:v", "1", "-qp", "0", "-c:a", "pcm_s16le", path], default);
        return path;
    }

    private SequenceRenderPlan Plan(params (decimal From, decimal To, long At, VoiceFinish? Voice)[] pieces) => Plan(pieces, []);

    private SequenceRenderPlan Plan((decimal From, decimal To, long At, VoiceFinish? Voice)[] pieces, params AssemblyOperation[] operations) =>
        new(Document(sourceRate, pieces, sound: true, operations), new Dictionary<Guid, EditDocument>());

    private static SequenceDocument Document(int rate, (decimal From, decimal To, long At, VoiceFinish? Voice)[] pieces,
        bool sound, params AssemblyOperation[] operations)
    {
        SequenceSourceStream picture = new(0, "video", new(1, 15_360), 0, (long)(Seconds * 15_360), null);
        var media = new SequenceSource(Guid.NewGuid(), "fonte.mov", new string('0', 64), 0, (long)(Seconds * 1_000_000),
            sound ? [picture, new(1, "audio", new(1, rate), 0, (long)(Seconds * rate), rate)] : [picture]);
        var id = 0;
        var segments = pieces.Select(piece => SequenceAssembler.FromCut(new(new Guid(++id, 0, 0, new byte[8]), null, null, "Voz", piece.From, piece.To, null, []),
            piece.At, sound, false) with { AudioFinish = piece.Voice is null ? null : new(new AudioFinish(Voice: piece.Voice)) }).ToArray();
        var assembly = SequenceAssembler.Apply(new(segments.Max(s => s.EndFrame), SequenceAssembler.DefaultTracks, segments), operations, sound,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
        return SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Voz", media, []), "Voz", assembly);
    }

    private Task<SequenceRenderPlan> MeasuredAsync(SequenceRenderPlan plan, string source, long frames) =>
        renderer.MeasureVoicesAsync(plan, 0, frames, null, null, source, folder, default);

    private async Task<double[]> SoundAsync(SequenceRenderPlan plan, string source, long from, long to)
    {
        var measured = await MeasuredAsync(plan, source, plan.Document.DurationFrames);
        var work = Directory.CreateDirectory(Path.Combine(folder, Guid.NewGuid().ToString("N"))).FullName;
        await renderer.RenderAsync(measured, null, new("audio", from, to, [], null, null, null), source, work, _ => Task.CompletedTask, default);
        return await DecodeAsync(Path.Combine(work, "audio.wav"));
    }

    // The left channel. The three sources are the same on both sides.
    private async Task<double[]> DecodeAsync(string path, string filter = "")
    {
        var output = Path.Combine(folder, "decoded.f32");
        await runner.RunAsync("ffmpeg", ["-v", "error", "-y", "-i", path, "-vn", "-af", filter + "pan=mono|c0=c0", "-f", "f32le", output], default);
        return Floats(await File.ReadAllBytesAsync(output));
    }

    private static double[] Floats(byte[] bytes) =>
        Enumerable.Range(0, bytes.Length / 4).Select(i => (double)BinaryPrimitives.ReadSingleLittleEndian(bytes.AsSpan(i * 4))).ToArray();
    private static int Peak(double[] samples, int from, int to) => Enumerable.Range(from, to - from).MaxBy(i => Math.Abs(samples[i]));
    private static double Rms(double[] samples, int from, int to) => Math.Sqrt(samples[from..to].Average(value => value * value));
    private static double Db(double ratio) => 20 * Math.Log10(ratio + 1e-12);
    private static double Difference(double[] sound, double[] side, decimal gain) =>
        sound.Zip(side, (a, b) => Math.Abs(a * Math.Pow(10, (double)gain / 20) - b)).Max();
    private static string Hash(string path) => Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(path)));

    public void Dispose() => Directory.Delete(folder, recursive: true);
}
