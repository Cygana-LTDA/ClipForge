using System.Diagnostics;
using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Timeline;
using ClipForge.Core.Timeline;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// Measures whether the narrative preview and the final render still agree in a long timeline: picture, level, sync and
/// memory. Everything comes from <c>lavfi</c> sources. Opt-in, because it renders the whole duration twice:
/// <c>CLIPFORGE_NARRATIVE_PARITY_MINUTES</c> is the length in minutes and <c>CLIPFORGE_NARRATIVE_PARITY_OUT</c> the
/// folder of <c>parity-report.json</c> (docs/index.html#paridade-narrativa).
/// </summary>
[Collection(NarrativeParityCollection.Name)]
public sealed partial class NarrativeParityTests(ITestOutputHelper output)
{
    /// <summary>Declared tolerance. The report repeats it next to what was measured.</summary>
    private sealed record Tolerance(double MinSsim, double MinPsnrDb, double MaxRmsDeltaDb, double MaxLufsDelta,
        double MaxAudioOnsetMilliseconds, int MaxCutOffsetFrames);

    private static readonly Tolerance Limits = new(0.95, 30, 0.1, 0.1, 1000d / TimelineDocument.FramesPerSecond, 0);
    private static readonly JsonSerializerOptions ReportJson = new(JsonSerializerDefaults.Web) { WriteIndented = true };
    private const int Variants = 8;
    private const int UniformSamples = 40;
    private const int BoundarySamples = 12;
    private const int WindowSeconds = 10;
    private const double Silence = -120;

    [NarrativeParityFact]
    public async Task Preview_and_final_agree_along_the_whole_timeline()
    {
        var minutes = NarrativeParityFactAttribute.Minutes!.Value;
        var folder = Environment.GetEnvironmentVariable("CLIPFORGE_NARRATIVE_PARITY_OUT") is { Length: > 0 } configured
            ? Directory.CreateDirectory(Path.GetFullPath(configured)).FullName : null;
        using var lab = new Lab(folder);
        var request = await lab.PrepareAsync(minutes);
        var preview = await lab.RenderAsync(request with { Mode = "preview" });
        var final = await lab.RenderAsync(request);

        var frames = await lab.CompareFramesAsync(preview.Path, final.Path, request);
        var previewAudio = await lab.LevelsAsync(preview.Path);
        var finalAudio = await lab.LevelsAsync(final.Path);
        var windows = previewAudio.Windows.Zip(finalAudio.Windows, (left, right) =>
            new Window(left.Second, left.RmsDb, right.RmsDb, left.Lufs, right.Lufs)).ToArray();
        var sync = new List<Sync>();
        foreach (var boundary in Boundaries(request))
            foreach (var (mode, path) in new[] { ("preview", preview.Path), ("final", final.Path) })
                sync.Add(await lab.SyncAsync(mode, path, boundary));

        var worst = new
        {
            ssim = frames.Min(frame => frame.Ssim), psnrDb = frames.Min(frame => frame.PsnrDb),
            rmsDeltaDb = windows.Max(window => Math.Abs(window.PreviewRmsDb - window.FinalRmsDb)),
            lufsDelta = windows.Max(window => Math.Abs(window.PreviewLufs - window.FinalLufs)),
            audioOnsetMilliseconds = sync.Max(point => Math.Abs(point.AudioOnsetMilliseconds)),
            cutOffsetFrames = sync.Max(point => Math.Abs(point.CutOffsetFrames)),
        };
        var passed = previewAudio.Windows.Count == finalAudio.Windows.Count
            && worst.ssim >= Limits.MinSsim && worst.psnrDb >= Limits.MinPsnrDb
            && worst.rmsDeltaDb <= Limits.MaxRmsDeltaDb && worst.lufsDelta <= Limits.MaxLufsDelta
            && worst.audioOnsetMilliseconds <= Limits.MaxAudioOnsetMilliseconds && worst.cutOffsetFrames <= Limits.MaxCutOffsetFrames;
        var report = JsonSerializer.Serialize(new
        {
            report = "narrative-parity", version = 1, passed, minutes, scenes = request.Scenes.Count,
            distinctScenes = Math.Min(Variants, request.Scenes.Count), frames = request.Scenes.Sum(scene => scene.FrameCount),
            ffmpeg = await lab.EngineAsync(), tolerance = Limits, worst,
            sameAudioStream = previewAudio.StreamHash == finalAudio.StreamHash,
            integratedLufs = new { preview = previewAudio.IntegratedLufs, final = finalAudio.IntegratedLufs },
            render = new
            {
                preview = new { preview.Seconds, preview.MiB, preview.PeakMemoryMiB },
                final = new { final.Seconds, final.MiB, final.PeakMemoryMiB },
            },
            sync, samples = frames, windows,
        }, ReportJson);
        if (folder is not null) await File.WriteAllTextAsync(Path.Combine(folder, "parity-report.json"), report);
        output.WriteLine(report);
        Assert.True(passed, $"Fora da tolerância declarada: {JsonSerializer.Serialize(worst, ReportJson)}");
    }

