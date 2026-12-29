using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The voice cleaner inside the sound that comes out. A cleaner that changes nothing shows where every sample goes.</summary>
public sealed partial class SequenceVoiceRenderTests
{
    private string Cache => Path.Combine(folder, "voices");
    // As the render reads it: FFmpeg lowers one channel by 3 dB when it makes two of it.
    private const string InStereo = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,";

    [Theory]
    [InlineData(48_000, 2)]
    [InlineData(44_100, 1)]
    public async Task ACleanerThatChangesNothingGivesBackTheOriginalSampleBySample(int rate, int channels)
    {
        var cleaner = new Unchanged(runner);
        var source = await SourceAsync(rate, channels);
        var before = Hash(source);
        // From the first instant of the file, from the middle, three frames alone and up to the very end.
        (decimal From, decimal To, long At)[] cuts = [(0, .5m, 0), (.7m, 1.9m, 15), (1.3m, 1.4m, 51), (1.4m, 2.4m, 54)];
        var clean = Plan(cuts.Select(cut => (cut.From, cut.To, cut.At, (VoiceFinish?)new VoiceFinish(Clean: 50))).ToArray());
        // Read without a cut: at 44.1 kHz a cut alone changes the samples at its edges.
        var whole = await DecodeAsync(source, InStereo);
        var expected = cuts.SelectMany(cut => whole[(int)(cut.From * Rate)..(int)(cut.To * Rate)]).ToArray();
        var actual = await CleanSoundAsync(cleaner, clean, source, 0, 84);
        Assert.Equal(expected.Length, actual.Length);
        Assert.InRange(expected.Zip(actual, (a, b) => Math.Abs(a - b)).Max(), 0, 1.6 / 32_768);
        // One block for the four cuts. A window, a split and another order take it from the cache.
        Assert.Equal(1, cleaner.Runs);
        var split = Plan([.. cuts.Select(cut => (cut.From, cut.To, cut.At, (VoiceFinish?)new VoiceFinish(Clean: 50)))],
            new SplitSegment(clean.Document.Segments[1].Id, Guid.NewGuid(), 24));
        Assert.Equal(actual[(20 * 1600)..(60 * 1600)], await CleanSoundAsync(cleaner, split, source, 20, 60));
        Assert.Equal(1, cleaner.Runs);
        await CleanSoundAsync(cleaner, Plan((0, .5m, 0, new VoiceFinish(Clean: 51))), source, 0, 3);
        Assert.Equal(2, cleaner.Runs);
        // After the original was released only what was kept is read, and the voice stays in its place.
        var released = Plan((.7m, 1.9m, 0, new VoiceFinish(Clean: 50))) with { Kept = [new(0, .3m), new(.61m, 2.01m)] };
        var kept = await CleanSoundAsync(cleaner, released, source, 0, 36);
        Assert.InRange(kept.Zip(whole[(7 * Rate / 10)..(19 * Rate / 10)], (a, b) => Math.Abs(a - b)).Max(), 0, 1.6 / 32_768);
        Assert.Equal(before, Hash(source));
    }

