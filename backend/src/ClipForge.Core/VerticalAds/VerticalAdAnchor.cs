using System.Globalization;
using System.Text.RegularExpressions;

namespace ClipForge.Core.VerticalAds;

public enum VerticalAdAnchorKind
{
    Seconds,
    TakeStart,
    Word,
    WordIndex,
    EndCard,
    Total,
}

/// <summary>
/// Time anchor of the vertical-ad edit (<c>adlib.resolve</c> in the Skill): a JSON number (absolute output second) or
/// a string <c>R1</c> | <c>R1:recado</c> | <c>R1:o#2</c> | <c>R1@2</c> | <c>end</c> | <c>total</c>, with an optional
/// <c>+0.1</c>/<c>-0.3</c> suffix. The grammar must stay identical to the Python resolver: an anchor accepted here
/// but refused by the build would only fail minutes into a render.
/// </summary>
public sealed record VerticalAdAnchor(
    VerticalAdAnchorKind Kind,
    string Raw,
    double Offset,
    double? Seconds = null,
    string? TakeId = null,
    string? Word = null,
    int Occurrence = 1,
    int WordIndex = 0)
{
    // Same split as the Python regex ^(.*?)([+\-]\d+(?:\.\d+)?)?$ applied after removing spaces.
    private static readonly Regex Split = new(@"^(.*?)([+\-]\d+(?:\.\d+)?)?$", RegexOptions.CultureInvariant | RegexOptions.Singleline);

    public static VerticalAdAnchor FromSeconds(double seconds) =>
        new(VerticalAdAnchorKind.Seconds, seconds.ToString(CultureInfo.InvariantCulture), 0, Seconds: seconds);

    /// <summary>Parses the string form. Numeric strings such as <c>"4.2"</c> are take ids for the Python resolver, so they are refused here too.</summary>
    public static bool TryParse(string? text, out VerticalAdAnchor? anchor, out string? error)
    {
        anchor = null;
        error = null;
        if (string.IsNullOrWhiteSpace(text) || text.Length > 200)
        {
            error = "A âncora deve ser um texto não vazio de até 200 caracteres.";
            return false;
        }
        var compact = text.Replace(" ", "", StringComparison.Ordinal);
        var match = Split.Match(compact);
        var core = match.Groups[1].Value;
        var offset = match.Groups[2].Success ? double.Parse(match.Groups[2].Value, CultureInfo.InvariantCulture) : 0.0;
        if (core.Length == 0)
        {
            error = $"Âncora \"{text}\" sem referência (use um trecho, uma palavra, end ou total).";
            return false;
        }
        if (core == "end")
        {
            anchor = new(VerticalAdAnchorKind.EndCard, text, offset);
            return true;
        }
        if (core == "total")
        {
            anchor = new(VerticalAdAnchorKind.Total, text, offset);
            return true;
        }
        if (core.Contains('@'))
        {
            var parts = core.Split('@');
            if (parts.Length != 2 || !VerticalAdNames.IsIdentifier(parts[0]) || !IsDigits(parts[1])
                || !int.TryParse(parts[1], NumberStyles.None, CultureInfo.InvariantCulture, out var index))
            {
                error = $"Âncora \"{text}\" inválida: use TRECHO@ÍNDICE (por exemplo R2@2).";
                return false;
            }
            anchor = new(VerticalAdAnchorKind.WordIndex, text, offset, TakeId: parts[0], WordIndex: index);
            return true;
        }
        if (core.Contains(':'))
        {
            var separator = core.IndexOf(':');
            var take = core[..separator];
            var word = core[(separator + 1)..];
            var occurrence = 1;
            if (word.Contains('#'))
            {
                var pieces = word.Split('#');
                if (pieces.Length != 2 || !IsDigits(pieces[1])
                    || !int.TryParse(pieces[1], NumberStyles.None, CultureInfo.InvariantCulture, out occurrence) || occurrence < 1)
                {
                    error = $"Âncora \"{text}\" inválida: a ocorrência deve ser PALAVRA#N com N >= 1.";
                    return false;
                }
                word = pieces[0];
            }
            if (!VerticalAdNames.IsIdentifier(take) || VerticalAdNames.NormalizeWord(word).Length == 0)
            {
                error = $"Âncora \"{text}\" inválida: use TRECHO:palavra (por exemplo R1:recado).";
                return false;
            }
            anchor = new(VerticalAdAnchorKind.Word, text, offset, TakeId: take, Word: word, Occurrence: occurrence);
            return true;
        }
        if (!VerticalAdNames.IsIdentifier(core))
        {
            error = $"Âncora \"{text}\" inválida: \"{core}\" não é um id de trecho.";
            return false;
        }
        anchor = new(VerticalAdAnchorKind.TakeStart, text, offset, TakeId: core);
        return true;
    }

    /// <summary>
    /// Checks that the anchor can resolve against the edit: the take exists and, when the take has verified text,
    /// the word or word index exists in it. Word timings come from that text in the build (<c>align_text</c>), so a
    /// word missing from the text can never resolve. Takes without text are transcribed at build time and only the
    /// take id is checked.
    /// </summary>
    public string? ValidateAgainst(IReadOnlyDictionary<string, VerticalAdTake> takes)
    {
        if (Kind is VerticalAdAnchorKind.Seconds or VerticalAdAnchorKind.EndCard or VerticalAdAnchorKind.Total) return null;
        if (TakeId is null || !takes.TryGetValue(TakeId, out var take))
            return $"Âncora \"{Raw}\" aponta para o trecho inexistente \"{TakeId}\".";
        if (take.Text is null) return null;
        var tokens = VerticalAdNames.TakeTokens(take.Text);
        if (Kind == VerticalAdAnchorKind.WordIndex && WordIndex >= tokens.Count)
            return $"Âncora \"{Raw}\": o trecho {TakeId} tem {tokens.Count} palavras.";
        if (Kind == VerticalAdAnchorKind.Word)
        {
            var wanted = VerticalAdNames.NormalizeWord(Word!);
            var hits = tokens.Count(token => VerticalAdNames.NormalizeWord(token) == wanted);
            if (hits < Occurrence)
                return hits == 0
                    ? $"Âncora \"{Raw}\": a palavra \"{Word}\" não está no texto do trecho {TakeId}."
                    : $"Âncora \"{Raw}\": o trecho {TakeId} tem só {hits} ocorrência(s) de \"{Word}\".";
        }
        return null;
    }

    private static bool IsDigits(string value) => value.Length is > 0 and <= 6 && value.All(char.IsAsciiDigit);
}
