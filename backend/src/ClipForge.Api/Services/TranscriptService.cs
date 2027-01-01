using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using ClipForge.Api.Models;
using ClipForge.Core.Editing;
using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Services;

public sealed class TranscriptService(IExternalProcessRunner runner, AppPaths paths, IConfiguration configuration)
{
    /// <summary>Model and language of the media pipeline (Worker:WhisperModel, Worker:Language).</summary>
    public WhisperSelection DefaultWhisper => DefaultWhisperFrom(configuration);

    public static WhisperSelection DefaultWhisperFrom(IConfiguration configuration) =>
        new(configuration["Worker:WhisperModel"] ?? "small", configuration["Worker:Language"] ?? "en");

    /// <param name="whisper">Model and language for this pass; null keeps the media pipeline's <see cref="DefaultWhisper"/>.
    /// A narration passes its own (pt-BR needs the multilingual model), and so does a project with names or with pieces to hear again.</param>
    public async Task<(string Json, string Srt)> TranscribeAsync(string audioPath, string outputDirectory, CancellationToken ct,
        Action<TranscriptionProgress>? onProgress = null, WhisperSelection? whisper = null)
    {
        Directory.CreateDirectory(outputDirectory);
        var configuredPython = configuration["Worker:PythonExecutable"] ?? "python";
        var repositoryRoot = Directory.GetParent(paths.Root)?.FullName ?? Environment.CurrentDirectory;
        var python = Path.IsPathRooted(configuredPython) || configuredPython == "python"
            ? configuredPython
            : Path.GetFullPath(Path.Combine(repositoryRoot, configuredPython));
        var pass = whisper ?? DefaultWhisper;
        var cpuThreads = configuration.GetValue("Worker:CpuThreads", Math.Max(1, Environment.ProcessorCount - 2));
        var batchSize = Math.Min(configuration.GetValue("Worker:BatchSize", 8), pass.MostWindows ?? int.MaxValue);
        var hotwords = pass.Unprompted ? "" : string.Join(", ", new[] { configuration["Worker:Hotwords"], pass.Stretches is { Count: > 0 } ? null : pass.Hint }.Where(words => !string.IsNullOrWhiteSpace(words)));
        string[] stretches = [];
        if (pass.Stretches is { Count: > 0 })
        {
            // Only in a file: Windows refuses to start a process whose command line has the script of half an hour of narration.
            var file = Path.Combine(outputDirectory, "hints.json");
            await File.WriteAllTextAsync(file, JsonSerializer.Serialize(
                pass.Stretches.Select(stretch => new { text = stretch.Text, start = stretch.StartSeconds, end = stretch.EndSeconds })), ct);
            stretches = ["--hint-stretches", file];
        }
        if (pass.Retake is { } retake)
        {
            var file = Path.Combine(outputDirectory, "retake.json");
            await File.WriteAllTextAsync(file, JsonSerializer.Serialize(new { transcript = retake.TranscriptJson,
                pieces = retake.Pieces.Select(piece => new { start = piece.StartSeconds, end = piece.EndSeconds }) }), ct);
            stretches = [.. stretches, "--retake", file];
        }
        string[] options = [.. pass.Recording ? ["--recording"] : Array.Empty<string>(), .. pass.Names is { Count: > 0 } ? ["--names", string.Join(", ", pass.Names)] : Array.Empty<string>(),
            .. pass.Sequential ? ["--sequential"] : Array.Empty<string>(), .. pass.LocalOnly ? ["--local-files-only"] : Array.Empty<string>(), .. stretches];
        await runner.RunStreamingAsync(python, [paths.WorkerScript, "--audio", audioPath, "--output-dir", outputDirectory,
            "--model", pass.Model, "--device", "cpu", "--compute-type", "int8", "--language", pass.Language,
            "--cpu-threads", cpuThreads.ToString(CultureInfo.InvariantCulture), "--batch-size", batchSize.ToString(CultureInfo.InvariantCulture),
            "--hotwords", hotwords, .. options], line =>
            {
                if (TryParseProgress(line, out var progress)) onProgress?.Invoke(progress);
            }, null, ct, paths.RepositoryRoot, TimeSpan.FromHours(12));
        var json = Path.Combine(outputDirectory, "transcript.json"); var srt = Path.Combine(outputDirectory, "transcript.srt");
        if (!File.Exists(json) || !File.Exists(srt)) throw new InvalidDataException("O worker não gerou os arquivos de transcrição esperados.");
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

    public static async Task<GeneratedClipMetadata> CreateClipMetadataAsync(
        string? transcriptJson,
        double clipStart,
        double clipEnd,
        string? requestedTitle,
        CancellationToken ct)
    {
        var captions = transcriptJson is not null && File.Exists(transcriptJson)
            ? await CreateClipCaptionsAsync(transcriptJson, clipStart, clipEnd, ct)
            : [];
        var excerpt = string.Join(' ', captions.Select(item => item.Text.Trim()));
        excerpt = Regex.Replace(excerpt, @"\s+", " ").Trim();
        var title = string.IsNullOrWhiteSpace(requestedTitle) ? BuildTitle(excerpt) : requestedTitle.Trim();
        if (title.Length > 200) title = title[..200].TrimEnd();
        var description = excerpt.Length == 0
            ? $"Trecho de {FormatReadableTime(clipStart)} a {FormatReadableTime(clipEnd)}."
            : excerpt.Length <= 500 ? excerpt : excerpt[..497].TrimEnd() + "...";
        return new(title, description);
    }

    public static async Task<bool> CreateAnimatedClipAssAsync(
        string? transcriptJson,
        string outputAss,
        double clipStart,
        double clipEnd,
        int sequenceNumber,
        string title,
        CancellationToken ct,
        bool includeCaptions = true,
        string captionStyle = CaptionStyles.Karaoke,
        CaptionStyleOptions? captionStyleOptions = null,
        IReadOnlyList<EditCaptionCue>? editedCues = null,
        ClipAppearance? appearance = null)
    {
        appearance ??= ClipAppearance.Classic;
        var visualStyle = CaptionStyles.Resolve(captionStyle, captionStyleOptions);
        TranscriptDocument? transcript = null;
        if (includeCaptions && editedCues is not { Count: 0 } && transcriptJson is not null && File.Exists(transcriptJson))
        {
            try
            {
                await using var stream = File.OpenRead(transcriptJson);
                transcript = await JsonSerializer.DeserializeAsync<TranscriptDocument>(stream,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }, ct);
            }
            catch (Exception error) when (editedCues is not null && error is (IOException or UnauthorizedAccessException or JsonException))
            {
                // A lost historical transcript only disables optional word highlighting for saved cues.
            }
        }
        var words = transcript?.Segments?
            .SelectMany(segment => segment.Words ?? [])
            .Where(word => word.End > clipStart && word.Start < clipEnd && !string.IsNullOrWhiteSpace(word.Text))
            .Select(word => new TranscriptWord(
                Math.Max(0, word.Start - clipStart),
                Math.Min(clipEnd - clipStart, word.End - clipStart),
                word.Text,
                word.Probability))
            .Where(word => word.End > word.Start)
            .OrderBy(word => word.Start)
            .ToArray() ?? [];
        var captions = !includeCaptions ? []
            : editedCues is not null ? BuildEditedCaptionGroups(editedCues, words).ToArray()
            : words.Length > 0 ? BuildCaptionWordGroups(words).ToArray()
            : transcriptJson is not null && File.Exists(transcriptJson)
                ? (await CreateClipCaptionsAsync(transcriptJson, clipStart, clipEnd, ct))
                    .Select(caption => new CaptionWordGroup(caption.Start, caption.End,
                        [new TranscriptWord(caption.Start, caption.End, caption.Text)])).ToArray()
                : [];
        var duration = Math.Max(0.01, clipEnd - clipStart);
        var builder = new StringBuilder();
        builder.AppendLine("[Script Info]")
            .AppendLine("ScriptType: v4.00+")
            .AppendLine("PlayResX: 1080")
            .AppendLine("PlayResY: 1920")
            .AppendLine("ScaledBorderAndShadow: yes")
            .AppendLine("WrapStyle: 2")
            .AppendLine()
            .AppendLine("[V4+ Styles]")
            .AppendLine("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding")
            .Append("Style: Caption,").Append(visualStyle.FontName).Append(',').Append(visualStyle.FontSize).Append(',')
            .Append(CaptionStyles.ToAssColor(visualStyle.HighlightColor)).Append(',')
            .Append(CaptionStyles.ToAssColor(visualStyle.TextColor))
            .Append(",&H90000000,&H78000000,-1,0,0,0,100,100,0,0,").Append(visualStyle.BorderStyle).Append(',')
            .Append(visualStyle.Outline).Append(",1,2,70,70,365,1").AppendLine()
            .AppendLine("Style: Title,Arial,42,&H00FFFFFF,&H00FFFFFF,&H80000000,&H70000000,-1,0,0,0,100,100,0,0,3,2,0,8,90,90,150,1")
            .AppendLine("Style: Badge,Arial,34,&H00101010,&H00101010,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1")
            .AppendLine()
            .AppendLine("[Events]")
            .AppendLine("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text");

        var introEnd = Math.Min(duration, 4.5);
        var safeTitle = FormatAssTitle(title);
        if (appearance.ShowTitle)
            builder.Append("Dialogue: 2,").Append(FormatAssTime(0)).Append(',').Append(FormatAssTime(introEnd))
                .Append(",Title,,0,0,0,,{\\fad(180,350)\\move(540,115,540,155,0,350)\\fscx92\\fscy92\\t(0,300,\\fscx100\\fscy100)}")
                .AppendLine(safeTitle);
        if (appearance.ShowNumber)
        {
            builder.Append("Dialogue: 3,").Append(FormatAssTime(0)).Append(',').Append(FormatAssTime(introEnd))
                .Append(",Badge,,0,0,0,,{\\an7\\pos(72,84)\\fad(120,300)\\c&H00E8FF&\\p1}m 0 0 l 148 0 148 62 0 62")
                .AppendLine();
            builder.Append("Dialogue: 4,").Append(FormatAssTime(0)).Append(',').Append(FormatAssTime(introEnd))
                .Append(",Badge,,0,0,0,,{\\an5\\pos(146,115)\\fad(120,300)\\c&H101010&}#")
                .AppendLine(Math.Max(1, sequenceNumber).ToString("00", CultureInfo.InvariantCulture));
        }

        foreach (var group in captions)
        {
            var start = FormatAssTime(group.Start);
            var end = FormatAssTime(group.End);
            if (editedCues is not null && start == end)
                end = FormatAssTime(group.Start + .01);
            builder.Append("Dialogue: 5,").Append(start).Append(',').Append(end)
                .Append(",Caption,,0,0,0,,").Append(visualStyle.Animation)
                .Append("{\\an2\\pos(540,").Append(visualStyle.PositionY).Append(")}");
            foreach (var word in group.Words)
            {
                var centiseconds = Math.Max(1, (int)Math.Round((word.End - word.Start) * 100));
                var text = visualStyle.Uppercase ? word.Text.Trim().ToUpperInvariant() : word.Text.Trim();
                builder.Append(visualStyle.HighlightWords ? "{\\kf" : "{\\k").Append(centiseconds).Append('}')
                    .Append(EscapeAssText(text)).Append(' ');
            }
            builder.AppendLine();
        }

        const int progressSteps = 40;
        for (var index = 0; appearance.ShowProgress && index < progressSteps; index++)
        {
            var start = duration * index / progressSteps;
            var end = duration * (index + 1) / progressSteps;
            var width = Math.Max(8, (int)Math.Round(1080d * (index + 1) / progressSteps));
            builder.Append("Dialogue: 1,").Append(FormatAssTime(start)).Append(',').Append(FormatAssTime(end))
                .Append(",Badge,,0,0,0,,{\\an7\\pos(0,34)\\p1\\c&H00E8FF&}m 0 0 l ")
                .Append(width).Append(" 0 ").Append(width).Append(" 9 0 9").AppendLine();
        }
        await File.WriteAllTextAsync(outputAss, builder.ToString(), new UTF8Encoding(false), ct);
        return captions.Length > 0;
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

    private static IEnumerable<CaptionWordGroup> BuildCaptionWordGroups(IReadOnlyList<TranscriptWord> words)
    {
        var current = new List<TranscriptWord>();
        foreach (var word in words)
        {
            var text = JoinWords(current.Append(word));
            var duration = current.Count == 0 ? 0 : word.End - current[0].Start;
            var gap = current.Count == 0 ? 0 : word.Start - current[^1].End;
            if (current.Count > 0 && (text.Length > 34 || duration > 3.6 || gap > .75))
            {
                yield return new(current[0].Start, current[^1].End, current.ToArray());
                current.Clear();
            }
            current.Add(word);
        }
        if (current.Count > 0) yield return new(current[0].Start, current[^1].End, current.ToArray());
    }

    private static IEnumerable<CaptionWordGroup> BuildEditedCaptionGroups(
        IReadOnlyList<EditCaptionCue> cues, IReadOnlyList<TranscriptWord> transcriptWords)
    {
        const double timestampTolerance = .001;
        foreach (var cue in cues)
        {
            var words = transcriptWords.Where(word => word.Start + timestampTolerance >= cue.StartSeconds &&
                word.End <= cue.EndSeconds + timestampTolerance).ToArray();
            // A revised cue is authoritative. Reuse official word timing only when the text and
            // both bounds match. Otherwise style the whole cue without inventing timings for words.
            var matchesTranscript = words.Length > 0 &&
                Math.Abs(words[0].Start - cue.StartSeconds) <= timestampTolerance &&
                Math.Abs(words[^1].End - cue.EndSeconds) <= timestampTolerance &&
                string.Join(' ', words.Select(word => word.Text.Trim())) == cue.Text.Trim();
            if (!matchesTranscript && cue.WordTimes == true && words.Length > 0)
            {
                yield return new(cue.StartSeconds, cue.EndSeconds, Retimed(cue, words));
                continue;
            }
            yield return new(cue.StartSeconds, cue.EndSeconds,
                matchesTranscript ? words : [new(cue.StartSeconds, cue.EndSeconds, cue.Text)]);
        }
    }

    // The changed text over the times of the words that were spoken. Karaoke counts from the start of the cue, so each word
    // lasts until the next one starts; a word that is no longer written gives its time to the one before it.
    private static TranscriptWord[] Retimed(EditCaptionCue cue, TranscriptWord[] words)
    {
        var pieces = SequenceWordCaptions.Pieces(cue.Text);
        var shown = SequenceWordCaptions.Align(words.Select(word => word.Text.Trim()).ToArray(), pieces);
        var written = words.Select((word, index) => (word.Start, Shown: shown[index])).Where(word => word.Shown != 0).ToArray();
        var result = new TranscriptWord[written.Length];
        for (int index = 0, at = 0; index < written.Length; at += written[index++].Shown)
        {
            var start = index == 0 ? cue.StartSeconds : written[index].Start;
            var end = index + 1 < written.Length ? written[index + 1].Start : cue.EndSeconds;
            result[index] = new(start, Math.Max(start, end), string.Join(' ', pieces.Skip(at).Take(written[index].Shown)));
        }
        return result;
    }

    private static string BuildTitle(string excerpt)
    {
        if (string.IsNullOrWhiteSpace(excerpt)) return "Novo corte";
        var sentence = Regex.Split(excerpt, @"(?<=[.!?])\s+")[0].Trim();
        var words = sentence.Split(' ', StringSplitOptions.RemoveEmptyEntries).Take(10);
        var title = string.Join(' ', words).Trim(' ', '.', ',', ';', ':', '!', '?');
        if (title.Length > 90) title = title[..90].TrimEnd();
        return string.IsNullOrWhiteSpace(title) ? "Novo corte" : title;
    }

    private static string FormatReadableTime(double seconds) => TimeSpan.FromSeconds(Math.Max(0, seconds)).ToString(@"hh\:mm\:ss", CultureInfo.InvariantCulture);
    private static string FormatAssTime(double seconds)
    {
        var time = TimeSpan.FromMilliseconds(Math.Max(0, Math.Round(seconds * 1000)));
        return $"{(int)time.TotalHours}:{time.Minutes:00}:{time.Seconds:00}.{time.Milliseconds / 10:00}";
    }
    private static string EscapeAssText(string value) => value.Replace("\\", "\\\\", StringComparison.Ordinal)
        .Replace("{", "\\{", StringComparison.Ordinal).Replace("}", "\\}", StringComparison.Ordinal)
        .Replace("\r", " ", StringComparison.Ordinal).Replace("\n", "\\N", StringComparison.Ordinal);

    private static string FormatAssTitle(string value)
    {
        var words = Regex.Replace(value, @"\s+", " ").Trim().Split(' ', StringSplitOptions.RemoveEmptyEntries);
        var lines = new List<string>();
        var current = new StringBuilder();
        foreach (var word in words)
        {
            if (lines.Count == 2) break;
            if (current.Length > 0 && current.Length + word.Length + 1 > 28)
            {
                lines.Add(current.ToString()); current.Clear();
                if (lines.Count == 2) break;
            }
            if (current.Length > 0) current.Append(' ');
            current.Append(word);
        }
        if (current.Length > 0 && lines.Count < 2) lines.Add(current.ToString());
        var title = string.Join("\\N", lines);
        if (words.Length > string.Join(' ', lines).Split(' ', StringSplitOptions.RemoveEmptyEntries).Length)
            title += "...";
        return EscapeAssText(title).Replace("\\\\N", "\\N", StringComparison.Ordinal);
    }

    private sealed record CaptionWordGroup(double Start, double End, IReadOnlyList<TranscriptWord> Words);
}

public sealed record TranscriptionProgress(string Stage, double Percent, int? EtaSeconds);

/// <summary>faster-whisper model name and the language passed to <c>--language</c>.</summary>
/// <param name="Sequential">One window after the other instead of the batch: slower, and its times never pass the end of the audio.</param>
/// <param name="LocalOnly">Never look for the model on the network: one that is not installed ends the worker with <see cref="ModelNotInstalled"/>.</param>
/// <param name="Hint">Words this audio is expected to have, beside the ones of Worker:Hotwords.</param>
/// <param name="Unprompted">Not even the words of Worker:Hotwords: this pass is there to say what was spoken.</param>
public sealed record WhisperSelection(string Model, string Language, bool Sequential = false, bool LocalOnly = false, string? Hint = null, bool Unprompted = false)
{
    /// <summary>
    /// The parts of <see cref="Hint"/> and when each is spoken. Whisper keeps about 220 tokens of a hint and hears the rest of a longer
    /// one badly, so the worker then gives each stretch of audio its own text.
    /// </summary>
    public IReadOnlyList<SpokenParagraph>? Stretches { get; init; }

