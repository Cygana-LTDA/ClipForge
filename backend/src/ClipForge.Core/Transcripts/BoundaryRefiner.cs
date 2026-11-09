namespace ClipForge.Core.Transcripts;

public sealed record BoundaryRefinementOptions(
    int MaximumExpansionWords = 12,
    double PauseBoundarySeconds = 0.75);

public interface IBoundaryRefiner
{
    WordRange Refine(
        TranscriptSnapshot snapshot,
        WordRange range,
        BoundaryRefinementOptions? options = null);
}

public sealed class BoundaryRefiner : IBoundaryRefiner
{
    public WordRange Refine(
        TranscriptSnapshot snapshot,
        WordRange range,
        BoundaryRefinementOptions? options = null)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        _ = WordTimestampMapper.Map(snapshot, range);
        options ??= new();
        if (options.MaximumExpansionWords < 0 || !double.IsFinite(options.PauseBoundarySeconds) ||
            options.PauseBoundarySeconds < 0)
            throw new ArgumentOutOfRangeException(nameof(options));

        var start = range.StartWordIndex;
        if (!IsStartBoundary(snapshot.Words, start, options.PauseBoundarySeconds))
        {
            var minimum = Math.Max(0, start - options.MaximumExpansionWords);
            for (var index = start - 1; index >= minimum; index--)
            {
                if (!IsStartBoundary(snapshot.Words, index, options.PauseBoundarySeconds)) continue;
                start = index;
                break;
            }
        }

        var end = range.EndWordIndex;
        if (!IsEndBoundary(snapshot.Words, end, options.PauseBoundarySeconds))
        {
            var maximum = Math.Min(snapshot.Words.Count - 1, end + options.MaximumExpansionWords);
            for (var index = end + 1; index <= maximum; index++)
            {
                if (!IsEndBoundary(snapshot.Words, index, options.PauseBoundarySeconds)) continue;
                end = index;
                break;
            }
        }

        return new(start, end);
    }

    private static bool IsStartBoundary(
        IReadOnlyList<TranscriptWordSnapshot> words,
        int index,
        double pauseSeconds) =>
        index == 0 || IsSentenceEnd(words[index - 1].Text) ||
        words[index].StartSeconds - words[index - 1].EndSeconds >= pauseSeconds;

    private static bool IsEndBoundary(
        IReadOnlyList<TranscriptWordSnapshot> words,
        int index,
        double pauseSeconds) =>
        index == words.Count - 1 || IsSentenceEnd(words[index].Text) ||
        words[index + 1].StartSeconds - words[index].EndSeconds >= pauseSeconds;

    private static bool IsSentenceEnd(string text)
    {
        var trimmed = text.TrimEnd();
        return trimmed.EndsWith('.') || trimmed.EndsWith('!') || trimmed.EndsWith('?');
    }
}
