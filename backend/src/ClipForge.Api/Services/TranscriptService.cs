using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClipForge.Api.Services;

public sealed class TranscriptService(IExternalProcessRunner runner, AppPaths paths, IConfiguration configuration)
{
    public async Task<(string Json, string Srt)> TranscribeAsync(string audioPath, string outputDirectory, CancellationToken ct,
        Action<TranscriptionProgress>? onProgress = null)
    {
        Directory.CreateDirectory(outputDirectory);
        var configuredPython = configuration["Worker:PythonExecutable"] ?? "python";
        var repositoryRoot = Directory.GetParent(paths.Root)?.FullName ?? Environment.CurrentDirectory;
        var python = Path.IsPathRooted(configuredPython) || configuredPython == "python"
            ? configuredPython
            : Path.GetFullPath(Path.Combine(repositoryRoot, configuredPython));
        var model = configuration["Worker:WhisperModel"] ?? "small";
        var language = configuration["Worker:Language"] ?? "en";
        var cpuThreads = configuration.GetValue("Worker:CpuThreads", Math.Max(1, Environment.ProcessorCount - 2));
        var batchSize = configuration.GetValue("Worker:BatchSize", 8);
        var hotwords = configuration["Worker:Hotwords"] ?? "";
        await runner.RunStreamingAsync(python, [paths.WorkerScript, "--audio", audioPath, "--output-dir", outputDirectory,
            "--model", model, "--device", "cpu", "--compute-type", "int8", "--language", language,
            "--cpu-threads", cpuThreads.ToString(CultureInfo.InvariantCulture), "--batch-size", batchSize.ToString(CultureInfo.InvariantCulture),
            "--hotwords", hotwords], line =>
            {
                if (TryParseProgress(line, out var progress)) onProgress?.Invoke(progress);
            }, null, ct, paths.RepositoryRoot, TimeSpan.FromHours(12));
        var json = Path.Combine(outputDirectory, "transcript.json"); var srt = Path.Combine(outputDirectory, "transcript.srt");
        if (!File.Exists(json) || !File.Exists(srt)) throw new InvalidOperationException("O worker não gerou os arquivos de transcrição esperados.");
        return (json, srt);
    }

    public static bool TryParseProgress(string line, out TranscriptionProgress progress)
    {
        progress = default!;
        if (string.IsNullOrWhiteSpace(line) || line[0] != '{') return false;
        try
        {
            using var document = JsonDocument.Parse(line);
            var root = document.RootElement;
            if (!root.TryGetProperty("type", out var type) || type.GetString() != "progress" ||
                !root.TryGetProperty("stage", out var stage) || !root.TryGetProperty("percent", out var percent) ||
                percent.ValueKind != JsonValueKind.Number)
                return false;
            var stageValue = stage.GetString();
            if (string.IsNullOrWhiteSpace(stageValue)) return false;
            var eta = root.TryGetProperty("etaSeconds", out var etaElement) && etaElement.TryGetInt32(out var etaValue)
                ? etaValue : (int?)null;
            progress = new(stageValue, Math.Clamp(percent.GetDouble(), 0, 100), eta);
            return true;
        }
        catch (JsonException) { return false; }
    }

    public static async Task<bool> CreateClipSrtAsync(string transcriptJson, string outputSrt, double clipStart, double clipEnd, CancellationToken ct)
    {
        var captions = await CreateClipCaptionsAsync(transcriptJson, clipStart, clipEnd, ct);
        if (captions.Count == 0) return false;
        await WriteSrtAsync(outputSrt, captions, ct);
        return true;
    }

    public static async Task<IReadOnlyList<TranscriptSegment>> CreateClipCaptionsAsync(
        string transcriptJson,
        double clipStart,
        double clipEnd,
        CancellationToken ct)
    {
        await using var stream = File.OpenRead(transcriptJson);
        var transcript = await JsonSerializer.DeserializeAsync<TranscriptDocument>(stream, new JsonSerializerOptions { PropertyNameCaseInsensitive = true }, ct);
        if (transcript?.Segments is null) return [];
        var selected = transcript.Segments.Where(s => s.End > clipStart && s.Start < clipEnd).ToArray();
        if (selected.Length == 0) return [];
        var words = selected.SelectMany(s => s.Words ?? []).Where(w => w.End > clipStart && w.Start < clipEnd)
            .Select(w => new TranscriptWord(Math.Max(0, w.Start - clipStart), Math.Min(clipEnd - clipStart, w.End - clipStart), w.Text, w.Probability))
            .OrderBy(w => w.Start).ToArray();
        IEnumerable<TranscriptSegment> captions;
        if (words.Length > 0)
            captions = BuildCaptionsFromWords(words);
        else
        {
            var shifted = selected.Select(s => new TranscriptSegment(Math.Max(0, s.Start - clipStart), Math.Min(clipEnd - clipStart, s.End - clipStart), s.Text));
            captions = shifted.SelectMany(segment => SplitForCaptions(segment));
        }
        return captions.Where(item => item.End > item.Start).ToArray();
    }

