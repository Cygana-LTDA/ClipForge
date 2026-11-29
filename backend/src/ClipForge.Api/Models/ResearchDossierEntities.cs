namespace ClipForge.Api.Models;

internal sealed class ResearchDossierRevision
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid BriefRevisionId { get; init; }
    public int Number { get; init; }
    public required string DocumentJson { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
    public ResearchDossierReview? Review { get; init; }
}

internal sealed class ResearchDossierReview
{
    public Guid ResearchRevisionId { get; init; }
    public required string Decision { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset ReviewedAt { get; init; }
}

internal sealed class ResearchDossierOperation
{
    public long Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid RevisionId { get; init; }
    public required string IdempotencyKey { get; init; }
    public required string Fingerprint { get; init; }
    public required string Action { get; init; }
    public required string RequestId { get; init; }
    public string? AgentRunId { get; init; }
    public string? Skill { get; init; }
    public string? SkillVersion { get; init; }
    public bool? Confirmed { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}
