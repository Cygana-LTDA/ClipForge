using System.Text;
using System.Text.RegularExpressions;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.NarrationVoices;

namespace ClipForge.Api.Services.Scriptwriting;

internal static partial class EnglishScriptValidation
{
    public const string Approved = "approved";
    public const string Rejected = "rejected";
    public static EnglishScriptDurationModel DurationModel { get; } =
        new(165m, "kokoro-fp32-v1.0-am_michael-en-us-speed-1.0", 10m);

    /// <summary>
    /// pt-BR estimate calibrated on the default pt-BR voice: the F0 benchmark's 93 VoxCPM2 clone clips speak 177 words per
    /// minute in aggregate and 185 per sentence at the median (artifacts/animation-f0/voice/asr/vox-clone-pt.jsonl); the
    /// F4 pipeline also pauses 150–300 ms between sentences. Re-check after synthesis, as with English.
    /// </summary>
    public static EnglishScriptDurationModel PortugueseDurationModel { get; } =
        new(180m, "voxcpm2-clone-user-pt-br-seed-1", 10m);

    public static EnglishScriptDurationModel DurationModelFor(string language) =>
        language == ProductionLanguages.BrazilianPortuguese ? PortugueseDurationModel : DurationModel;

    /// <summary>
    /// Measured rhythm of each catalog voice: words of the text × 60 / seconds of audio, added over the 93 clips of the F0
    /// benchmark that voice spoke (artifacts/animation-f0/voice/asr/*.jsonl). The default voices keep the calibration above.
    /// A voice joins this table only with a number measured on it.
    /// </summary>
    private static readonly Dictionary<(string ModelId, string Voice), EnglishScriptDurationModel> VoiceModels = new()
    {
        [(NarrationEngines.KokoroModelId, "am_michael")] = DurationModel,
        [(NarrationEngines.KokoroModelId, "af_heart")] = F0(184m, "kokoro-af_heart"),
        [(NarrationEngines.QwenCustomVoiceModelId, NarrationEngines.QwenAiden)] = F0(169m, "qwen-aiden"),
        [(NarrationEngines.QwenCustomVoiceModelId, NarrationEngines.QwenRyan)] = F0(147m, "qwen-ryan"),
        [(NarrationEngines.QwenVoiceDesignModelId, NarrationEngines.QwenDesignedPtBr)] = F0(156m, "qwen-designed-pt-br"),
        [(NarrationEngines.VoxCpmDesignModelId, NarrationEngines.VoxCpmDesignedPtBr)] = F0(181m, "voxcpm2-designed-pt-br"),
        [(NarrationEngines.VoxCpmCloneModelId, NarrationEngines.VoxCpmCloneUser)] = PortugueseDurationModel,
    };

    private static EnglishScriptDurationModel F0(decimal wordsPerMinute, string voice) => new(wordsPerMinute, $"{voice}-f0-93-clips", 10m);

    /// <summary>The script timed by the voice that will read it; a voice without a measured rhythm keeps the language's default.</summary>
    public static EnglishScriptVoiceDuration DurationFor(EnglishScriptDuration script, string language, NarrationVoiceProfileDocument voice)
    {
        var measured = VoiceModels.TryGetValue((voice.ModelId, voice.Voice), out var model);
        model ??= DurationModelFor(language);
        // Only Kokoro takes a speed; the GPU engines are always at 1.
        var rate = decimal.Round(model.WordsPerMinute * voice.Speed, 1);
        var baseline = voice.Speed == 1m ? model.Baseline : FormattableString.Invariant($"{model.Baseline}-x{voice.Speed:0.##}");
        return new EnglishScriptVoiceDuration(voice.ModelId, voice.Voice, voice.Speed, measured,
            Estimate(script.WordCount, script.PauseMilliseconds, model with { WordsPerMinute = rate, Baseline = baseline }));
    }

    private static EnglishScriptDuration Estimate(int words, int pauses, EnglishScriptDurationModel model) =>
        new(words, pauses, (int)Math.Round(words * 60_000m / model.WordsPerMinute + pauses, MidpointRounding.AwayFromZero),
            model.WordsPerMinute, model.Baseline, model.TolerancePercent);

