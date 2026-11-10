using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ClipForge.Core.Transcripts;

public static class CandidateJsonContract
{
    public const int SchemaVersion = 2;
    public const int MaximumCandidates = 20;
    public const int MaximumTitleLength = 120;
    public const int MaximumHookLength = 400;
    public const int MaximumJustificationLength = 500;
    public const int MaximumEvidenceItems = 4;

    public const string JsonSchema = """
        {
          "$schema": "https://json-schema.org/draft/2020-12/schema",
          "type": "object",
          "additionalProperties": false,
          "required": ["schemaVersion", "candidates"],
          "properties": {
            "schemaVersion": { "const": 2 },
            "candidates": {
              "type": "array",
              "maxItems": 20,
              "items": {
                "type": "object",
                "additionalProperties": false,
                "required": ["startWordIndex", "endWordIndex", "title", "hook", "narrativeRecipe", "narrativeElements", "evidence", "justification", "scores"],
                "properties": {
                  "startWordIndex": { "type": "integer", "minimum": 0 },
                  "endWordIndex": { "type": "integer", "minimum": 0 },
                  "title": { "type": "string", "minLength": 1, "maxLength": 120 },
                  "hook": { "type": "string", "minLength": 1, "maxLength": 400 },
                  "narrativeRecipe": {
                    "type": "string",
                    "enum": ["storytelling", "humor_stream", "informative", "tutorial", "other"]
                  },
                  "narrativeElements": {
                    "type": "object",
                    "additionalProperties": false,
                    "required": ["hook", "context", "development", "payoff", "selfContainment", "clarity"],
                    "properties": {
                      "hook": { "type": "string", "enum": ["present", "absent", "notApplicable"] },
                      "context": { "type": "string", "enum": ["present", "absent", "notApplicable"] },
                      "development": { "type": "string", "enum": ["present", "absent", "notApplicable"] },
                      "payoff": { "type": "string", "enum": ["present", "absent", "notApplicable"] },
                      "selfContainment": { "type": "string", "enum": ["present", "absent", "notApplicable"] },
                      "clarity": { "type": "string", "enum": ["present", "absent", "notApplicable"] }
                    }
                  },
                  "evidence": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 4,
                    "items": {
                      "type": "object",
                      "additionalProperties": false,
                      "required": ["startWordIndex", "endWordIndex"],
                      "properties": {
                        "startWordIndex": { "type": "integer", "minimum": 0 },
                        "endWordIndex": { "type": "integer", "minimum": 0 }
                      }
                    }
                  },
                  "justification": { "type": "string", "minLength": 1, "maxLength": 500 },
                  "scores": {
                    "type": "object",
                    "additionalProperties": false,
                    "required": ["hookStrength", "selfContainment", "payoff", "clarity", "value", "pacing", "contentFit"],
                    "properties": {
                      "hookStrength": { "type": "number", "minimum": 0, "maximum": 10 },
                      "selfContainment": { "type": "number", "minimum": 0, "maximum": 10 },
                      "payoff": { "type": "number", "minimum": 0, "maximum": 10 },
                      "clarity": { "type": "number", "minimum": 0, "maximum": 10 },
                      "value": { "type": "number", "minimum": 0, "maximum": 10 },
                      "pacing": { "type": "number", "minimum": 0, "maximum": 10 },
                      "contentFit": { "type": "number", "minimum": 0, "maximum": 10 }
                    }
                  }
                }
              }
            }
          }
        }
        """;

    public static string JsonSchemaForMaximumCandidates(int maximumCandidates)
    {
        if (maximumCandidates is <= 0 or > MaximumCandidates)
            throw new ArgumentOutOfRangeException(nameof(maximumCandidates));
        var root = JsonNode.Parse(JsonSchema)?.AsObject()
            ?? throw new InvalidOperationException("O schema de candidatos é inválido.");
        root["properties"]!.AsObject()["candidates"]!.AsObject()["maxItems"] = maximumCandidates;
        return root.ToJsonString(new JsonSerializerOptions { WriteIndented = true });
    }
}

