using System.Text.Json;

namespace ClipForge.Core.Transcripts;

public static class AnalysisExchangeContract
{
    public const string PackageContract = "clipforge.analysis-package";
    public const int PackageSchemaVersion = 1;
    public const string CandidateImportContract = "clipforge.candidate-import";
    public const int LegacyCandidateImportSchemaVersion = 1;
    public const int CandidateImportSchemaVersion = 2;
    public const string EditorialSkillName = "clipforge-editorial-selection";
    /// <summary>
    /// Version of the selection procedure this program exports packages for, recorded as provenance. It follows the Skill's
    /// own <c>metadata.version</c> only when the exchange or the procedure changes, not on every text revision.
    /// </summary>
    public const string CurrentEditorialSkillVersion = "1.4.0";
    public const string CurrentEditorialRubricVersion = "1.0.0";
    public const int MaximumImportCharacters = 262_144;
}

/// <summary>
/// Limits a request may choose for its excerpts. They travel in the package and come back in the import
/// (<c>candidateLimits</c>), so an import is checked against what its package asked for. Without them, the values of
/// <see cref="CandidateValidationOptions"/> apply, as for every package exported before this choice existed.
/// </summary>
public sealed record CandidateLimits(
    double MinimumDurationSeconds,
    double MaximumDurationSeconds,
    int MinimumSpokenWordCount,
    double MinimumSpeechCoverageRatio)
{
    /// <summary>The longest clip the program cuts: a longer candidate could never be promoted.</summary>
    public const double LongestClipSeconds = 180;

    public static CandidateLimits Default { get; } = From(new());

    public static CandidateLimits From(CandidateValidationOptions options) => new(options.MinimumDurationSeconds,
        options.MaximumDurationSeconds, options.MinimumSpokenWordCount, options.MinimumSpeechCoverageRatio);

    public CandidateValidationOptions Apply(CandidateValidationOptions options) => options with
    {
        MinimumDurationSeconds = MinimumDurationSeconds,
        MaximumDurationSeconds = MaximumDurationSeconds,
        MinimumSpokenWordCount = MinimumSpokenWordCount,
        MinimumSpeechCoverageRatio = MinimumSpeechCoverageRatio
    };

    /// <summary>Reason the limits cannot be used, or null.</summary>
    public string? Problem()
    {
        if (!double.IsFinite(MinimumDurationSeconds) || !double.IsFinite(MaximumDurationSeconds) ||
            MinimumDurationSeconds <= 0 || MaximumDurationSeconds < MinimumDurationSeconds)
            return "A duração mínima deve ser maior que zero e não pode passar da máxima.";
        if (MaximumDurationSeconds > LongestClipSeconds)
            return $"A duração máxima vai até {LongestClipSeconds:0} segundos, porque o ClipForge corta trechos de até 3 minutos.";
        if (MinimumSpokenWordCount < 1)
            return "O trecho precisa de pelo menos uma palavra, porque o tempo dele sai das palavras da transcrição.";
        if (!double.IsFinite(MinimumSpeechCoverageRatio) || MinimumSpeechCoverageRatio is < 0 or > 1)
            return "A parte do trecho com fala vai de 0 a 1.";
        return null;
    }
}

public sealed record CandidateImportReference(
    Guid ProjectId,
    Guid TranscriptRevisionId,
    string TranscriptContentHash,
    string CandidateDocumentJson,
    int ImportSchemaVersion,
    CandidateImportProducer? Producer,
    CandidateLimits? Limits = null);

public sealed record CandidateImportProducer(
    string SkillName,
    string SkillVersion,
    string RubricVersion);

public sealed record CandidateImportEnvelopeResult(
    CandidateImportReference? Reference,
    IReadOnlyList<CandidateValidationError> Errors)
{
    public bool IsValid => Reference is not null && Errors.Count == 0;
}

public static class CandidateImportEnvelopeParser
{
    private static readonly string[] LegacyRootProperties =
    [
        "contract", "schemaVersion", "projectId", "transcriptRevisionId",
        "transcriptContentHash", "candidateDocument"
    ];
    private static readonly string[] CurrentRootProperties = [.. LegacyRootProperties, "producer"];
    private static readonly string[] OptionalRootProperties = ["candidateLimits"];
    private static readonly string[] LimitProperties =
        ["minimumDurationSeconds", "maximumDurationSeconds", "minimumSpokenWordCount", "minimumSpeechCoverageRatio"];
    private static readonly string[] ProducerProperties = ["skillName", "skillVersion", "rubricVersion"];

