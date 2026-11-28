namespace ClipForge.Api.Models;

public sealed class ProductionProject
{
    public Guid Id { get; init; }
    public required string Status { get; set; }
    public DateTimeOffset CreatedAt { get; init; }
    public DateTimeOffset UpdatedAt { get; set; }
    public List<ProductionRevision> Revisions { get; } = [];
}

/// <summary>An immutable brief. Review decisions are written separately to preserve the reviewed content.</summary>
public sealed class ProductionRevision
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public int Number { get; init; }
    public required string Title { get; init; }
    public required string Language { get; init; }
    public required string Audience { get; init; }
    public required string Format { get; init; }
    public int TargetDurationSeconds { get; init; }
    public required string ArtifactSha256 { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
    public ProductionRevisionReview? Review { get; init; }
}

public sealed class ProductionRevisionReview
{
    public Guid ProductionRevisionId { get; init; }
    public required string Decision { get; init; }
}

/// <summary>The committed mutation serves as both an idempotency receipt and an audit event.</summary>
public sealed class ProductionOperation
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