public sealed record CandidateValidationOptions(
    double MinimumDurationSeconds = 15,
    double MaximumDurationSeconds = 75,
    int MinimumSpokenWordCount = 8,
    double MinimumSpeechCoverageRatio = 0.35,
    int HookSearchWindowWords = 24,
    int MaximumCandidates = CandidateJsonContract.MaximumCandidates,
    int MaximumResponseCharacters = 262_144);

public sealed record CandidateEditorialScores(
    double HookStrength,
    double SelfContainment,
    double Payoff,
    double Clarity,
    double Value,
    double Pacing,
    double ContentFit);

public enum CandidateNarrativeRecipe
{
    Storytelling,
    HumorStream,
    Informative,
    Tutorial,
    Other
}

public enum CandidateNarrativeElementStatus
{
    Present,
    Absent,
    NotApplicable
}

public sealed record CandidateNarrativeElements(
    CandidateNarrativeElementStatus Hook,
    CandidateNarrativeElementStatus Context,
    CandidateNarrativeElementStatus Development,
    CandidateNarrativeElementStatus Payoff,
    CandidateNarrativeElementStatus SelfContainment,
    CandidateNarrativeElementStatus Clarity);

public sealed record CandidateEvidence(WordRange WordRange, string Text);

public sealed record ValidatedCandidate(
    int SourceIndex,
    WordRange WordRange,
    TimestampRange TimeRange,
    string Title,
    string Hook,
    CandidateNarrativeRecipe NarrativeRecipe,
    CandidateNarrativeElements NarrativeElements,
    IReadOnlyList<CandidateEvidence> Evidence,
    string Justification,
    CandidateEditorialScores Scores,
    int SpokenWordCount,
    double SpeechCoverageRatio);

public sealed record CandidateValidationError(string Code, string Path, string Message);

public sealed record CandidateValidationResult(
    IReadOnlyList<ValidatedCandidate> Candidates,
    IReadOnlyList<CandidateValidationError> Errors)
{
    public bool IsValid => Errors.Count == 0;
    public bool HasUsableCandidateSubset =>
        Candidates.Count > 0 &&
        Errors.Count > 0 &&
        Errors.All(error => error.Path.StartsWith("$.candidates[", StringComparison.Ordinal));
}

public interface ICandidateParserValidator
{
    CandidateValidationResult ParseAndValidate(
        string response,
        TranscriptSnapshot snapshot,
        TranscriptChunk chunk,
        CandidateValidationOptions? options = null);
}

public sealed class CandidateParserValidator : ICandidateParserValidator
{
    private static readonly string[] RootProperties = ["schemaVersion", "candidates"];
    private static readonly string[] CandidateProperties =
        ["startWordIndex", "endWordIndex", "title", "hook", "narrativeRecipe", "narrativeElements", "evidence", "justification", "scores"];
    private static readonly string[] NarrativeElementProperties =
        ["hook", "context", "development", "payoff", "selfContainment", "clarity"];
    private static readonly string[] EvidenceProperties = ["startWordIndex", "endWordIndex"];
    private static readonly string[] ScoreProperties =
        ["hookStrength", "selfContainment", "payoff", "clarity", "value", "pacing", "contentFit"];

    public CandidateValidationResult ParseAndValidate(
        string response,
        TranscriptSnapshot snapshot,
        TranscriptChunk chunk,
        CandidateValidationOptions? options = null)
    {
        ArgumentNullException.ThrowIfNull(response);
        ArgumentNullException.ThrowIfNull(snapshot);
        ArgumentNullException.ThrowIfNull(chunk);
        snapshot.EnsureWordAnalysisCompatible();
        options ??= new();
        ValidateOptions(options);

        if (response.Length > options.MaximumResponseCharacters)
            return Invalid("response_too_large", "$", "A resposta excede o tamanho máximo permitido.");

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(response, new JsonDocumentOptions
            {
                AllowTrailingCommas = false,
                CommentHandling = JsonCommentHandling.Disallow,
                MaxDepth = 32
            });
        }
        catch (JsonException exception)
        {
            return Invalid("invalid_json", "$", $"A resposta não contém um único JSON válido: {exception.Message}");
        }

