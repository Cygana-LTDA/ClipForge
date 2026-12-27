using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>One thing a person can ask of a sequence: the same modes the review service runs.</summary>
/// <param name="Mode">A mode of <c>clipforge.sequence-review</c>, or one of the three compilations that do not go through
/// <see cref="SequenceReviewRenderer.RenderAsync"/> alone: <c>qc</c>, <see cref="Source"/> and <see cref="Measuring"/>.</param>
internal sealed record RecordWindow(string Name, string Mode, long? Start = null, long? End = null, string? Track = null, string? Item = null,
    int? Board = null)
{
    /// <summary>The picture before the crop, which the reframing detector looks at.</summary>
    internal const string Source = "source";
    /// <summary>The captions with every word enlarged, which legibility measures.</summary>
    internal const string Measuring = "measuring";
}

internal sealed record RecordCase(string Name, SequenceDocument Document, IReadOnlyDictionary<Guid, EditDocument> Edits,
    IReadOnlyList<RecordWindow> Windows)
{
    /// <summary>What the review service reads before a grade is drawn, given the plan and a folder. Such a case is only compiled: the tables of a grade, which are of
    /// the Core, take a second to calculate, and their last digits belong to the processor. Their names already say what is in them.</summary>
    internal Func<SequenceRenderPlan, string, SequenceRenderPlan>? Prepare { get; init; }
}

/// <summary>
/// The text a sequence sends to FFmpeg (arguments, graph and ASS files), written down before the horizontal format and the voice
/// treatment existed. The renderer runs as in production, with a runner that keeps the commands instead of starting them.
/// </summary>
internal static partial class SequenceRecord
{
    /// <summary>A folder that receives what the code gives now. The tests that write there always fail, so a recording never
    /// passes for a verification, and the versioned files only change when a person copies them.</summary>
    internal const string RecordVariable = "CLIPFORGE_RECORD_SEQUENCE";
    private const string Heading = "=== ";
    private const int ShownLines = 3;
    private const int ShownCharacters = 90;

    internal static string Folder => RepositoryRoot.PathOf("backend", "tests", "ClipForge.Api.Tests", "Fixtures", "sequence-record");

    private static readonly string? Recording = Environment.GetEnvironmentVariable(RecordVariable);

    internal static string Recorded(string name)
    {
        var path = Path.Combine(Folder, name);
        return File.Exists(path) ? File.ReadAllText(path) : throw new FileNotFoundException(
            $"Falta o registro {name}. Grave numa pasta vazia com {RecordVariable} e copie só o arquivo do caso novo.");
    }

    internal static void Keep(string name, string text)
    {
        if (string.IsNullOrEmpty(Recording)) return;
        Directory.CreateDirectory(Recording);
        File.WriteAllText(Path.Combine(Recording, name), text);
    }

    internal static void FailAfterRecording() =>
        Assert.True(string.IsNullOrEmpty(Recording), $"Gravado em {Recording}. Isto não é uma verificação: rode de novo sem {RecordVariable}.");

    internal static async Task<string> CaptureAsync(RecordCase item, string folder)
    {
        await using var broll = new SequenceBrollInputs();
        await using var graphics = new SequenceGraphicsInputs();
        foreach (var media in (item.Document.Broll?.Items ?? []).Select(placement => placement.Asset.Media).DistinctBy(media => media.Sha256))
            broll.Add(media, Open($"broll-{media.Sha256[..4]}.{media.Extension}"));
        foreach (var overlay in (item.Document.Graphics?.Items ?? []).Select(placement => placement.Overlay).DistinctBy(overlay => overlay.Sha256))
            graphics.Add(overlay, Open($"grafico-{overlay.Sha256[..4]}.mov"));
        var plan = new SequenceRenderPlan(item.Document, item.Edits, new SequenceFonts(), broll, graphics);
        var sections = new List<(string Name, string Text)>();
        foreach (var window in item.Windows)
        {
            var work = Directory.CreateDirectory(Path.Combine(folder, window.Name)).FullName;
            var parts = item.Prepare is { } prepare ? Compiled(prepare(plan, folder), window) : await CaptureAsync(plan, window, work);
            foreach (var (name, text) in parts) sections.Add(($"{window.Name} / {name}", Neutral(text)));
        }
        return string.Concat(sections.Select(section => $"{Heading}{section.Name}\n{section.Text}\n"));

        FileStream Open(string name)
        {
            var path = Path.Combine(folder, name);
            if (!File.Exists(path)) File.WriteAllText(path, name);
            return File.OpenRead(path);
        }

        // Only the temporary folder and the separator of this system. Everything else is compared as it is.
        string Neutral(string text) => LocalPath().Replace(text.Replace(folder, "<pasta>", StringComparison.Ordinal),
            path => path.Value.Replace('\\', '/'));
    }

