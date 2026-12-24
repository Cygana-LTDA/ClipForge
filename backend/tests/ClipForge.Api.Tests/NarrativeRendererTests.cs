using System.Security.Cryptography;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Timeline;
using ClipForge.Core.Timeline;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class NarrativeRendererTests
{
    private static readonly Func<int, CancellationToken, Task> NoProgress = (_, _) => Task.CompletedTask;
    private static readonly string FirstHash = new('a', 64);

    [Fact]
    public async Task Preview_and_final_share_scenes_captions_and_audio_then_reuse_only_unchanged_scenes()
    {
        using var sandbox = new Sandbox();
        var request = await sandbox.PrepareAsync();
        var renderer = sandbox.Open();
        var preview = await renderer.RenderAsync(request with { Mode = "preview" }, NoProgress, default);
        Assert.Equal((960, 540, 0), (preview.Width, preview.Height, preview.ReusedScenes));
        var final = await renderer.RenderAsync(request, NoProgress, default);
        Assert.Equal((1920, 1080, 2), (final.Width, final.Height, final.ReusedScenes));
        Assert.Equal(request.Scenes.Sum(scene => scene.FrameCount), final.DurationFrames);
        Assert.Equal(preview.DurationFrames, final.DurationFrames);
        Assert.Equal(final.Sha256, (await InputAsync(final.AbsolutePath)).Sha256);
        Assert.Equal(final, await sandbox.Open().RenderAsync(request, NoProgress, default));

        var firstBoundary = request.Scenes[0].FrameCount;
        var limit = TimelineValidation.SceneFrames(request.Scenes[0].NarrationFrames, 0);
        var previewPixels = await sandbox.FrameSamplesAsync(preview.AbsolutePath, 0, (int)limit + 1, firstBoundary + 14);
        var finalPixels = await sandbox.FrameSamplesAsync(final.AbsolutePath, 0, (int)limit + 1, firstBoundary + 14);
        for (var index = 0; index < finalPixels.Length; index++)
            Assert.InRange(Math.Abs(previewPixels[index] - finalPixels[index]), 0, 12);
        Assert.True(finalPixels[0] + 35 < finalPixels[1], $"caption box must disappear once measured narration ends ({finalPixels[0]}, {finalPixels[1]})");
        Assert.True(finalPixels[1] > finalPixels[2] + 25, "source color and cut must follow scene order");

        // Read output speech around both sides of the boundary. The music bed is measurable in the pause
        // and is reduced by the same narration-driven sidechain in both delivery files.
        var previewAudio = await sandbox.AudioAsync(preview.AbsolutePath);
        var finalAudio = await sandbox.AudioAsync(final.AbsolutePath);
        Assert.Equal(previewAudio, finalAudio);
        var boundary = request.Scenes[0].FrameCount / 30d;
        Assert.True(Tone(finalAudio, 440, .20, .48) > Tone(finalAudio, 660, .20, .48) * 8);
        Assert.True(Tone(finalAudio, 660, boundary + .15, boundary + .35) > Tone(finalAudio, 440, boundary + .15, boundary + .35) * 8);
        Assert.True(Tone(finalAudio, 120, .65, .75) > Tone(finalAudio, 120, .33, .43) * 1.3);

        var changed = request.Scenes.ToArray();
        changed[1] = changed[1] with { Settings = changed[1].Settings with { Keyframes = [new TimelineKeyframe(0, .4m, .6m, 1.3m)] } };
        var revised = await renderer.RenderAsync(request with
        {
            RevisionId = Guid.NewGuid(), DocumentSha256 = new string('b', 64), Scenes = changed,
        }, NoProgress, default);
        Assert.Equal(1, revised.ReusedScenes);
        Assert.Equal(final.DurationFrames, revised.DurationFrames);
        Assert.NotEqual(final.Sha256, revised.Sha256);
        Assert.Equal(final.Sha256, (await InputAsync(final.AbsolutePath)).Sha256);
    }

    [Fact]
    public async Task Cancellation_preserves_completed_scenes_and_never_replaces_incomplete_output()
    {
        using var sandbox = new Sandbox();
        var request = await sandbox.PrepareAsync();
        using var cancellation = new CancellationTokenSource();
        var interrupted = sandbox.Open();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => interrupted.RenderAsync(request, (progress, _) =>
        {
            if (progress <= 75) cancellation.Cancel();
            return Task.CompletedTask;
        }, cancellation.Token));
        var root = Path.Combine(sandbox.Paths.Root, "production", "timeline");
        Assert.Empty(Directory.GetDirectories(Path.Combine(root, "work")));
        Assert.Single(Directory.GetDirectories(Path.Combine(root, "scenes")));
        Assert.False(Directory.Exists(Path.Combine(root, "outputs")));

        var resumed = await sandbox.Open().RenderAsync(request, NoProgress, default);
        Assert.Equal(1, resumed.ReusedScenes);
        var untrusted = request.Scenes.ToArray();
        untrusted[0] = untrusted[0] with { Visual = untrusted[0].Visual with { Sha256 = new string('c', 64) } };
        await Assert.ThrowsAsync<InvalidDataException>(() => sandbox.Open().RenderAsync(request with { Scenes = untrusted }, NoProgress, default));
        Assert.Equal(resumed.Sha256, (await InputAsync(resumed.AbsolutePath)).Sha256);
    }

    /// <summary>FFmpeg crashed without an error line when the caption font fell past 260 characters.</summary>
    [Fact]
    public async Task A_deep_data_folder_still_renders_the_captions()
    {
        using var sandbox = new Sandbox(rootLength: 140);
        Assert.Equal(140, sandbox.Paths.Root.Length);
        var request = await sandbox.PrepareAsync();
        var result = await sandbox.Open().RenderAsync(request with { Mode = "preview" }, NoProgress, default);
        Assert.Equal(request.Scenes.Sum(scene => scene.FrameCount), result.DurationFrames);
    }

    /// <summary>A pixel-art scene made in the horizontal format (docs/index.html#estudio-pixel) reaches the delivery whole.</summary>
    [Fact]
    public async Task A_full_hd_scene_enters_without_crop_or_bars()
    {
        using var sandbox = new Sandbox();
        var request = await sandbox.PrepareAsync();
        var scene = Path.Combine(sandbox.Paths.Root, "scene.mp4");
        // The green frame touches the four edges: a crop would remove it and a bar would push it inwards.
        await sandbox.FFmpegAsync(["-f", "lavfi", "-i", "color=blue:s=1920x1080:r=30:d=0.5", "-vf", "drawbox=color=lime:t=16",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-threads", "1", scene]);
        var whole = request.Scenes[1] with
        {
            Visual = await InputAsync(scene),
            Settings = request.Scenes[1].Settings with { Crop = null, Keyframes = [], Transition = "cut", TransitionFrames = 0 },
        };
        var result = await sandbox.Open().RenderAsync(request with { Scenes = [whole] }, NoProgress, default);
        Assert.Equal((1920, 1080), (result.Width, result.Height));

        var pixels = await sandbox.RgbFrameAsync(result.AbsolutePath, 5);
        (int X, int Y)[] border = [(4, 4), (1915, 4), (4, 1075), (1915, 1075), (960, 4), (960, 1075), (4, 540), (1915, 540)];
        (int X, int Y)[] inside = [(24, 24), (1895, 24), (24, 1055), (1895, 1055), (960, 24), (960, 1055), (24, 540), (1895, 540)];
        Assert.All(border, point => Assert.True(IsMostly(1, point), $"the scene edge is missing at {point}"));
        Assert.All(inside, point => Assert.True(IsMostly(2, point), $"the scene moved or changed size at {point}"));

        bool IsMostly(int channel, (int X, int Y) point)
        {
            var at = (point.Y * 1920 + point.X) * 3;
            return Enumerable.Range(0, 3).All(other => other == channel || pixels[at + channel] > pixels[at + other] + 100);
        }
    }

    private static async Task<TimelineRenderInput> InputAsync(string path)
    {
        await using var stream = File.OpenRead(path);
        return new TimelineRenderInput(path, Convert.ToHexStringLower(await SHA256.HashDataAsync(stream)));
    }

    private static double Tone(short[] pcm, int frequency, double start, double end)
    {
        var from = (int)(48000 * start);
        var to = (int)(48000 * end);
        var real = 0d;
        var imaginary = 0d;
        for (var index = from; index < to; index++)
        {
            var angle = 2 * Math.PI * frequency * index / 48000;
            real += pcm[index] * Math.Cos(angle);
            imaginary += pcm[index] * Math.Sin(angle);
        }
        return Math.Sqrt(real * real + imaginary * imaginary);
    }

    private sealed class Sandbox(int rootLength = 0) : IDisposable
    {
        private readonly string sandbox = Path.Combine(Path.GetTempPath(), $"clipforge-render-{Guid.NewGuid():N}");
        private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);
        private readonly IConfiguration config = new ConfigurationBuilder().Build();
        public AppPaths Paths => paths ??= new AppPaths(Path.Combine(sandbox, "data".PadRight(Math.Max(4, rootLength - sandbox.Length - 1), 'a')));
        private AppPaths? paths;
        public NarrativeRenderer Open() => new(Paths, runner, config);

        public async Task<NarrativeRenderRequest> PrepareAsync()
        {
            var still = Path.Combine(Paths.Root, "still.png");
            var video = Path.Combine(Paths.Root, "motion.mp4");
            var voiceOne = Path.Combine(Paths.Root, "one.wav");
            var voiceTwo = Path.Combine(Paths.Root, "two.wav");
            var music = Path.Combine(Paths.Root, "music.wav");
            await FFmpegAsync(["-f", "lavfi", "-i", "color=yellow:s=320x180", "-frames:v", "1", "-threads", "1", still]);
            await FFmpegAsync(["-f", "lavfi", "-i", "color=blue:s=320x180:r=30:d=0.35", "-vf", "drawbox=x=95:y=55:w=65:h=45:color=red:t=fill",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-threads", "1", video]);
            await FFmpegAsync(["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=24000:duration=0.61", "-c:a", "pcm_s16le", voiceOne]);
            await FFmpegAsync(["-f", "lavfi", "-i", "sine=frequency=660:sample_rate=24000:duration=0.83", "-c:a", "pcm_s16le", voiceTwo]);
            await FFmpegAsync(["-f", "lavfi", "-i", "sine=frequency=120:sample_rate=24000:duration=0.4", "-c:a", "pcm_s16le", music]);

            const int firstFrames = 14640;
            const int secondFrames = 19920;
            const int firstPause = 190;
            const int secondPause = 220;
            var first = new TimelineScene(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), "zoom-in", 0, null, [], "cut", 0);
            var second = new TimelineScene(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), "none", 100, new TimelineCrop(.05m, .05m, .90m, .90m),
                [new TimelineKeyframe(0, .5m, .5m, 1.1m), new TimelineKeyframe(13, .55m, .5m, 1.3m)], "dip", 3);
            return new NarrativeRenderRequest(Guid.NewGuid(), FirstHash, "final", [
                new TimelineRenderScene(first, await InputAsync(still), "image", await InputAsync(voiceOne),
                    TimelineValidation.SceneFrames(firstFrames, firstPause), firstFrames, firstPause, "The first narrated paragraph."),
                new TimelineRenderScene(second, await InputAsync(video), "video", await InputAsync(voiceTwo),
                    TimelineValidation.SceneFrames(secondFrames, secondPause), secondFrames, secondPause, "The second narrated paragraph."),
            ], new TimelineRenderMusic(await InputAsync(music), .35m));
        }

        public async Task<int[]> FrameSamplesAsync(string path, params int[] frames)
        {
            var raw = Path.Combine(sandbox, Guid.NewGuid().ToString("N") + ".raw");
            var select = string.Join('+', frames.Select(frame => $"eq(n,{frame})"));
            await FFmpegAsync(["-i", path, "-vf", $"select='{select}',scale=192:108,format=gray", "-fps_mode", "passthrough",
                "-f", "rawvideo", "-threads", "1", raw]);
            var data = await File.ReadAllBytesAsync(raw);
            Assert.Equal(frames.Length * 192 * 108, data.Length);
            // Lower center remains under the caption box. A patch is less sensitive to a glyph or encoder rounding.
            return Enumerable.Range(0, frames.Length).Select(frame => Enumerable.Range(96, 5)
                .SelectMany(row => Enumerable.Range(85, 22).Select(column => (int)data[frame * 192 * 108 + row * 192 + column]))
                .Sum() / (5 * 22)).ToArray();
        }

        public async Task<short[]> AudioAsync(string path)
        {
            var raw = Path.Combine(sandbox, Guid.NewGuid().ToString("N") + ".pcm");
            await FFmpegAsync(["-i", path, "-map", "0:a:0", "-ac", "1", "-f", "s16le", raw]);
            var data = await File.ReadAllBytesAsync(raw);
            var samples = new short[data.Length / 2];
            Buffer.BlockCopy(data, 0, samples, 0, data.Length);
            return samples;
        }

        public async Task<byte[]> RgbFrameAsync(string path, int frame)
        {
            var raw = Path.Combine(sandbox, Guid.NewGuid().ToString("N") + ".raw");
            await FFmpegAsync(["-i", path, "-vf", $"select='eq(n,{frame})',format=rgb24", "-frames:v", "1", "-f", "rawvideo", "-threads", "1", raw]);
            var data = await File.ReadAllBytesAsync(raw);
            Assert.Equal(1920 * 1080 * 3, data.Length);
            return data;
        }

        public Task<ProcessResult> FFmpegAsync(string[] args) => runner.RunAsync("ffmpeg",
            ["-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-filter_threads", "1", .. args], default,
            timeout: TimeSpan.FromMinutes(2));

        public void Dispose()
        {
            var fullPath = Path.GetFullPath(sandbox);
            var prefix = Path.Combine(Path.GetFullPath(Path.GetTempPath()), "clipforge-render-");
            if (fullPath.StartsWith(prefix, StringComparison.OrdinalIgnoreCase) && Directory.Exists(fullPath))
                Directory.Delete(fullPath, recursive: true);
        }
    }
}
