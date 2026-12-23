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
    private static readonly HashSet<string> PortugueseCommonWords = new(StringComparer.OrdinalIgnoreCase)
    {
        "agora", "ainda", "algo", "alguma", "alguns", "antes", "aquela", "aquele", "aqui", "assim", "cada", "como", "depois",
        "desde", "dessa", "desse", "desta", "deste", "disso", "disto", "dela", "dele", "delas", "deles", "elas", "eles", "entre",
        "essa", "essas", "esse", "esses", "esta", "está", "estão", "estas", "este", "estes", "fazer", "foram", "isso", "isto",
        "mais", "mas", "mesma", "mesmo", "muita", "muito", "muitos", "nada", "nessa", "nesse", "nesta", "neste", "numa", "onde",
        "outra", "outras", "outro", "outros", "para", "pela", "pelas", "pelo", "pelos", "pode", "porque", "quais", "qual",
        "quando", "quanto", "quem", "seja", "sempre", "será", "seus", "suas", "sobre", "também", "tinha", "toda", "todas",
        "todo", "todos", "tudo", "umas", "vezes", "você", "vocês",
    };

    // What YouTube refuses (developers.google.com/youtube/v3/docs/videos): titles over 100 and descriptions over 5000
    // characters, "<" and ">", and more than 500 characters of tags. The rest of the limits only bound the payload.
    internal const int MaximumTitle = 100;
    internal const int MaximumDescription = 5000;
    private const int MaximumKeyword = 100;
    private const int MaximumKeywordTotal = 500;
    private const int MaximumVariants = 50;
    private const int MaximumChapters = 100;

    internal static PublicationEditorialDocument Propose(EnglishScriptDocument script)
    {
        var paragraphs = script.Sections.SelectMany(section => section.Paragraphs).ToArray();
        var portuguese = script.Language == ProductionLanguages.BrazilianPortuguese;
        var opening = script.Sections.Where(section => section.Kind is not ("payoff" or "conclusion")).ToArray();
        var sections = opening.Length > 0 ? opening : script.Sections.ToArray();
        var titles = new[] { Shorten(script.Title, MaximumTitle) }
            .Concat(sections.Select(section => Shorten($"{script.Title}: {section.Title}", MaximumTitle)))
            .Distinct(StringComparer.OrdinalIgnoreCase).Take(3).ToArray();
        var descriptions = paragraphs.Select(paragraph => Shorten(paragraph.Text, 600))
            .Where(text => text.Length > 0).Distinct(StringComparer.OrdinalIgnoreCase).Take(3).ToArray();

        // Use words already present in approved source material. Prefer repeated topic terms, without writing claims or padding the list.
        var common = portuguese ? PortugueseCommonWords : CommonWords;
        var words = (portuguese ? AccentedTopicWords() : TopicWords())
            .Matches(script.Title + " " + string.Join(' ', paragraphs.Select(paragraph => paragraph.Text)))
            .Select(match => match.Value.ToLowerInvariant()).Where(word => !common.Contains(word));
        var keywords = words.GroupBy(word => word, StringComparer.Ordinal).OrderByDescending(group => group.Count())
            .ThenBy(group => group.Key, StringComparer.Ordinal).Take(6).Select(group => group.Key).ToArray();
        var thumbnails = sections.Take(3).Select(section => new PublicationThumbnailProposal(section.Paragraphs[0].Id,
            Shorten(section.Title, 70), portuguese
                ? "Confira um quadro desta cena. O texto sugerido precisa ser fiel ao roteiro aprovado."
                : "Review a frame from this selected scene. Keep the suggested overlay short and faithful to the approved script."))
            .ToArray();
        return new PublicationEditorialDocument(script.Language, titles, descriptions, keywords, thumbnails, 0, 0, 0);
    }

    /// <summary>The places a chapter can start at, in script order.</summary>
    internal static IReadOnlyList<PublicationScriptParagraph> ScriptParagraphs(EnglishScriptDocument script) => script.Sections
        .SelectMany(section => section.Paragraphs.Select(paragraph => new PublicationScriptParagraph(paragraph.Id, section.Title,
            Shorten(paragraph.Text, 80)))).ToArray();

    internal static void Validate(PublicationEditorialDocument? document, EnglishScriptDocument script)
    {
        // Either supported language is accepted, not only the script's: a pt-BR video may carry English metadata, and revisions
        // saved while only English existed can still be edited.
        if (document is null || !ProductionLanguages.IsSupported(document.Language))
            throw BadRequest("invalid_publication_language", $"Informe os metadados com language=en ou language=pt-BR. O roteiro desta produção está em {script.Language}.");
        ValidateList(document.Titles, 1, MaximumVariants, MaximumTitle, "títulos");
        ValidateList(document.Descriptions, 1, MaximumVariants, MaximumDescription, "descrições", multiline: true);
        ValidateList(document.Keywords, 0, MaximumKeywordTotal, MaximumKeyword, "palavras-chave");
        if (document.Titles.Concat(document.Descriptions).Any(text => text.IndexOfAny(['<', '>']) >= 0))
            throw BadRequest("invalid_publication_metadata", "Retire os sinais < e > de títulos e descrições. O YouTube recusa os dois.");
        if (document.Keywords.Any(keyword => keyword.IndexOfAny([',', '"', '<', '>']) >= 0))
            throw BadRequest("invalid_publication_keywords", "Retire vírgula, aspas, < e > das palavras-chave. A vírgula e as aspas separam os termos no upload e o YouTube recusa os sinais.");
        // YouTube counts one separator between tags and the quotation marks it adds around a tag with spaces.
        var keywordTotal = document.Keywords.Sum(keyword => keyword.Length + (keyword.Contains(' ') ? 2 : 0)) + Math.Max(0, document.Keywords.Count - 1);
        if (keywordTotal > MaximumKeywordTotal)
            throw BadRequest("invalid_publication_keywords", $"As palavras-chave somam {keywordTotal} caracteres; o YouTube recusa mais de {MaximumKeywordTotal}, contando os separadores.");
        if (document.Thumbnails is not { Count: >= 1 and <= MaximumVariants })
            throw BadRequest("invalid_publication_thumbnails", $"Informe de uma a {MaximumVariants} propostas de thumbnail. O pacote precisa de um quadro escolhido.");
        if (!InRange(document.SelectedTitle, document.Titles.Count) || !InRange(document.SelectedDescription, document.Descriptions.Count)
            || !InRange(document.SelectedThumbnail, document.Thumbnails.Count))
            throw BadRequest("invalid_publication_selection", "Confira os índices das variantes escolhidas.");
        var known = script.Sections.SelectMany(section => section.Paragraphs).Select(paragraph => paragraph.Id).ToHashSet();
        var selected = new HashSet<Guid>();
        foreach (var proposal in document.Thumbnails)
        {
            if (proposal is null || !known.Contains(proposal.ParagraphId) || !selected.Add(proposal.ParagraphId))
                throw BadRequest("invalid_publication_thumbnail", "Cada proposta de thumbnail exige um parágrafo único do roteiro aprovado.");
            // A cover without text is a valid choice.
            if (proposal.Overlay is not null)
                Text(proposal.Overlay, 70, "sobreposição sugerida");
            Text(proposal.Direction, 600, "direção da thumbnail", multiline: true);
        }
        if (document.Disclosure is not null)
            Text(document.Disclosure, 500, "disclosure", multiline: true);
        ValidateChapters(document.Chapters, script);
    }

    /// <summary>
    /// Every narration of a production comes from a speech engine, so an approved video always carries a synthetic voice. Saying it
    /// to the public is the person's decision (the rule depends on the destination): this only points at the empty field.
    /// </summary>
    internal static IReadOnlyList<string> DisclosureWarnings(PublicationEditorialDocument document) =>
        string.IsNullOrWhiteSpace(document.Disclosure)
            ? ["A narração deste vídeo é uma voz gerada e o aviso ao público (disclosure) está vazio. Você decide se o destino pede o aviso."]
            : [];

    private static void ValidateChapters(IReadOnlyList<PublicationChapter>? chapters, EnglishScriptDocument script)
    {
        if (chapters is null)
            return;
        if (chapters.Count is < 1 or > MaximumChapters)
            throw BadRequest("invalid_publication_chapters", $"Informe de 1 a {MaximumChapters} capítulos, ou deixe o campo chapters de fora.");
        var order = script.Sections.SelectMany(section => section.Paragraphs).Select((paragraph, index) => (paragraph.Id, index))
            .ToDictionary(item => item.Id, item => item.index);
        var previous = -1;
        foreach (var chapter in chapters)
        {
            if (chapter is null || !order.TryGetValue(chapter.ParagraphId, out var position) || position <= previous)
                throw BadRequest("invalid_publication_chapters", "Cada capítulo aponta para um parágrafo diferente do roteiro aprovado, na ordem do roteiro.");
            Text(chapter.Title, 100, "título do capítulo");
            if (chapter.Title.IndexOfAny(['<', '>']) >= 0)
                throw BadRequest("invalid_publication_chapters", "Retire os sinais < e > dos capítulos. Eles vão na descrição, e o YouTube recusa os dois.");
            previous = position;
        }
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

    private static void Text(string? value, int limit, string field, bool multiline = false) =>
        EditorialField.Validate(value, limit, field, multiline, message => BadRequest("invalid_publication_metadata", message));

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
    [GeneratedRegex(@"\p{L}{4,24}", RegexOptions.CultureInvariant)]
    private static partial Regex AccentedTopicWords();
    [GeneratedRegex(@"\s+", RegexOptions.CultureInvariant)]
    private static partial Regex CompactWhitespace();
}