    public static EnglishScriptDocument ValidateEnvelope(Guid id, EnglishScriptImport input)
    {
        if (input.Contract != EnglishScriptImport.ContractName
            || input.Version is not (EnglishScriptImport.CurrentVersion or EnglishScriptImport.EnglishOnlyVersion))
            throw Invalid("unsupported_contract", "Envie clipforge.script-import v2 (ou v1, só para roteiros em inglês).");
        if (input.ProductionProjectId != id || id == Guid.Empty || input.BriefRevisionId == Guid.Empty
            || input.ResearchRevisionId == Guid.Empty || input.ExpectedRevisionId == Guid.Empty)
            throw Invalid("invalid_script_identity", "O pacote precisa identificar a produção, o briefing, a pesquisa e a revisão esperada.");
        ProductionProjectService.ValidateActor(input.Actor);
        return input.Document ?? throw Invalid("missing_script_document", "Informe o documento do roteiro.");
    }

    /// <param name="briefLanguage">Language of the approved brief; the script must be written in it.</param>
    /// <param name="version">Import version: v1 only knows English.</param>
    public static EnglishScriptDuration ValidateDocument(EnglishScriptDocument document, IReadOnlyList<ResearchClaim> claims,
        string briefLanguage, int version)
    {
        RequireText(document.Title, 160, "título do roteiro");
        if (version == EnglishScriptImport.EnglishOnlyVersion && document.Language != ProductionLanguages.English)
            throw Invalid("invalid_script_language",
                "clipforge.script-import v1 aceita só language=en. Use v2 para um roteiro em pt-BR.");
        if (!ProductionLanguages.IsSupported(document.Language))
            throw Invalid("invalid_script_language", "O roteiro deve declarar language=en ou language=pt-BR.");
        if (document.Language != briefLanguage)
            throw Invalid("script_language_mismatch",
                $"O briefing aprovado declara idioma {briefLanguage}; o roteiro deve declarar language={briefLanguage}. "
                + "A revisão humana confirma o idioma editorial.");
        var portuguese = document.Language == ProductionLanguages.BrazilianPortuguese;
        var sections = ValidateStructure(document);

        var knownClaims = claims.ToDictionary(claim => claim.Id);
        var usedIds = new HashSet<Guid>();
        var wordCount = 0;
        var pauses = 0;
        var limits = EnglishScriptLimits.Production;
        var total = sections.Sum(section => section.Paragraphs?.Count ?? 0);
        if (total > limits.Paragraphs)
            throw Invalid("invalid_script_paragraphs",
                $"O roteiro tem {total} parágrafos e o limite é {limits.Paragraphs} (20 por minuto, para o vídeo mais longo, "
                + $"de {limits.Minutes} minutos). Junte frases no mesmo parágrafo ou divida o assunto em dois vídeos.");
        foreach (var section in sections)
        {
            RequireUniqueId(usedIds, section.Id);
            RequireText(section.Title, 160, "título do bloco");
            if (section.Paragraphs is not { Count: >= 1 } paragraphs)
                throw Invalid("invalid_script_paragraphs", "Cada bloco precisa conter parágrafos.");
            foreach (var paragraph in paragraphs)
            {
                if (paragraph is null)
                    throw Invalid("invalid_script_paragraphs", "Cada parágrafo deve ser um objeto.");
                RequireUniqueId(usedIds, paragraph.Id);
                RequireText(paragraph.Text, 6000, "texto do parágrafo");
                var words = (portuguese ? PortugueseWordPattern() : SpokenWordPattern()).Count(paragraph.Text);
                if (words == 0)
                    throw Invalid("invalid_script_text", "Cada parágrafo deve conter texto narrável.");
                if (paragraph.PauseAfterMilliseconds is < 0 or > 10_000)
                    throw Invalid("invalid_script_pause", "Cada pausa deve ter de 0 a 10000 milissegundos.");
                ValidateClaims(paragraph, knownClaims);
                wordCount += words;
                pauses += paragraph.PauseAfterMilliseconds;
            }
        }

        ValidateGlossary(document.Glossary);
        return Estimate(wordCount, pauses, DurationModelFor(document.Language));
    }

    private static IReadOnlyList<EnglishScriptSection> ValidateStructure(EnglishScriptDocument document)
    {
        var limits = EnglishScriptLimits.Production;
        var tooMany = document.Sections is { } all && all.Count > limits.Blocks
            ? $" Este tem {all.Count}: o limite é 4 por minuto do vídeo mais longo, de {limits.Minutes} minutos." : "";
        if (document.Structure == EnglishScriptDocument.FreeStructure)
        {
            if (document.Sections is not { Count: >= 1 } free || free.Count > limits.Blocks || free.Any(section => section is null))
                throw Invalid("invalid_script_sections", $"Um roteiro de estrutura livre tem de 1 a {limits.Blocks} blocos." + tooMany);
            if (free.Any(section => section.Kind is not ("section" or "hook" or "development" or "payoff" or "conclusion")))
                throw Invalid("invalid_script_sections", "Cada bloco usa kind section, hook, development, payoff ou conclusion. Na estrutura livre, section serve para qualquer bloco.");
            return free;
        }
        if (document.Structure is not null)
            throw Invalid("invalid_script_structure", "Informe structure=free ou deixe o campo de fora.");
        if (document.Sections is not { Count: >= 4 } sections || sections.Count > limits.Blocks || sections.Any(section => section is null)
            || sections[0].Kind != "hook" || sections[^2].Kind != "payoff" || sections[^1].Kind != "conclusion"
            || sections.Skip(1).SkipLast(2).Any(section => section.Kind != "development"))
            throw Invalid("invalid_script_sections", $"Sem o campo structure, o roteiro usa de 4 a {limits.Blocks} blocos na ordem hook, development, payoff e conclusion. Para outra ordem ou quantidade, informe structure=free." + tooMany);
        return sections;
    }