    public static CandidateImportEnvelopeResult Parse(string json)
    {
        ArgumentNullException.ThrowIfNull(json);
        if (json.Length > AnalysisExchangeContract.MaximumImportCharacters)
            return Invalid("import_too_large", "$", "O arquivo de importação excede o tamanho máximo permitido.");

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(json, new JsonDocumentOptions
            {
                AllowTrailingCommas = false,
                CommentHandling = JsonCommentHandling.Disallow,
                MaxDepth = 40
            });
        }
        catch (JsonException exception)
        {
            return Invalid("invalid_json", "$", $"O arquivo não contém um único JSON válido: {exception.Message}");
        }

        using (document)
        {
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
                return Invalid("invalid_root", "$", "A raiz da importação deve ser um objeto JSON.");

            var errors = new List<CandidateValidationError>();
            var contract = ReadString(root, "contract", "$.contract", errors);
            var schemaVersion = ReadInteger(root, "schemaVersion", "$.schemaVersion", errors);
            var supportedSchema = schemaVersion is AnalysisExchangeContract.LegacyCandidateImportSchemaVersion
                or AnalysisExchangeContract.CandidateImportSchemaVersion;
            ValidateObjectShape(root,
                schemaVersion == AnalysisExchangeContract.LegacyCandidateImportSchemaVersion
                    ? LegacyRootProperties
                    : CurrentRootProperties,
                "$", errors,
                schemaVersion == AnalysisExchangeContract.LegacyCandidateImportSchemaVersion ? [] : OptionalRootProperties);
            var projectId = ReadGuid(root, "projectId", "$.projectId", errors);
            var revisionId = ReadGuid(root, "transcriptRevisionId", "$.transcriptRevisionId", errors);
            var hash = ReadString(root, "transcriptContentHash", "$.transcriptContentHash", errors);

            if (contract is not null && contract != AnalysisExchangeContract.CandidateImportContract)
                errors.Add(new("unsupported_contract", "$.contract", "O contrato de importação não é suportado."));
            if (schemaVersion is not null && !supportedSchema)
                errors.Add(new("unsupported_schema", "$.schemaVersion", "A versão do contrato de importação não é suportada."));
            if (hash is not null && (hash.Length != 64 || hash.Any(character => !Uri.IsHexDigit(character))))
                errors.Add(new("invalid_hash", "$.transcriptContentHash", "O hash da transcrição deve ser um SHA-256 hexadecimal."));

            string? candidateDocumentJson = null;
            if (TryGetUniqueProperty(root, "candidateDocument", out var candidateDocument))
            {
                if (candidateDocument.ValueKind != JsonValueKind.Object)
                    errors.Add(new("invalid_type", "$.candidateDocument", "candidateDocument deve ser um objeto JSON."));
                else
                    candidateDocumentJson = candidateDocument.GetRawText();
            }

            CandidateImportProducer? producer = null;
            if (schemaVersion == AnalysisExchangeContract.CandidateImportSchemaVersion &&
                TryGetUniqueProperty(root, "producer", out var producerElement))
            {
                if (producerElement.ValueKind != JsonValueKind.Object)
                    errors.Add(new("invalid_type", "$.producer", "producer deve ser um objeto JSON."));
                else
                {
                    ValidateObjectShape(producerElement, ProducerProperties, "$.producer", errors);
                    var skillName = ReadString(producerElement, "skillName", "$.producer.skillName", errors);
                    var skillVersion = ReadString(producerElement, "skillVersion", "$.producer.skillVersion", errors);
                    var rubricVersion = ReadString(producerElement, "rubricVersion", "$.producer.rubricVersion", errors);
                    if (skillName is not null && skillName != AnalysisExchangeContract.EditorialSkillName)
                        errors.Add(new("unsupported_producer", "$.producer.skillName", "A Skill informada não é suportada."));
                    if (skillVersion is not null && !IsVersion(skillVersion))
                        errors.Add(new("invalid_version", "$.producer.skillVersion", "A versão da Skill deve usar o formato semântico x.y.z."));
                    if (rubricVersion is not null && !IsVersion(rubricVersion))
                        errors.Add(new("invalid_version", "$.producer.rubricVersion", "A versão da rubrica deve usar o formato semântico x.y.z."));
                    if (skillName is not null && skillVersion is not null && rubricVersion is not null)
                        producer = new(skillName, skillVersion, rubricVersion);
                }
            }

            CandidateLimits? limits = null;
            if (schemaVersion == AnalysisExchangeContract.CandidateImportSchemaVersion &&
                TryGetUniqueProperty(root, "candidateLimits", out var limitsElement))
                limits = ReadLimits(limitsElement, errors);

            if (errors.Count > 0 || projectId is null || revisionId is null || hash is null ||
                candidateDocumentJson is null || schemaVersion is null)
                return new(null, errors);

            return new(new(projectId.Value, revisionId.Value, hash.ToLowerInvariant(), candidateDocumentJson,
                schemaVersion.Value, producer, limits), []);
        }
    }

    private static CandidateLimits? ReadLimits(JsonElement element, List<CandidateValidationError> errors)
    {
        const string path = "$.candidateLimits";
        if (element.ValueKind != JsonValueKind.Object)
        {
            errors.Add(new("invalid_type", path, "candidateLimits deve ser um objeto JSON."));
            return null;
        }
        ValidateObjectShape(element, LimitProperties, path, errors);
        var minimum = ReadNumber(element, "minimumDurationSeconds", $"{path}.minimumDurationSeconds", errors);
        var maximum = ReadNumber(element, "maximumDurationSeconds", $"{path}.maximumDurationSeconds", errors);
        var words = ReadInteger(element, "minimumSpokenWordCount", $"{path}.minimumSpokenWordCount", errors);
        var coverage = ReadNumber(element, "minimumSpeechCoverageRatio", $"{path}.minimumSpeechCoverageRatio", errors);
        if (minimum is null || maximum is null || words is null || coverage is null)
            return null;
        var limits = new CandidateLimits(minimum.Value, maximum.Value, words.Value, coverage.Value);
        if (limits.Problem() is not { } problem)
            return limits;
        errors.Add(new("invalid_candidate_limits", path, problem));
        return null;
    }

    private static double? ReadNumber(
        JsonElement root,
        string name,
        string path,
        List<CandidateValidationError> errors)
    {
        if (!TryGetUniqueProperty(root, name, out var element)) return null;
        if (element.ValueKind == JsonValueKind.Number && element.TryGetDouble(out var value)) return value;
        errors.Add(new("invalid_type", path, "O campo deve ser um número."));
        return null;
    }

    private static void ValidateObjectShape(
        JsonElement root,
        IReadOnlyCollection<string> properties,
        string path,
        List<CandidateValidationError> errors,
        IReadOnlyCollection<string>? optional = null)
    {
        var allowed = properties.Concat(optional ?? []).ToHashSet(StringComparer.Ordinal);
        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (var property in root.EnumerateObject())
        {
            if (!seen.Add(property.Name))
                errors.Add(new("duplicate_property", $"{path}.{property.Name}", "A propriedade aparece mais de uma vez."));
            if (!allowed.Contains(property.Name))
                errors.Add(new("unknown_property", $"{path}.{property.Name}", "A propriedade não pertence ao contrato."));
        }
        foreach (var property in properties)
            if (!seen.Contains(property))
                errors.Add(new("missing_property", $"{path}.{property}", "A propriedade obrigatória está ausente."));
    }

    private static bool IsVersion(string value)
    {
        var parts = value.Split('.');
        return parts.Length == 3 && parts.All(part => part.Length > 0 && part.All(char.IsDigit));
    }

    private static string? ReadString(
        JsonElement root,
        string name,
        string path,
        List<CandidateValidationError> errors)
    {
        if (!TryGetUniqueProperty(root, name, out var element)) return null;
        if (element.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(element.GetString()))
        {
            errors.Add(new("invalid_type", path, "O campo deve ser texto não vazio."));
            return null;
        }
        return element.GetString()!;
    }

    private static int? ReadInteger(
        JsonElement root,
        string name,
        string path,
        List<CandidateValidationError> errors)
    {
        if (!TryGetUniqueProperty(root, name, out var element)) return null;
        if (element.ValueKind != JsonValueKind.Number || !element.TryGetInt32(out var value))
        {
            errors.Add(new("invalid_type", path, "O campo deve ser um número inteiro."));
            return null;
        }
        return value;
    }

    private static Guid? ReadGuid(
        JsonElement root,
        string name,
        string path,
        List<CandidateValidationError> errors)
    {
        var value = ReadString(root, name, path, errors);
        if (value is null) return null;
        if (!Guid.TryParse(value, out var parsed))
        {
            errors.Add(new("invalid_guid", path, "O identificador deve ser um GUID válido."));
            return null;
        }
        return parsed;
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

    private static CandidateImportEnvelopeResult Invalid(string code, string path, string message) =>
        new(null, [new(code, path, message)]);
}
