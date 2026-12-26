using System.Globalization;
using System.Security.Cryptography;
using ClipForge.Api.Services.Editing.Color;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewRenderer
{
    internal const string PerceptionRecipe = Recipe + "/perception-v1";

    internal async Task<SequencePerceptionReport> PerceiveAsync(SequenceRenderPlan plan, SequenceReviewSpec spec,
        Guid revisionId, string signature, string sourcePath, string work, string publish, Func<int, Task> progress, CancellationToken ct)
    {
        // Keep the preview graph, including captions and track processing. Replace only the output
        // sinks so scoring sees the composed frames and float mix before H.264/AAC encoding.
        await PassAsync(audio: true,
            $"[video]scale={plan.Width / 4}:{plan.Height / 4}:flags=area,settb=1/{SequenceRenderPlan.Fps},setpts=N,select='gte(scene,0)',metadata=print:file=scenes.txt[measured]",
            ["-map", "[measured]", "-fps_mode", "passthrough", "-f", "null", "-",
                "-map", "[audio]", "-c:a", "pcm_f32le", "-f", "f32le", "mix.f32"]);
        await progress(55);
        var pcmPath = Path.Combine(work, "mix.f32");
        var expectedBytes = (spec.EndFrame - spec.StartFrame) * SequenceRenderPlan.SamplesPerFrame * 2 * sizeof(float);
        if (new FileInfo(pcmPath).Length != expectedBytes)
            throw new InvalidDataException("A duração da mixagem medida é inválida.");
        var scenePath = Path.Combine(work, "scenes.txt");
        if (new FileInfo(scenePath).Length > (spec.EndFrame - spec.StartFrame) * 256)
            throw new InvalidDataException("O relatório de cenas excedeu o tamanho esperado.");
        var report = SequencePerception.Inspect(plan.Document, spec, revisionId, signature,
            await File.ReadAllLinesAsync(scenePath, ct), await File.ReadAllBytesAsync(pcmPath, ct), ct);
        var positions = report.Alerts.SelectMany(alert => alert.Frames).Distinct().Order().ToArray();
        if (positions.Length == 0) return report;

        var selection = string.Join("+", positions.Select(frame => FormattableString.Invariant($"eq(n,{frame - spec.StartFrame})")));
        await PassAsync(audio: false, $"[video]select='{selection}',scale={plan.Width / 4}:{plan.Height / 4}:flags=area[evidence]",
            ["-map", "[evidence]", "-fps_mode", "passthrough", "-c:v", "png", "-threads:v", "1", "event-%02d.png"]);
        if (Directory.EnumerateFiles(work, "event-*.png").Count() != positions.Length)
            throw new InvalidDataException("A quantidade de quadros de evidência diverge dos eventos.");
        var frames = new List<SequencePerceptionFrame>(positions.Length);
        for (var index = 0; index < positions.Length; index++)
        {
            var name = $"event-{(index + 1).ToString("00", CultureInfo.InvariantCulture)}.png";
            await ProbeImageAsync(work, name, ct);
            var path = Path.Combine(work, name);
            await using (var file = File.OpenRead(path))
                frames.Add(new(positions[index], name, file.Length, Convert.ToHexStringLower(await SHA256.HashDataAsync(file, ct))));
            File.Move(path, Path.Combine(publish, name));
        }
        await progress(90);
        return report with { Frames = frames };

        async Task PassAsync(bool audio, string measurement, string[] outputs)
        {
            var grades = new List<GradeFile>();
            var (arguments, graph) = plan.Compile(sourcePath, spec, "", video: true, audio, measure: false, image: false,
                wave: false, outputArguments: outputs, grades: grades);
            await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), graph + ";\n" + measurement, ct);
            await plan.WriteTextAsync(spec, work, ct);
            await RunGradedAsync(plan, grades, arguments, work, TimeSpan.FromMinutes(10), ct);
        }
    }
}
