using System.Text.RegularExpressions;

namespace ClipForge.Core.Transcripts;

/// <summary>Where a sentence ends, by the punctuation of a word. The one rule of the program: the edges of a candidate and the blocks of a caption read it.</summary>
internal static partial class SentenceEnd
{
    private static readonly HashSet<string> Shortened = new(StringComparer.OrdinalIgnoreCase)
    {
        "Mr", "Mrs", "Ms", "Dr", "Dra", "Prof", "Profa", "Sr", "Sra", "Srta", "Jr", "St", "Gen", "Col", "Sgt", "Capt", "Lt", "Rev", "Hon", "Gov",
        "Sen", "Rep", "vs", "Inc", "Ltd", "Corp", "Co", "approx", "Fig", "Ph.D", "Exmo"
    };

    /// <param name="next">The word after it, when known: a transcript may write «1.5» in two pieces.</param>
    public static bool Is(string text, string? next = null)
    {
        var said = text.TrimEnd().TrimEnd('"', '\'', '”', '’', '»', ')', ']');
        if (said.EndsWith('!') || said.EndsWith('?') || said.EndsWith('…') || said.EndsWith("..", StringComparison.Ordinal)) return true;
        if (!said.EndsWith('.')) return false;
        var word = said[..^1];
        word = word[(word.LastIndexOfAny([' ', '\t', '\n', '"', '\'', '“', '‘', '«', '(', '[']) + 1)..];
        // A dot inside or after letters that stand for words does not say whether the sentence goes on, so it never ends one.
        if (Shortened.Contains(word) || Initials().IsMatch(word)) return false;
        return !(word.Length != 0 && char.IsAsciiDigit(word[^1]) && next?.TrimStart() is [>= '0' and <= '9', ..]);
    }

    // «U.S», «a.m», and the «J» of a name. A vowel alone is a word: «So do I.», «É.»
    [GeneratedRegex(@"^(?:(?:\p{L}\.)+\p{L}|[B-DF-HJ-NP-Z])$")] private static partial Regex Initials();
}