    private static List<(string Name, string Text)> Compiled(SequenceRenderPlan plan, RecordWindow window)
    {
        var spec = new SequenceReviewRequest(SequenceReviewRequest.Contract, 1, new Guid(1, 0, 0, new byte[8]), window.Mode, window.Start, window.End,
            window.Board, window.Track, window.Item, null).Resolve(plan.Document, null);
        var files = new List<GradeFile>();
        var (arguments, graph) = window.Mode == "board" ? plan.CompileStills("fonte.mp4", spec.Frames, "tile=5x1", ["-frames:v", "1", "prancha.png"], files)
            : plan.Compile("fonte.mp4", spec, "saida", video: true, audio: window.Mode != "frame", measure: false, image: window.Mode == "frame", wave: false, grades: files);
        return [("argumentos", string.Join('\n', arguments)), ("grafo", graph),
            ("tabelas", string.Join('\n', files.Select(file => $"{file.Name} {file.Size} {file.Bytes} [{string.Join(' ', file.Clocks)}]")))];
    }

    private static async Task<List<(string Name, string Text)>> CaptureAsync(SequenceRenderPlan plan, RecordWindow window, string work)
    {
        var mode = window.Mode is RecordWindow.Source or RecordWindow.Measuring ? "segment" : window.Mode;
        var spec = new SequenceReviewRequest(SequenceReviewRequest.Contract, 1, new Guid(1, 0, 0, new byte[8]), mode, window.Start, window.End,
            window.Board, window.Track, window.Item, null).Resolve(plan.Document, null);
        var runner = new Recorder(spec, plan.Document.Geometry);
        var renderer = new SequenceReviewRenderer(runner);
        switch (window.Mode)
        {
            case RecordWindow.Measuring:
                return [("sequence.ass", Lines(plan.Text(spec, measuring: true).Render()))];
            // These two feed their result to a measurement of pixels, so only their own compilation is written down.
            case "qc" or RecordWindow.Source:
                var (arguments, graph) = plan.Compile("fonte.mp4", spec, "saida.mp4", video: true, audio: window.Mode == "qc",
                    measure: window.Mode == "qc", image: false, wave: false, sourceVideo: window.Mode == RecordWindow.Source);
                return [("argumentos", string.Join('\n', arguments)), ("grafo", graph)];
            case SequenceReviewRequest.AudioRecoveryMode:
                await renderer.RecoverAudioAsync(plan, spec, Guid.Empty, "assinatura", "fonte.mp4", work,
                    Directory.CreateDirectory(Path.Combine(work, "publicado")).FullName, _ => Task.CompletedTask, default);
                break;
            default:
                await renderer.RenderAsync(plan, null, spec, "fonte.mp4", work, _ => Task.CompletedTask, default);
                break;
        }
        return runner.Calls;
    }

    // StringBuilder.AppendLine writes the line ending of the system; libass reads both the same way.
    private static string Lines(string text) => text.Replace("\r\n", "\n", StringComparison.Ordinal);

    /// <summary>Keeps each FFmpeg command with the files it names, and answers what the production checks expect.</summary>
    private sealed class Recorder(SequenceReviewSpec spec, SequenceGeometry screen) : IExternalProcessRunner
    {
        internal List<(string Name, string Text)> Calls { get; } = [];
        private int commands;

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            RunAsync(executable, arguments.Skip(FfmpegProgress.Arguments.Length), ct, workingDirectory, timeout);     // how it is followed is not what it draws

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            if (executable == "ffprobe") return new(0, Probe(list[^1]), "");
            Assert.Equal("ffmpeg", executable);
            var suffix = ++commands == 1 ? "" : $" {commands}";
            Calls.Add(($"argumentos{suffix}", string.Join('\n', list)));
            var at = Array.IndexOf(list, "-/filter_complex");
            if (at >= 0)
            {
                var graph = await File.ReadAllTextAsync(Path.Combine(workingDirectory!, list[at + 1]), ct);
                Calls.Add(($"grafo{suffix}", graph));
                foreach (var name in SubtitleFile().Matches(graph).Select(match => match.Groups[1].Value).Distinct())
                    Calls.Add(($"{name}{suffix}", Lines(await File.ReadAllTextAsync(Path.Combine(workingDirectory!, name), ct))));
            }
            foreach (var wave in list.Where(argument => argument.EndsWith(".wav", StringComparison.Ordinal)))
                await File.WriteAllTextAsync(Path.Combine(workingDirectory!, wave), "som", ct);
            return new(0, "", "");
        }