    /// <summary>
    /// The sound is a recording, not a narration the program made: the worker joins the numbers Whisper splits and moves the words it
    /// starts before the voice (docs/index.html#transcricao). A narration never asks for it, so its transcript stays the same.
    /// </summary>
    public bool Recording { get; init; }

    /// <summary>
    /// How the names of a recording are written. They are never a <see cref="Hint"/>, with which Whisper skips speech: the worker hears the
    /// sound once more with them, and takes only the names from there.
    /// </summary>
    public IReadOnlyList<string>? Names { get; init; }

    /// <summary>Only these pieces are heard; every other word comes from a transcript that already exists.</summary>
    public WhisperRetake? Retake { get; init; }

    /// <summary>The most windows of audio the batch hears at once, when Worker:BatchSize would take too much memory.</summary>
    public int? MostWindows { get; init; }

    /// <summary>Exit code of worker/transcription/transcribe.py (MODEL_NOT_INSTALLED).</summary>
    public const int ModelNotInstalled = 3;

    /// <summary>
    /// The memory of a job of this model, when it is not the one of its row in the machine's table (measured for the small one):
    /// medium int8 took 2.6 GB with the script as the hint and 2.3 GB checking the voice, from 102 s of speech on.
    /// </summary>
    internal static double? RamMiB(string model) => model == LargerModel ? 2700 : null;

