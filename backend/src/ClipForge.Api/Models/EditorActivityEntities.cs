namespace ClipForge.Api.Models;

/// <summary>A tab of one editor. Exactly one of the project columns is set, by <see cref="Surface"/>.</summary>
internal sealed class EditorActivitySessionRow
{
    public Guid Id { get; init; }
    public required string Surface { get; init; }
    public Guid? ProjectId { get; init; }
    public Guid? ProductionProjectId { get; init; }
}

internal sealed class EditorActivityEventRow
{
    public Guid SessionId { get; init; }
    public int Sequence { get; init; }
    public long AtUtcTicks { get; init; }
    public required string Kind { get; init; }
    public string? Command { get; init; }
    public Guid? RevisionId { get; init; }
}
