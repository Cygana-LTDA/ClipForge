namespace ClipForge.Api.Services.Publication;

/// <summary>Shared local validation for text recorded in editorial delivery metadata.</summary>
internal static class EditorialField
{
    internal static void Validate(string? value, int limit, string field, bool multiline, Func<string, Exception> error,
        bool allowTab = true, bool rejectDirectionalControls = false)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > limit ||
            value.Any(character => char.IsControl(character) &&
                !(multiline && (character is '\r' or '\n' || allowTab && character == '\t'))) ||
            rejectDirectionalControls && value.Any(character => character is '\u061c' or '\u200e' or '\u200f' or
                >= '\u202a' and <= '\u202e' or >= '\u2066' and <= '\u2069'))
            throw error($"Informe {field} com até {limit} caracteres.");
    }
}
