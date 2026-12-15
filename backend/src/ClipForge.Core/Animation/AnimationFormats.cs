using System.Globalization;
using System.Text.RegularExpressions;

namespace ClipForge.Core.Animation;

/// <summary>
/// Lexical formats of the animation contracts. Patterns use <c>[0-9]</c> and <c>\z</c> on
/// purpose: in .NET <c>\d</c> matches non-ASCII digits and <c>$</c> accepts a trailing newline,
/// and JavaScript does neither. Keep them identical to the TypeScript validator.
/// </summary>
public static partial class AnimationFormats
{
    public const int SlugMaxLength = 64;
    public const int TokenMaxLength = 64;
    public const int EntryIdMaxLength = 64;
    public const int UrlMaxLength = 2048;

    public static readonly IReadOnlyList<string> BaseColorTokens = ["bg", "fg", "accent", "muted"];
    public static readonly IReadOnlyList<string> BaseFontTokens = ["display", "body"];

    [GeneratedRegex(@"\A[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\z", RegexOptions.CultureInvariant)]
    private static partial Regex UuidPattern();

    [GeneratedRegex(@"\A[a-z0-9]+(-[a-z0-9]+)*\z", RegexOptions.CultureInvariant)]
    private static partial Regex SlugPattern();

    [GeneratedRegex(@"\A[a-z0-9]+(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*)*\z", RegexOptions.CultureInvariant)]
    private static partial Regex EntryIdPattern();

    [GeneratedRegex(@"\A[a-zA-Z][a-zA-Z0-9]*(\.[a-zA-Z0-9-]+)*\z", RegexOptions.CultureInvariant)]
    private static partial Regex TokenPattern();

    [GeneratedRegex(@"\A#[0-9a-fA-F]{6}\z", RegexOptions.CultureInvariant)]
    private static partial Regex HexColorPattern();

    [GeneratedRegex(@"\A[0-9a-f]{64}\z", RegexOptions.CultureInvariant)]
    private static partial Regex Sha256Pattern();

    [GeneratedRegex(@"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\z", RegexOptions.CultureInvariant)]
    private static partial Regex DatePattern();

    [GeneratedRegex(@"\A[a-z][a-zA-Z0-9]{0,47}\z", RegexOptions.CultureInvariant)]
    private static partial Regex PropNamePattern();

    [GeneratedRegex(@"\A(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-[0-9A-Za-z.-]+)?(\+[0-9A-Za-z.-]+)?\z", RegexOptions.CultureInvariant)]
    private static partial Regex SemVerPattern();

    [GeneratedRegex(@"\Ahttps?://[^\s/?#]+([/?#][^\s]*)?\z", RegexOptions.CultureInvariant | RegexOptions.IgnoreCase)]
    private static partial Regex HttpUrlPattern();

    /// <summary>Canonical 8-4-4-4-12 hexadecimal UUID, any case, excluding the nil UUID.</summary>
    public static bool IsUuid(string value) =>
        UuidPattern().IsMatch(value) && Guid.Parse(value) != Guid.Empty;

    public static bool IsSlug(string value) => SlugPattern().IsMatch(value);

    public static bool IsEntryId(string value) => EntryIdPattern().IsMatch(value);

    public static bool IsToken(string value) => value.Length <= TokenMaxLength && TokenPattern().IsMatch(value);

    public static bool IsHexColor(string value) => HexColorPattern().IsMatch(value);

    /// <summary>Lowercase hexadecimal SHA-256, as every hash in the animation contracts.</summary>
    public static bool IsSha256(string value) => Sha256Pattern().IsMatch(value);

    public static bool IsPropName(string value) => PropNamePattern().IsMatch(value);

    public static bool IsSemVer(string value) => SemVerPattern().IsMatch(value);

    /// <summary>AAAA-MM-DD that is a real calendar date (2026-02-30 is rejected).</summary>
    public static bool IsCalendarDate(string value) =>
        DatePattern().IsMatch(value) &&
        DateOnly.TryParseExact(value, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out _);

    /// <summary>
    /// Absolute http or https URL with a host and no whitespace. The check is lexical on purpose:
    /// the URL is a citation, never fetched by the engine.
    /// </summary>
    public static bool IsHttpUrl(string value) =>
        HttpUrlPattern().IsMatch(value) && !value.Any(char.IsControl);

    /// <summary>Repository-relative font path: forward slashes, no root, no drive, no <c>..</c>.</summary>
    public static bool IsRelativeFilePath(string value)
    {
        if (value.Length == 0 || value.StartsWith('/') || value.Contains('\\') || value.Contains(':') || value.Any(char.IsControl))
        {
            return false;
        }

        return value.Split('/').All(segment => segment.Length > 0 && segment != "." && segment != "..");
    }

    /// <summary>Unicode code points: an emoji counts as one, as in the TypeScript validator.</summary>
    public static int CodePointCount(string value)
    {
        var count = 0;
        for (var i = 0; i < value.Length; i++)
        {
            if (char.IsHighSurrogate(value[i]) && i + 1 < value.Length && char.IsLowSurrogate(value[i + 1]))
            {
                i++;
            }

            count++;
        }

        return count;
    }
}
