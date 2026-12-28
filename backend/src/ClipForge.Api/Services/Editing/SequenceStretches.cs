using System.Text.Json;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed partial record SequenceRenderPlan
{
    /// <summary>The size and the codec of the original, as the project keeps them. They only say how much of the video is drawn at a time. Null counts 1080p.</summary>
    internal (int Width, int Height, string Codec)? Opened { get; init; }
}

/// <summary>
/// A movie with many cuts, drawn a few at a time (docs/index.html#exportacao-por-trechos). FFmpeg opens every cut of a graph at once, and each one holds frames until its
/// turn. Here each stretch is a run with only its cuts, and the pictures of all of them go, one after the other and with nothing compressed, into a single run that
/// encodes. What the encoder receives is what it would receive from one run, so the video is the same.
/// </summary>
public sealed partial class SequenceReviewRenderer
{
    /// <summary>What a movie drawn in one run may hold, by the calculation of <see cref="SequenceReviewMemory"/>. Above it the movie is divided.</summary>
    internal const double UsualDrawnMiB = 1200;
    internal double DrawnMiB { get; init; } = UsualDrawnMiB;
    /// <summary>What each stretch may hold, over the same: while one is drawn the next is already open.</summary>
    internal const double StretchShare = .6;

    /// <summary>The runs that draw a window. One is the movie as it always was, in a single command.</summary>
    internal IReadOnlyList<SequenceReviewSpec> Stretches(SequenceRenderPlan plan, SequenceReviewSpec window)
    {
        return [.. Stretches(plan.Document, window.StartFrame, window.EndFrame, plan.Opened is { Width: > 0, Height: > 0 } original ? original : (1920, 1080, "h264"), DrawnMiB)
            .Select(stretch => window with { StartFrame = stretch.From, EndFrame = stretch.To })];
    }

    /// <summary>The same for who only counts the memory.</summary>
    internal static IReadOnlyList<(long From, long To)> Stretches(SequenceDocument document, long from, long to, (int Width, int Height, string Codec) original, double most = UsualDrawnMiB) =>
        SequenceReviewMemory.Stretches(document, from, to, original.Width, original.Height, original.Codec, most, most * StretchShare);

