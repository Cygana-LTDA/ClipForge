using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>
/// Typed reads of contract fields (not props) that report the generic <c>schema.*</c> codes.
/// Every method returns false after reporting, so callers skip the checks that depend on the
/// field ("nó com tipo errado ou ausente não recebe as checagens que dependem dele").
/// </summary>
internal sealed class AnimationFieldReader(AnimationIssueSink sink)
{
    public AnimationIssueSink Sink { get; } = sink;

    public bool RequireObject(JsonElement element, string path, string what)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            return true;
        }

        TypeError(path, "object", element, $"{what} precisa ser um objeto JSON.");
        return false;
    }

    public bool RequireArray(JsonElement element, string path, string what)
    {
        if (element.ValueKind == JsonValueKind.Array)
        {
            return true;
        }

        TypeError(path, "array", element, $"{what} precisa ser uma lista JSON.");
        return false;
    }

    /// <summary>Reports every property outside <paramref name="allowed"/>; the contract is closed.</summary>
    public bool CheckUnknown(JsonElement obj, string path, IReadOnlyCollection<string> allowed, string? hint = null)
    {
        var clean = true;
        foreach (var property in obj.EnumerateObject())
        {
            if (allowed.Contains(property.Name))
            {
                continue;
            }

            clean = false;
            Sink.Error(AnimationIssueCodes.SchemaUnknownProperty, AnimationJsonPointer.Append(path, property.Name),
                $"A propriedade \"{property.Name}\" não faz parte do contrato neste ponto.",
                expected: Strings(allowed),
                hint: hint ?? "Remova a propriedade. Campos aceitos aqui: " + string.Join(", ", allowed) + ".");
        }

        return clean;
    }

    public bool TryGetRequired(JsonElement obj, string name, string path, out JsonElement value, string? hint = null)
    {
        if (obj.TryGetProperty(name, out value))
        {
            return true;
        }

        Sink.Error(AnimationIssueCodes.SchemaRequired, AnimationJsonPointer.Append(path, name),
            $"O campo obrigatório \"{name}\" está ausente.", hint: hint);
        return false;
    }

    public bool TryString(JsonElement element, string path, out string value)
    {
        if (element.ValueKind == JsonValueKind.String)
        {
            value = element.GetString()!;
            return true;
        }

        value = "";
        TypeError(path, "string", element, "O valor precisa ser uma string.");
        return false;
    }

    /// <summary>String with a length in Unicode code points inside <c>[min, max]</c>.</summary>
    public bool TryText(JsonElement element, string path, int min, int max, out string value)
    {
        if (!TryString(element, path, out value))
        {
            return false;
        }

        var length = AnimationFormats.CodePointCount(value);
        if (length >= min && length <= max)
        {
            return true;
        }

        Sink.Error(AnimationIssueCodes.SchemaStringLength, path,
            $"O texto tem {Int(length)} caracteres; o campo aceita de {Int(min)} a {Int(max)}.",
            expected: Range(min, max), actual: JsonValue.Create(length));
        return false;
    }

    public bool TryBoolean(JsonElement element, string path, out bool value)
    {
        value = element.ValueKind == JsonValueKind.True;
        if (element.ValueKind is JsonValueKind.True or JsonValueKind.False)
        {
            return true;
        }

        TypeError(path, "boolean", element, "O valor precisa ser true ou false.");
        return false;
    }

    /// <summary>
    /// A finite number of integral value. Integers are accepted by value: <c>90.0</c> is 90,
    /// because JSON.parse cannot tell the two forms apart.
    /// </summary>
    public bool TryIntegerValue(JsonElement element, string path, out double value)
    {
        value = 0;
        if (element.ValueKind != JsonValueKind.Number)
        {
            TypeError(path, "integer", element, "O valor precisa ser um número inteiro.");
            return false;
        }

        if (!AnimationStrictJson.TryGetFinite(element, out value))
        {
            NotFinite(path, element);
            return false;
        }

        if (Math.Floor(value) == value)
        {
            return true;
        }

        Sink.Error(AnimationIssueCodes.SchemaType, path,
            $"O valor {element.GetRawText()} não é inteiro.",
            expected: JsonValue.Create("integer"), actual: JsonValue.Create(value),
            hint: "Use um número sem parte fracionária.");
        return false;
    }

    /// <summary>Integer in <c>[min, max]</c>; outside it the code is <c>schema.range</c>.</summary>
    public bool TryInteger(JsonElement element, string path, long min, long max, out int value, string? hint = null)
    {
        value = 0;
        if (!TryIntegerValue(element, path, out var number))
        {
            return false;
        }

        if (number < min || number > max)
        {
            Sink.Error(AnimationIssueCodes.SchemaRange, path,
                max == int.MaxValue
                    ? $"O valor {Num(number)} precisa ser maior ou igual a {Int(min)}."
                    : $"O valor {Num(number)} está fora do intervalo de {Int(min)} a {Int(max)}.",
                expected: max == int.MaxValue ? new JsonObject { ["min"] = min } : Range(min, max),
                actual: JsonValue.Create(number), hint: hint);
            return false;
        }

        value = (int)number;
        return true;
    }

    public bool TryNumber(JsonElement element, string path, out double value)
    {
        value = 0;
        if (element.ValueKind != JsonValueKind.Number)
        {
            TypeError(path, "number", element, "O valor precisa ser um número.");
            return false;
        }

        if (AnimationStrictJson.TryGetFinite(element, out value))
        {
            return true;
        }

        NotFinite(path, element);
        return false;
    }

    public void NotFinite(string path, JsonElement element) =>
        Sink.Error(AnimationIssueCodes.NumberNotFinite, path,
            $"O número {element.GetRawText()} não cabe num double finito.",
            actual: JsonValue.Create(element.GetRawText()),
            hint: "Use um valor finito; não existe Infinity nem NaN em JSON.");

    public void TypeError(string path, string expectedType, JsonElement actual, string message) =>
        Sink.Error(AnimationIssueCodes.SchemaType, path,
            $"{message} Recebido: {AnimationStrictJson.KindName(actual.ValueKind)}.",
            expected: JsonValue.Create(expectedType),
            actual: JsonValue.Create(AnimationStrictJson.KindName(actual.ValueKind)),
            hint: actual.ValueKind == JsonValueKind.Null ? "null não equivale a ausência: remova o campo ou dê um valor." : null);

    public static JsonObject Range(double min, double max) => new() { ["min"] = min, ["max"] = max };

    public static JsonObject Range(long min, long max) => new() { ["min"] = min, ["max"] = max };

    public static JsonArray Strings(IEnumerable<string> values) => new(values.Select(value => (JsonNode?)JsonValue.Create(value)).ToArray());

    public static string Int(long value) => value.ToString(CultureInfo.InvariantCulture);

    public static string Num(double value) => AnimationCanonicalJson.FormatNumber(value);
}
