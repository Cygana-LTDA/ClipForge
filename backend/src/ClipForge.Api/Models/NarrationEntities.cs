namespace ClipForge.Api.Models;

internal sealed class NarrationProfile
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public int Number { get; init; }
    public required string DocumentJson { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}

internal sealed class NarrationWork
{
    public Guid JobId { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid ScriptRevisionId { get; init; }
    public Guid ProfileId { get; init; }
    public Guid? ExpectedRevisionId { get; init; }
    public required string RegenerateParagraphIdsJson { get; init; }
    public Guid? ResultRevisionId { get; set; }
    public Job Job { get; init; } = null!;
}

internal sealed class NarrationRevision
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid ScriptRevisionId { get; init; }
    public Guid ProfileId { get; init; }
    public int Number { get; init; }
    public required string AudioSha256 { get; init; }
    public long Frames { get; init; }
    public int SampleRate { get; init; }
    public decimal LoudnessLufs { get; init; }
    public decimal TruePeakDb { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
    public List<NarrationSegment> Segments { get; init; } = [];
    public NarrationRevisionReview? Review { get; init; }
}

internal sealed class NarrationSegment
{
    public Guid Id { get; init; }
    public Guid NarrationRevisionId { get; init; }
    public Guid ParagraphId { get; init; }
    public int Number { get; init; }
    public required string Text { get; init; }
    public int PauseAfterMilliseconds { get; init; }
    public required string InputSha256 { get; init; }
    public required string AudioSha256 { get; init; }
    public long Frames { get; init; }
    public int SampleRate { get; init; }
    public bool Reused { get; init; }
    public NarrationSegmentReview? Review { get; init; }
}

internal sealed class NarrationSegmentReview
{
    public Guid SegmentId { get; init; }
    public required string Decision { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset ReviewedAt { get; init; }
    public Guid? InheritedFromSegmentId { get; init; }
}

internal sealed class NarrationRevisionReview
{
    public Guid NarrationRevisionId { get; init; }
    public required string Decision { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset ReviewedAt { get; init; }
}

internal sealed class NarrationOperation
{
    public long Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid? RevisionId { get; init; }
    public Guid? SegmentId { get; init; }
    public Guid? JobId { get; init; }
    public Guid? ProfileId { get; init; }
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
