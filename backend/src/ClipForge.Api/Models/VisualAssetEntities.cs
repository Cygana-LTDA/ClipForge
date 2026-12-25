namespace ClipForge.Api.Models;

/// <summary>Local immutable media with the provenance under which it was acquired.</summary>
internal sealed class VisualAsset
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public required string Kind { get; init; }
    public required string Title { get; init; }
    public required string Provider { get; init; }
    public required string Creator { get; init; }
    public string? SourceUrl { get; init; }
    public required string License { get; init; }
    public string? LicenseUrl { get; init; }
    public DateOnly AccessedAt { get; init; }
    public required string Authorization { get; init; }
    public string? Restrictions { get; init; }
    public required string ReviewFlagsJson { get; init; }
    public required string Sha256 { get; init; }
    public required string Extension { get; init; }
    public long ByteLength { get; init; }
    public int Width { get; init; }
    public int Height { get; init; }
    public double? DurationSeconds { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}

/// <summary>Append-only choices, including a cleared choice, scoped to a script and paragraph.</summary>
internal sealed class VisualSceneSelection
{
    public Guid Id { get; init; }
    public Guid ScriptRevisionId { get; init; }
    public Guid SceneId { get; init; }
    public Guid? AssetId { get; init; }
    public int Number { get; init; }
    public DateTimeOffset SelectedAt { get; init; }
    public string? Reason { get; init; }
}

internal sealed class VisualAssetOperation
{
    public required string IdempotencyKey { get; init; }
    public required string Fingerprint { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid? AssetId { get; init; }
    public Guid? SelectionId { get; init; }
    public required string Action { get; init; }
    public required string RequestId { get; init; }
    public string? AgentRunId { get; init; }
    public string? Skill { get; init; }
    public string? SkillVersion { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}

/// <summary>
/// Answers of the Pexels and Pixabay searches, removed on 2026-12-24. Nothing reads or writes it. The entity stays because the
/// table exists in the users' databases: without it, the model stops matching the last migration and
/// <c>MigrateAsync</c> refuses to open the database, and dropping the table would delete saved data.
/// </summary>
internal sealed class VisualAssetSearchCache
{
    public required string Id { get; init; }
    public DateTimeOffset CachedAt { get; set; }
    public required string ResultsJson { get; set; }
}
