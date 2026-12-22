using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClipForge.Api.Services.Production;

internal static class ProductionJson
{
    internal static JsonSerializerOptions Options { get; } = new(JsonSerializerDefaults.Web)
    {
        AllowDuplicateProperties = false,
        NumberHandling = JsonNumberHandling.Strict,
        PropertyNameCaseInsensitive = false,
    };
}

/// <summary>
/// Languages a narrative production can be made in. <c>en</c> is the original (and default) one; <c>pt-BR</c> arrived
/// with F4 (<c>clipforge.production-brief</c> v2, <c>clipforge.script-import</c> v2, <c>clipforge.script-package</c> v2).
/// </summary>
public static class ProductionLanguages
{
    public const string English = "en";
    public const string BrazilianPortuguese = "pt-BR";

    public static bool IsSupported(string? language) => language is English or BrazilianPortuguese;
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ProductionBrief(string Title, string Language, string Audience, string Format, int TargetDurationSeconds);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ProductionActor(string? RequestId, string? AgentRunId, string? Skill, string? SkillVersion)
{
    internal bool IsAgent => AgentRunId is not null || Skill is not null || SkillVersion is not null;
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record CreateProductionRequest(ProductionBrief? Brief, ProductionActor? Actor);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record CreateProductionRevisionRequest(ProductionBrief? Brief, Guid ExpectedRevisionId, ProductionActor? Actor);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ReviewProductionRevisionRequest(string? Decision, bool Confirmed, string? Reason, ProductionActor? Actor);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record CancelProductionRequest(bool Confirmed, string? Reason, ProductionActor? Actor);

public sealed record ProductionCapabilities(bool CreateRevision, bool ReviewRevision, bool Cancel);
public sealed record ProductionHumanGate(string Kind, Guid RevisionId);
public sealed record ProductionArtifact(string Path, string Sha256);

public record ProductionState(
    Guid Id,
    string Status,
    string StageStatus,
    DateTimeOffset CreatedAt,
    DateTimeOffset UpdatedAt,
    Guid CurrentRevisionId,
    Guid? ApprovedRevisionId,
    ProductionBrief Brief,
    ProductionCapabilities Capabilities,
    ProductionHumanGate? PendingHumanGate)
{
    public string Contract => "clipforge.production-state";
    public int Version => 1;
    public string Stage => "brief";
}

public sealed record ProductionRevisionDetail(
    Guid Id, int Number, ProductionBrief Brief, string Status, DateTimeOffset CreatedAt, ProductionArtifact Artifact);

public sealed record ProductionAudit(
    string Action, string RequestId, string? AgentRunId, string? Skill, string? SkillVersion, DateTimeOffset CreatedAt,
    Guid RevisionId, bool? Confirmed, string? Reason);

public sealed record ProductionDetail : ProductionState
{
    public IReadOnlyList<ProductionRevisionDetail> Revisions { get; }
    public IReadOnlyList<ProductionAudit> Audit { get; }

    internal ProductionDetail(ProductionState state, IReadOnlyList<ProductionRevisionDetail> revisions,
        IReadOnlyList<ProductionAudit> audit) : base(state)
    {
        Revisions = revisions;
        Audit = audit;
    }
}

public sealed record ProductionMutation(ProductionDetail Detail, bool Replayed);

public sealed class ProductionRequestException(int statusCode, string code, string message) : Exception(message)
{
    public int StatusCode { get; } = statusCode;
    public string Code { get; } = code;

    /// <summary>How long to wait before repeating the request, when an external provider said so.</summary>
    public TimeSpan? RetryAfter { get; init; }
}