    /// <summary>First frames of scenes that start with a plain cut after another plain cut, spread along the timeline.</summary>
    private static int[] Boundaries(NarrativeRenderRequest request)
    {
        var cuts = new List<int>();
        var start = 0;
        for (var index = 0; index < request.Scenes.Count; index++)
        {
            if (index > 0 && request.Scenes[index].Settings.Transition == "cut" && request.Scenes[index - 1].Settings.Transition == "cut")
                cuts.Add(start);
            start += request.Scenes[index].FrameCount;
        }
        return Spread(cuts, BoundarySamples);
    }

    /// <summary>At most <paramref name="count"/> items, evenly spaced, the first and the last always included.</summary>
    private static int[] Spread(List<int> items, int count) => items.Count <= count ? [.. items]
        : [.. Enumerable.Range(0, count).Select(index => items[(int)((long)index * (items.Count - 1) / (count - 1))])];

    private sealed record Rendered(string Path, double Seconds, double MiB, double PeakMemoryMiB);
    private sealed record FrameSample(int Frame, double Ssim, double PsnrDb);
    private sealed record Level(int Second, double RmsDb, double Lufs);
    private sealed record Levels(List<Level> Windows, double IntegratedLufs, string StreamHash);
    private sealed record Window(int Second, double PreviewRmsDb, double FinalRmsDb, double PreviewLufs, double FinalLufs);
    private sealed record Sync(string Mode, int Frame, int CutOffsetFrames, double AudioOnsetMilliseconds);

    private sealed partial class Lab : IDisposable
    {
        private readonly DirectoryInfo sandbox;
        private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);
        private readonly AppPaths paths;

        public Lab(string? folder)
        {
            // The videos of a long run take gigabytes: they stay in the chosen disk and leave with the test.
            sandbox = Directory.CreateDirectory(Path.Combine(folder ?? Path.GetTempPath(), $"clipforge-parity-{Guid.NewGuid():N}"));
            paths = new AppPaths(Path.Combine(sandbox.FullName, "data"));
        }

        public async Task<string> EngineAsync() =>
            (await runner.RunAsync("ffmpeg", ["-version"], default)).StandardOutput.Split('\n')[0].Trim();

        /// <summary>
        /// Cycles eight distinct scenes: the scene cache compiles each one once, so the long run spends its time in what
        /// changes with duration (assembly, loudness and mixing), not in the scenes. Levels vary by 20 dB between voices,
        /// which is what makes a dynamic normalization diverge if the two outputs do not share it.
        /// </summary>
        public async Task<NarrativeRenderRequest> PrepareAsync(int minutes)
        {
            // A timeline holds at most 200 scenes, so they get longer with the total.
            var speech = Math.Max(12, minutes * 60 / 190d);
            var variants = new TimelineRenderScene[Variants];
            for (var index = 0; index < Variants; index++)
                variants[index] = await VariantAsync(index, speech * (0.8 + 0.05 * index));
            var music = Path.Combine(paths.Root, "music.wav");
            await FFmpegAsync("-f", "lavfi", "-i", "sine=frequency=90:sample_rate=48000:duration=47", "-af", "tremolo=f=0.3:d=0.4,volume=2",
                "-c:a", "pcm_s16le", music);

            var scenes = new List<TimelineRenderScene>();
            for (long total = 0; total < minutes * 60L * TimelineDocument.FramesPerSecond; total += scenes[^1].FrameCount)
                scenes.Add(variants[scenes.Count % Variants]);
            return new NarrativeRenderRequest(Guid.NewGuid(), new string('a', 64), "final", scenes,
                new TimelineRenderMusic(await InputAsync(music), .2m));
        }

