using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Services;

public interface ITranscriptSnapshotReader
{
    Task<TranscriptSnapshot> ReadAsync(TranscriptRevisionSource revision, CancellationToken cancellationToken = default);
}

/// <summary>Opens the JSON of a revision. What it says is judged by the Core.</summary>
public sealed class TranscriptSnapshotReader : ITranscriptSnapshotReader
{
    public async Task<TranscriptSnapshot> ReadAsync(TranscriptRevisionSource revision, CancellationToken cancellationToken = default)
    {
        TranscriptSnapshotParser.ValidateRevision(revision);
        byte[] content;
        try
        {
            content = await File.ReadAllBytesAsync(revision.JsonPath, cancellationToken);
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
        {
            throw new TranscriptValidationException("Não foi possível ler o JSON da revisão de transcrição.", exception);
        }
        return TranscriptSnapshotParser.Parse(revision, content);
    }
}