    /// <summary>The whole movie: the sound goes out first, still in floats, and is encoded with the picture.</summary>
    /// <returns>What the run that encodes said, with the measures of the quality control when <paramref name="measure"/> asks for them.</returns>
    private async Task<ProcessResult> MovieInStretchesAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, IReadOnlyList<SequenceReviewSpec> stretches, string source, string work,
        string output, bool measure, ProgressSpan progress, CancellationToken ct)
    {
        var canvas = await CanvasColorAsync(plan, source, ct);
        var sounds = new List<string>();
        foreach (var window in SoundWindows(plan.Document, spec))
        {
            var name = $"som-{sounds.Count:000}";
            var folder = Directory.CreateDirectory(Path.Combine(work, name)).FullName;
            await runner.RunAsync("ffmpeg", await PreparePieceAsync(plan, window, source, canvas, sound: true, folder, ct), ct, folder, TimeSpan.FromHours(1));
            sounds.Add($"{name}/{PieceFile}");
        }
        const string list = "som.txt";
        await File.WriteAllLinesAsync(Path.Combine(work, list), sounds.Select(sound => $"file '{sound}'"), ct);
        return await DrawInStretchesAsync(plan, spec, stretches, source, canvas, work, ["-protocol_whitelist", "file", "-f", "concat", "-i", list], measure,
            ["-map", "1:a:0", .. measure ? new[] { "-af", SequenceRenderPlan.PeakMeter } : [], .. SequenceRenderPlan.SoundCodec(SequenceRenderPlan.HeardMusic(plan.Document, spec) is not null),
                "-movflags", "+faststart", output], progress.AtAsync, ct);
    }

    /// <summary>Draws the stretches and encodes them in one run.</summary>
    /// <param name="sound">The input with the sound, if any.</param>
    /// <param name="output">What comes after the codec of the picture.</param>
    /// <param name="drawn">Told how much is ready.</param>
    private async Task<ProcessResult> DrawInStretchesAsync(SequenceRenderPlan plan, SequenceReviewSpec window, IReadOnlyList<SequenceReviewSpec> stretches, string source, string canvas,
        string work, string[] sound, bool measure, string[] output, Func<double, Task> drawn, CancellationToken ct)
    {
        var frames = window.EndFrame - window.StartFrame;
        var picture = plan.Width * plan.Height * 3 / 2;
        // Raw pictures have no marks of colour, and the encoder writes the ones of the composition.
        var marks = await MarksAsync(plan, window, source, canvas, work, ct);
        var ready = 0L;
        return await runner.RunPipedAsync("ffmpeg", ["-hide_banner", "-nostdin", "-loglevel", measure ? "info" : "error", "-nostats", "-xerror", "-n",
            "-f", "rawvideo", "-pixel_format", "yuv420p", "-video_size", $"{plan.Width}x{plan.Height}", "-framerate", $"{SequenceRenderPlan.Fps}", .. marks, "-i", "pipe:0", .. sound,
            "-map", "0:v:0", "-vf", $"setsar=1,settb=1/{SequenceRenderPlan.Fps},setpts=N{(measure ? SequenceRenderPlan.BlackMeter(frames) : "")}", .. SequenceRenderPlan.PictureCodec, .. output],
            DrawAllAsync, null, ct, work, TimeSpan.FromHours(4));

        // To open the original and the tables of colour takes FFmpeg a second or more. The next stretch does it while this one is drawn, and then stops by itself, because
        // nobody takes its pictures: it never gets more than its first ones ahead.
        async Task DrawAllAsync(Stream encoder, CancellationToken token)
        {
            using var giveUp = CancellationTokenSource.CreateLinkedTokenSource(token);
            var (open, turn) = (Gates(), Gates());
            open[0].SetResult();
            turn[0].SetResult();
            await Task.WhenAll(stretches.Select(async (_, index) =>
            {
                try { await StretchAsync(index, open, turn, encoder, giveUp.Token); }
                catch { giveUp.Cancel(); throw; }
            }));

            TaskCompletionSource[] Gates() => [.. Enumerable.Range(0, stretches.Count + 1).Select(_ => new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously))];
        }

        async Task StretchAsync(int index, TaskCompletionSource[] open, TaskCompletionSource[] turn, Stream encoder, CancellationToken token)
        {
            await open[index].Task.WaitAsync(token);
            var stretch = stretches[index];
            var folder = Directory.CreateDirectory(Path.Combine(work, $"trecho-{stretch.StartFrame}")).FullName;
            var grades = new List<GradeFile>();
            var (arguments, graph) = plan.Compile(source, stretch, "", video: true, audio: false, measure: false, image: false, wave: false,
                ["-map", "[video]", "-fps_mode", "passthrough", "-c:v", "rawvideo", "-f", "rawvideo", "pipe:1"], nearWindow: true, grades: grades);
            await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), OnCanvas(graph, canvas), token);
            await plan.WriteTextAsync(stretch, folder, token);
            await RunGradedAsync(plan, grades, arguments, folder, TimeSpan.FromHours(4), token, read: async (pictures, tablesRead, reading) =>
            {
                await turn[index].Task.WaitAsync(reading);
                var buffer = new byte[picture];
                for (var frame = stretch.StartFrame; frame < stretch.EndFrame; frame++)
                {
                    try { await pictures.ReadExactlyAsync(buffer, reading); }
                    // The same kind of error, so that what FFmpeg says, if it failed, still comes first.
                    catch (EndOfStreamException) { throw new EndOfStreamException("Um trecho do vídeo saiu com quadros a menos."); }
                    if (frame == stretch.StartFrame) tablesRead();
                    open[index + 1].TrySetResult();
                    await encoder.WriteAsync(buffer, reading);
                    // Told by who draws, one at a time: the caller writes it with the context of the job.
                    if (++ready % SequenceRenderPlan.Fps == 0 || ready == frames) await drawn((double)ready / frames);
                }
                if (await pictures.ReadAsync(buffer, reading) != 0) throw new InvalidDataException("Um trecho do vídeo saiu com quadros a mais.");
                turn[index + 1].SetResult();
            });
            Directory.Delete(folder, recursive: true);
        }
    }

    /// <summary>The marks of colour that the composition leaves on its pictures, as the arguments that put them on raw ones. Its canvas alone has them, and FFmpeg itself says which.</summary>
    private async Task<string[]> MarksAsync(SequenceRenderPlan plan, SequenceReviewSpec window, string source, string canvas, string work, CancellationToken ct)
    {
        var folder = Directory.CreateDirectory(Path.Combine(work, "marcas")).FullName;
        const string name = "marcas.mp4";
        var (arguments, graph) = (plan with { Document = plan.Document with { Tracks = [] } }).Compile(source, window with { EndFrame = window.StartFrame + 1 }, name, video: true, audio: false,
            measure: false, image: false, wave: false, ["-map", "[video]", .. SequenceRenderPlan.PictureCodec, name]);
        await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), OnCanvas(graph, canvas), ct);
        await runner.RunAsync("ffmpeg", arguments, ct, folder, TimeSpan.FromMinutes(1));
        var probe = await runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-of", "json", "-show_entries",
            "stream=color_range,color_space,color_transfer,color_primaries,chroma_location", name], ct, folder, TimeSpan.FromMinutes(1));
        Directory.Delete(folder, recursive: true);
        using var json = JsonDocument.Parse(probe.StandardOutput);
        var stream = json.RootElement.GetProperty("streams").EnumerateArray().Single();
        return [.. new[] { ("color_range", "-color_range"), ("color_space", "-colorspace"), ("color_transfer", "-color_trc"), ("color_primaries", "-color_primaries"),
            ("chroma_location", "-chroma_sample_location") }.SelectMany(mark => Mark(stream, mark.Item1) is { } value ? new[] { mark.Item2, value } : [])];
    }
}
