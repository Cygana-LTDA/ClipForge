using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClipForge.Core.VerticalAds;

/// <summary>One explicit contract violation. Paths use JSONPath-like notation (<c>$.takes[2].end</c>).</summary>
public sealed record VerticalAdContractError(string Code, string Path, string Message);

/// <summary>
/// Result of parsing one of the vertical-ad documents written by the <c>clipforge-vertical-ad</c> Skill.
/// A document is either fully valid or rejected with every error found; invalid data is never repaired.
/// </summary>
public sealed class VerticalAdParseResult<T> where T : class
{
    internal VerticalAdParseResult(T? value, IReadOnlyList<VerticalAdContractError> errors)
    {
        Errors = errors;
        Value = errors.Count == 0 ? value : null;
    }

    public T? Value { get; }
    public IReadOnlyList<VerticalAdContractError> Errors { get; }
    public bool IsValid => Value is not null && Errors.Count == 0;

    public T Require() => IsValid ? Value! : throw new VerticalAdContractException(Errors);

    internal static VerticalAdParseResult<T> Invalid(string code, string path, string message) =>
        new(null, [new(code, path, message)]);
}

public sealed class VerticalAdContractException(IReadOnlyList<VerticalAdContractError> errors)
    : Exception(errors.Count == 0 ? "Documento inválido." : $"{errors[0].Path}: {errors[0].Message}")
{
    public IReadOnlyList<VerticalAdContractError> Errors { get; } = errors;
}

/// <summary>
/// Strict, path-aware reader over <see cref="JsonElement"/>. It records every type or range error instead of
/// throwing, so a caller can report the complete list. Unknown properties are tolerated on purpose: the Skill's
/// Python scripts ignore them (for example <c>takes[].raw</c> in the Pixel edit), and rejecting them here would make
/// the app refuse documents that the render pipeline accepts.
/// </summary>
internal sealed class ContractReader
{
    private static readonly JsonDocumentOptions DocumentOptions = new()
    {
        AllowTrailingCommas = false,
        CommentHandling = JsonCommentHandling.Disallow,
        MaxDepth = 64,
    };

    public List<VerticalAdContractError> Errors { get; } = [];

    public void Error(string code, string path, string message) => Errors.Add(new(code, path, message));

    /// <summary>Parses the text and rejects duplicate keys, which Python's json module would silently collapse.</summary>
    public static JsonDocument? Parse(string json, int maximumCharacters, out VerticalAdContractError? error)
    {
        ArgumentNullException.ThrowIfNull(json);
        error = null;
        if (json.Length > maximumCharacters)
        {
            error = new("document_too_large", "$", $"O documento excede {maximumCharacters} caracteres.");
            return null;
        }
        JsonDocument document;
        try { document = JsonDocument.Parse(json, DocumentOptions); }
        catch (JsonException exception)
        {
            error = new("invalid_json", "$", $"O arquivo não contém JSON válido: {exception.Message}");
            return null;
        }
        var duplicate = FindDuplicate(document.RootElement, "$");
        if (duplicate is not null)
        {
            document.Dispose();
            error = new("duplicate_property", duplicate, "A propriedade aparece mais de uma vez.");
            return null;
        }
        if (document.RootElement.ValueKind != JsonValueKind.Object)
        {
            document.Dispose();
            error = new("invalid_root", "$", "A raiz deve ser um objeto JSON.");
            return null;
        }
        return document;
    }

    public void RequireContract(JsonElement root, string schema, IReadOnlyCollection<int> versions, out int version)
    {
        version = 0;
        var actual = OptionalString(root, "schema", "$.schema");
        if (actual != schema)
            Error("unsupported_schema", "$.schema", $"schema deve ser \"{schema}\".");
        if (!root.TryGetProperty("version", out var value) || value.ValueKind != JsonValueKind.Number || !value.TryGetInt32(out version))
        {
            Error("unsupported_version", "$.version", $"version deve ser um inteiro entre as versões suportadas ({string.Join(", ", versions)}).");
            version = 0;
            return;
        }
        if (!versions.Contains(version))
        {
            Error("unsupported_version", "$.version", $"A versão {version} não é suportada (aceitas: {string.Join(", ", versions)}).");
            version = 0;
        }
    }

    public static bool Has(JsonElement obj, string name) => obj.TryGetProperty(name, out _);

    public static bool IsPresent(JsonElement obj, string name) =>
        obj.TryGetProperty(name, out var value) && value.ValueKind != JsonValueKind.Null;