        private async Task<TimelineRenderScene> VariantAsync(int index, double seconds)
        {
            var video = index % 2 == 1;
            var visual = Path.Combine(paths.Root, video ? $"visual-{index}.mp4" : $"visual-{index}.png");
            var source = $"testsrc2=s=1280x720:r=30:d=8,hue=h={index * 45}:s={Number(1 - 0.08 * index)}";
            await FFmpegAsync(["-f", "lavfi", "-i", source, .. video
                ? new[] { "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast" } : ["-frames:v", "1"], "-threads", "2", visual]);

            // Not a multiple of a video frame on purpose: the pause absorbs the rounding of each scene.
            var samples = (long)(seconds * TimelineDocument.NarrationSampleRate) + 7 * index + 1;
            var pause = 500 + 90 * index;
            var pitch = 140 + 25 * index;
            var level = Math.Pow(10, (-6 - 20d * ((index * 3) % Variants) / (Variants - 1)) / 20);
            var narration = Path.Combine(paths.Root, $"voice-{index}.wav");
            var expression = $"{Number(level)}*(0.55+0.45*sin(2*PI*3.1*t))*(sin(2*PI*{pitch}*t)+0.5*sin(4*PI*{pitch}*t)+0.25*sin(10*PI*{pitch}*t))/1.75";
            await FFmpegAsync("-f", "lavfi", "-i", $"aevalsrc=exprs='{expression}':s={TimelineDocument.NarrationSampleRate}:d={Number(seconds + 1)}",
                "-af", $"atrim=end_sample={samples}", "-c:a", "pcm_s16le", narration);

            TimelineKeyframe[] keys = index == 5 ? [new(0, .5m, .5m, 1.1m), new(150, .55m, .45m, 1.35m)] : [];
            var settings = new TimelineScene(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(),
                index switch { 0 => "zoom-in", 2 => "pan-left", 4 => "zoom-out", 6 => "pan-right", _ => "none" }, 0,
                index == 3 ? new TimelineCrop(.05m, .05m, .9m, .9m) : null, keys, index is 3 or 7 ? "dip" : "cut", index is 3 or 7 ? 6 : 0);
            return new TimelineRenderScene(settings, await InputAsync(visual), video ? "video" : "image", await InputAsync(narration),
                TimelineValidation.SceneFrames(samples, pause), samples, pause, $"Synthetic paragraph {index + 1} of the parity fixture.");
        }

        public async Task<Rendered> RenderAsync(NarrativeRenderRequest request)
        {
            var clock = Stopwatch.StartNew();
            var measured = new MeasuredRunner(runner);
            var result = await new NarrativeRenderer(paths, measured, new ConfigurationBuilder().Build())
                .RenderAsync(request, (_, _) => Task.CompletedTask, default);
            return new Rendered(result.AbsolutePath, Math.Round(clock.Elapsed.TotalSeconds, 1),
                Math.Round(new FileInfo(result.AbsolutePath).Length / 1048576d, 1), measured.TakePeakMiB());
        }

        public async Task<List<FrameSample>> CompareFramesAsync(string preview, string final, NarrativeRenderRequest request)
        {
            var total = request.Scenes.Sum(scene => scene.FrameCount);
            // Both sides of a cut: a drift of one frame shows there even when the pictures are still.
            var frames = Enumerable.Range(0, UniformSamples).Select(index => (int)((long)index * (total - 1) / (UniformSamples - 1)))
                .Concat(Boundaries(request).SelectMany(frame => new[] { frame - 1, frame })).Distinct().Order();
            var samples = new List<FrameSample>();
            const string one = "trim=end_frame=1,setpts=PTS-STARTPTS";
            foreach (var frame in frames)
            {
                await FFmpegAsync([.. Seek(frame), "-i", preview, .. Seek(frame), "-i", final, "-filter_complex",
                    $"[0:v]{one},split[p1][p2];[1:v]{one},scale=960:540:flags=bicubic,split[f1][f2];"
                    + "[p1][f1]ssim=stats_file=ssim.log[a];[p2][f2]psnr=stats_file=psnr.log[b]",
                    "-map", "[a]", "-f", "null", "-", "-map", "[b]", "-f", "null", "-"]);
                samples.Add(new FrameSample(frame, await MetricAsync("ssim.log", SsimPattern()), await MetricAsync("psnr.log", PsnrPattern())));
            }
            return samples;
        }

