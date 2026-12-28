using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Services.Narration;

/// <summary>A pass whose output was refused before the one that was published (<c>ModelConfigurationJson.refused</c>).</summary>
public sealed record RefusedTranscription(
    string Model, [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Sequential, string Reason);

/// <summary>
/// The Whisper models faster-whisper finds on this machine without the network: the snapshot folders of the Hugging Face
/// cache. The narration only offers itself a larger model that is already here; nothing downloads one.
/// </summary>
public static class InstalledWhisper
{
    private static readonly string[] Files = ["model.bin", "config.json", "tokenizer.json"];

    public static bool Has(string model) => Has(CacheFolder(), model);

    public static bool Has(string cache, string model)
    {
        var snapshots = Path.Combine(cache, $"models--Systran--faster-whisper-{model}", "snapshots");
        try
        {
            // An interrupted download leaves a snapshot without the weights.
            return Directory.Exists(snapshots) && Directory.EnumerateDirectories(snapshots)
                .Any(snapshot => Files.All(file => File.Exists(Path.Combine(snapshot, file))));
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return false; }
    }

    /// <summary>The places huggingface_hub looks at, in its order.</summary>
    private static string CacheFolder()
    {
        foreach (var name in new[] { "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE" })
        {
            if (Environment.GetEnvironmentVariable(name) is { Length: > 0 } folder) return folder;
        }
        if (Environment.GetEnvironmentVariable("HF_HOME") is { Length: > 0 } home) return Path.Combine(home, "hub");
        var cache = Environment.GetEnvironmentVariable("XDG_CACHE_HOME") is { Length: > 0 } xdg ? xdg
            : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".cache");
        return Path.Combine(cache, "huggingface", "hub");
    }
}

/// <summary>
/// The pass that says what the voice said, beside a transcript made with the script as the hint (<c>ModelConfigurationJson.check</c>).
/// Without <paramref name="JsonPath"/> no pass was valid, and <paramref name="Refused"/> says why.
/// </summary>
internal sealed record RecordedSpeechCheck(
    string? Model, int? BatchSize, string? JsonPath, string? ContentHash, double DurationSeconds, int WordCount, IReadOnlyList<RefusedTranscription>? Refused);

/// <summary>
/// What tells whether the voice said the script (docs/index.html#transcricao): the words of a pass without a hint. When
/// <paramref name="Status"/> is <see cref="Unchecked"/> there is none, nothing may say the speech is right, and
/// <paramref name="Reason"/> says why.
/// </summary>
public sealed record NarrationSpeechCheck(string Status,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Model,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Reason,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<NarrationTranscriptWord>? Words)
{
    public const string Checked = "checked";
    public const string Unchecked = "unchecked";

    internal static NarrationSpeechCheck Missing(string reason) => new(Unchecked, null, reason, null);
}

public sealed partial class NarrationService
{
    private const string CheckFolder = "check";

    /// <summary>
    /// The transcript of a narration, and beside it, when it had the script as a hint, the pass that checks the voice. That one never
    /// costs the transcript: without it, the speech is only «not checked».
    /// </summary>
    private async Task<NarrationTranscript> TranscribeUntilValidAsync(Guid jobId, TranscribedAudio source, string audioPath, string language,
        IReadOnlyList<SpokenParagraph> script, Guid transcriptId, string relativeFolder, CancellationToken ct)
    {
        var engine = transcriber ?? throw new InvalidOperationException("A transcrição de narração não está configurada nesta API.");
        IReadOnlyList<WhisperSelection> attempts = [.. engine.Attempts(language, [.. script.Select(paragraph => paragraph.Text)])
            .Select(attempt => attempt.Hint is null ? attempt : attempt with { Stretches = script })];
        var (transcript, refused) = await HearAsync(engine, jobId, source, audioPath, attempts, relativeFolder,
            new(5, attempts.Any(attempt => attempt.Hint is not null) ? 60 : 90), ct);
        if (transcript is null)
            throw refused.Count == 1 ? new InvalidDataException(refused[0].Reason) : new InvalidDataException(
                $"Nenhuma das {refused.Count} tentativas do Whisper deu uma transcrição válida: "
                + string.Join(" · ", refused.Select(item => $"{item.Model}{(item.Sequential ? " em sequência" : "")}: {item.Reason}")));
        RecordedSpeechCheck? check = null;
        if (WhisperNarrationTranscriber.ChecksFor(transcript.Whisper) is { Count: > 0 } checks)
        {
            var (heard, missed) = await HearAsync(engine, jobId, source, audioPath, checks, Path.Combine(relativeFolder, CheckFolder), new(60, 90), ct);
            // The hint may also make Whisper skip whole stretches. Then the pass without it is the better transcript, and its own check.
            if (heard is not null && ScriptSpelling.DifferentWords(script, heard.Words) is var plain
                && ScriptSpelling.DifferentWords(script, transcript.Words) is var hinted && hinted > plain)
            {
                refused = [.. refused, new(transcript.Model, transcript.Whisper.Sequential,
                    $"Com o roteiro como pista, {hinted} palavras saíram diferentes dele; sem a pista, {plain}."), .. missed];
                transcript = heard;
            }
            else check = new(heard?.Model, heard?.Processing?.BatchSize, heard?.JsonPath, heard?.ContentHash, heard?.DurationSeconds ?? 0, heard?.WordCount ?? 0,
                missed.Count > 0 ? missed : null);
        }
        return new NarrationTranscript
        {
            Id = transcriptId, ProductionProjectId = source.ProductionProjectId, NarrationRevisionId = source.Id,
            SourceSha256 = source.Sha256, SchemaVersion = TranscriptSchema, ContentHash = transcript.ContentHash,
            JsonPath = transcript.JsonPath, SrtPath = transcript.SrtPath, Language = transcript.Whisper.Language, Model = transcript.Model,
            ModelConfigurationJson = JsonSerializer.Serialize(new
            {
                model = transcript.Model, language = transcript.Whisper.Language, device = transcript.Processing?.Device,
                computeType = transcript.Processing?.ComputeType, cpuThreads = transcript.Processing?.CpuThreads,
                batchSize = transcript.Processing?.BatchSize, sequential = transcript.Whisper.Sequential ? true : (bool?)null, hint = transcript.Whisper.Hint,
                refused = refused.Count > 0 ? refused : null, check,
            }, ModelConfigurationJson),
            DurationSeconds = transcript.DurationSeconds, WordCount = transcript.WordCount, CreatedAt = timeProvider.GetUtcNow(),
        };
    }

