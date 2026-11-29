namespace ClipForge.Api.Models;

/// <summary>Immutable metadata choices scoped to the approved English script used as their source.</summary>
internal sealed class PublicationEditorialRevision
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid ScriptRevisionId { get; init; }
    public int Number { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
    public required string DocumentJson { get; init; }
    public required string DocumentSha256 { get; init; }
    public PublicationEditorialReview? Review { get; init; }
}

internal sealed class PublicationEditorialReview
{
    public Guid RevisionId { get; init; }
    public Guid? OutputId { get; init; }
    public required string Decision { get; init; }
    public required string ChecklistJson { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset ReviewedAt { get; init; }
}

/// <summary>The ZIP and manifest identify the exact approved render and editorial review.</summary>
internal sealed class PublicationPackageRecord
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid RevisionId { get; init; }
    public Guid TimelineRevisionId { get; init; }
    public Guid OutputId { get; init; }
    public required string ArchiveSha256 { get; init; }
    public long ArchiveLength { get; init; }
    public required string ManifestJson { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}

internal sealed class PublicationOperation
{
    public long Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid RevisionId { get; init; }
    public Guid? PackageId { get; init; }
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
