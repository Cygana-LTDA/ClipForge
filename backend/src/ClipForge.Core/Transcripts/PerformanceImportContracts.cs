using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Transcripts;

public static class PerformanceImportContract
{
    public const string Contract = "clipforge.performance-import";
    public const int SchemaVersion = 1;
    public const int MaximumCharacters = 1_048_576;
    public const int MaximumObservations = 500;
}

public sealed record PerformanceImportSource(
    [property: JsonRequired] string Provider,
    [property: JsonRequired] string AccountReference,
    [property: JsonRequired] string AuthorizationReference);

public sealed record PerformanceMetrics(
    [property: JsonRequired] long Views,
    [property: JsonRequired] long Impressions,
    [property: JsonRequired] long Clicks,
    [property: JsonRequired] long Likes,
    [property: JsonRequired] long Comments,
    [property: JsonRequired] long Shares,
    double? WatchTimeSeconds,
    decimal? Spend,
    string? Currency);

public sealed record PerformanceObservationImport(
    [property: JsonRequired] Guid ClipId,
    string? CampaignId,
    string? AssetId,
    [property: JsonRequired] DateTimeOffset ObservedAt,
    [property: JsonRequired] PerformanceMetrics Metrics);

public sealed record PerformanceImportDocument(
    [property: JsonRequired] string Contract,
    [property: JsonRequired] int SchemaVersion,
    [property: JsonRequired] PerformanceImportSource Source,
    [property: JsonRequired] IReadOnlyList<PerformanceObservationImport> Observations);

public sealed record PerformanceImportParseResult(
    PerformanceImportDocument? Document,
    IReadOnlyList<CandidateValidationError> Errors)
{
    public bool IsValid => Document is not null && Errors.Count == 0;
}

public static class PerformanceImportParser
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        MaxDepth = 20
    };

    public static PerformanceImportParseResult Parse(string json)
    {
        ArgumentNullException.ThrowIfNull(json);
        if (json.Length > PerformanceImportContract.MaximumCharacters)
            return Invalid("import_too_large", "$", "O arquivo de métricas excede o limite permitido.");
        JsonDocument root;
        try
        {
            root = JsonDocument.Parse(json, new JsonDocumentOptions
            {
                AllowTrailingCommas = false,
                CommentHandling = JsonCommentHandling.Disallow,
                MaxDepth = 20
            });
        }
        catch (JsonException exception)
        {
            return Invalid("invalid_json", "$", $"O arquivo não contém JSON válido: {exception.Message}");
        }
        using (root)
        {
            var duplicate = FindDuplicate(root.RootElement, "$");
            if (duplicate is not null) return Invalid("duplicate_property", duplicate, "A propriedade aparece mais de uma vez.");
        }

        PerformanceImportDocument? document;
        try { document = JsonSerializer.Deserialize<PerformanceImportDocument>(json, JsonOptions); }
        catch (JsonException exception) { return Invalid("invalid_contract", "$", exception.Message); }
        if (document is null) return Invalid("invalid_root", "$", "A raiz deve ser um objeto.");
        var errors = new List<CandidateValidationError>();
        if (document.Contract != PerformanceImportContract.Contract)
            errors.Add(new("unsupported_contract", "$.contract", "O contrato de métricas não é suportado."));
        if (document.SchemaVersion != PerformanceImportContract.SchemaVersion)
            errors.Add(new("unsupported_schema", "$.schemaVersion", "A versão do contrato de métricas não é suportada."));
        if (document.Source is null)
            errors.Add(new("missing_property", "$.source", "A origem é obrigatória."));
        else
        {
            ValidateText(document.Source.Provider, "$.source.provider", 50, errors);
            ValidateText(document.Source.AccountReference, "$.source.accountReference", 200, errors);
            ValidateText(document.Source.AuthorizationReference, "$.source.authorizationReference", 500, errors);
        }
        if (document.Observations is null || document.Observations.Count is < 1 or > PerformanceImportContract.MaximumObservations)
            errors.Add(new("invalid_count", "$.observations", $"Informe entre 1 e {PerformanceImportContract.MaximumObservations} observações."));
        else
        {
            for (var i = 0; i < document.Observations.Count; i++) Validate(document.Observations[i], i, errors);
        }
        return errors.Count == 0 ? new(document, []) : new(null, errors);
    }

    private static void Validate(PerformanceObservationImport observation, int index, List<CandidateValidationError> errors)
    {
        var path = $"$.observations[{index}]";
        if (observation.ClipId == Guid.Empty) errors.Add(new("invalid_guid", path + ".clipId", "clipId deve ser um GUID não vazio."));
        if (observation.ObservedAt == default) errors.Add(new("invalid_timestamp", path + ".observedAt", "observedAt é obrigatório."));
        if (observation.CampaignId?.Length > 200) errors.Add(new("text_too_long", path + ".campaignId", "campaignId excede 200 caracteres."));
        if (observation.AssetId?.Length > 200) errors.Add(new("text_too_long", path + ".assetId", "assetId excede 200 caracteres."));
        if (observation.Metrics is null)
        {
            errors.Add(new("missing_property", path + ".metrics", "As métricas são obrigatórias."));
            return;
        }
        var metrics = observation.Metrics;
        foreach (var item in new Dictionary<string, long>
        {
            ["views"] = metrics.Views, ["impressions"] = metrics.Impressions, ["clicks"] = metrics.Clicks,
            ["likes"] = metrics.Likes, ["comments"] = metrics.Comments, ["shares"] = metrics.Shares
        }) if (item.Value < 0) errors.Add(new("negative_metric", path + ".metrics." + item.Key, "A métrica não pode ser negativa."));
        if (metrics.WatchTimeSeconds < 0) errors.Add(new("negative_metric", path + ".metrics.watchTimeSeconds", "A métrica não pode ser negativa."));
        if (metrics.Spend < 0) errors.Add(new("negative_metric", path + ".metrics.spend", "A métrica não pode ser negativa."));
        if (metrics.Spend is not null && (metrics.Currency is null || metrics.Currency.Length != 3 || !metrics.Currency.All(char.IsLetter)))
            errors.Add(new("invalid_currency", path + ".metrics.currency", "Informe a moeda ISO de três letras quando houver gasto."));
        if (metrics.Currency is not null && metrics.Spend is null)
            errors.Add(new("orphan_currency", path + ".metrics.currency", "Moeda só é permitida quando houver gasto."));
    }

    private static void ValidateText(string? value, string path, int maxLength, List<CandidateValidationError> errors)
    {
        if (string.IsNullOrWhiteSpace(value)) errors.Add(new("invalid_text", path, "O campo deve ser texto não vazio."));
        else if (value.Length > maxLength) errors.Add(new("text_too_long", path, $"O campo excede {maxLength} caracteres."));
    }

    private static string? FindDuplicate(JsonElement element, string path)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
            {
                var next = path + "." + property.Name;
                if (!seen.Add(property.Name)) return next;
                var nested = FindDuplicate(property.Value, next);
                if (nested is not null) return nested;
            }
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            var index = 0;
            foreach (var item in element.EnumerateArray())
            {
                var nested = FindDuplicate(item, $"{path}[{index++}]");
                if (nested is not null) return nested;
            }
        }
        return null;
    }

    private static PerformanceImportParseResult Invalid(string code, string path, string message) =>
        new(null, [new(code, path, message)]);
}
