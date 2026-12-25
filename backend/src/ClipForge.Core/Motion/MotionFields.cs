using System.Text.Json;

namespace ClipForge.Core.Motion;

/// <summary>
/// Reading of the parts of an animated value (<see cref="MotionTrack"/>): what is asked of every field, with the codes both
/// languages give. Twin of animation/src/time/fields.ts.
/// </summary>
internal static class MotionFields
{
    public static bool TryFinite(JsonElement element, out double value)
    {
        value = 0;
        return element.ValueKind == JsonValueKind.Number && element.TryGetDouble(out value) && double.IsFinite(value);
    }

    /// <summary>Integers are accepted by value (12.0 is 12): JavaScript cannot tell them apart.</summary>
    public static bool IsIndex(double value) => Math.Floor(value) == value && value is >= 0 and <= int.MaxValue;

    /// <summary>A literal such as 1e400, where a number is read: the code every other field of a document gives.</summary>
    public static void NotFinite(string path, List<MotionIssue> issues) =>
        issues.Add(new("number.not_finite", path, "O número não cabe num double finito."));

    public static void UnknownKeys(JsonElement obj, string[] allowed, string path, List<MotionIssue> issues, string code = "track.unknown_key")
    {
        foreach (var property in obj.EnumerateObject())
        {
            if (allowed.Contains(property.Name, StringComparer.Ordinal)) continue;
            var pointer = property.Name.Replace("~", "~0", StringComparison.Ordinal).Replace("/", "~1", StringComparison.Ordinal);
            issues.Add(new(code, $"{path}/{pointer}", $"A propriedade «{property.Name}» não existe aqui. Use {string.Join(", ", allowed)}."));
        }
    }

    /// <summary>A required number that passes <paramref name="good"/>; null after reporting <paramref name="code"/> with what the field takes.</summary>
    public static double? Number(JsonElement obj, string key, string path, Func<double, bool> good, string code, string message, List<MotionIssue> issues)
    {
        var present = obj.TryGetProperty(key, out var element);
        if (present && TryFinite(element, out var value))
        {
            if (good(value)) return value;
        }
        else if (present && element.ValueKind == JsonValueKind.Number)
        {
            NotFinite($"{path}/{key}", issues);
            return null;
        }

        issues.Add(new(code, $"{path}/{key}", message));
        return null;
    }
}
