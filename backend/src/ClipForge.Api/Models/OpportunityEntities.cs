namespace ClipForge.Api.Models;

public sealed class Opportunity
{
    public Guid Id { get; init; }
    public required string Fingerprint { get; init; }
    public required string Source { get; init; }
    public required string Term { get; init; }
    public required string NormalizedTerm { get; init; }
    public string? Region { get; init; }
    public string? Language { get; init; }
    public required string Status { get; set; }
    public long CreatedAtMs { get; init; }
    public long? DecidedAtMs { get; set; }
    public Guid? ReviewedObservationId { get; set; }
    public string? DecisionReason { get; set; }
    public List<OpportunityObservation> Observations { get; } = [];
}

/// <summary>One immutable sighting, with optional reference to locally retained source bytes.</summary>
public sealed class OpportunityObservation
{
    public Guid Id { get; init; }
    public Guid OpportunityId { get; init; }
    public required string Fingerprint { get; init; }
    public long ObservedAtMs { get; init; }
    public long RecordedAtMs { get; init; }
    public long? SearchVolume { get; init; }
    public decimal? CompetitionScore { get; init; }
    public decimal? ProviderOverallScore { get; init; }
    public int? ObservedCredits { get; init; }
    public decimal? ObservedCost { get; init; }
    public string? Currency { get; init; }
    public string? SourceReference { get; init; }
    public string? PayloadSha256 { get; init; }
    public int RankScore { get; init; }
}

public sealed class OpportunityOperation
{
    public required string IdempotencyKey { get; init; }
    public required string Fingerprint { get; init; }
    public required string ReceiptJson { get; init; }
    public Guid? OpportunityId { get; init; }
    public required string Action { get; init; }
    public required string RequestId { get; init; }
    public string? AgentRunId { get; init; }
    public string? Skill { get; init; }
    public string? SkillVersion { get; init; }
    public long CreatedAtMs { get; init; }
}
