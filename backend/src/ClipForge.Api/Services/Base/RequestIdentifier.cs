namespace ClipForge.Api.Services.Base;

/// <summary>What a request may call itself, its agent or its Skill.</summary>
internal static class RequestIdentifier
{
    internal static bool IsIdentifier(string? value, bool allowPlus = false) =>
        value is { Length: > 0 and <= 128 }
        && value.All(character => char.IsAsciiLetterOrDigit(character) || character is '.' or '_' or '-' or ':'
            || (allowPlus && character == '+'));
}
