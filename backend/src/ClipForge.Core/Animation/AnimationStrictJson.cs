using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>
/// Strict JSON reading shared by the document and the manifest. The rules exist so that the C#
/// and the TypeScript validators see the same input: a leading UTF-8 BOM is ignored, the text is
/// limited to 2 MiB, a repeated key is an error (JSON.parse would silently keep the last one) and
/// invalid UTF-8 or UTF-16 is <c>json.invalid</c>. Any failure here ends validation with one issue.
/// </summary>
internal static class AnimationStrictJson
{
    /// <summary>Upper bound for the whole document, in UTF-8 bytes after the BOM.</summary>
    public const int MaxBytes = 2 * 1024 * 1024;

    private static readonly UTF8Encoding StrictUtf8 = new(encoderShouldEmitUTF8Identifier: false, throwOnInvalidBytes: true);

    private static readonly JsonDocumentOptions Options = new()
    {
        AllowTrailingCommas = false,
        CommentHandling = JsonCommentHandling.Disallow,
        // 64 levels of objects/arrays, the root included (the 65th fails); the TypeScript parser
        // applies the same limit, so both validators accept exactly the same texts.
        MaxDepth = 64,
    };

    /// <summary>Encodes a string as UTF-8, or null when it holds a lone surrogate.</summary>
    public static byte[]? TryEncode(string text)
    {
        try
        {
            return StrictUtf8.GetBytes(text);
        }
        catch (EncoderFallbackException)
        {
            return null;
        }
    }

    /// <param name="maxBytes">
    /// Size limit after the BOM. Documents and manifests use <see cref="MaxBytes"/>; the import envelope
    /// (<c>clipforge.animation-import</c>) allows a little more so a 2 MiB document still fits inside it.
    /// </param>
    public static JsonDocument? Parse(ReadOnlyMemory<byte> utf8, AnimationIssueSink sink, int maxBytes = MaxBytes)
    {
        var span = utf8.Span;
        if (span.Length >= 3 && span[0] == 0xEF && span[1] == 0xBB && span[2] == 0xBF)
        {
            utf8 = utf8[3..];
        }

        if (utf8.Length > maxBytes)
        {
            // The catalog has no dedicated size code; json.* is the family that ends validation.
            sink.Error(AnimationIssueCodes.JsonInvalid, "",
                $"O texto tem {utf8.Length.ToString(CultureInfo.InvariantCulture)} bytes e passa do limite de {maxBytes.ToString(CultureInfo.InvariantCulture)} bytes.",
                expected: JsonValue.Create(maxBytes), actual: JsonValue.Create(utf8.Length),
                hint: "Reduza o documento: séries de dados longas costumam ser a causa; até 2000 pontos por série.");
            return null;
        }

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(utf8, Options);
        }
        catch (JsonException exception)
        {
            var where = exception.LineNumber is { } line
                ? $" (linha {(line + 1).ToString(CultureInfo.InvariantCulture)}, byte {(exception.BytePositionInLine ?? 0).ToString(CultureInfo.InvariantCulture)})"
                : "";
            sink.Error(AnimationIssueCodes.JsonInvalid, "",
                $"O texto não é JSON UTF-8 válido{where}.",
                hint: "Envie um único objeto JSON completo, sem comentários, sem vírgula sobrando e com aspas duplas.");
            return null;
        }

        if (!CheckKeysAndStrings(document.RootElement, "", sink))
        {
            document.Dispose();
            return null;
        }

        return document;
    }

    /// <summary>
    /// Walks the tree in document order. The first repeated key is reported with the pointer of
    /// its second occurrence. Strings are decoded here once so a lone escaped surrogate
    /// (<c>"\ud800"</c>) becomes json.invalid instead of an exception later.
    /// </summary>
    private static bool CheckKeysAndStrings(JsonElement element, string path, AnimationIssueSink sink)
    {
        try
        {
            switch (element.ValueKind)
            {
                case JsonValueKind.Object:
                    var names = new HashSet<string>(StringComparer.Ordinal);
                    foreach (var property in element.EnumerateObject())
                    {
                        var childPath = AnimationJsonPointer.Append(path, property.Name);
                        if (!names.Add(property.Name))
                        {
                            sink.Error(AnimationIssueCodes.JsonDuplicateKey, childPath,
                                $"A chave \"{property.Name}\" aparece mais de uma vez no mesmo objeto.",
                                hint: "Deixe uma única ocorrência da chave; o validador não escolhe entre os valores.");
                            return false;
                        }

                        if (!CheckKeysAndStrings(property.Value, childPath, sink))
                        {
                            return false;
                        }
                    }

                    return true;
                case JsonValueKind.Array:
                    var index = 0;
                    foreach (var item in element.EnumerateArray())
                    {
                        if (!CheckKeysAndStrings(item, AnimationJsonPointer.Append(path, index++), sink))
                        {
                            return false;
                        }
                    }

                    return true;
                case JsonValueKind.String:
                    _ = element.GetString();
                    return true;
                default:
                    return true;
            }
        }
        catch (InvalidOperationException)
        {
            sink.Error(AnimationIssueCodes.JsonInvalid, "",
                "O texto contém uma string com codificação inválida (UTF-8 malformado ou surrogate isolado).",
                hint: "Salve o arquivo em UTF-8 e remova escapes \\uD800–\\uDFFF sem par.");
            return false;
        }
    }

    /// <summary>
    /// Reads a JSON number as a finite double. <c>1e400</c> overflows: .NET refuses it and
    /// JavaScript turns it into Infinity, so both validators report <c>number.not_finite</c>.
    /// </summary>
    public static bool TryGetFinite(JsonElement element, out double value) =>
        element.TryGetDouble(out value) && double.IsFinite(value);

    /// <summary>
    /// Converts a validated element to a node with numbers as doubles. The composition only
    /// carries IEEE doubles, the same values JavaScript sees after JSON.parse.
    /// </summary>
    public static JsonNode? ToNode(JsonElement element) => element.ValueKind switch
    {
        JsonValueKind.Object => ToObject(element),
        JsonValueKind.Array => new JsonArray(element.EnumerateArray().Select(ToNode).ToArray()),
        JsonValueKind.String => JsonValue.Create(element.GetString()!),
        JsonValueKind.Number => JsonValue.Create(element.GetDouble()),
        JsonValueKind.True => JsonValue.Create(true),
        JsonValueKind.False => JsonValue.Create(false),
        _ => null,
    };

    private static JsonObject ToObject(JsonElement element)
    {
        var result = new JsonObject();
        foreach (var property in element.EnumerateObject())
        {
            result[property.Name] = ToNode(property.Value);
        }

        return result;
    }

    public static string KindName(JsonValueKind kind) => kind switch
    {
        JsonValueKind.Object => "object",
        JsonValueKind.Array => "array",
        JsonValueKind.String => "string",
        JsonValueKind.Number => "number",
        JsonValueKind.True or JsonValueKind.False => "boolean",
        JsonValueKind.Null => "null",
        _ => "undefined",
    };
}

/// <summary>RFC 6901 pointers into the document as written.</summary>
public static class AnimationJsonPointer
{
    public static string Escape(string token) => token.Replace("~", "~0", StringComparison.Ordinal).Replace("/", "~1", StringComparison.Ordinal);

    public static string Append(string path, string token) => path + "/" + Escape(token);

    public static string Append(string path, int index) => path + "/" + index.ToString(CultureInfo.InvariantCulture);
}