    public string? RequiredString(JsonElement obj, string name, string path, int maximumLength = 4096)
    {
        if (!obj.TryGetProperty(name, out var value))
        {
            Error("missing_property", path, "Campo obrigatório ausente.");
            return null;
        }
        return ReadString(value, path, maximumLength, allowNull: false);
    }

    public string? OptionalString(JsonElement obj, string name, string path, int maximumLength = 4096) =>
        obj.TryGetProperty(name, out var value) ? ReadString(value, path, maximumLength, allowNull: true) : null;

    public string? ReadString(JsonElement value, string path, int maximumLength, bool allowNull)
    {
        if (value.ValueKind == JsonValueKind.Null && allowNull) return null;
        if (value.ValueKind != JsonValueKind.String)
        {
            Error("invalid_type", path, allowNull ? "Deve ser texto ou null." : "Deve ser texto.");
            return null;
        }
        var text = value.GetString()!;
        if (string.IsNullOrWhiteSpace(text))
        {
            Error("empty_text", path, "O texto não pode ser vazio.");
            return null;
        }
        if (text.Length > maximumLength)
        {
            Error("text_too_long", path, $"O texto excede {maximumLength} caracteres.");
            return null;
        }
        if (text.Contains('\0'))
        {
            Error("invalid_text", path, "O texto contém caractere nulo.");
            return null;
        }
        return text;
    }

    /// <summary>Reads text that may legitimately be empty (for example a heard transcript), but still typed.</summary>
    public string? OptionalLooseString(JsonElement obj, string name, string path, int maximumLength = 4096)
    {
        if (!obj.TryGetProperty(name, out var value) || value.ValueKind == JsonValueKind.Null) return null;
        if (value.ValueKind != JsonValueKind.String)
        {
            Error("invalid_type", path, "Deve ser texto ou null.");
            return null;
        }
        var text = value.GetString()!;
        if (text.Length > maximumLength)
        {
            Error("text_too_long", path, $"O texto excede {maximumLength} caracteres.");
            return null;
        }
        return text;
    }

    public double? RequiredNumber(JsonElement obj, string name, string path, double minimum = double.MinValue,
        double maximum = double.MaxValue, bool exclusiveMinimum = false)
    {
        if (!obj.TryGetProperty(name, out var value))
        {
            Error("missing_property", path, "Campo obrigatório ausente.");
            return null;
        }
        return ReadNumber(value, path, minimum, maximum, exclusiveMinimum, allowNull: false);
    }

    public double? OptionalNumber(JsonElement obj, string name, string path, double minimum = double.MinValue,
        double maximum = double.MaxValue, bool exclusiveMinimum = false) =>
        obj.TryGetProperty(name, out var value) ? ReadNumber(value, path, minimum, maximum, exclusiveMinimum, allowNull: true) : null;

    public double? ReadNumber(JsonElement value, string path, double minimum, double maximum, bool exclusiveMinimum, bool allowNull)
    {
        if (value.ValueKind == JsonValueKind.Null && allowNull) return null;
        if (value.ValueKind != JsonValueKind.Number || !value.TryGetDouble(out var number) || !double.IsFinite(number))
        {
            Error("invalid_type", path, allowNull ? "Deve ser número ou null." : "Deve ser número.");
            return null;
        }
        var belowMinimum = exclusiveMinimum ? number <= minimum : number < minimum;
        if (belowMinimum || number > maximum)
        {
            var lower = minimum == double.MinValue ? "" : (exclusiveMinimum ? $"> {Format(minimum)}" : $">= {Format(minimum)}");
            var upper = maximum == double.MaxValue ? "" : $"<= {Format(maximum)}";
            Error("out_of_range", path, $"Valor fora do intervalo ({string.Join(" e ", new[] { lower, upper }.Where(x => x.Length > 0))}).");
            return null;
        }
        return number;
    }

    public int? RequiredInteger(JsonElement obj, string name, string path, int minimum = int.MinValue, int maximum = int.MaxValue)
    {
        if (!obj.TryGetProperty(name, out var value))
        {
            Error("missing_property", path, "Campo obrigatório ausente.");
            return null;
        }
        return ReadInteger(value, path, minimum, maximum, allowNull: false);
    }

    public int? OptionalInteger(JsonElement obj, string name, string path, int minimum = int.MinValue, int maximum = int.MaxValue) =>
        obj.TryGetProperty(name, out var value) ? ReadInteger(value, path, minimum, maximum, allowNull: true) : null;

