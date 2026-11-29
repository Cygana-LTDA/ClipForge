using System.Text.Json.Serialization;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Planning;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record VideoPlanDocument(
    string? Title, string? Theme, string? Objective = null, string? Audience = null, string? Format = null,
    string? Language = null, int? TargetDurationSeconds = null, string? Series = null, string? Priority = null,
    DateOnly? TargetDate = null, string? Owner = null, string? Synopsis = null, string? Script = null, string? Notes = null,
    string? Status = null, Guid? OpportunityId = null, IReadOnlyList<VideoPlanMaterial>? Materials = null,
    IReadOnlyList<VideoPlanChecklistItem>? Checklist = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record VideoPlanMaterial(
    Guid Id, string? Title, string? Kind, string? Description = null, string? Reference = null,
    string? Source = null, string? License = null, string? Authorization = null)
{
    internal bool NeedsReview => string.IsNullOrWhiteSpace(Source)
        || (string.IsNullOrWhiteSpace(License) && string.IsNullOrWhiteSpace(Authorization));
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record VideoPlanChecklistItem(Guid Id, string? Label, [property: JsonRequired] bool Done);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record CreateVideoPlanRequest(VideoPlanDocument? Document, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ReviseVideoPlanRequest(Guid ExpectedRevisionId, VideoPlanDocument? Document, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ReviewVideoPlanThemeRequest(
    Guid ExpectedRevisionId, string? Decision, bool Confirmed, string? Reason = null, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record HandoffVideoPlanRequest(Guid ExpectedRevisionId, bool Confirmed, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record VideoPlanPackage(
    string? Contract, int Version, Guid PlanId, Guid ExpectedRevisionId, VideoPlanDocument? Document)
{
    public const string ContractName = "clipforge.video-plan-package";
    public const int CurrentVersion = 1;
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ApplyVideoPlanPackageRequest(VideoPlanPackage? Package, ProductionActor? Actor = null, string? PreviewToken = null);

public record VideoPlanSummary(
    Guid Id, string Title, string Theme, string? Series, string? Priority, DateOnly? TargetDate, string Status,
    Guid? OpportunityId, Guid? ProductionProjectId, Guid CurrentRevisionId, DateTimeOffset CreatedAt, DateTimeOffset UpdatedAt);

public sealed record VideoPlanThemeDecision(string Decision, string? Reason, DateTimeOffset ReviewedAt);
public sealed record VideoPlanRevisionSummary(Guid Id, int Number, DateTimeOffset CreatedAt, VideoPlanThemeDecision? ThemeReview);
public sealed record VideoPlanRevisionDetail(
    Guid Id, int Number, DateTimeOffset CreatedAt, VideoPlanDocument Document, VideoPlanThemeDecision? ThemeReview);
public sealed record VideoPlanLink(Guid PlanId, Guid RevisionId, Guid ProductionProjectId, DateTimeOffset CreatedAt);
public sealed record VideoPlanProductionSource(
    Guid PlanId, Guid RevisionId, Guid ProductionProjectId, DateTimeOffset CreatedAt, VideoPlanRevisionDetail Revision);
public sealed record VideoPlanAudit(
    string Action, Guid RevisionId, string RequestId, string? AgentRunId, string? Skill, string? SkillVersion, DateTimeOffset CreatedAt,
    bool? Confirmed, string? Reason);
public sealed record VideoPlanCapabilities(bool Edit, bool ReviewTheme, bool Handoff, bool OpenProduction);

public sealed record VideoPlanDetail : VideoPlanSummary
{
    public VideoPlanRevisionDetail CurrentRevision { get; }
    public IReadOnlyList<VideoPlanRevisionSummary> Revisions { get; }
    public VideoPlanLink? Link { get; }
    public IReadOnlyList<VideoPlanAudit> Audit { get; }
    public IReadOnlyList<VideoPlanChecklistItem> PendingChecklist { get; }
    public VideoPlanCapabilities Capabilities { get; }
    public IReadOnlyList<string> HandoffBlockers { get; }

    internal VideoPlanDetail(
        VideoPlanSummary summary, VideoPlanRevisionDetail currentRevision, IReadOnlyList<VideoPlanRevisionSummary> revisions,
        VideoPlanLink? link, IReadOnlyList<VideoPlanAudit> audit, IReadOnlyList<VideoPlanChecklistItem> pendingChecklist,
        VideoPlanCapabilities capabilities, IReadOnlyList<string> handoffBlockers) : base(summary)
    {
        CurrentRevision = currentRevision;
        Revisions = revisions;
        Link = link;
        Audit = audit;
        PendingChecklist = pendingChecklist;
        Capabilities = capabilities;
        HandoffBlockers = handoffBlockers;
    }
}

public sealed record VideoPlanMutation(VideoPlanDetail Detail, bool Replayed);
public sealed record VideoPlanPreview(
    string Action, Guid? PlanId, Guid? ExpectedRevisionId, IReadOnlyList<string> Changes, ProductionBrief? ProductionBrief = null,
    string? PreviewToken = null);