        private string Probe(string name)
        {
            var frames = spec.EndFrame - spec.StartFrame;
            var seconds = ((double)frames / SequenceRenderPlan.Fps).ToString("R", CultureInfo.InvariantCulture);
            var video = $"\"width\":{screen.Width},\"height\":{screen.Height},\"nb_frames\":\"{frames}\"";
            var sound = $"\"sample_rate\":\"{SequenceRenderPlan.SampleRate}\",\"start_time\":\"0\",\"duration\":\"{seconds}\"";
            return "{\"streams\":[" + Path.GetExtension(name) switch
            {
                ".png" => $$"""{"codec_type":"video","codec_name":"png",{{video}}}""",
                ".wav" => $$"""{"codec_type":"audio","codec_name":"pcm_s16le",{{sound}}}""",
                _ => $$"""{"codec_type":"video","codec_name":"h264",{{video}},"start_time":"0","duration":"{{seconds}}"},{"codec_type":"audio","codec_name":"aac",{{sound}}}"""
            } + "]}";
        }
    }

    /// <summary>What changed, by window, part and line. For the graph, also the segment whose picture or sound the line makes.</summary>
    internal static List<string> Differences(string recorded, string now, SequenceDocument document)
    {
        var (before, after) = (Sections(recorded), Sections(now));
        var result = new List<string>();
        foreach (var name in before.Keys.Union(after.Keys))
        {
            if (!before.TryGetValue(name, out var old)) { result.Add($"{name}: não existia no registro."); continue; }
            if (!after.TryGetValue(name, out var current)) { result.Add($"{name}: existe no registro e não sai mais."); continue; }
            if (old.SequenceEqual(current)) continue;
            var changed = Enumerable.Range(0, Math.Max(old.Length, current.Length))
                .Where(index => old.ElementAtOrDefault(index) != current.ElementAtOrDefault(index)).ToArray();
            var text = new StringBuilder($"{name}: {changed.Length} de {old.Length} linhas mudaram.");
            foreach (var index in changed.Take(ShownLines))
            {
                var (was, isNow) = (old.ElementAtOrDefault(index) ?? "", current.ElementAtOrDefault(index) ?? "");
                var column = was.Zip(isNow).TakeWhile(pair => pair.First == pair.Second).Count();
                text.Append($"\n    linha {index + 1}, coluna {column + 1}{Owner(old, index)}")
                    .Append($"\n      registro: {Around(was, column)}\n      agora:    {Around(isNow, column)}");
            }
            result.Add(text.ToString());
        }
        return result;

        // Captions carry the time of the sequence, and every branch of the graph starts at the decoder with the source clock of its item, and its labels share one number.
        string Owner(string[] lines, int index)
        {
            if (index < lines.Length && DialogueLine().Match(lines[index]) is { Success: true } dialogue)
            {
                // The time is rounded down to a hundredth, a third of a frame.
                var time = TimeSpan.Parse(dialogue.Groups[1].Value, CultureInfo.InvariantCulture);
                var frame = (long)((time.TotalSeconds + .01) * SequenceRenderPlan.Fps);
                return $", aos {dialogue.Groups[1].Value}" + Named(document.Segments.Where(segment => segment.StartFrame <= frame && frame < segment.EndFrame)
                    .Select(segment => segment.Label));
            }
            var number = index < lines.Length ? BranchLabel().Match(lines[index]).Groups[1].Value : "";
            if (number.Length == 0) return "";
            var decoder = lines.FirstOrDefault(line => DecoderLine().Match(line) is { Success: true } match && match.Groups["branch"].Value == number);
            if (decoder is null) return "";
            var match = DecoderLine().Match(decoder);
            var end = match.Groups["end"].Value;
            var stream = document.Source.Streams.Single(item => item.Index == int.Parse(match.Groups["stream"].Value, CultureInfo.InvariantCulture));
            return Named(document.Tracks.SelectMany(track => track.Items).Where(item => item.Source is { } range && range.StreamIndex == stream.Index &&
                    Clock(range.EndPts) == end)
                .Select(item => document.Segments.Single(segment => segment.Id == item.SegmentId).Label));

            static string Named(IEnumerable<string> labels) => labels.Distinct().ToArray() is { Length: > 0 } owners
                ? $", trecho {string.Join(" ou ", owners.Select(label => $"«{label}»"))}" : "";

            // The graph cuts the sound on samples of the source and the picture on its PTS.
            string Clock(long pts) => (stream.Kind == "video" ? pts : new SequenceRate(stream.SampleRate!.Value, 1).CeilingUnitsAt(
                new SequenceRate(stream.TimeBase.Denominator, stream.TimeBase.Numerator).SecondsFor(pts))).ToString(CultureInfo.InvariantCulture);
        }
    }

    /// <summary>The first value of the document that is not the recorded one, by its path.</summary>
    internal static string? DocumentDifference(string recorded, string now)
    {
        if (recorded == now) return null;
        using var before = JsonDocument.Parse(recorded);
        using var after = JsonDocument.Parse(now);
        return $"documento: {Compare(before.RootElement, after.RootElement, "$") ?? "mesmos valores, escritos de outro jeito."}";

        static string? Compare(JsonElement was, JsonElement isNow, string path)
        {
            if (was.ValueKind != isNow.ValueKind) return Say(was, isNow, path);
            if (was.ValueKind == JsonValueKind.Object)
            {
                var (old, current) = (was.EnumerateObject().ToArray(), isNow.EnumerateObject().ToArray());
                if (!old.Select(member => member.Name).SequenceEqual(current.Select(member => member.Name)))
                    return $"{path}: campos no registro [{string.Join(", ", old.Select(member => member.Name))}], agora [{string.Join(", ", current.Select(member => member.Name))}]";
                return old.Zip(current).Select(pair => Compare(pair.First.Value, pair.Second.Value, $"{path}.{pair.First.Name}")).FirstOrDefault(found => found is not null);
            }
            if (was.ValueKind == JsonValueKind.Array)
                return was.GetArrayLength() != isNow.GetArrayLength() ? $"{path}: {was.GetArrayLength()} itens no registro, agora {isNow.GetArrayLength()}"
                    : was.EnumerateArray().Zip(isNow.EnumerateArray()).Select((pair, index) => Compare(pair.First, pair.Second, $"{path}[{index}]")).FirstOrDefault(found => found is not null);
            return was.GetRawText() == isNow.GetRawText() ? null : Say(was, isNow, path);
        }

        static string Say(JsonElement was, JsonElement isNow, string path) =>
            $"{path}: registro {Around(was.GetRawText(), 0)}, agora {Around(isNow.GetRawText(), 0)}";
    }

    /// <summary>The widths the word captions were laid out with, in units that do not depend on the file or its folder.</summary>
    internal static string Fonts()
    {
        var fonts = new SequenceFonts();
        const string letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÁÃÇÉÍÓÕÚáãçéíóõú0123456789 .,!?";
        return string.Join('\n', new[] { "sans", "serif", "mono", "Arial" }.SelectMany(name => new[] { null, SequenceFinishing.HeavyWeight }.Select(weight =>
        {
            var font = fonts.Resolve(new(Font: name, Weight: weight));
            var file = name == "Arial" && weight is null ? InstalledFonts.BoldFile(name) : font.File;
            var metrics = FontMetrics.Load(file);
            return $"{name} {weight ?? "bold"}: {font.Family}, " + (metrics is null ? "sem medida" : string.Join(' ', letters.Select(letter =>
                metrics.Width(letter.ToString(), 1000, 0)?.ToString("0.###", CultureInfo.InvariantCulture) ?? "-")));
        }))) + "\n";
    }

    private static Dictionary<string, string[]> Sections(string text) => text.Split(Heading, StringSplitOptions.RemoveEmptyEntries)
        .Select(part => part.Split('\n')).ToDictionary(lines => lines[0], lines => lines[1..^1], StringComparer.Ordinal);

    private static string Around(string text, int column)
    {
        var from = Math.Max(0, Math.Min(column, text.Length) - ShownCharacters / 3);
        var to = Math.Min(text.Length, from + ShownCharacters);
        return $"{(from > 0 ? "…" : "")}{text[from..to]}{(to < text.Length ? "…" : "")}";
    }

    [GeneratedRegex(@"<pasta>[^\s'\]]*")] private static partial Regex LocalPath();
    [GeneratedRegex(@"subtitles=([a-z]+\.ass)")] private static partial Regex SubtitleFile();
    [GeneratedRegex(@"^Dialogue: \d+,([\d:.]+),")] private static partial Regex DialogueLine();
    [GeneratedRegex(@"\[(?:raw|bg|fg|b|f|layer|sound)(\d+)\]")] private static partial Regex BranchLabel();
    [GeneratedRegex(@"^\[\d+:(?<stream>\d+)\].*?(?:(?<audio>atrim=start_pts=\d+:end_pts=(?<end>\d+))|trim=end_pts=(?<end>\d+)).*\[(?:raw|sound)(?<branch>\d+)\];?$")]
    private static partial Regex DecoderLine();
}
