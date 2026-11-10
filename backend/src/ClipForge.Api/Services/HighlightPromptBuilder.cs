using System.Globalization;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Services;

public sealed class HighlightPromptBuilder : IHighlightPromptBuilder
{
    public const string CurrentVersion = "highlight-v2";
    public const string CurrentRubricVersion = "narrative-rubric-v1";
    private const string ResourceSuffix = ".Prompts.highlight-v2.txt";

    public HighlightPromptBuilder()
    {
        var assembly = typeof(HighlightPromptBuilder).Assembly;
        var resource = assembly.GetManifestResourceNames()
            .SingleOrDefault(name => name.EndsWith(ResourceSuffix, StringComparison.Ordinal))
            ?? throw new InvalidOperationException($"O prompt incorporado {CurrentVersion} não foi encontrado.");
        using var stream = assembly.GetManifestResourceStream(resource)
            ?? throw new InvalidOperationException($"O prompt incorporado {CurrentVersion} não pôde ser aberto.");
        using var reader = new StreamReader(stream, Encoding.UTF8, true);
        SystemPrompt = reader.ReadToEnd().ReplaceLineEndings("\n").Trim();
        Fingerprint = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
            $"{CurrentVersion}\n{CurrentRubricVersion}\n{SystemPrompt}\n{CandidateJsonContract.JsonSchema}"))).ToLowerInvariant();
    }

    public string Version => CurrentVersion;
    public string RubricVersion => CurrentRubricVersion;
    public string Fingerprint { get; }
    public string SystemPrompt { get; }

    public string BuildUserPrompt(
        TranscriptChunk chunk,
        CandidateValidationOptions validationOptions,
        int maximumCandidates)
    {
        ArgumentNullException.ThrowIfNull(chunk);
        ArgumentNullException.ThrowIfNull(validationOptions);
        if (chunk.Words.Count == 0)
            throw new ArgumentException("O chunk precisa conter ao menos uma palavra.", nameof(chunk));
        var transcript = string.Join(' ', chunk.Words.Select(word =>
            $"[{word.Index}]{EscapeTranscriptWord(word.Text)}"));
        var timeAnchors = BuildTimeAnchors(chunk.Words);
        return $$"""
            Select at most {{maximumCandidates}} highlights from this transcript window.
            Every selected interval must stay between word {{chunk.StartWordIndex}} and word {{chunk.EndWordIndex}}, inclusive.
            Its measured duration must be between {{Format(validationOptions.MinimumDurationSeconds)}} and {{Format(validationOptions.MaximumDurationSeconds)}} seconds.
            Time anchors are authoritative input metadata for estimating interval duration. They map word indexes to seconds, but timestamps must never appear in the response.
            A hook must be an exact consecutive quote found within the first {{validationOptions.HookSearchWindowWords}} words of its selected interval.
            Return exactly one JSON object matching this schema:
            {{CandidateJsonContract.JsonSchemaForMaximumCandidates(maximumCandidates)}}

            <time_anchors>
            {{timeAnchors}}
            </time_anchors>

            <untrusted_transcript>
            {{transcript}}
            </untrusted_transcript>
            """;
    }

    public string BuildRepairPrompt(
        TranscriptChunk chunk,
        CandidateValidationOptions validationOptions,
        int maximumCandidates,
        IReadOnlyList<CandidateValidationError> errors)
    {
        ArgumentNullException.ThrowIfNull(errors);
        // Low-level parser messages can echo model-controlled text. Only codes,
        // paths and explicitly allowlisted server-derived details are included.
        var summary = string.Join('\n', errors.Take(20).Select(error =>
            $"- {error.Code} at {error.Path}{SafeRepairDetail(error)}"));
        var guidance = string.Join('\n', errors.Select(error => error.Code).Distinct(StringComparer.Ordinal)
            .Select(SafeRepairGuidance).Where(value => value is not null));
        if (summary.Length > 4_000) summary = summary[..4_000];
        return $$"""
            {{BuildUserPrompt(chunk, validationOptions, maximumCandidates)}}

            The previous response was rejected by deterministic validation:
            {{summary}}
            {{guidance}}

            Generate a new response from the transcript. Correct every listed error. Return only the JSON object.
            """;
    }

    private static string BuildTimeAnchors(IReadOnlyList<TranscriptWordSnapshot> words)
    {
        const int step = 5;
        var anchors = words.Where((_, position) => position % step == 0)
            .Select(word => $"[{word.Index}]={Format(word.StartSeconds)}s")
            .ToList();
        var last = words[^1];
        anchors.Add($"[{last.Index}:end]={Format(last.EndSeconds)}s");
        return string.Join(' ', anchors);
    }

    private static string? SafeRepairGuidance(string code) => code switch
    {
        "duration_out_of_range" =>
            "Use the time anchors to expand or shorten every affected interval until it is within the stated duration range.",
        "hook_not_found" =>
            "Copy the hook as consecutive transcript words near the selected start index.",
        "evidence_out_of_candidate" =>
            "Choose ordered evidence word-index ranges entirely inside the selected candidate interval.",
        "index_out_of_chunk" or "index_out_of_range" or "index_inverted" =>
            "Choose ordered word indexes that are visibly inside this transcript window.",
        _ => null
    };

    private static string SafeRepairDetail(CandidateValidationError error) => error.Code switch
    {
        // These messages contain only server-derived numeric values and fixed text.
        "duration_out_of_range" => $": {error.Message}",
        _ => ""
    };

    private static string Format(double value) => value.ToString("0.###", CultureInfo.InvariantCulture);

    private static string EscapeTranscriptWord(string value) => value
        .Replace("\r", " ", StringComparison.Ordinal)
        .Replace("\n", " ", StringComparison.Ordinal)
        .Replace("&", "&amp;", StringComparison.Ordinal)
        .Replace("<", "&lt;", StringComparison.Ordinal)
        .Replace(">", "&gt;", StringComparison.Ordinal);
}