    public static Task WriteSrtAsync(string outputSrt, IEnumerable<TranscriptSegment> captions, CancellationToken ct) =>
        File.WriteAllTextAsync(outputSrt, BuildSrt(captions), new UTF8Encoding(false), ct);

    public static string BuildSrt(IEnumerable<TranscriptSegment> segments)
    {
        var builder = new StringBuilder(); var index = 1;
        foreach (var segment in segments.Where(s => s.End > s.Start))
        {
            builder.AppendLine((index++).ToString(CultureInfo.InvariantCulture));
            builder.Append(FormatSrtTime(segment.Start)).Append(" --> ").AppendLine(FormatSrtTime(segment.End));
            builder.AppendLine(segment.Text.Trim()).AppendLine();
        }
        return builder.ToString();
    }

    public static IEnumerable<TranscriptSegment> BuildCaptionsFromWords(IEnumerable<TranscriptWord> source, int maxCharacters = 32, double maxDuration = 5, double maxGap = 1)
    {
        var words = source.OrderBy(w => w.Start).Where(w => !string.IsNullOrWhiteSpace(w.Text)).ToArray();
        var current = new List<TranscriptWord>();
        foreach (var word in words)
        {
            var candidate = JoinWords(current.Append(word));
            var duration = current.Count == 0 ? 0 : word.End - current[0].Start;
            var gap = current.Count == 0 ? 0 : word.Start - current[^1].End;
            var attachesToPrevious = ",.;:!?%)]}’'-".Contains(word.Text.TrimStart().FirstOrDefault());
            if (current.Count > 0 && !attachesToPrevious && (candidate.Length > maxCharacters || duration > maxDuration || gap > maxGap))
            {
                yield return new TranscriptSegment(current[0].Start, current[^1].End, JoinWords(current));
                current.Clear();
            }
            current.Add(word);
        }
        if (current.Count > 0)
            yield return new TranscriptSegment(current[0].Start, current[^1].End, JoinWords(current));
    }

    public static string JoinWords(IEnumerable<TranscriptWord> words)
    {
        var text = string.Join(' ', words.Select(w => w.Text.Trim()));
        text = Regex.Replace(text, @"\s+([,.;:!?%\)\]\}])", "$1");
        text = Regex.Replace(text, @"([\(\[\{\$£€])\s+", "$1");
        return Regex.Replace(text, @"\s*([-’'])\s*", "$1");
    }

    public static IEnumerable<TranscriptSegment> SplitForCaptions(TranscriptSegment segment, int maxCharacters = 32, double maxDuration = 5)
    {
        var words = segment.Text.Split(' ', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (words.Length == 0) yield break;
        var groups = new List<string>(); var current = new StringBuilder();
        foreach (var word in words)
        {
            if (current.Length > 0 && current.Length + 1 + word.Length > maxCharacters)
            {
                groups.Add(current.ToString()); current.Clear();
            }
            if (current.Length > 0) current.Append(' ');
            current.Append(word);
        }
        if (current.Length > 0) groups.Add(current.ToString());
        var originalDuration = Math.Max(0, segment.End - segment.Start);
        var duration = Math.Min(originalDuration, groups.Count * maxDuration);
        var totalCharacters = groups.Sum(g => g.Length); var cursor = segment.Start;
        for (var i = 0; i < groups.Count; i++)
        {
            var end = i == groups.Count - 1 ? Math.Min(segment.End, segment.Start + duration) : cursor + duration * groups[i].Length / totalCharacters;
            end = Math.Min(end, cursor + maxDuration);
            yield return new TranscriptSegment(cursor, end, groups[i]); cursor = end;
        }
    }
    public static string FormatSrtTime(double seconds)
    {
        var time = TimeSpan.FromMilliseconds(Math.Max(0, Math.Round(seconds * 1000)));
        return $"{(int)time.TotalHours:00}:{time.Minutes:00}:{time.Seconds:00},{time.Milliseconds:000}";
    }
}

public sealed record TranscriptionProgress(string Stage, double Percent, int? EtaSeconds);

public sealed record TranscriptDocument(string? Language, double Duration, List<TranscriptSegment> Segments, bool WordTimestamps = false, TranscriptProcessing? Processing = null);
public sealed record TranscriptSegment(double Start, double End, string Text, List<TranscriptWord>? Words = null);
public sealed record TranscriptWord(double Start, double End, string Text, double Probability = 1);
public sealed record TranscriptProcessing(string? Model, string? Device, string? ComputeType, int? CpuThreads, int? BatchSize);
