using System.Globalization;
using System.Text.Json;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewRenderer(IExternalProcessRunner runner, IConfiguration? configuration = null,
    IWebHostEnvironment? environment = null, VoiceCleaner? cleaner = null, PersonCutter? cutter = null, ILogger<SequenceReviewRenderer>? logger = null, FaceFinder? faces = null)
{
    private readonly PersonCutter cutter = cutter ?? new(runner, configuration, environment);
    internal IExternalProcessRunner Runner => runner;

    /// <summary>FFmpeg over a stretch of <paramref name="frames"/>, saying which part of it is drawn.</summary>
    internal Task DrawAsync(IReadOnlyList<string> arguments, long frames, Func<double, Task> drawn, string work, TimeSpan timeout, CancellationToken ct) =>
        FfmpegProgress.RunAsync(runner, arguments, new(frames, false, drawn), work, timeout, ct);

    // Bump when filter, measurement or encoding semantics change. The value belongs in the cache signature.
    internal const string Recipe = "sequence-1080x1920-30fps-48khz-v2";

    /// <summary>Every recipe starts with the vertical size. Another screen writes its own there, and the vertical recipes, with the
    /// results already made with them, stay as they were.</summary>
    internal static string RecipeFor(SequenceDocument document, string recipe) => document.Format is null ? recipe
        : recipe.Replace("1080x1920", $"{document.Geometry.Width}x{document.Geometry.Height}", StringComparison.Ordinal);

    internal async Task<string> ToolIdentityAsync(CancellationToken ct)
    {
        var ffmpeg = await runner.RunAsync("ffmpeg", ["-version"], ct, timeout: TimeSpan.FromSeconds(15));
        var ffprobe = await runner.RunAsync("ffprobe", ["-version"], ct, timeout: TimeSpan.FromSeconds(15));
        return ffmpeg.StandardOutput + ffprobe.StandardOutput;
    }

    internal async Task<(string Name, string Type)> RenderAsync(SequenceRenderPlan plan, SequenceRenderPlan? reference,
        SequenceReviewSpec spec, string sourcePath, string work, Func<int, Task> progress, CancellationToken ct,
        int from = ProgressSpan.Prepared)
    {
        switch (spec.Mode)
        {
            case "frame":
                await RenderGraphAsync(plan, spec, sourcePath, work, "quadro.png", image: true, ct: ct);
                await ProbeImageAsync(work, "quadro.png", ct);
                return ("quadro.png", "image/png");
            case "board":
                for (var index = 0; index < spec.Frames.Count; index++)
                {
                    await RenderGraphAsync(plan, AtFrame(spec, spec.Frames[index]), sourcePath, work,
                        $"frame-{index:00}.png", image: true, ct: ct);
                    await new ProgressSpan(progress, from, 85).AtAsync((index + 1d) / spec.Frames.Count);
                }
                var columns = Math.Min(4, spec.Frames.Count);
                var rows = (spec.Frames.Count + columns - 1) / columns;
                await RunAsync(["-framerate", "1", "-i", "frame-%02d.png", "-vf",
                    $"scale={plan.Width / 4}:{plan.Height / 4},tile={columns}x{rows}:nb_frames={spec.Frames.Count}:padding=4:margin=4",
                    "-threads:v", "1", "-frames:v", "1", "-update", "1", "prancha.png"], work, ct);
                await ProbeImageAsync(work, "prancha.png", ct);
                return ("prancha.png", "image/png");
            case "audio":
                await RenderGraphAsync(plan, spec, sourcePath, work, "audio.wav", wave: true, ct: ct);
                var waveform = await ProbeAsync(work, "audio.wav", ct);
                if (waveform is not [{ Kind: "audio", Codec: "pcm_s16le", SampleRate: SequenceRenderPlan.SampleRate } stream] ||
                    Math.Abs(stream.DurationSeconds - ExpectedSeconds(spec)) > 1d / SequenceRenderPlan.SampleRate)
                    throw new InvalidDataException("O WAV não cobre as amostras solicitadas.");
                return ("audio.wav", "audio/wav");
            case "comparison":
                await RenderGraphAsync(plan, spec, sourcePath, work, "composition.png", image: true, ct: ct);
                await progress(55);
                await RenderGraphAsync(reference!, spec, sourcePath, work, "reference.png", image: true, ct: ct);
                var half = $"{plan.Width / 2}:{plan.Height / 2}";
                await RunAsync(["-i", "composition.png", "-i", "reference.png", "-filter_complex_threads", "2",
                    "-filter_complex", $"[0:v]scale={half}[left];[1:v]scale={half}[right];[left][right]hstack",
                    "-threads:v", "1", "-frames:v", "1", "-update", "1", "comparacao.png"], work, ct);
                await ProbeImageAsync(work, "comparacao.png", ct);
                return ("comparacao.png", "image/png");
            default:
                var qc = spec.Mode == "qc";
                var name = spec.Mode == "export" ? "sequencia.mp4" : "trecho.mp4";
                // The check still draws the texts to measure them, after the movie.
                var drawing = new ProgressSpan(progress, from, qc ? 75 : ProgressSpan.Drawn);
                var stretches = Stretches(plan, spec);
                var log = stretches.Count > 1 ? await MovieInStretchesAsync(plan, spec, stretches, sourcePath, work, name, qc, drawing, ct)
                    : await RenderGraphAsync(plan, spec, sourcePath, work, name, measure: qc, watch: new(spec.EndFrame - spec.StartFrame, false, drawing.AtAsync), ct: ct);
                await drawing.AtAsync(1);
                var streams = await ProbeAsync(work, name, ct);
                ValidateMovie(plan.Geometry, spec, streams);
                if (!qc) return (name, "video/mp4");
                var contrast = await MeasureContrastAsync(plan, sourcePath, work, spec.StartFrame, spec.EndFrame, ct);
                await progress(ProgressSpan.Drawn);
                var report = SequenceQuality.Inspect(plan, spec, log.StandardError, streams, contrast);
                await File.WriteAllTextAsync(Path.Combine(work, "qc.json"), SequenceReviewJson.Write(report), ct);
                return ("qc.json", "application/json");
        }
    }

    private static SequenceReviewSpec AtFrame(SequenceReviewSpec spec, long frame) =>
        spec with { StartFrame = frame, EndFrame = frame + 1 };

    private async Task<ProcessResult> RenderGraphAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source,
        string work, string output, bool image = false, bool wave = false, bool measure = false, DrawWatch? watch = null, CancellationToken ct = default)
    {
        var grades = new List<GradeFile>();
        var (arguments, graph) = plan.Compile(source, spec, output, !wave, !image, measure, image, wave, grades: grades);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), graph, ct);
        if (!wave) await plan.WriteTextAsync(spec, work, ct);
        if (!image) await plan.WriteMusicAsync(spec, work, ct);
        return await RunGradedAsync(plan, grades, arguments, work, TimeSpan.FromHours(4), ct, watch);
    }

    private Task<ProcessResult> RunAsync(IEnumerable<string> arguments, string work, CancellationToken ct) =>
        runner.RunAsync("ffmpeg", new[] { "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-filter_threads", "2" }
            .Concat(arguments), ct, work, TimeSpan.FromMinutes(3));

    private async Task ProbeImageAsync(string work, string name, CancellationToken ct)
    {
        var streams = await ProbeAsync(work, name, ct);
        if (streams is not [{ Kind: "video", Codec: "png", Width: > 0, Height: > 0 }])
            throw new InvalidDataException("O PNG gerado não contém uma imagem válida.");
    }

    internal async Task<SequenceQcStream[]> ProbeAsync(string work, string name, CancellationToken ct)
    {
        var probe = await runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-of", "json",
            "-show_entries", "stream=codec_type,codec_name,width,height,nb_frames,sample_rate,start_time,duration", name],
            ct, work, TimeSpan.FromMinutes(1));
        using var json = JsonDocument.Parse(probe.StandardOutput);
        return json.RootElement.GetProperty("streams").EnumerateArray().Select(s => new SequenceQcStream(
            s.GetProperty("codec_type").GetString()!, s.GetProperty("codec_name").GetString()!,
            Int(s, "width"), Int(s, "height"), Long(s, "nb_frames"), Int(s, "sample_rate"),
            Number(s, "start_time"), Number(s, "duration"))).ToArray();
    }

    private static double ExpectedSeconds(SequenceReviewSpec spec) =>
        (double)(spec.EndFrame - spec.StartFrame) / SequenceRenderPlan.Fps;

    private static void ValidateMovie(SequenceGeometry screen, SequenceReviewSpec spec, SequenceQcStream[] streams)
    {
        var seconds = ExpectedSeconds(spec);
        var tolerance = 1d / SequenceRenderPlan.Fps + .000001;
        if (streams is not [{ Kind: "video", Codec: "h264" } video,
                { Kind: "audio", Codec: "aac", SampleRate: SequenceRenderPlan.SampleRate } audio] ||
            video.Width != screen.Width || video.Height != screen.Height || video.Frames != spec.EndFrame - spec.StartFrame || streams.Any(s => Math.Abs(s.StartSeconds) > tolerance) ||
            Math.Abs(video.DurationSeconds - seconds) > .000002 || Math.Abs(audio.DurationSeconds - seconds) > tolerance)
            throw new InvalidDataException("O MP4 não corresponde aos relógios, streams ou quadros solicitados.");
    }

    private static string? Value(JsonElement stream, string key) => stream.TryGetProperty(key, out var value) ? value.ToString() : null;
    private static int? Int(JsonElement stream, string key) => int.TryParse(Value(stream, key), CultureInfo.InvariantCulture, out var value) ? value : null;
    private static long? Long(JsonElement stream, string key) => long.TryParse(Value(stream, key), CultureInfo.InvariantCulture, out var value) ? value : null;
    private static double Number(JsonElement stream, string key) =>
        double.TryParse(Value(stream, key), CultureInfo.InvariantCulture, out var value) && double.IsFinite(value) ? value : 0;
}
