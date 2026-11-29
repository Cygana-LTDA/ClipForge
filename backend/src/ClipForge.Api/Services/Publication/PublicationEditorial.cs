using System.Text.RegularExpressions;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scriptwriting;

namespace ClipForge.Api.Services.Publication;

internal static partial class PublicationEditorial
{
    internal const string Approved = "approved";
    internal const string Rejected = "rejected";
    private static readonly HashSet<string> CommonWords = new(StringComparer.OrdinalIgnoreCase)
    {
        "about", "after", "again", "also", "another", "because", "before", "being", "between", "could", "does",
        "every", "from", "have", "here", "into", "just", "like", "made", "make", "many", "more", "most", "only",
        "other", "over", "really", "same", "some", "such", "take", "than", "that", "their", "them", "then", "there",
        "these", "they", "thing", "think", "this", "those", "through", "very", "want", "well", "were", "what", "when",
        "where", "which", "while", "will", "with", "would", "your",
    };

    internal static PublicationEditorialDocument Propose(EnglishScriptDocument script)
    {
        var paragraphs = script.Sections.SelectMany(section => section.Paragraphs).ToArray();
        var sections = script.Sections.Where(section => section.Kind is "hook" or "development").ToArray();
        var titles = new[] { Shorten(script.Title, 100) }.Concat(sections.Select(section => Shorten($"{script.Title}: {section.Title}", 100)))
            .Distinct(StringComparer.OrdinalIgnoreCase).Take(3).ToArray();
        var descriptions = paragraphs.Select(paragraph => Shorten(paragraph.Text, 600))
            .Where(text => text.Length > 0).Distinct(StringComparer.OrdinalIgnoreCase).Take(3).ToArray();

        // Use words already present in approved source material. Prefer repeated topic terms, without writing claims or padding the list.
        var words = TopicWords().Matches(script.Title + " " + string.Join(' ', paragraphs.Select(paragraph => paragraph.Text)))
            .Select(match => match.Value.ToLowerInvariant()).Where(word => !CommonWords.Contains(word));
        var keywords = words.GroupBy(word => word, StringComparer.Ordinal).OrderByDescending(group => group.Count())
            .ThenBy(group => group.Key, StringComparer.Ordinal).Take(6).Select(group => group.Key).ToArray();
        var thumbnails = sections.Take(3).Select(section => new PublicationThumbnailProposal(section.Paragraphs[0].Id,
            Shorten(section.Title, 70), "Review a frame from this selected scene. Keep the suggested overlay short and faithful to the approved script."))
            .ToArray();
        return new PublicationEditorialDocument("en", titles, descriptions, keywords, thumbnails, 0, 0, 0);
    }

    internal static void Validate(PublicationEditorialDocument? document, EnglishScriptDocument script)
    {
        if (document is null || document.Language != "en")
            throw BadRequest("invalid_publication_language", "Informe metadados em inglês com language=en.");
        ValidateList(document.Titles, 1, 5, 100, "títulos");
        ValidateList(document.Descriptions, 1, 5, 5000, "descrições", multiline: true);
        ValidateList(document.Keywords, 0, 12, 60, "palavras-chave");
        if (document.Keywords.Any(keyword => KeywordPhrase().IsMatch(keyword) is false ||
            keyword.Split(' ').Select(word => word.ToUpperInvariant()).Distinct().Count() != keyword.Split(' ').Length))
            throw BadRequest("invalid_publication_keywords", "Use palavras-chave distintas de até quatro palavras, sem pontuação promocional ou repetição.");
        if (document.Thumbnails is not { Count: >= 1 and <= 5 })
            throw BadRequest("invalid_publication_thumbnails", "Informe entre uma e cinco propostas de thumbnail.");
        if (!InRange(document.SelectedTitle, document.Titles.Count) || !InRange(document.SelectedDescription, document.Descriptions.Count)
            || !InRange(document.SelectedThumbnail, document.Thumbnails.Count))
            throw BadRequest("invalid_publication_selection", "Confira os índices das variantes escolhidas.");
        var known = script.Sections.SelectMany(section => section.Paragraphs).Select(paragraph => paragraph.Id).ToHashSet();
        var selected = new HashSet<Guid>();
        foreach (var proposal in document.Thumbnails)
        {
            if (proposal is null || !known.Contains(proposal.ParagraphId) || !selected.Add(proposal.ParagraphId))
                throw BadRequest("invalid_publication_thumbnail", "Cada proposta de thumbnail exige um parágrafo único do roteiro aprovado.");
            Text(proposal.Overlay, 70, "sobreposição sugerida");
            Text(proposal.Direction, 600, "direção da thumbnail", multiline: true);
        }
        if (document.Disclosure is not null)
            Text(document.Disclosure, 500, "disclosure", multiline: true);
    }

    private static void ValidateList(IReadOnlyList<string>? items, int minimum, int maximum, int length, string field, bool multiline = false)
    {
        if (items is null || items.Count < minimum || items.Count > maximum)
            throw BadRequest("invalid_publication_metadata", $"Informe de {minimum} a {maximum} itens em {field}.");
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var item in items)
        {
            Text(item, length, field, multiline);
            if (!seen.Add(CompactWhitespace().Replace(item.Trim(), " ")))
                throw BadRequest("duplicate_publication_metadata", $"Remova itens repetidos em {field}.");
        }
    }

    private static void Text(string? value, int limit, string field, bool multiline = false)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > limit || value.Any(character => char.IsControl(character)
            && !(multiline && character is '\t' or '\r' or '\n')))
            throw BadRequest("invalid_publication_metadata", $"Informe {field} com até {limit} caracteres.");
    }

    private static string Shorten(string value, int maximum)
    {
        var text = CompactWhitespace().Replace(value.Trim(), " ");
        if (text.Length <= maximum)
            return text;
        var boundary = text.LastIndexOf(' ', maximum - 1);
        return (boundary >= maximum / 2 ? text[..boundary] : text[..(char.IsHighSurrogate(text[maximum - 1]) ? maximum - 1 : maximum)]).TrimEnd();
    }

    private static bool InRange(int index, int length) => index >= 0 && index < length;
    internal static ProductionRequestException BadRequest(string code, string message) => new(400, code, message);
    internal static ProductionRequestException NotFound(string code, string message) => new(404, code, message);
    internal static ProductionRequestException Conflict(string code, string message) => new(409, code, message);

    [GeneratedRegex(@"[A-Za-z]{4,24}", RegexOptions.CultureInvariant)]
    private static partial Regex TopicWords();
    [GeneratedRegex(@"\A[A-Za-z0-9][A-Za-z0-9'-]*(?: [A-Za-z0-9][A-Za-z0-9'-]*){0,3}\z", RegexOptions.CultureInvariant)]
    private static partial Regex KeywordPhrase();
    [GeneratedRegex(@"\s+", RegexOptions.CultureInvariant)]
    private static partial Regex CompactWhitespace();
}
