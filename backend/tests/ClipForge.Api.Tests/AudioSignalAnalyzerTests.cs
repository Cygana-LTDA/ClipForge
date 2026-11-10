using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class AudioSignalAnalyzerTests
{
    [Fact]
    public async Task Mono_envelope_is_extracted_once_and_reused_from_cache()
    {
        var root = Path.Combine(Path.GetTempPath(), $"clipforge-audio-{Guid.NewGuid():N}");
        Directory.CreateDirectory(root);
        try
        {
            var paths = new AppPaths(Path.Combine(root, "data"));
            var source = Path.Combine(root, "source.mp4");
            await File.WriteAllBytesAsync(source, [1, 2, 3, 4]);
            var project = new Project
            {
                Id = Guid.NewGuid(),
                SourcePath = source,
                HasAudio = true,
                FileSizeBytes = 4
            };
            var runner = new PcmProcessRunner();
            var analyzer = new FfmpegAudioSignalAnalyzer(runner, paths,
                NullLogger<FfmpegAudioSignalAnalyzer>.Instance);

            var first = await analyzer.AnalyzeAsync(project, default);
            var second = await analyzer.AnalyzeAsync(project, default);

            Assert.NotNull(first);
            Assert.NotNull(second);
            Assert.Equal(1, runner.Calls);
            Assert.Equal(first.SourceFingerprint, second.SourceFingerprint);
            Assert.Equal(first.NormalizedRms, second.NormalizedRms);
            Assert.Equal(FfmpegAudioSignalAnalyzer.CurrentVersion, first.Version);
            var measured = first.Measure(new(0, 0.2));
            Assert.NotNull(measured);
            Assert.InRange(measured.EnergyPercentile, 0, 1);
        }
        finally
        {
            if (Directory.Exists(root)) Directory.Delete(root, true);
        }
    }

    private sealed class PcmProcessRunner : IExternalProcessRunner
    {
        public int Calls { get; private set; }

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            Calls++;
            var output = arguments.Last();
            var samples = Enumerable.Range(0, 2_400)
                .Select(index => index < 800 ? 0.01f : index < 1_600 ? 0.25f : 0.75f)
                .ToArray();
            var bytes = new byte[samples.Length * sizeof(float)];
            Buffer.BlockCopy(samples, 0, bytes, 0, bytes.Length);
            await File.WriteAllBytesAsync(output, bytes, ct);
            return new(0, "", "");
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments,
            Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) =>
            RunAsync(executable, arguments, ct, workingDirectory, timeout);
    }
}