    /// <summary>
    /// Runs Whisper until an output passes the validation. Output that fails it is never repaired: its files are deleted, the reason is
    /// kept, and the next attempt runs from the same WAV. Returns no pass when every attempt failed.
    /// </summary>
    private async Task<(WhisperPass? Pass, IReadOnlyList<RefusedTranscription> Refused)> HearAsync(INarrationTranscriber engine, Guid jobId,
        TranscribedAudio source, string audioPath, IReadOnlyList<WhisperSelection> attempts, string relativeFolder, ProgressPart part, CancellationToken ct)
    {
        if (attempts.Count == 0) throw new InvalidOperationException("O Whisper da narração não ofereceu nenhuma tentativa.");
        var folder = paths.SafeUnderRoot(Path.Combine(paths.Root, relativeFolder));
        var refused = new List<RefusedTranscription>();
        string? missing = null;
        foreach (var whisper in attempts)
        {
            // Without the hint, or in another mode, a model that is not on this machine is missing all the same.
            if (whisper.Model == missing) continue;
            try
            {
                var (json, srt) = await RunWithProgressAsync(jobId,
                    (report, token) => engine.TranscribeAsync(audioPath, folder, whisper, report, token), part, ct);
                return (await InspectPassAsync(source, whisper, relativeFolder, json, srt, ct), refused);
            }
            // A worker that did not finish counts too: the larger model may not fit in the memory of this machine.
            catch (Exception error) when (error is InvalidDataException or ProcessFailedException)
            {
                var notInstalled = error is ProcessFailedException { Result.ExitCode: WhisperSelection.ModelNotInstalled };
                if (notInstalled) missing = whisper.Model;
                refused.Add(new(whisper.Model, whisper.Sequential, notInstalled ? whisper.NotInstalledMessage : error.Message));
                if (Directory.Exists(folder)) Directory.Delete(folder, recursive: true);
            }
        }
        return (null, refused);
    }

    /// <summary>What <see cref="SpeechCheckAsync"/> answers by the record alone: the file of the pass is not opened for a status.</summary>
    private static bool HasSpeechCheck(NarrationTranscript row)
    {
        using var document = JsonDocument.Parse(row.ModelConfigurationJson);
        return !document.RootElement.TryGetProperty("hint", out _)
            || (document.RootElement.TryGetProperty("check", out var recorded)
                && recorded.Deserialize<RecordedSpeechCheck>(ProductionJson.Options) is { JsonPath: not null, ContentHash: not null });
    }

    /// <summary>What checks the voice of a transcript. A transcript made without a hint, as all the older ones, checks itself.</summary>
    private async Task<NarrationSpeechCheck> SpeechCheckAsync(NarrationTranscript row, IReadOnlyList<NarrationTranscriptWord> words, CancellationToken ct)
    {
        using var document = JsonDocument.Parse(row.ModelConfigurationJson);
        if (!document.RootElement.TryGetProperty("hint", out _))
            return new(NarrationSpeechCheck.Checked, row.Model, null, words);
        if (!document.RootElement.TryGetProperty("check", out var recorded)
            || recorded.Deserialize<RecordedSpeechCheck>(ProductionJson.Options) is not { } check)
            return NarrationSpeechCheck.Missing("A transcrição foi feita com o roteiro como pista e não tem a passada sem pista.");
        if (check is not { JsonPath: { } path, ContentHash: { } hash })
            return NarrationSpeechCheck.Missing("A passada sem pista falhou: "
                + string.Join(" · ", (check.Refused ?? []).Select(item => $"{item.Model}: {item.Reason}")));
        try
        {
            return new(NarrationSpeechCheck.Checked, check.Model, null,
                await ReadWordsAsync(PassSource(path, check.DurationSeconds, check.WordCount, hash), ct));
        }
        catch (TranscriptValidationException error)
        {
            return NarrationSpeechCheck.Missing($"A passada sem pista não pôde ser lida: {error.Message}");
        }
    }

    /// <summary>The refused passes a transcript records, or null when the first one was good.</summary>
    private static IReadOnlyList<RefusedTranscription>? Refused(NarrationTranscript row)
    {
        using var document = JsonDocument.Parse(row.ModelConfigurationJson);
        return document.RootElement.TryGetProperty("refused", out var refused)
            ? refused.Deserialize<RefusedTranscription[]>(ProductionJson.Options) : null;
    }

    /// <summary>One Whisper output that passed the validation. Paths are relative to the data root.</summary>
    private sealed record WhisperPass(WhisperSelection Whisper, TranscriptProcessing? Processing, string JsonPath, string SrtPath, string ContentHash,
        double DurationSeconds, int WordCount)
    {
        public IReadOnlyList<TranscriptWordSnapshot> Words { get; init; } = [];
        public string Model => Processing?.Model ?? Whisper.Model;
    }

    /// <summary>The part of the job's 0–100 that one step fills.</summary>
    private readonly record struct ProgressPart(int From, int To);
}
