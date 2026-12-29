using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;

namespace ClipForge.Api.Tests;

/// <summary>What is asked of the voice cleaner and what is accepted from it, without the program.</summary>
public sealed class SequenceVoiceCleanerTests : IDisposable
{
    private readonly string folder = Directory.CreateTempSubdirectory("clipforge-cleaner-").FullName;
    private readonly Runner runner = new();

    [Fact]
    public async Task AProgramThatIsMissingOrIsNotTheTestedOneNeverRuns()
    {
        var program = Path.Combine(folder, "limpador.exe");
        var cleaner = new VoiceCleaner(runner, program, new string('0', 64));
        Assert.False(cleaner.Installed);
        Assert.Contains("não está nesta máquina", (await Assert.ThrowsAsync<SequenceMediaException>(() => cleaner.HoldAsync(default))).Message);
        await File.WriteAllTextAsync(program, "programa");
        Assert.True(cleaner.Installed);
        var error = await Assert.ThrowsAsync<SequenceMediaException>(() => cleaner.HoldAsync(default));
        Assert.Contains("não é o que foi testado", error.Message);
        Assert.Contains("Redução simples", error.Message);

        var hash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(await File.ReadAllBytesAsync(program)));
        await using (await new VoiceCleaner(runner, program, hash).HoldAsync(default))
            // Between the check and the last use, nobody changes what was checked.
            Assert.ThrowsAny<IOException>(() => File.WriteAllText(program, "outro"));
        File.WriteAllText(program, "outro");
        Assert.Empty(runner.Calls);
        // The place and the sum are those of the code, with nothing to configure.
        Assert.EndsWith(@"\.cache\clipforge\voice-cleaner\deep-filter-0.5.6-x86_64-pc-windows-msvc.exe", VoiceCleaner.DefaultProgram);
        Assert.Equal("75e11fa16445f560cb6b021521ddb89e89270d13b83089705d98776f58fd7915", VoiceCleaner.Sha256);
    }

    [Fact]
    public async Task TheSoundGoesWithSilenceForTheProgramToLoseAndComesBackWhole()
    {
        var sound = Sound(2, 5);
        runner.Answer = wave => VoicePcm.Read(wave) is { } pcm ? pcm.Slice(0, pcm.Frames - VoiceCleaner.LostAtTheEnd).ToWave() : [];
        var clean = await new VoiceCleaner(runner, "limpador.exe").RunAsync(sound, 12, folder, default);
        Assert.Equal(sound.Samples, clean.Samples);
        var (program, arguments) = Assert.Single(runner.Calls);
        Assert.Equal("limpador.exe", program);
        Assert.Equal(["-D", "-a", "12", "-o", "limpo", "limpar.wav"], arguments);
        Assert.Empty(Directory.GetFiles(folder, "*", SearchOption.AllDirectories));
    }

    [Fact]
    public async Task WhatIsNotTheSameSoundIsRefusedAndNothingIsLeftBehind()
    {
        var sound = Sound(2, 6_000);
        Func<byte[], byte[]>[] answers =
        [
            _ => [], _ => "RIFF"u8.ToArray(), wave => wave[..100], wave => new byte[wave.Length + 5_000],
            _ => Sound(1, 12_000).ToWave(), _ => sound.Slice(0, 5_999).ToWave(),
            wave => { wave[24] ^= 1; return wave; }, wave => { wave[20] = 3; return wave; }
        ];
        foreach (var answer in answers)
        {
            runner.Answer = answer;
            Assert.Contains("som inválido", (await Assert.ThrowsAsync<SequenceMediaException>(Run)).Message);
            Assert.Empty(Directory.GetFiles(folder, "*", SearchOption.AllDirectories));
        }
        runner.Answer = _ => throw new ProcessFailedException("limpador", new(101, "", "panicked"));
        Assert.Contains("falhou (código 101)", (await Assert.ThrowsAsync<SequenceMediaException>(Run)).Message);
        // The time limit is a failure of the job; the user giving up is not.
        runner.Answer = _ => throw new OperationCanceledException();
        Assert.Contains("tempo-limite", (await Assert.ThrowsAsync<SequenceMediaException>(Run)).Message);
        using var gaveUp = new CancellationTokenSource();
        runner.Answer = _ => { gaveUp.Cancel(); throw new OperationCanceledException(gaveUp.Token); };
        await Assert.ThrowsAsync<OperationCanceledException>(() => new VoiceCleaner(runner, "limpador.exe").RunAsync(sound, 12, folder, gaveUp.Token));
        Assert.Empty(Directory.GetFiles(folder, "*", SearchOption.AllDirectories));

        Task Run() => new VoiceCleaner(runner, "limpador.exe").RunAsync(sound, 12, folder, default);
    }

    [Fact]
    public void TwoEqualChannelsAreCleanedAsOne()
    {
        var mono = Sound(1, 100);
        Assert.Equal(mono.Samples, new VoicePcm(2, mono.Samples.SelectMany(value => new[] { value, value }).ToArray()).Narrow().Samples);
        Assert.Equal(2, Sound(2, 100).Narrow().Channels);
        Assert.Equal([2, 1, 1, 2, 3], SequenceReviewRenderer.Mirrored(new(1, [1, 2, 3]), 2).Samples);
        Assert.Equal([3, 4, 1, 2, 1, 2, 3, 4], SequenceReviewRenderer.Mirrored(new(2, [1, 2, 3, 4]), 2).Samples);
    }

    [Fact]
    public void TheBlocksStayInTheSamePlaceOfTheOriginalWhateverTheCut()
    {
        var source = new CleanSource(1, 44_100, 0, long.MaxValue);
        const long minute = CleanSource.BlockLength;
        Assert.Equal([0L], source.Blocks(0, minute));
        Assert.Equal([0L, 1], source.Blocks(minute - 1, minute + 1));
        // In the first instant of a block the one before it is still fading out.
        Assert.Equal([1L, 2, 3], source.Blocks(2 * minute + CleanSource.Fade - 1, 3 * minute + 1));
        Assert.Equal([2L], source.Blocks(2 * minute + CleanSource.Fade, 3 * minute));
        Assert.Equal((0L, 61L * 44_100), SequenceReviewRenderer.ReadRange(source, 0));
        Assert.Equal((105L * 44_100, 181L * 44_100), SequenceReviewRenderer.ReadRange(source, 2));
        // A sound that starts a little before zero, or at the very end of a block, does not make a block of milliseconds.
        Assert.Equal((0L, -1_200L), (new CleanSource(1, 48_000, -1_200, long.MaxValue).BlockAt(-1_200), new CleanSource(1, 48_000, -1_200, long.MaxValue).BlockStart(0)));
        var kept = new CleanSource(1, 48_000, minute - 600, 2 * minute);
        Assert.Equal((1L, minute - 600), (kept.FirstBlock, kept.BlockStart(1)));
        Assert.Equal((minute - 600, 2 * minute), SequenceReviewRenderer.ReadRange(kept, 1));

        // Each thing that changes the samples changes the key.
        string[] keys =
        [
            SequenceReviewRenderer.CleanKey("a", source, 12, 1), SequenceReviewRenderer.CleanKey("b", source, 12, 1),
            SequenceReviewRenderer.CleanKey("a", source with { Stream = 2 }, 12, 1), SequenceReviewRenderer.CleanKey("a", source, 100, 1),
            SequenceReviewRenderer.CleanKey("a", source, 12, 2), SequenceReviewRenderer.CleanKey("a", source with { From = 50 * 44_100 }, 12, 1)
        ];
        Assert.Equal(keys.Length, keys.Distinct().Count());
        // What is kept far from the block does not.
        Assert.Equal(keys[0], SequenceReviewRenderer.CleanKey("a", source with { From = 10 * 44_100 }, 12, 1));
    }

    [Fact]
    public void OneBlockFadesIntoTheNextAndOutsideOfTheSoundThereIsSilence()
    {
        var source = new CleanSource(0, 48_000, 0, long.MaxValue);
        var one = new VoicePcm(1, [.. Enumerable.Repeat((short)1_000, (int)CleanSource.BlockLength + CleanSource.Fade)]);
        var two = new VoicePcm(2, [.. Enumerable.Repeat((short)3_000, 2 * CleanSource.Fade + 20)]);
        var output = new short[2 * (CleanSource.Fade + 20)];
        SequenceReviewRenderer.Join(source, 1, two, one, CleanSource.BlockLength, output);
        Assert.Equal((1_000, 3_000), (output[0], output[^21]));
        Assert.Equal(2_000d, output[CleanSource.Fade], 1d);
        Assert.Equal(output.Order(), [.. output[^20..], .. output[..^20]]);
        Assert.All(output[^20..], sample => Assert.Equal(0, sample));
        SequenceReviewRenderer.Join(source, 0, one, null, -10, output);
        Assert.Equal((0, 1_000), (output[19], output[20]));
    }

    private static VoicePcm Sound(int channels, int frames) =>
        new(channels, Enumerable.Range(0, channels * frames).Select(i => (short)(i * 7 + 1)).ToArray());

    public void Dispose() => Directory.Delete(folder, recursive: true);

    /// <summary>Answers for the program: reads what it was given and writes what <see cref="Answer"/> says.</summary>
    private sealed class Runner : IExternalProcessRunner
    {
        public List<(string Program, string[] Arguments)> Calls { get; } = [];
        public Func<byte[], byte[]> Answer { get; set; } = wave => wave;

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null,
            TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            Calls.Add((executable, list));
            var answer = Answer(File.ReadAllBytes(Path.Combine(workingDirectory!, list[^1])));
            File.WriteAllBytes(Path.Combine(workingDirectory!, list[^2], list[^1]), answer);
            return Task.FromResult(new ProcessResult(0, "", ""));
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            RunAsync(executable, arguments, ct, workingDirectory, timeout);
    }
}
