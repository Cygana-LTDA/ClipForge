namespace ClipForge.Core.Transcripts;

public sealed record TranscriptChunk(
    int Index,
    int StartWordIndex,
    int EndWordIndex,
    double StartSeconds,
    double EndSeconds,
    int EstimatedTokens,
    IReadOnlyList<TranscriptWordSnapshot> Words)
{
    public WordRange WordRange => new(StartWordIndex, EndWordIndex);
}
