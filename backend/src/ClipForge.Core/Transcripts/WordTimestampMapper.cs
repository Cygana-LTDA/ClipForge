namespace ClipForge.Core.Transcripts;

public static class WordTimestampMapper
{
    public static TimestampRange Map(
        TranscriptSnapshot snapshot,
        WordRange range,
        WordRange? window = null)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        snapshot.EnsureWordAnalysisCompatible();

        if (range.StartWordIndex < 0 || range.EndWordIndex < range.StartWordIndex ||
            range.EndWordIndex >= snapshot.Words.Count)
            throw new ArgumentOutOfRangeException(nameof(range), "Os índices de palavras são inexistentes ou estão invertidos.");
        if (window is { } required &&
            (range.StartWordIndex < required.StartWordIndex || range.EndWordIndex > required.EndWordIndex))
            throw new ArgumentException("O intervalo de palavras não pertence integralmente à janela informada.", nameof(range));

        return new(
            snapshot.Words[range.StartWordIndex].StartSeconds,
            snapshot.Words[range.EndWordIndex].EndSeconds);
    }
}
