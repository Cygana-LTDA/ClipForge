using System.Text.Json.Serialization;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.VisualAssets;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record LocalVisualAssetInput(string? Title, string? Creator, string? SourceUrl, string? License, string? LicenseUrl,
    DateOnly AccessedAt, string? Authorization, bool Authorized, string? Restrictions = null, IReadOnlyList<string>? ReviewFlags = null,
    ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record DownloadVisualAssetInput(string? Provider, string? ResultId, bool Authorized, string? Authorization,
    IReadOnlyList<string>? ReviewFlags = null, string? Restrictions = null, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SelectVisualAssetInput(Guid ExpectedScriptRevisionId, [property: JsonRequired] Guid? ExpectedSelectionId,
    [property: JsonRequired] Guid? AssetId, bool Confirmed, string? Reason = null, ProductionActor? Actor = null);

public sealed record VisualAssetView(Guid Id, string Kind, string Title, string Provider, string Creator,
    string? SourceUrl, string License, string? LicenseUrl, DateOnly AccessedAt, string Authorization, string Sha256,
    int Width, int Height, double? DurationSeconds, string Orientation, string? Restrictions, IReadOnlyList<string> ReviewFlags,
    DateTimeOffset CreatedAt);

public sealed record VisualSceneSelectionView(Guid Id, Guid? AssetId, DateTimeOffset SelectedAt, string? Reason);
public sealed record VisualScene(Guid Id, Guid SectionId, string SectionTitle, string Text, IReadOnlyList<string> Keywords,
    VisualSceneSelectionView? Selection);
public sealed record VisualAssetCapabilities(bool CanCurate, bool CanImport);
public sealed record VisualAssetProvider(string Id, bool Configured, string SourceUrl);
public sealed record VisualAssetState(Guid ProductionProjectId, Guid? ScriptRevisionId, IReadOnlyList<VisualScene> Scenes,
    IReadOnlyList<VisualAssetView> Library, IReadOnlyList<VisualAssetProvider> Providers, VisualAssetCapabilities Capabilities,
    IReadOnlyList<string> Blockers, IReadOnlyList<VisualAssetAudit> Audit);

public sealed record VisualAssetAudit(string Action, Guid? AssetId, Guid? SelectionId, string RequestId, string? AgentRunId,
    string? Skill, string? SkillVersion, DateTimeOffset CreatedAt);

public sealed record VisualAssetCredits(Guid ProductionProjectId, Guid? ScriptRevisionId, IReadOnlyList<VisualAssetCredit> Credits);
public sealed record VisualAssetCredit(Guid AssetId, string Title, string Provider, string Creator, string? SourceUrl, string License,
    string? LicenseUrl, DateOnly AccessedAt, string Sha256, string Authorization, string? Restrictions, IReadOnlyList<string> ReviewFlags,
    IReadOnlyList<Guid> SceneIds);

public sealed record VisualAssetSearchQuery(string? Provider, string? Kind, string? Q, string? Orientation,
    int? MinWidth, int? MinHeight, double? MinDurationSeconds, double? MaxDurationSeconds);
public sealed record VisualAssetSearchResult(string Provider, string Query, DateTimeOffset CachedAt, DateTimeOffset ExpiresAt,
    IReadOnlyList<VisualAssetCandidate> Items);
public sealed record VisualAssetCandidate(string Id, string Kind, string Title, string Provider, string Creator, string SourceUrl,
    string PreviewUrl, string License, string LicenseUrl, int Width, int Height, double? DurationSeconds, string Orientation);
public sealed record VisualAssetMutation(VisualAssetView Asset, bool Replayed);
public sealed record VisualSelectionMutation(VisualSceneSelectionView Selection, bool Replayed);
public sealed record VisualAssetContent(string AbsolutePath, string ContentType);

internal sealed record RemoteAssetCandidate(VisualAssetCandidate Item, string DownloadUrl);
