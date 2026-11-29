using System.Globalization;
using System.Text;
using System.Text.Json;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Opportunities;

internal static class OpportunityRules
{
    public const string Manual = "manual";
    public const string Trends = "google_trends";
    public const string VidIq = "vidiq";
    public const string Pending = "pending_review";
    public const string Approved = "approved";
    public const string Rejected = "rejected";

    public static string NormalizeTerm(string value) =>
        string.Join(' ', value.Normalize(NormalizationForm.FormKC)
            .Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries)).ToUpperInvariant();

    public static string? NormalizeRegion(string? input)
    {
        if (input is null)
            return null;
        var parts = input.Trim().Split('-');
        if (parts.Length > 2 || parts[0].Length != 2 || !parts[0].All(char.IsAsciiLetter)
            || (parts.Length == 2 && (parts[1].Length is < 1 or > 3 || !parts[1].All(char.IsAsciiLetterOrDigit))))
            throw Invalid("invalid_region", "Informe uma região como BR, US ou US-CA.");
        return string.Join('-', parts).ToUpperInvariant();
    }

    public static string? NormalizeLanguage(string? input)
    {
        if (input is null)
            return null;
        var value = input.Trim();
        var parts = value.Split('-');
        if (value.Length > 32 || parts[0].Length is < 2 or > 8 || !parts[0].All(char.IsAsciiLetter)
            || parts.Skip(1).Any(part => part.Length is < 1 or > 8 || !part.All(char.IsAsciiLetterOrDigit)))
            throw Invalid("invalid_language", "Informe um código de idioma como en ou pt-BR.");
        return value.ToLowerInvariant();
    }

    public static ObservationCandidate Candidate(string source, string? term, string? region, string? language, long observedAtMs)
    {
        if (string.IsNullOrWhiteSpace(term) || term.Length > 200 || term.Any(char.IsControl))
            throw Invalid("invalid_term", "Informe um tema de até 200 caracteres.");
        string normalizedTerm;
        try { normalizedTerm = NormalizeTerm(term); }
        catch (ArgumentException) { throw Invalid("invalid_term", "O tema deve conter texto Unicode válido."); }
        if (normalizedTerm.Length is 0 or > 500)
            throw Invalid("invalid_term", "O tema normalizado deve conter entre 1 e 500 caracteres.");

        return new ObservationCandidate(source, term.Trim(), normalizedTerm, NormalizeRegion(region),
            NormalizeLanguage(language), observedAtMs);
    }

    public static ObservationCandidate[] ValidateImport(OpportunityImportInput input)
    {
        if (input.Contract != "clipforge.opportunity-import" || input.SchemaVersion != 1 || input.Source != VidIq)
            throw Invalid("unsupported_contract", "Envie clipforge.opportunity-import v1 com source=vidiq.");
        if (input.Observations is not { Count: >= 1 and <= 100 })
            throw Invalid("invalid_observations", "Envie de 1 a 100 observações vidIQ.");
        return input.Observations.Select(ValidateVidIqObservation).ToArray();
    }

    private static ObservationCandidate ValidateVidIqObservation(VidIqObservationInput? input)
    {
        if (input is null || input.ObservedAt is not { Length: > 19 } timestamp ||
            (!timestamp.EndsWith('Z') && (timestamp[^6] is not ('+' or '-') || timestamp[^3] != ':'))
            || !DateTimeOffset.TryParseExact(timestamp, "yyyy-MM-dd'T'HH:mm:ss.FFFFFFFK", CultureInfo.InvariantCulture,
                DateTimeStyles.None, out var observedAt))
            throw Invalid("invalid_observation", "Cada observação precisa de observedAt em ISO 8601 com fuso explícito.");
        if (input.SearchVolume is < 0 || input.CompetitionScore is < 0 or > 100 || input.ProviderOverallScore is < 0 or > 100)
            throw Invalid("invalid_metrics", "Volume deve ser não negativo. Competição e pontuação vidIQ vão de 0 a 100.");
        if (input.SearchVolume is null && input.CompetitionScore is null && input.ProviderOverallScore is null)
            throw Invalid("missing_metrics", "Informe pelo menos uma métrica numérica observada no vidIQ.");
        if (input.ObservedCredits is < 0 || input.ObservedCost is < 0 ||
            (input.ObservedCost is null) != (input.Currency is null) ||
            (input.Currency is not null && (input.Currency.Length != 3 || !input.Currency.All(char.IsAsciiLetterUpper))))
            throw Invalid("invalid_cost", "Informe créditos reais não negativos. Custos em dinheiro exigem moeda de três letras maiúsculas.");
        if (string.IsNullOrWhiteSpace(input.SourceReference) || input.SourceReference.Length > 1000)
            throw Invalid("missing_source_reference", "Identifique a tela, consulta ou resultado observado em sourceReference.");

        return Candidate(VidIq, input.Term, input.Region, input.Language, observedAt.ToUnixTimeMilliseconds()) with
        {
            SearchVolume = input.SearchVolume,
            CompetitionScore = input.CompetitionScore,
            ProviderOverallScore = input.ProviderOverallScore,
            ObservedCredits = input.ObservedCredits,
            ObservedCost = input.ObservedCost,
            Currency = input.Currency,
            SourceReference = input.SourceReference,
        };
    }

    public static OpportunityRank Rank(string source, long? volume, decimal? competition, decimal? providerOverall)
    {
        var signals = new List<OpportunitySignal>(2);
        if (volume is { } observedVolume)
        {
            var maximum = source == Trends ? 100 : 60;
            var proportion = Math.Min(Math.Log10(1d + observedVolume) / 6d, 1d);
            signals.Add(new OpportunitySignal(source == Trends ? "google_traffic_bucket_floor" : "vidiq_search_volume",
                observedVolume, (int)Math.Round(maximum * proportion, MidpointRounding.AwayFromZero), maximum));
        }

        if (competition is { } observedCompetition)
        {
            signals.Add(new OpportunitySignal("vidiq_inverse_competition", observedCompetition,
                (int)Math.Round(40m * (100m - observedCompetition) / 100m, MidpointRounding.AwayFromZero), 40));
        }

        // The provider combines these metrics in its own score. Use it only when component data was omitted.
        if (signals.Count == 0 && providerOverall is { } observedProviderScore)
            signals.Add(new OpportunitySignal("vidiq_overall_score", observedProviderScore,
                (int)Math.Round(observedProviderScore, MidpointRounding.AwayFromZero), 100));

        return new OpportunityRank(signals.Sum(signal => signal.Points), signals);
    }

    public static string Hash(object value) =>
        ProductionArtifactStore.GetHash(JsonSerializer.SerializeToUtf8Bytes(value, ProductionJson.Options));

    public static string Identity(ObservationCandidate candidate) =>
        Hash(new { candidate.Source, candidate.NormalizedTerm, candidate.Region, candidate.Language });

    public static string ObservationFingerprint(string identity, ObservationCandidate candidate)
    {
        // RSS news headlines and feed order can change independently of a trend. Preserve the accepted
        // source document with its observation, while deduplicating on the reported signal identity.
        return Hash(new
        {
            identity,
            candidate.ObservedAtMs,
            candidate.SearchVolume,
            candidate.CompetitionScore,
            candidate.ProviderOverallScore,
            candidate.ObservedCredits,
            candidate.ObservedCost,
            candidate.Currency,
        });
    }

    public static bool IsIdentifier(string? value, bool allowPlus = false) => value is { Length: > 0 and <= 128 } &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '.' or '_' or '-' or ':'
            || (allowPlus && character == '+'));

    public static void ValidateActor(ProductionActor? actor)
    {
        if (actor?.RequestId is not null && !IsIdentifier(actor.RequestId)
            || actor?.IsAgent == true && (!IsIdentifier(actor.RequestId) || !IsIdentifier(actor.AgentRunId)
                || !IsIdentifier(actor.Skill) || !IsIdentifier(actor.SkillVersion, allowPlus: true)))
            throw Invalid("invalid_actor", "Use identificadores válidos e identifique a execução, a Skill e sua versão em ações de agentes.");
    }

    public static OpportunityRequestException Invalid(string code, string message) => new(400, code, message);
    public static OpportunityRequestException Conflict(string code, string message) => new(409, code, message);
    public static OpportunityRequestException NotFound() => new(404, "opportunity_not_found", "Oportunidade não encontrada.");
}
