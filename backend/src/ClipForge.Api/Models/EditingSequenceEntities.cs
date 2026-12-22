namespace ClipForge.Api.Models;

public sealed class EditingSequence
{
    public Guid Id { get; set; }
    public Guid ProjectId { get; set; }
    public Guid CurrentRevisionId { get; set; }
    public List<EditingSequenceRevision> Revisions { get; set; } = [];
}

public sealed class EditingSequenceRevision
{
    public Guid Id { get; set; }
    public Guid SequenceId { get; set; }
    public Guid? ParentRevisionId { get; set; }
    public Guid RequestId { get; set; }
    public string? AssemblyRequestHash { get; set; }
    public Guid? RestoredFromRevisionId { get; set; }
    public int Number { get; set; }
    public string Name { get; set; } = "";
    public string DocumentJson { get; set; } = "";
    public DateTimeOffset CreatedAt { get; set; }

    /// <summary><c>editor</c> for the browser editor, <c>api</c> for an agent or script; null in revisions older than the field.</summary>
    public string? Client { get; set; }
}

public sealed class SequenceReviewWork
{
    public Guid JobId { get; set; }
    public Job Job { get; set; } = null!;
    public Guid RevisionId { get; set; }
    public Guid RequestId { get; set; }
    public string SpecJson { get; set; } = "";
    public string? Signature { get; set; }
    public string? ResultJson { get; set; }
    public string? CacheStatus { get; set; }
}

public sealed class SequenceAlertDecision
{
    public Guid RevisionId { get; set; }
    public string Signature { get; set; } = "";
    public string AlertId { get; set; } = "";
    public int Version { get; set; }
    public Guid RequestId { get; set; }
    public string Decision { get; set; } = "";
    public string? Note { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
}

public sealed class SequenceAccountVariant
{
    public Guid Id { get; set; }
    public Guid ProjectId { get; set; }
    public Guid RevisionId { get; set; }
    public Guid RequestId { get; set; }
    public string RequestSha256 { get; set; } = "";
    public string ManifestJson { get; set; } = "";
    public string ManifestSha256 { get; set; } = "";
    public long CreatedAtUtcTicks { get; set; }
}
