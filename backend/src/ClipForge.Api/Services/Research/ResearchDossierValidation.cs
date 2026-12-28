using ClipForge.Api.Services.Production;
using ClipForge.Core.Animation;

namespace ClipForge.Api.Services.Research;

internal static class ResearchDossierValidation
{
    internal const string Approved = "approved";
    internal const string Rejected = "rejected";
    internal const string Verified = "verified";
    internal const string Conflicting = "conflicting";
    internal const string Hypothesis = "hypothesis";
    internal const string Creative = "creative";

    internal static ResearchDossierDocument Validate(
        Guid projectId, ResearchImportPackage? package, DateTimeOffset now)
    {
        if (package?.Contract != ResearchImportPackage.ContractName || package.Version != ResearchImportPackage.CurrentVersion)
            throw BadRequest("invalid_research_contract", "Use clipforge.research-import v1.");
        if (package.ProductionProjectId != projectId || package.BriefRevisionId == Guid.Empty
            || package.ExpectedResearchRevisionId == Guid.Empty)
            throw BadRequest("invalid_research_identity", "Confira os IDs da produção, do briefing e da revisão de pesquisa esperada.");
        var document = package.Document;
        if (document?.Sources is null || document.Claims is null || document.Gaps is null
            || document.Sources.Count > 100 || document.Claims.Count > 200 || document.Gaps.Count > 100
            || document.Sources.Count + document.Claims.Count + document.Gaps.Count == 0)
            throw BadRequest("invalid_research_document", "Informe ao menos uma fonte, afirmação ou lacuna. Limites: 100 fontes, 200 afirmações e 100 lacunas.");

        HashSet<Guid> sourceIds = [];
        var today = DateOnly.FromDateTime(now.UtcDateTime);
        foreach (var source in document.Sources)
        {
            if (source is null)
                throw BadRequest("invalid_research_source", "Cada fonte deve ser um objeto.");
            Unique(source.Id, sourceIds, "source.id");
            Text(source.Title, 300, "source.title");
            OptionalText(source.Author, 300, "source.author");
            OptionalText(source.Note, 2000, "source.note");
            if (source.AccessedAt == default || source.AccessedAt > today)
                throw BadRequest("invalid_research_source", "Informe uma data de acesso válida sem data futura.");
            if (source.Origin is not null)
            {
                if (!AnimationDataSource.Origins.Contains(source.Origin))
                    throw BadRequest("invalid_research_source", $"A origem de uma fonte sem página é {string.Join(" ou ", AnimationDataSource.Origins)}.");
                if (source.Url is not null)
                    throw BadRequest("invalid_research_source", "Fonte com origin não leva url: página da internet é só a url.");
                Text(source.Note, 2000, "source.note");
                continue;
            }
            if (source.Url is not { Length: > 0 and <= 2048 } || source.Url != source.Url.Trim()
                || source.Url.Any(char.IsControl) || !Uri.TryCreate(source.Url, UriKind.Absolute, out var uri)
                || uri.Scheme is not ("http" or "https") || uri.Host.Length == 0 || uri.UserInfo.Length > 0)
                throw BadRequest("invalid_research_source", "Cada fonte precisa de uma URL HTTP(S) sem credenciais ou, sem página na internet, de origin e note.");
        }

        HashSet<Guid> claimIds = [];
        foreach (var claim in document.Claims)
        {
            if (claim is null)
                throw BadRequest("invalid_research_claim", "Cada afirmação deve ser um objeto.");
            Unique(claim.Id, claimIds, "claim.id");
            Text(claim.Text, 2000, "claim.text");
            OptionalText(claim.Note, 2000, "claim.note");
            if (claim.Classification is not (Verified or Conflicting or Hypothesis or Creative))
                throw BadRequest("invalid_research_claim", "Classifique a afirmação como verified, conflicting, hypothesis ou creative.");
            var requiredEvidence = claim.Classification switch { Verified => 1, Conflicting => 2, _ => 0 };
            if (claim.Evidence is null || claim.Evidence.Count < requiredEvidence || claim.Evidence.Count > 10)
                throw BadRequest("invalid_research_evidence", $"Uma afirmação {claim.Classification} precisa de {requiredEvidence} a 10 evidências.");
            HashSet<(Guid SourceId, string Excerpt)> evidenceKeys = [];
            foreach (var evidence in claim.Evidence)
            {
                if (evidence is null || !sourceIds.Contains(evidence.SourceId))
                    throw BadRequest("invalid_research_evidence", "Cada evidência precisa apontar para uma fonte do mesmo dossiê.");
                Text(evidence.Excerpt, 3000, "evidence.excerpt");
                if (!evidenceKeys.Add((evidence.SourceId, evidence.Excerpt.Trim())))
                    throw BadRequest("invalid_research_evidence", "Uma afirmação não pode repetir a mesma evidência.");
            }
        }

        HashSet<Guid> gapIds = [];
        foreach (var gap in document.Gaps)
        {
            if (gap is null)
                throw BadRequest("invalid_research_gap", "Cada lacuna deve ser um objeto.");
            Unique(gap.Id, gapIds, "gap.id");
            Text(gap.Description, 2000, "gap.description");
        }
        return document;
    }

    internal static IReadOnlyList<string> ApprovalBlockers(ResearchDossierDocument document)
    {
        List<string> blockers = [];
        if (document.Claims.Any(claim => claim.Classification == Conflicting))
            blockers.Add("Resolva as afirmações conflitantes em uma nova revisão.");
        if (document.Gaps.Count > 0)
            blockers.Add("Resolva as lacunas do dossiê em uma nova revisão.");
        return blockers;
    }

    private static void Unique(Guid id, HashSet<Guid> ids, string field)
    {
        if (id == Guid.Empty || !ids.Add(id))
            throw BadRequest("invalid_research_document", $"Informe um UUID válido e único em {field}.");
    }

    private static void OptionalText(string? value, int limit, string field)
    {
        if (value is not null)
            Text(value, limit, field);
    }

    private static void Text(string? value, int limit, string field)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > limit
            || value.Any(ch => char.IsControl(ch) && ch is not ('\t' or '\r' or '\n')))
            throw BadRequest("invalid_research_document", $"O campo {field} precisa de 1 a {limit} caracteres válidos.");
    }

    internal static ProductionRequestException BadRequest(string code, string message) =>
        new(StatusCodes.Status400BadRequest, code, message);
    internal static ProductionRequestException NotFound(string code, string message) =>
        new(StatusCodes.Status404NotFound, code, message);
    internal static ProductionRequestException Conflict(string code, string message) =>
        new(StatusCodes.Status409Conflict, code, message);
}