    [Fact]
    public async Task TheJoinOfTwoBlocksIsNotHeardAndAChangedFileIsMadeAgain()
    {
        var cleaner = new Unchanged(runner);
        var source = Path.Combine(folder, "longa.wav");
        await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "aevalsrc=0.3*sin(2*PI*(200+3*t)*t):s=44100:d=62", "-c:a", "pcm_s16le", source], default);
        SequenceRenderPlan Tone(VoiceFinish voice)
        {
            var media = new SequenceSource(Guid.NewGuid(), "longa.wav", new string('1', 64), 0, 62_000_000, [new(0, "audio", new(1, 44_100), 0, 62 * 44_100, 44_100)]);
            var cut = SequenceAssembler.FromCut(new(new Guid(1, 0, 0, new byte[8]), null, null, "Voz", 59, 61.9m, null, []), 0, true, false);
            var assembly = SequenceAssembler.Apply(new(cut.EndFrame, SequenceAssembler.DefaultTracks, [cut with { Video = null }]),
                [new SetAudioFinish(cut.Input.Id, new(Voice: voice))], true, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
            return new(SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Voz", media, []), "Voz", assembly), new Dictionary<Guid, EditDocument>());
        }
        var expected = (await DecodeAsync(source, InStereo))[(59 * Rate)..(619 * Rate / 10)];
        var clean = Tone(new(Clean: 100));
        var actual = await CleanSoundAsync(cleaner, clean, source, 0, 87);
        Assert.InRange(expected.Zip(actual, (a, b) => Math.Abs(a - b)).Max(), 0, 1.6 / 32_768);
        Assert.Equal(2, cleaner.Runs);

        var files = Directory.GetFiles(Cache);
        Assert.Equal(2, files.Length);
        // One gone and the other cut short, as by a power cut: both are made again, with the same bytes.
        File.Delete(files[0]);
        await using (var file = File.OpenWrite(files[1])) file.SetLength(file.Length / 2);
        Assert.Equal(actual, await CleanSoundAsync(cleaner, clean, source, 0, 87));
        Assert.Equal(4, cleaner.Runs);
        Assert.Equal(files.Order(), Directory.GetFiles(Cache).Order());

        // Giving up in the middle leaves nothing that could be taken for the voice.
        foreach (var file in files) File.Delete(file);
        using var gaveUp = new CancellationTokenSource();
        cleaner.Before = gaveUp.Cancel;
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => CleanSoundAsync(cleaner, clean, source, 0, 87, gaveUp.Token));
        Assert.Empty(Directory.GetFiles(Cache));
    }

    /// <summary>The next one may have to clean: what this one took must not lower what is reserved for it (docs/index.html#reserva-de-memoria).</summary>
    [Fact]
    public async Task AVoiceThatWasAlreadyCleanTellsTheReservationWhenNoPictureIsDrawn()
    {
        var source = await SourceAsync(48_000, 2);
        var cleaner = new Unchanged(runner);
        var plan = Plan((.3m, .9m, 0, new VoiceFinish(Clean: 50)));
        async Task<bool> ReusedAsync(bool alone)
        {
            var meter = JobMemoryTests.Listen();
            await CleanSoundAsync(cleaner, plan, source, 0, 18, alone: alone);
            return meter.Reused;
        }
        Assert.False(await ReusedAsync(alone: true));       // cleaned now
        Assert.True(await ReusedAsync(alone: true));
        Assert.False(await ReusedAsync(alone: false));
        Assert.Equal(1, cleaner.Runs);
    }

    /// <summary>There the sound goes out in parts, each one in a folder of its own, and the cleaned voice is in the one of the job. The AAC is the one of a single run, byte for byte.</summary>
    [Theory]
    [InlineData(null)]              // drawn in stretches (docs/index.html#exportacao-por-trechos)
    [InlineData("horizontal")]      // in pieces (docs/index.html#exportacao-em-pedacos)
    [Trait("Category", "Render")]
    public async Task ACleanedVoiceIsTheSameWhenTheSoundOfTheMovieGoesOutInParts(string? format)
    {
        var cleaner = new Unchanged(runner);
        var source = await SourceAsync(48_000, 2);
        var plan = Plan((.7m, 1.1m, 0, new VoiceFinish(Clean: 50)), (1.3m, 1.7m, 12, new VoiceFinish(Clean: 50, Compress: 60)));
        if (format is not null) plan = plan with { Document = SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Voz", plan.Document.Source, [], format), "Voz", plan.Document.Assembly! with { Format = format }) };
        var spec = new SequenceReviewSpec("export", 0, 24, [], null, null, null);
        var program = Path.Combine(folder, "limpador.exe");
        await File.WriteAllTextAsync(program, "limpador de teste");
        VoiceCleaner Cleaner() => new(cleaner, program, Hash(program));
        var whole = await SoundOfAsync(new(cleaner, cleaner: Cleaner()) { DrawnMiB = double.MaxValue }, "inteiro");
        var parts = await SoundOfAsync(format is null ? new(cleaner, cleaner: Cleaner()) { DrawnMiB = 1, SoundCuts = 1 } : new(cleaner, cleaner: Cleaner()) { PieceFrames = 12, SoundCuts = 1 }, "partes");
        Assert.Equal(whole, parts);
        // Another job, in another folder, finds the pieces of the one that stopped.
        if (format is null) return;
        var drawn = Written();
        Assert.Equal(whole, await SoundOfAsync(new(cleaner, cleaner: Cleaner()) { PieceFrames = 12, SoundCuts = 1 }, "de novo"));
        Assert.Equal(drawn, Written());

        DateTime[] Written() => [.. Directory.GetFiles(Path.Combine(folder, "pedacos")).Where(path => path.EndsWith(".mov")).Order().Select(File.GetLastWriteTimeUtc)];

        async Task<string> SoundOfAsync(SequenceReviewRenderer with, string name)
        {
            var work = Directory.CreateDirectory(Path.Combine(folder, name)).FullName;
            var ready = await with.CleanVoicesAsync(plan, 0, 24, null, null, source, Cache, work, _ => Task.CompletedTask, default);
            ready = await with.MeasureVoicesAsync(ready, 0, 24, null, null, source, work, default);
            var (movie, _) = with.InPieces(plan.Document, spec) ? await with.ExportPiecesAsync(ready, spec, source, work, new(Path.Combine(folder, "pedacos")), _ => Task.CompletedTask, default)
                : await with.RenderAsync(ready, null, spec, source, work, _ => Task.CompletedTask, default);
            return (await runner.RunAsync("ffmpeg", ["-v", "error", "-i", Path.Combine(work, movie), "-map", "0:a", "-c", "copy", "-f", "md5", "-"], default)).StandardOutput;
        }
    }

    [Fact]
    public async Task WithoutTheProgramOnlyTheSoundThatAsksForItIsRefused()
    {
        var source = await SourceAsync(48_000, 2);
        var missing = new SequenceReviewRenderer(runner, cleaner: new(runner, Path.Combine(folder, "nao-existe.exe")));
        Assert.Contains("não está nesta máquina", (await Assert.ThrowsAsync<SequenceMediaException>(() =>
            CleanedAsync(missing, Plan((.3m, 2.3m, 0, new VoiceFinish(Clean: 50))), source))).Message);
        var others = Plan((.3m, 2.3m, 0, All));
        Assert.Same(others, await CleanedAsync(missing, others, source));
        // Nor does a render start by mistake with the voice as it was recorded.
        var spec = new SequenceReviewSpec("audio", 0, 60, [], null, null, null);
        Assert.Contains("limpador", Assert.Throws<InvalidOperationException>(() => (Plan((.3m, 2.3m, 0, new VoiceFinish(Clean: 50))) with
            { VoiceLevels = new Dictionary<VoiceKey, VoiceLevel> { [new("audio", new(Clean: 50))] = VoiceLevel.None } })
            .Compile(source, spec, "a.wav", false, true, false, false, true)).Message);
    }

    [CleanerFact]
    public async Task TheRealProgramKeepsTheClicksInPlaceAndTakesTheNoiseOut()
    {
        var source = await SourceAsync(44_100, 1);
        var real = new Unchanged(runner) { Real = true };
        var strong = new VoiceFinish(Clean: 100);
        var plan = Plan((.3m, 2.3m, 0, null), (.3m, 2.3m, 60, new VoiceFinish(Clean: 50)), (.3m, 2.3m, 120, strong), (0, .5m, 180, strong), (2.3m, 2.4m, 195, strong));
        var pcm = await CleanSoundAsync(real, plan, source, 0, 198);
        Assert.Equal(198 * 1600, pcm.Length);
        double Noise(int part) => Db(Rms(pcm, part * 2 * Rate + 60_500, part * 2 * Rate + 69_000) / Rms(pcm, 60_500, 69_000));
        // What the synthetic sound shows is the limit doing its work and more coming out without it. Whether it sounds good is for the ear.
        Assert.InRange(Noise(1), -13.5, -8);
        Assert.True(Noise(2) < Noise(1) - 3, $"Sem limite tirou {Noise(2):0.0} dB; com 12 dB, {Noise(1):0.0} dB.");
        // The middle version keeps a quarter of the original in step with the voice: out of step, the click would be two.
        var part = pcm[(2 * Rate)..(4 * Rate)];
        foreach (var click in Clicks)
        {
            var expected = (int)Math.Round((click - .3) * Rate);
            Assert.InRange(Peak(part, Math.Max(0, expected - 900), Math.Min(part.Length, expected + 900)), expected - 1, expected + 1);
        }
    }

    private async Task<double[]> CleanSoundAsync(Unchanged cleaner, SequenceRenderPlan plan, string source, long from, long to, CancellationToken ct = default, bool alone = false)
    {
        var program = cleaner.Real ? VoiceCleaner.DefaultProgram : Path.Combine(folder, "limpador.exe");
        if (!cleaner.Real) await File.WriteAllTextAsync(program, "limpador de teste", ct);
        var sum = cleaner.Real ? null : Hash(program);
        var clean = new SequenceReviewRenderer(cleaner, cleaner: new(cleaner, program, sum));
        var work = Directory.CreateDirectory(Path.Combine(folder, Guid.NewGuid().ToString("N"))).FullName;
        plan = await clean.CleanVoicesAsync(plan, 0, plan.Document.DurationFrames, null, null, source, Cache, work, _ => Task.CompletedTask, ct, alone);
        plan = await clean.MeasureVoicesAsync(plan, 0, plan.Document.DurationFrames, null, null, source, work, ct);
        await clean.RenderAsync(plan, null, new("audio", from, to, [], null, null, null), source, work, _ => Task.CompletedTask, ct);
        return await DecodeAsync(Path.Combine(work, "audio.wav"));
    }

    private Task<SequenceRenderPlan> CleanedAsync(SequenceReviewRenderer with, SequenceRenderPlan plan, string source) =>
        with.CleanVoicesAsync(plan, 0, 60, null, null, source, Cache, Path.Combine(folder, "job"), _ => Task.CompletedTask, default);

    /// <summary>FFmpeg for real, and in the place of the cleaner a copy that also loses the last 1,440 samples.</summary>
    private sealed class Unchanged(IExternalProcessRunner real) : IExternalProcessRunner
    {
        public int Runs { get; private set; }
        public bool Real { get; init; }
        public Action? Before { get; set; }

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null,
            TimeSpan? timeout = null)
        {
            if (executable is "ffmpeg" or "ffprobe") return await real.RunAsync(executable, arguments, ct, workingDirectory, timeout);
            Runs++;
            Before?.Invoke();
            ct.ThrowIfCancellationRequested();
            if (Real) return await real.RunAsync(executable, arguments, ct, workingDirectory, timeout);
            var list = arguments.ToArray();
            var pcm = VoicePcm.Read(await File.ReadAllBytesAsync(Path.Combine(workingDirectory!, list[^1]), ct))!;
            await File.WriteAllBytesAsync(Path.Combine(workingDirectory!, list[^2], list[^1]),
                pcm.Slice(0, pcm.Frames - VoiceCleaner.LostAtTheEnd).ToWave(), ct);
            return new(0, "", "");
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            RunAsync(executable, arguments, ct, workingDirectory, timeout);

        public Task<ProcessResult> RunPipedAsync(string executable, IEnumerable<string> arguments, Func<Stream, CancellationToken, Task>? write, Func<Stream, CancellationToken, Task>? read,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) => real.RunPipedAsync(executable, arguments, write, read, ct, workingDirectory, timeout);
    }

    private sealed class CleanerFactAttribute : FactAttribute
    {
        public CleanerFactAttribute()
        {
            if (!new VoiceCleaner(null!).Installed)
                Skip = "O limpador de voz (DeepFilterNet3 0.5.6) não está nesta máquina: docs/index.html#tratamento-voz-limpador. Nada é baixado.";
        }
    }
}
