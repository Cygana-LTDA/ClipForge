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
    public int Number { get; set; }
    public string Name { get; set; } = "";
    public string DocumentJson { get; set; } = "";
    public DateTimeOffset CreatedAt { get; set; }
}
