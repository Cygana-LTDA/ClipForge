using System.Text.Json.Serialization;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Research;

/// <param name="Url">Of a page of the internet; absent in a source with an <paramref name="Origin"/>.</param>
/// <param name="Origin">What the source is when it has no address: <c>document</c> or <c>calculation</c>. Its note says which
/// document, or shows the arithmetic. Both fields are left out of the JSON when null: a dossier of pages keeps its bytes.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ResearchSource(Guid Id, string Title,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Url, DateOnly AccessedAt,
    string? Author = null, string? Note = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Origin = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ResearchEvidence(Guid SourceId, string Excerpt);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ResearchClaim(
    Guid Id, string Text, string Classification, IReadOnlyList<ResearchEvidence> Evidence, string? Note = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ResearchGap(Guid Id, string Description);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ResearchDossierDocument(
    IReadOnlyList<ResearchSource> Sources, IReadOnlyList<ResearchClaim> Claims, IReadOnlyList<ResearchGap> Gaps);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ResearchImportPackage(
    string? Contract, int Version, Guid ProductionProjectId, Guid BriefRevisionId,
    [property: JsonRequired] Guid? ExpectedResearchRevisionId, ResearchDossierDocument? Document)
{
    public const string ContractName = "clipforge.research-import";
    public const int CurrentVersion = 1;
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ImportResearchDossierRequest(ResearchImportPackage? Package, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ReviewResearchDossierRequest(string? Decision, bool Confirmed, string? Reason = null, ProductionActor? Actor = null);

public sealed record ResearchDossierDecision(string Decision, string? Reason, DateTimeOffset ReviewedAt);
public sealed record ResearchDossierRevisionSummary(
    Guid Id, int Number, Guid BriefRevisionId, DateTimeOffset CreatedAt, ResearchDossierDecision? Review);
public sealed record ResearchDossierRevisionDetail(
    Guid Id, int Number, Guid BriefRevisionId, DateTimeOffset CreatedAt, ResearchDossierDocument Document, ResearchDossierDecision? Review);
public sealed record ResearchDossierAudit(
    string Action, Guid RevisionId, string RequestId, string? AgentRunId, string? Skill, string? SkillVersion, DateTimeOffset CreatedAt,
    bool? Confirmed, string? Reason);
public sealed record ResearchDossierCapabilities(bool Import, bool Review, bool Approve);
public sealed record ResearchDossierDetail(
    Guid ProductionProjectId, Guid BriefRevisionId, Guid? CurrentRevisionId, Guid? ApprovedRevisionId,
    ResearchDossierRevisionDetail? CurrentRevision, IReadOnlyList<ResearchDossierRevisionSummary> Revisions,
    IReadOnlyList<ResearchDossierAudit> Audit, ResearchDossierCapabilities Capabilities, IReadOnlyList<string> Blockers);
public sealed record ResearchDossierPreview(
    string Action, Guid BriefRevisionId, Guid? ExpectedResearchRevisionId, int SourceCount, int ClaimCount, int GapCount,
    IReadOnlyList<string> Blockers);
public sealed record ResearchExportPackage(
    Guid ProductionProjectId, Guid BriefRevisionId, ProductionBrief Brief,
    Guid? ExpectedResearchRevisionId, ResearchDossierRevisionDetail? CurrentRevision, VideoPlanProductionSource? PlanningSource)
{
    public string Contract => "clipforge.research-package";
    public int Version => 1;
}
