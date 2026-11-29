namespace ClipForge.Api.Models;

internal sealed class TimelineRevision
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid NarrationRevisionId { get; init; }
    public Guid ScriptRevisionId { get; init; }
    public int Number { get; init; }
    public required string DocumentJson { get; init; }
    public required string DocumentSha256 { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}

internal sealed class TimelineWork
{
    public Guid JobId { get; init; }
    public Guid RevisionId { get; init; }
    public required string Mode { get; init; }
    public Guid? OutputId { get; set; }
    public Job Job { get; init; } = null!;
}

internal sealed class TimelineOutput
{
    public Guid Id { get; init; }
    public Guid RevisionId { get; init; }
    public required string Mode { get; init; }
    public required string VideoSha256 { get; init; }
    public required string RelativePath { get; init; }
    public int DurationFrames { get; init; }
    public int Width { get; init; }
    public int Height { get; init; }
    public int ReusedScenes { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
    public TimelineOutputReview? Review { get; init; }
}

internal sealed class TimelineOutputReview
{
    public Guid OutputId { get; init; }
    public required string Decision { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset ReviewedAt { get; init; }
}

internal sealed class TimelineMusicAsset
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public required string Title { get; init; }
    public required string Creator { get; init; }
    public required string License { get; init; }
    public required string Authorization { get; init; }
    public string? SourceUrl { get; init; }
    public required string Sha256 { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}

internal sealed class TimelineOperation
{
    public long Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid? RevisionId { get; init; }
    public Guid? JobId { get; init; }
    public Guid? OutputId { get; init; }
    public Guid? MusicId { get; init; }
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
