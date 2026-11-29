namespace ClipForge.Api.Models;

/// <summary>A script revision pins approved source revisions and immutable text for subsequent narration.</summary>
internal sealed class EnglishScriptRevision
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid BriefRevisionId { get; init; }
    public Guid ResearchRevisionId { get; init; }
    public int Number { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
    public required string DocumentJson { get; init; }
    public required string DocumentSha256 { get; init; }
    public required string DurationJson { get; init; }
    public EnglishScriptReview? Review { get; init; }
}

internal sealed class EnglishScriptReview
{
    public Guid EnglishScriptRevisionId { get; init; }
    public required string Decision { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset ReviewedAt { get; init; }
}

internal sealed class EnglishScriptOperation
{
    public long Id { get; init; }
    public Guid RevisionId { get; init; }
    public required string IdempotencyKey { get; init; }
    public required string Fingerprint { get; init; }
    public required string Action { get; init; }
    public required string RequestId { get; init; }
    public string? AgentRunId { get; init; }
    public string? Skill { get; init; }
    public string? SkillVersion { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
    public bool? Confirmed { get; init; }
    public string? Reason { get; init; }
}
