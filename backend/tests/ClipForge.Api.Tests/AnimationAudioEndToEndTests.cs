using System.Globalization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The real audio path: the v2 DataSound demo with Sonify on (<c>animation/examples/data-sound-demo-sonify.json</c>,
/// 720 frames) rendered as a draft. The API synthesizes the Sonify, mixes and normalizes it with FFmpeg, hands the mix
/// to the renderer (render input v2) and probes AAC 48 kHz stereo with the document length; the MP4 is then measured
/// with <c>ebur128</c>. Opt-in like the other render E2E (<c>CLIPFORGE_ANIMATION_E2E=1</c>). Set
/// <c>CLIPFORGE_ANIMATION_E2E_OUTPUT</c> to a folder to keep a copy of the MP4 for listening.
/// </summary>
public sealed class AnimationAudioEndToEndTests
{
    [AnimationEndToEndFact]
    [Trait("Category", "Render")]
    public async Task The_sonified_data_sound_demo_renders_with_normalized_audio()
    {
        var root = AnimationEndToEndFactAttribute.Root()!;
        var folder = Directory.CreateTempSubdirectory("clipforge-animation-audio-e2e-").FullName;
        try
        {
            var runner = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
            var tools = new AnimationTools(root, new AnimationToolsOptions(), runner);
            var paths = new AppPaths(Path.Combine(folder, "data"));
            var factory = new AnimationSandbox.TestDbFactory(new DbContextOptionsBuilder<AppDbContext>()
                .UseSqlite("Data Source=" + Path.Combine(folder, "e2e.db") + ";Pooling=False").Options);
            await using (var db = factory.CreateDbContext()) await db.Database.EnsureCreatedAsync();
            var store = new AnimationStore(paths, new AnimationContextBuilder(tools, new FakeNarrationSource()));
            var renderer = new AnimationRendering(store, tools, factory, runner, new AnimationRendererProcess(NullLogger<AnimationRendererProcess>.Instance),
                new DownloadProgressStore());
            var document = await File.ReadAllBytesAsync(Path.Combine(root, "animation", "examples", "data-sound-demo-sonify.json"));

            var project = await store.CreateAsync("E2E áudio", default);
            var revision = (await store.SaveRevisionAsync(project.Id, document, false, null, default)).Revision;
            var job = await renderer.CreateAsync(project.Id, revision.Id, "draft", default);
            await renderer.ProcessAsync(job.Id, default);
            await using (var db = factory.CreateDbContext())
            {
                (await db.Jobs.SingleAsync(item => item.Id == job.Id)).Status = JobStatus.Completed;
                await db.SaveChangesAsync();
            }

            var status = (await renderer.GetStatusAsync(job.Id, default))!;
            var probe = status.Output!.Probe;
            Assert.Equal(("h264", 720, 1280, 720L), (probe.VideoCodec, probe.Width, probe.Height, probe.Frames));
            Assert.Equal((1, "aac", 48000, 2), (probe.AudioStreams, probe.AudioCodec, probe.AudioSampleRate, probe.AudioChannels));
            Assert.Equal(24, probe.DurationSeconds, 0.05);
            var audio = status.Output.Audio!;
            Assert.Equal(["sonify"], audio.Sources);
            Assert.Contains(audio.Normalization, new[] { "linear", "dynamic" });

            var video = (await renderer.GetOutputAsync(job.Id, default))!;
            var ebur = await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostats", "-i", video, "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"],
                default);
            var summary = ebur.StandardError[ebur.StandardError.LastIndexOf("Summary:", StringComparison.Ordinal)..];
            var integrated = Number(summary, "I:");
            var truePeak = Number(summary[summary.IndexOf("True peak:", StringComparison.Ordinal)..], "Peak:");
            // AAC at 128 kbps moves the loudness a few tenths of a LU and the peak a little above the WAV's −1 dBTP.
            Assert.InRange(integrated, -15, -13);
            Assert.True(truePeak <= 0, $"true peak {truePeak} dBTP");
            Console.WriteLine($"[audio-e2e] mix: in {audio.InputIntegratedLufs} LUFS / {audio.InputTruePeakDb} dBTP, out " +
                $"{audio.OutputIntegratedLufs} LUFS / {audio.OutputTruePeakDb} dBTP ({audio.Normalization}); MP4 ebur128: I {integrated} LUFS, " +
                $"true peak {truePeak} dBTP");

            if (Environment.GetEnvironmentVariable("CLIPFORGE_ANIMATION_E2E_OUTPUT") is { Length: > 0 } output)
            {
                Directory.CreateDirectory(output);
                File.Copy(video, Path.Combine(output, "data-sound-demo-sonify.draft.mp4"), true);
                await File.WriteAllTextAsync(Path.Combine(output, "data-sound-demo-sonify.loudness.txt"),
                    $"ebur128 integrated {integrated.ToString(CultureInfo.InvariantCulture)} LUFS; true peak {truePeak.ToString(CultureInfo.InvariantCulture)} dBTP; " +
                    $"loudnorm {audio.Normalization}, input {audio.InputIntegratedLufs?.ToString(CultureInfo.InvariantCulture)} LUFS, " +
                    $"output {audio.OutputIntegratedLufs?.ToString(CultureInfo.InvariantCulture)} LUFS{Environment.NewLine}");
            }
        }
        finally
        {
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            await AnimationRendering.DeleteDirectoryAsync(folder);
        }
    }

    private static double Number(string text, string label)
    {
        var at = text.IndexOf(label, StringComparison.Ordinal) + label.Length;
        var number = new string(text[at..].TrimStart().TakeWhile(c => c is '-' or '.' or (>= '0' and <= '9')).ToArray());
        return double.Parse(number, CultureInfo.InvariantCulture);
    }
}