        using (document)
        {
            var errors = new List<CandidateValidationError>();
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
                return Invalid("invalid_root", "$", "A raiz da resposta deve ser um objeto JSON.");

            ValidateObjectShape(root, "$", RootProperties, errors);
            if (!TryReadInteger(root, "schemaVersion", "$.schemaVersion", errors, out var schemaVersion))
                schemaVersion = -1;
            else if (schemaVersion != CandidateJsonContract.SchemaVersion)
                errors.Add(new("unsupported_schema", "$.schemaVersion",
                    $"A versão de schema {schemaVersion} não é suportada."));
            var hasRootErrors = errors.Count > 0;

            if (!TryGetUniqueProperty(root, "candidates", out var candidatesElement))
                return new([], errors);
            if (candidatesElement.ValueKind != JsonValueKind.Array)
            {
                errors.Add(new("invalid_type", "$.candidates", "O campo candidates deve ser um array."));
                return new([], errors);
            }
            if (candidatesElement.GetArrayLength() > options.MaximumCandidates)
            {
                errors.Add(new("candidate_limit", "$.candidates",
                    $"A resposta contém mais de {options.MaximumCandidates} candidatos."));
                return new([], errors);
            }

            var validated = new List<ValidatedCandidate>();
            var index = 0;
            foreach (var element in candidatesElement.EnumerateArray())
            {
                ValidateCandidate(element, index, snapshot, chunk, options, validated, errors);
                index++;
            }

            // Keep independently valid siblings available to the provider. The
            // response is still invalid as a whole while Errors is non-empty;
            // callers may only salvage this subset when every error is scoped
            // to another candidate. Root/schema errors therefore remain fatal.
            return new(hasRootErrors ? [] : validated, errors);
        }
    }

    private static void ValidateCandidate(
        JsonElement element,
        int sourceIndex,
        TranscriptSnapshot snapshot,
        TranscriptChunk chunk,
        CandidateValidationOptions options,
        List<ValidatedCandidate> validated,
        List<CandidateValidationError> errors)
    {
        var path = $"$.candidates[{sourceIndex}]";
        if (element.ValueKind != JsonValueKind.Object)
        {
            errors.Add(new("invalid_type", path, "Cada candidato deve ser um objeto JSON."));
            return;
        }

        var initialErrorCount = errors.Count;
        ValidateObjectShape(element, path, CandidateProperties, errors);
        var hasStart = TryReadInteger(element, "startWordIndex", $"{path}.startWordIndex", errors, out var start);
        var hasEnd = TryReadInteger(element, "endWordIndex", $"{path}.endWordIndex", errors, out var end);
        var hasTitle = TryReadText(element, "title", $"{path}.title", CandidateJsonContract.MaximumTitleLength, errors, out var title);
        var hasHook = TryReadText(element, "hook", $"{path}.hook", CandidateJsonContract.MaximumHookLength, errors, out var hook);
        var hasRecipe = TryReadNarrativeRecipe(element, path, errors, out var narrativeRecipe);
        var hasElements = TryReadNarrativeElements(element, path, errors, out var narrativeElements);
        var hasEvidence = TryReadEvidence(element, path, errors, out var evidenceRanges);
        var hasJustification = TryReadText(element, "justification", $"{path}.justification",
            CandidateJsonContract.MaximumJustificationLength, errors, out var justification);
        var hasScores = TryReadScores(element, path, errors, out var scores);

        if (!hasStart || !hasEnd || !hasTitle || !hasHook || !hasRecipe || !hasElements || !hasEvidence ||
            !hasJustification || !hasScores ||
            errors.Count != initialErrorCount)
            return;

        if (start < 0 || end >= snapshot.Words.Count)
        {
            errors.Add(new("index_out_of_range", path, "O candidato referencia um índice de palavra inexistente."));
            return;
        }
        if (end < start)
        {
            errors.Add(new("index_inverted", path, "endWordIndex deve ser maior ou igual a startWordIndex."));
            return;
        }
        if (start < chunk.StartWordIndex || end > chunk.EndWordIndex)
        {
            errors.Add(new("index_out_of_chunk", path, "O intervalo deve pertencer integralmente ao chunk informado."));
            return;
        }

        var wordRange = new WordRange(start, end);
        var timeRange = WordTimestampMapper.Map(snapshot, wordRange, chunk);
        if (timeRange.DurationSeconds < options.MinimumDurationSeconds ||
            timeRange.DurationSeconds > options.MaximumDurationSeconds)
        {
            errors.Add(new("duration_out_of_range", path,
                $"A duração derivada foi {Invariant(timeRange.DurationSeconds)} segundos e deve ficar entre " +
                $"{Invariant(options.MinimumDurationSeconds)} e {Invariant(options.MaximumDurationSeconds)} segundos."));
            return;
        }

        var words = snapshot.Words.Skip(start).Take(wordRange.Length).ToArray();
        if (words.Length < options.MinimumSpokenWordCount)
        {
            errors.Add(new("insufficient_words", path,
                $"O candidato deve conter pelo menos {options.MinimumSpokenWordCount} palavras."));
            return;
        }

        var coverage = CalculateSpeechCoverage(words, timeRange);
        if (coverage < options.MinimumSpeechCoverageRatio)
        {
            errors.Add(new("insufficient_speech", path,
                $"A cobertura de fala {coverage:R} é menor que o mínimo {options.MinimumSpeechCoverageRatio:R}."));
            return;
        }

        if (!HookExistsNearStart(hook, words, options.HookSearchWindowWords))
        {
            errors.Add(new("hook_not_found", $"{path}.hook",
                "O gancho deve reproduzir palavras existentes próximas ao início do candidato."));
            return;
        }

        var evidence = new List<CandidateEvidence>(evidenceRanges.Count);
        for (var evidenceIndex = 0; evidenceIndex < evidenceRanges.Count; evidenceIndex++)
        {
            var evidenceRange = evidenceRanges[evidenceIndex];
            if (evidenceRange.EndWordIndex < evidenceRange.StartWordIndex ||
                evidenceRange.StartWordIndex < start || evidenceRange.EndWordIndex > end)
            {
                errors.Add(new("evidence_out_of_candidate", $"{path}.evidence[{evidenceIndex}]",
                    "O intervalo de evidência deve ser ordenado e ficar dentro do candidato."));
                continue;
            }
            var evidenceText = string.Join(' ', snapshot.Words.Skip(evidenceRange.StartWordIndex)
                .Take(evidenceRange.Length).Select(word => word.Text));
            evidence.Add(new(evidenceRange, evidenceText));
        }
        if (errors.Count != initialErrorCount) return;

        validated.Add(new(sourceIndex, wordRange, timeRange, title, hook, narrativeRecipe, narrativeElements,
            evidence, justification, scores,
            words.Length, coverage));
    }

    private static string Invariant(double value) => value.ToString("R", CultureInfo.InvariantCulture);

    private static bool TryReadNarrativeRecipe(
        JsonElement candidate,
        string candidatePath,
        List<CandidateValidationError> errors,
        out CandidateNarrativeRecipe recipe)
    {
        recipe = CandidateNarrativeRecipe.Other;
        var path = $"{candidatePath}.narrativeRecipe";
        if (!TryGetUniqueProperty(candidate, "narrativeRecipe", out var element)) return false;
        if (element.ValueKind != JsonValueKind.String)
        {
            errors.Add(new("invalid_type", path, "A receita narrativa deve ser texto."));
            return false;
        }
        var value = element.GetString();
        var parsed = value switch
        {
            "storytelling" => CandidateNarrativeRecipe.Storytelling,
            "humor_stream" => CandidateNarrativeRecipe.HumorStream,
            "informative" => CandidateNarrativeRecipe.Informative,
            "tutorial" => CandidateNarrativeRecipe.Tutorial,
            "other" => CandidateNarrativeRecipe.Other,
            _ => (CandidateNarrativeRecipe?)null
        };
        if (parsed is null)
        {
            errors.Add(new("invalid_enum", path, "A receita narrativa não pertence ao contrato."));
            return false;
        }
        recipe = parsed.Value;
        return true;
    }

    private static bool TryReadNarrativeElements(
        JsonElement candidate,
        string candidatePath,
        List<CandidateValidationError> errors,
        out CandidateNarrativeElements elements)
    {
        elements = new(
            CandidateNarrativeElementStatus.Absent,
            CandidateNarrativeElementStatus.Absent,
            CandidateNarrativeElementStatus.Absent,
            CandidateNarrativeElementStatus.Absent,
            CandidateNarrativeElementStatus.Absent,
            CandidateNarrativeElementStatus.Absent);
        var path = $"{candidatePath}.narrativeElements";
        if (!TryGetUniqueProperty(candidate, "narrativeElements", out var element)) return false;
        if (element.ValueKind != JsonValueKind.Object)
        {
            errors.Add(new("invalid_type", path, "Os elementos narrativos devem formar um objeto."));
            return false;
        }

        var initialErrorCount = errors.Count;
        ValidateObjectShape(element, path, NarrativeElementProperties, errors);
        var values = new CandidateNarrativeElementStatus[NarrativeElementProperties.Length];
        for (var index = 0; index < NarrativeElementProperties.Length; index++)
        {
            var property = NarrativeElementProperties[index];
            TryReadNarrativeElementStatus(element, property, $"{path}.{property}", errors, out values[index]);
        }
        if (errors.Count != initialErrorCount) return false;

        elements = new(values[0], values[1], values[2], values[3], values[4], values[5]);
        return true;
    }

    private static bool TryReadNarrativeElementStatus(
        JsonElement parent,
        string name,
        string path,
        List<CandidateValidationError> errors,
        out CandidateNarrativeElementStatus status)
    {
        status = CandidateNarrativeElementStatus.Absent;
        if (!TryGetUniqueProperty(parent, name, out var element)) return false;
        if (element.ValueKind != JsonValueKind.String)
        {
            errors.Add(new("invalid_type", path, "O estado do elemento narrativo deve ser texto."));
            return false;
        }
        var parsed = element.GetString() switch
        {
            "present" => CandidateNarrativeElementStatus.Present,
            "absent" => CandidateNarrativeElementStatus.Absent,
            "notApplicable" => CandidateNarrativeElementStatus.NotApplicable,
            _ => (CandidateNarrativeElementStatus?)null
        };
        if (parsed is null)
        {
            errors.Add(new("invalid_enum", path, "O estado deve ser present, absent ou notApplicable."));
            return false;
        }
        status = parsed.Value;
        return true;
    }

    private static bool TryReadEvidence(
        JsonElement candidate,
        string candidatePath,
        List<CandidateValidationError> errors,
        out IReadOnlyList<WordRange> evidence)
    {
        evidence = [];
        var path = $"{candidatePath}.evidence";
        if (!TryGetUniqueProperty(candidate, "evidence", out var element)) return false;
        if (element.ValueKind != JsonValueKind.Array)
        {
            errors.Add(new("invalid_type", path, "O campo evidence deve ser um array."));
            return false;
        }
        if (element.GetArrayLength() is < 1 or > CandidateJsonContract.MaximumEvidenceItems)
        {
            errors.Add(new("evidence_limit", path,
                $"O candidato deve conter entre 1 e {CandidateJsonContract.MaximumEvidenceItems} evidências."));
            return false;
        }

        var values = new List<WordRange>(element.GetArrayLength());
        var index = 0;
        foreach (var item in element.EnumerateArray())
        {
            var itemPath = $"{path}[{index}]";
            if (item.ValueKind != JsonValueKind.Object)
                errors.Add(new("invalid_type", itemPath, "Cada evidência deve ser um intervalo de palavras."));
            else
            {
                var initialErrorCount = errors.Count;
                ValidateObjectShape(item, itemPath, EvidenceProperties, errors);
                var hasStart = TryReadInteger(item, "startWordIndex", $"{itemPath}.startWordIndex", errors,
                    out var start);
                var hasEnd = TryReadInteger(item, "endWordIndex", $"{itemPath}.endWordIndex", errors,
                    out var end);
                if (hasStart && hasEnd && errors.Count == initialErrorCount)
                    values.Add(new(start, end));
            }
            index++;
        }
        evidence = values;
        return values.Count == element.GetArrayLength();
    }

    private static bool TryReadScores(
        JsonElement candidate,
        string candidatePath,
        List<CandidateValidationError> errors,
        out CandidateEditorialScores scores)
    {
        scores = new(0, 0, 0, 0, 0, 0, 0);
        var path = $"{candidatePath}.scores";
        if (!TryGetUniqueProperty(candidate, "scores", out var element)) return false;
        if (element.ValueKind != JsonValueKind.Object)
        {
            errors.Add(new("invalid_type", path, "O campo scores deve ser um objeto."));
            return false;
        }

        var initialErrorCount = errors.Count;
        ValidateObjectShape(element, path, ScoreProperties, errors);
        var values = new double[ScoreProperties.Length];
        for (var index = 0; index < ScoreProperties.Length; index++)
        {
            var property = ScoreProperties[index];
            if (!TryReadScore(element, property, $"{path}.{property}", errors, out values[index]))
                continue;
        }
        if (errors.Count != initialErrorCount) return false;

        scores = new(values[0], values[1], values[2], values[3], values[4], values[5], values[6]);
        return true;
    }

    private static bool TryReadScore(
        JsonElement parent,
        string name,
        string path,
        List<CandidateValidationError> errors,
        out double value)
    {
        value = 0;
        if (!TryGetUniqueProperty(parent, name, out var element)) return false;
        if (element.ValueKind != JsonValueKind.Number || !element.TryGetDouble(out value) ||
            !double.IsFinite(value))
        {
            errors.Add(new("invalid_type", path, "A nota deve ser um número finito."));
            return false;
        }
        if (value is < 0 or > 10)
        {
            errors.Add(new("score_out_of_range", path, "A nota deve ficar entre 0 e 10."));
            return false;
        }
        return true;
    }

    private static bool TryReadInteger(
        JsonElement parent,
        string name,
        string path,
        List<CandidateValidationError> errors,
        out int value)
    {
        value = 0;
        if (!TryGetUniqueProperty(parent, name, out var element)) return false;
        if (element.ValueKind != JsonValueKind.Number || !element.TryGetInt32(out value))
        {
            errors.Add(new("invalid_type", path, "O campo deve ser um número inteiro."));
            return false;
        }
        return true;
    }

    private static bool TryReadText(
        JsonElement parent,
        string name,
        string path,
        int maximumLength,
        List<CandidateValidationError> errors,
        out string value)
    {
        value = "";
        if (!TryGetUniqueProperty(parent, name, out var element)) return false;
        if (element.ValueKind != JsonValueKind.String)
        {
            errors.Add(new("invalid_type", path, "O campo deve ser texto."));
            return false;
        }
        value = element.GetString()?.Trim() ?? "";
        if (value.Length == 0 || value.Length > maximumLength)
        {
            errors.Add(new("invalid_text", path,
                $"O texto deve ter entre 1 e {maximumLength} caracteres após trim."));
            return false;
        }
        return true;
    }

    private static void ValidateObjectShape(
        JsonElement element,
        string path,
        IReadOnlyList<string> requiredProperties,
        List<CandidateValidationError> errors)
    {
        var allowed = requiredProperties.ToHashSet(StringComparer.Ordinal);
        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (var property in element.EnumerateObject())
        {
            if (!seen.Add(property.Name))
                errors.Add(new("duplicate_property", $"{path}.{property.Name}", "A propriedade aparece mais de uma vez."));
            if (!allowed.Contains(property.Name))
                errors.Add(new("unknown_property", $"{path}.{property.Name}", "A propriedade não pertence ao contrato."));
        }
        foreach (var property in requiredProperties)
            if (!seen.Contains(property))
                errors.Add(new("missing_property", $"{path}.{property}", "A propriedade obrigatória está ausente."));
    }

    private static bool TryGetUniqueProperty(JsonElement parent, string name, out JsonElement value)
    {
        value = default;
        var found = false;
        foreach (var property in parent.EnumerateObject())
        {
            if (!string.Equals(property.Name, name, StringComparison.Ordinal)) continue;
            if (found) return false;
            value = property.Value;
            found = true;
        }
        return found;
    }

    private static double CalculateSpeechCoverage(
        IReadOnlyList<TranscriptWordSnapshot> words,
        TimestampRange range)
    {
        var covered = 0d;
        var cursor = range.StartSeconds;
        foreach (var word in words)
        {
            var start = Math.Max(cursor, Math.Max(range.StartSeconds, word.StartSeconds));
            var end = Math.Min(range.EndSeconds, word.EndSeconds);
            if (end <= start) continue;
            covered += end - start;
            cursor = Math.Max(cursor, end);
        }
        return range.DurationSeconds <= 0 ? 0 : covered / range.DurationSeconds;
    }

    private static bool HookExistsNearStart(
        string hook,
        IReadOnlyList<TranscriptWordSnapshot> words,
        int searchWindowWords) => TextExists(hook, words, searchWindowWords);

    private static bool TextExists(
        string text,
        IReadOnlyList<TranscriptWordSnapshot> words,
        int maximumStartWord)
    {
        var expectedTokens = Tokenize(text).ToArray();
        if (expectedTokens.Length == 0) return false;

        var transcriptTokens = words
            .SelectMany((word, relativeWordIndex) =>
                Tokenize(word.Text).Select(token => new IndexedToken(token, relativeWordIndex)))
            .ToArray();
        for (var start = 0; start + expectedTokens.Length <= transcriptTokens.Length; start++)
        {
            if (transcriptTokens[start].RelativeWordIndex >= maximumStartWord) break;
            var matches = true;
            for (var offset = 0; offset < expectedTokens.Length; offset++)
            {
                if (string.Equals(transcriptTokens[start + offset].Value, expectedTokens[offset], StringComparison.Ordinal)) continue;
                matches = false;
                break;
            }
            if (matches) return true;
        }
        return false;
    }

    private static IEnumerable<string> Tokenize(string text)
    {
        var normalized = text.Normalize(NormalizationForm.FormD);
        var builder = new StringBuilder(normalized.Length);
        foreach (var character in normalized)
        {
            var category = CharUnicodeInfo.GetUnicodeCategory(character);
            if (category == UnicodeCategory.NonSpacingMark) continue;
            builder.Append(char.IsLetterOrDigit(character) ? char.ToLowerInvariant(character) : ' ');
        }
        return builder.ToString().Split(' ', StringSplitOptions.RemoveEmptyEntries);
    }

    private static void ValidateOptions(CandidateValidationOptions options)
    {
        if (!double.IsFinite(options.MinimumDurationSeconds) || options.MinimumDurationSeconds < 0 ||
            !double.IsFinite(options.MaximumDurationSeconds) ||
            options.MaximumDurationSeconds < options.MinimumDurationSeconds ||
            options.MinimumSpokenWordCount <= 0 ||
            !double.IsFinite(options.MinimumSpeechCoverageRatio) ||
            options.MinimumSpeechCoverageRatio is < 0 or > 1 ||
            options.HookSearchWindowWords <= 0 ||
            options.MaximumCandidates is <= 0 or > CandidateJsonContract.MaximumCandidates ||
            options.MaximumResponseCharacters <= 0)
            throw new ArgumentOutOfRangeException(nameof(options), "As opções de validação de candidatos são inválidas.");
    }

    private static CandidateValidationResult Invalid(string code, string path, string message) =>
        new([], [new(code, path, message)]);

    private sealed record IndexedToken(string Value, int RelativeWordIndex);
}