    private static void ValidateClaims(EnglishScriptParagraph paragraph, IReadOnlyDictionary<Guid, ResearchClaim> claims)
    {
        if (paragraph.ClaimIds is not { Count: <= 30 } ids || ids.Distinct().Count() != ids.Count)
            throw Invalid("invalid_script_claims", $"O parágrafo {paragraph.Id} exige lista de até 30 claims distintos.");
        var expected = paragraph.Kind switch
        {
            "factual" => "verified",
            "hypothesis" => "hypothesis",
            "dramatization" => "creative",
            "editorial" => null,
            _ => throw Invalid("invalid_script_paragraph_kind", $"O parágrafo {paragraph.Id} usa tipo desconhecido."),
        };
        if (expected is null && ids.Count != 0 || expected == "verified" && ids.Count == 0)
            throw Invalid("invalid_script_claims", $"Os vínculos do parágrafo {paragraph.Id} são incompatíveis com {paragraph.Kind}.");
        foreach (var id in ids)
        {
            if (!claims.TryGetValue(id, out var claim) || claim.Classification != expected ||
                expected == "verified" && claim.Evidence.Count == 0)
                throw Invalid("invalid_script_claim", $"O claim {id} do parágrafo {paragraph.Id} é ausente ou incompatível com {paragraph.Kind}.");
        }
        // The server can verify the linkage, but only a human can determine if the words assert
        // additional facts or if an editorial transition or fictional passage needs a factual claim.
    }

    private static void ValidateGlossary(IReadOnlyList<EnglishScriptPronunciation> glossary)
    {
        if (glossary is not { Count: <= 100 })
            throw Invalid("invalid_script_glossary", "Informe uma lista de até 100 entradas de pronúncia.");
        var terms = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var item in glossary)
        {
            if (item is null)
                throw Invalid("invalid_script_glossary", "Cada entrada de pronúncia deve ser um objeto.");
            RequireText(item.Term, 160, "termo do glossário");
            RequireText(item.Pronunciation, 300, "pronúncia");
            if (item.Note is not null)
                RequireText(item.Note, 500, "nota de pronúncia");
            if (!terms.Add(item.Term.Trim().Normalize(NormalizationForm.FormKC)))
                throw Invalid("duplicate_glossary_term", $"O termo de pronúncia “{item.Term}” já aparece no glossário.");
        }
    }

    private static void RequireUniqueId(HashSet<Guid> ids, Guid id)
    {
        if (id == Guid.Empty || !ids.Add(id))
            throw Invalid("invalid_script_item_id", "Cada bloco e parágrafo precisa de um ID válido e distinto.");
    }

    private static void RequireText(string? value, int maxLength, string field)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > maxLength ||
            value.Any(character => char.IsControl(character) && character != '\n' && character != '\r' && character != '\t'))
            throw Invalid("invalid_script_text", $"Informe {field} com até {maxLength} caracteres de texto.");
    }

    public static ProductionRequestException Invalid(string code, string message) => new(400, code, message);
    public static ProductionRequestException Conflict(string code, string message) => new(409, code, message);
    public static ProductionRequestException NotFound(string code, string message) => new(404, code, message);

    // Match the Kokoro calibration's English tokenizer. Number expansion, names and initials
    // can affect actual narration time and should be checked again after synthesis.
    [GeneratedRegex(@"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*", RegexOptions.CultureInvariant)]
    private static partial Regex SpokenWordPattern();

    // pt-BR words carry accents and cedilla ("não", "lançamento"), which the English tokenizer would split. Hyphenated
    // forms ("fazê-lo") count as their spoken parts, like the F0 calibration's whitespace and hyphen split.
    [GeneratedRegex(@"[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*", RegexOptions.CultureInvariant)]
    private static partial Regex PortugueseWordPattern();
}
