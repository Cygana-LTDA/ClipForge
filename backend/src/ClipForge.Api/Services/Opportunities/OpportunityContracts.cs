using System.Text.Json.Serialization;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Opportunities;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ManualOpportunityInput(string? Term, string? Region, string? Language, ProductionActor? Actor);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record OpportunityReviewInput(Guid ExpectedObservationId, string? Decision, bool Confirmed, string? Reason,
    ProductionActor? Actor);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record OpportunityImportInput(string? Contract, int SchemaVersion, string? Source,
    IReadOnlyList<VidIqObservationInput?>? Observations, ProductionActor? Producer);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record VidIqObservationInput(string? Term, string? Region, string? Language, string? ObservedAt,
    long? SearchVolume, decimal? CompetitionScore, decimal? ProviderOverallScore, int? ObservedCredits,
    decimal? ObservedCost, string? Currency, string? SourceReference);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record TrendsCollectionInput(string? Region);

public sealed record OpportunityList(IReadOnlyList<OpportunitySummary> Items, int Total, int Limit, int Offset);
public sealed record OpportunitySummary(Guid Id, string Term, string Source, string? Region, string? Language, string Status,
    DateTimeOffset CreatedAt, OpportunityObservationView LatestObservation, bool CanReview);
public sealed record OpportunityDetail(OpportunitySummary Opportunity, IReadOnlyList<OpportunityObservationView> Observations,
    OpportunityDecision? Decision, IReadOnlyList<OpportunityAudit> Audit);
public sealed record OpportunityDecision(string Status, DateTimeOffset At, Guid ObservationId, string Reason);
public sealed record OpportunityAudit(string Action, string RequestId, string? AgentRunId, string? Skill, string? SkillVersion,
    DateTimeOffset At);
public sealed record OpportunityObservationView(Guid Id, DateTimeOffset ObservedAt, DateTimeOffset RecordedAt,
    long? SearchVolume, decimal? CompetitionScore, decimal? ProviderOverallScore, int? ObservedCredits,
    decimal? ObservedCost, string? Currency, string? SourceReference, OpportunityPayload? Payload, OpportunityRank Rank);
public sealed record OpportunityPayload(string Sha256, string Path);
public sealed record OpportunityRank(int Score, IReadOnlyList<OpportunitySignal> Signals);
public sealed record OpportunitySignal(string Name, decimal Value, int Points, int MaximumPoints);
public sealed record OpportunityIngestItem(string Term, string? Region, string? Language, Guid? OpportunityId,
    Guid? ObservationId, string Effect, OpportunityRank Rank, int? ObservedCredits, decimal? ObservedCost, string? Currency);
public sealed record OpportunityIngestResult(string Source, bool DryRun, string PayloadSha256, int CreatedOpportunities,
    int CreatedObservations, int SkippedObservations, IReadOnlyList<OpportunityIngestItem> Items);
public sealed record TrendsCollectionStatus(bool ScheduleEnabled, IReadOnlyList<string> Regions, int IntervalMinutes);

internal sealed record ObservationCandidate(string Source, string Term, string NormalizedTerm, string? Region, string? Language,
    long ObservedAtMs, long? SearchVolume = null, decimal? CompetitionScore = null, decimal? ProviderOverallScore = null,
    int? ObservedCredits = null, decimal? ObservedCost = null, string? Currency = null, string? SourceReference = null);

internal sealed class OpportunityRequestException(int status, string code, string message) : Exception(message)
{
    public int Status { get; } = status;
    public string Code { get; } = code;
}