        private async Task<double> MetricAsync(string name, Regex pattern)
        {
            var path = Path.Combine(sandbox.FullName, name);
            var match = pattern.Match(await File.ReadAllTextAsync(path));
            File.Delete(path);
            Assert.True(match.Success, $"O FFmpeg não mediu {name}.");
            // Identical frames have an infinite PSNR, which JSON cannot carry.
            return match.Groups[1].Value == "inf" ? 100 : double.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture);
        }

        public async Task<Levels> LevelsAsync(string path)
        {
            await FFmpegAsync("-i", path, "-map", "0:a:0", "-af", $"asetnsamples=n={48000 * WindowSeconds}:p=0,"
                + "astats=metadata=1:reset=1:measure_perchannel=none:measure_overall=RMS_level,ametadata=mode=print:file=rms.log", "-f", "null", "-");
            await FFmpegAsync("-i", path, "-map", "0:a:0", "-af", "ebur128=metadata=1:framelog=quiet,ametadata=mode=print:file=lufs.log", "-f", "null", "-");
            var rms = await MetadataAsync("rms.log", "lavfi.astats.Overall.RMS_level");
            var shortTerm = await MetadataAsync("lufs.log", "lavfi.r128.S", keep: true);
            var integrated = await MetadataAsync("lufs.log", "lavfi.r128.I");
            // ebur128 gives one value each 100 ms; the last one of a window covers its final 3 seconds.
            var windows = rms.Select((level, index) => new Level(index * WindowSeconds, level,
                shortTerm[Math.Min((index + 1) * WindowSeconds * 10, shortTerm.Count) - 1])).ToList();
            var hash = await FFmpegAsync("-i", path, "-map", "0:a:0", "-c", "copy", "-f", "streamhash", "-hash", "sha256", "-");
            return new Levels(windows, integrated[^1], hash.StandardOutput.Trim());
        }

        private async Task<List<double>> MetadataAsync(string name, string key, bool keep = false)
        {
            var path = Path.Combine(sandbox.FullName, name);
            var values = new List<double>();
            await foreach (var line in File.ReadLinesAsync(path))
                if (line.StartsWith(key + "=", StringComparison.Ordinal))
                    values.Add(double.TryParse(line.AsSpan(key.Length + 1), CultureInfo.InvariantCulture, out var value) && double.IsFinite(value)
                        ? Math.Max(Silence, value) : Silence);
            if (!keep) File.Delete(path);
            Assert.NotEmpty(values);
            return values;
        }

        /// <summary>Where the picture changes and the voice starts, against the frame the plan gives to the scene.</summary>
        public async Task<Sync> SyncAsync(string mode, string path, int frame)
        {
            const int around = 4;
            const int pixels = 64 * 36;
            await FFmpegAsync([.. Seek(frame - around), "-i", path, "-an", "-vf", "scale=64:36,format=gray", "-frames:v", (2 * around).ToString(CultureInfo.InvariantCulture),
                "-fps_mode", "passthrough", "-f", "rawvideo", "cut.raw"]);
            var picture = await TakeAsync("cut.raw");
            Assert.Equal(2 * around * pixels, picture.Length);
            var changes = Enumerable.Range(1, 2 * around - 1).Select(index => Enumerable.Range(0, pixels)
                .Sum(pixel => Math.Abs(picture[index * pixels + pixel] - picture[(index - 1) * pixels + pixel]))).ToArray();
            var cut = Array.IndexOf(changes, changes.Max()) + 1 - around;

            const double lead = 0.3;
            var start = (double)frame / TimelineDocument.FramesPerSecond - lead;
            await FFmpegAsync("-ss", Number(start), "-t", "0.5", "-i", path, "-vn", "-af", "aformat=channel_layouts=mono,highpass=f=300,highpass=f=300",
                "-ar", "48000", "-f", "s16le", "onset.raw");
            var bytes = await TakeAsync("onset.raw");
            var pcm = new short[bytes.Length / 2];
            Buffer.BlockCopy(bytes, 0, pcm, 0, pcm.Length * 2);
            var levels = pcm.Chunk(48).Select(chunk => Math.Sqrt(chunk.Average(sample => (double)sample * sample))).ToArray();
            var voice = levels.Skip((int)(lead * 1000) + 50).Take(100).Average();
            // The music bed is under the filter, so before the voice there is only the end of the previous pause.
            var onset = Array.FindIndex(levels, level => level > voice * 0.3);
            return new Sync(mode, frame, cut, onset - lead * 1000);
        }

        private async Task<byte[]> TakeAsync(string name)
        {
            var path = Path.Combine(sandbox.FullName, name);
            var data = await File.ReadAllBytesAsync(path);
            File.Delete(path);
            return data;
        }

        // Half a frame earlier: an accurate seek then lands on the wanted frame whatever the rounding of its timestamp.
        private static string[] Seek(int frame) => ["-ss", Number(Math.Max(0, (frame - 0.5) / TimelineDocument.FramesPerSecond))];

        private static string Number(double value) => value.ToString("0.######", CultureInfo.InvariantCulture);

        private static async Task<TimelineRenderInput> InputAsync(string path)
        {
            await using var stream = File.OpenRead(path);
            return new TimelineRenderInput(path, Convert.ToHexStringLower(await SHA256.HashDataAsync(stream)));
        }

        private Task<ProcessResult> FFmpegAsync(params string[] args) => runner.RunAsync("ffmpeg",
            ["-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-filter_threads", "2", .. args], default, sandbox.FullName, TimeSpan.FromHours(1));

        public void Dispose() => sandbox.Delete(recursive: true);

        [GeneratedRegex(@"All:([0-9.]+)")]
        private static partial Regex SsimPattern();

        [GeneratedRegex(@"psnr_avg:([0-9.]+|inf)")]
        private static partial Regex PsnrPattern();
    }

    /// <summary>
    /// Runs the same commands and keeps the largest memory FFmpeg reports about itself (<c>-benchmark</c>), so other FFmpeg
    /// processes of the machine never enter the number. Only the log changes, not the output.
    /// </summary>
    private sealed partial class MeasuredRunner(IExternalProcessRunner inner) : IExternalProcessRunner
    {
        private double peak;

        public double TakePeakMiB() => Math.Round(Interlocked.Exchange(ref peak, 0), 1);

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToList();
            var level = list.IndexOf("-loglevel");
            if (executable != "ffmpeg" || level < 0) return await inner.RunAsync(executable, list, ct, workingDirectory, timeout);
            list[level + 1] = "info";
            var result = await inner.RunAsync(executable, ["-benchmark", "-nostats", .. list], ct, workingDirectory, timeout);
            foreach (Match match in MaximumMemory().Matches(result.StandardError))
                peak = Math.Max(peak, long.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture) / 1024d);
            return result;
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            inner.RunStreamingAsync(executable, arguments, onStandardOutput, onStandardError, ct, workingDirectory, timeout);

        [GeneratedRegex(@"maxrss=([0-9]+)")]
        private static partial Regex MaximumMemory();
    }
}

/// <summary>Alone in the process: its renders would starve the tests that wait for a job with a deadline.</summary>
[CollectionDefinition(Name, DisableParallelization = true)]
public sealed class NarrativeParityCollection
{
    public const string Name = "narrative-parity";
}

[AttributeUsage(AttributeTargets.Method)]
internal sealed class NarrativeParityFactAttribute : FactAttribute
{
    public NarrativeParityFactAttribute()
    {
        if (Minutes is null) Skip = "Opt-in: defina CLIPFORGE_NARRATIVE_PARITY_MINUTES (1 a 180) e rode pela fila da máquina.";
    }

    public static int? Minutes => int.TryParse(Environment.GetEnvironmentVariable("CLIPFORGE_NARRATIVE_PARITY_MINUTES"),
        NumberStyles.None, CultureInfo.InvariantCulture, out var value) && value is >= 1 and <= 180 ? value : null;
}