    /// <summary>
    /// Accepts integral JSON numbers, including <c>30.0</c>: Python may write a computed integer as a float. A
    /// fractional value is an error, never truncated (Python's <c>int()</c> would truncate it silently).
    /// </summary>
    public int? ReadInteger(JsonElement value, string path, int minimum, int maximum, bool allowNull)
    {
        if (value.ValueKind == JsonValueKind.Null && allowNull) return null;
        if (value.ValueKind != JsonValueKind.Number || !value.TryGetDouble(out var number) || !double.IsFinite(number)
            || Math.Floor(number) != number || number < int.MinValue || number > int.MaxValue)
        {
            Error("invalid_type", path, "Deve ser um número inteiro.");
            return null;
        }
        var integer = (int)number;
        if (integer < minimum || integer > maximum)
        {
            Error("out_of_range", path, $"Valor fora do intervalo ({minimum} a {maximum}).");
            return null;
        }
        return integer;
    }

    public bool? RequiredBool(JsonElement obj, string name, string path)
    {
        if (!obj.TryGetProperty(name, out var value))
        {
            Error("missing_property", path, "Campo obrigatório ausente.");
            return null;
        }
        return ReadBool(value, path, allowNull: false);
    }

    public bool? OptionalBool(JsonElement obj, string name, string path) =>
        obj.TryGetProperty(name, out var value) ? ReadBool(value, path, allowNull: true) : null;

    private bool? ReadBool(JsonElement value, string path, bool allowNull)
    {
        if (value.ValueKind == JsonValueKind.Null && allowNull) return null;
        if (value.ValueKind is JsonValueKind.True or JsonValueKind.False) return value.GetBoolean();
        Error("invalid_type", path, allowNull ? "Deve ser booleano ou null." : "Deve ser booleano.");
        return null;
    }

    public JsonElement? RequiredObject(JsonElement obj, string name, string path)
    {
        if (!obj.TryGetProperty(name, out var value))
        {
            Error("missing_property", path, "Campo obrigatório ausente.");
            return null;
        }
        if (value.ValueKind == JsonValueKind.Object) return value;
        Error("invalid_type", path, "Deve ser um objeto.");
        return null;
    }

    public JsonElement? OptionalObject(JsonElement obj, string name, string path)
    {
        if (!obj.TryGetProperty(name, out var value) || value.ValueKind == JsonValueKind.Null) return null;
        if (value.ValueKind == JsonValueKind.Object) return value;
        Error("invalid_type", path, "Deve ser um objeto ou null.");
        return null;
    }

    public JsonElement? RequiredArray(JsonElement obj, string name, string path)
    {
        if (!obj.TryGetProperty(name, out var value))
        {
            Error("missing_property", path, "Campo obrigatório ausente.");
            return null;
        }
        if (value.ValueKind == JsonValueKind.Array) return value;
        Error("invalid_type", path, "Deve ser uma lista.");
        return null;
    }

    public JsonElement? OptionalArray(JsonElement obj, string name, string path)
    {
        if (!obj.TryGetProperty(name, out var value) || value.ValueKind == JsonValueKind.Null) return null;
        if (value.ValueKind == JsonValueKind.Array) return value;
        Error("invalid_type", path, "Deve ser uma lista ou null.");
        return null;
    }

    public DateTimeOffset? RequiredTimestamp(JsonElement obj, string name, string path)
    {
        var text = RequiredString(obj, name, path, 64);
        return text is null ? null : ParseTimestamp(text, path);
    }

    public DateTimeOffset? OptionalTimestamp(JsonElement obj, string name, string path)
    {
        var text = OptionalString(obj, name, path, 64);
        return text is null ? null : ParseTimestamp(text, path);
    }

    private DateTimeOffset? ParseTimestamp(string text, string path)
    {
        // ISO 8601 with an explicit offset or Z: a local time without offset is ambiguous across machines.
        if (DateTimeOffset.TryParse(text, CultureInfo.InvariantCulture, DateTimeStyles.RoundtripKind, out var parsed)
            && TimestampRegex.IsMatch(text))
            return parsed.ToUniversalTime();
        Error("invalid_timestamp", path, "Use data e hora ISO 8601 com fuso (por exemplo 2026-12-01T12:00:00Z).");
        return null;
    }

    private static string Format(double value) => value.ToString("0.###", CultureInfo.InvariantCulture);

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

    private static readonly Regex TimestampRegex = new(@"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,7})?(Z|[+-]\d{2}:\d{2})$", RegexOptions.CultureInvariant);
}

