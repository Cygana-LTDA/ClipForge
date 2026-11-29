namespace ClipForge.Api.Models;

internal sealed class VideoPlan
{
    public Guid Id { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset UpdatedAt { get; set; }
    public List<VideoPlanRevision> Revisions { get; set; } = [];
    public VideoPlanProductionLink? Link { get; set; }
}

internal sealed class VideoPlanRevision
{
    public Guid Id { get; set; }
    public Guid VideoPlanId { get; set; }
    public int Number { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
    public string DocumentJson { get; set; } = "";
    // The query columns index only fields needed to locate the current snapshot.
    public string Title { get; set; } = "";
    public string Theme { get; set; } = "";
    public string? Series { get; set; }
    public string? Priority { get; set; }
    public string SearchText { get; set; } = "";
    public string? SeriesKey { get; set; }
    public string Status { get; set; } = "";
    public DateOnly? TargetDate { get; set; }
    public Guid? OpportunityId { get; set; }
    public VideoPlanThemeReview? ThemeReview { get; set; }
}

internal sealed class VideoPlanThemeReview
{
    public Guid VideoPlanRevisionId { get; set; }
    public string Decision { get; set; } = "";
    public string? Reason { get; set; }
    public DateTimeOffset ReviewedAt { get; set; }
}

internal sealed class VideoPlanProductionLink
{
    public Guid VideoPlanId { get; set; }
    public Guid VideoPlanRevisionId { get; set; }
    public Guid ProductionProjectId { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
}

internal sealed class VideoPlanOperation
{
    public long Id { get; set; }
    public Guid VideoPlanId { get; set; }
    public Guid RevisionId { get; set; }
    public string IdempotencyKey { get; set; } = "";
    public string Fingerprint { get; set; } = "";
    public string Action { get; set; } = "";
    public string RequestId { get; set; } = "";
    public string? AgentRunId { get; set; }
    public string? Skill { get; set; }
    public string? SkillVersion { get; set; }
    public bool? Confirmed { get; set; }
    public string? Reason { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
}