    /// <summary>The model for what the small one hears badly: a narration in Portuguese, and the pieces of a recording heard again.</summary>
    internal const string LargerModel = "medium";

    public string NotInstalledMessage => NotInstalled("a narração nunca baixa modelos sozinha");

    public string NotInstalled(string why) =>
        $"O modelo Whisper «{Model}» não está instalado neste computador, e {why}. Para instalar, com internet, rode na pasta do ClipForge: "
        + $"& .venv/Scripts/python.exe worker/transcription/install_model.py {Model}. Depois peça a transcrição de novo.";
}
public sealed record WhisperRetake(string TranscriptJson, IReadOnlyList<TranscribePiece> Pieces);
public sealed record TranscriptDocument(string? Language, double Duration, List<TranscriptSegment> Segments, bool WordTimestamps = false, TranscriptProcessing? Processing = null);
public sealed record TranscriptSegment(double Start, double End, string Text, List<TranscriptWord>? Words = null);
public sealed record TranscriptWord(double Start, double End, string Text, double Probability = 1);
public sealed record TranscriptProcessing(string? Model, string? Device, string? ComputeType, int? CpuThreads, int? BatchSize)
{
    /// <summary>The names the transcription was asked to write right, when there were any.</summary>
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? Names { get; init; }

    /// <summary>The pieces heard again after the whole video, with the model of each, in the order they were asked.</summary>
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public IReadOnlyList<TranscriptRetake>? Retakes { get; init; }
}
public sealed record TranscriptRetake(double Start, double End, string Model, int WordsBefore, int WordsAfter,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Names = null);
public sealed record GeneratedClipMetadata(string Title, string Description);