/// <summary>Pure string checks shared by the vertical-ad contracts. No filesystem access happens here.</summary>
public static class VerticalAdNames
{
    private static readonly char[] ForbiddenFileNameCharacters = ['<', '>', ':', '"', '/', '\\', '|', '?', '*'];
    private static readonly Regex IdentifierRegex = new("^[A-Za-z0-9_-]{1,32}$", RegexOptions.CultureInvariant);
    private static readonly Regex SlugRegex = new("^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$", RegexOptions.CultureInvariant);
    private static readonly Regex OutputNameRegex = new(@"^\d{3} - \S(.*\S)?\.mp4$", RegexOptions.CultureInvariant);

    /// <summary>Take and source ids: <c>^[A-Za-z0-9_-]{1,32}$</c> (contract v2; v1 take ids follow it in practice).</summary>
    public static bool IsIdentifier(string? value) => value is not null && IdentifierRegex.IsMatch(value);

    /// <summary>
    /// Workspace folder names. Folders starting with <c>_</c> (raw takes, regression outputs, scripts) are never
    /// workspaces, and dots or separators cannot appear first, which blocks <c>..</c> and hidden folders.
    /// </summary>
    public static bool IsWorkspaceSlug(string? value) =>
        value is not null && SlugRegex.IsMatch(value) && !value.Contains("..", StringComparison.Ordinal);

    /// <summary>
    /// A single Windows-safe file name: no separators, no reserved characters, no control characters, not
    /// <c>.</c>/<c>..</c> and no trailing dot or space (Windows would silently strip them).
    /// </summary>
    public static bool IsPlainFileName(string? value, int maximumLength = 200)
    {
        if (string.IsNullOrEmpty(value) || value.Length > maximumLength) return false;
        if (value is "." or "..") return false;
        if (value.IndexOfAny(ForbiddenFileNameCharacters) >= 0 || value.Any(char.IsControl)) return false;
        if (value != value.Trim() || value.EndsWith('.')) return false;
        var stem = value.Split('.')[0].ToUpperInvariant();
        // Windows device names cannot be file names in any folder.
        return stem is not ("CON" or "PRN" or "AUX" or "NUL")
            && !(stem.Length == 4 && (stem.StartsWith("COM", StringComparison.Ordinal) || stem.StartsWith("LPT", StringComparison.Ordinal))
                && char.IsAsciiDigit(stem[3]));
    }

    /// <summary>
    /// Delivery names created by the app (music versions): <c>NNN - Título.mp4</c>, a plain file name that lands in the
    /// folder of the edit's output. Separators are refused instead of stripped so a name never escapes that folder.
    /// </summary>
    public static string? ValidateOutputName(string? value)
    {
        if (string.IsNullOrEmpty(value)) return "Informe outputName no formato \"NNN - Título.mp4\".";
        if (value.Length > 180) return "outputName pode ter no máximo 180 caracteres.";
        if (value.Contains('/') || value.Contains('\\') || value.Contains("..", StringComparison.Ordinal))
            return "outputName não pode conter separadores de caminho nem \"..\".";
        if (!IsPlainFileName(value, 180)) return "outputName contém caracteres não permitidos em nomes de arquivo.";
        if (!OutputNameRegex.IsMatch(value)) return "outputName deve seguir o formato \"NNN - Título.mp4\" (três dígitos, \" - \", título e .mp4).";
        return null;
    }

    /// <summary>
    /// A path relative to a document's folder that cannot leave it: not rooted, no drive, no <c>.</c>/<c>..</c>
    /// segments, every segment a plain file name. The app serves files from such paths (stems, gaze strips).
    /// </summary>
    public static bool IsRelativeInside(string? value)
    {
        if (string.IsNullOrEmpty(value) || value.Length > 500) return false;
        if (value.StartsWith('/') || value.StartsWith('\\') || value.Contains(':')) return false;
        var segments = value.Split('/', '\\');
        return segments.All(segment => segment.Length > 0 && segment != "." && segment != ".." && IsPlainFileName(segment));
    }

    /// <summary>Text normalization used by the Skill's anchors (<c>speech.norm</c>): lowercase, word characters only.</summary>
    public static string NormalizeWord(string text) => NonWordRegex.Replace(text.ToLowerInvariant(), "");

    /// <summary>Tokens of a verified take text (<c>speech.parse_marked_text</c>): <c>|</c> breaks captions, <c>*</c> marks keywords.</summary>
    public static IReadOnlyList<string> TakeTokens(string text) =>
        text.Split('|').SelectMany(group => group.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries))
            .Select(token => token.TrimStart('*')).ToArray();

    private static readonly Regex NonWordRegex = new(@"[^\w]", RegexOptions.CultureInvariant);
}
