using System.Globalization;
using System.Security.Cryptography;
using System.Text;

namespace ClipForge.Core.Transcripts;

public sealed record TranscriptChunkingOptions(
    double MaximumDurationSeconds = 120,
    double OverlapSeconds = 45,
    int MaximumEstimatedTokens = 3500,
    int BoundarySearchWords = 24,
    double MinimumWindowFillRatio = 0.65)
{
    public string Fingerprint()
    {
        var canonical = string.Join('|',
            MaximumDurationSeconds.ToString("R", CultureInfo.InvariantCulture),
            OverlapSeconds.ToString("R", CultureInfo.InvariantCulture),
            MaximumEstimatedTokens.ToString(CultureInfo.InvariantCulture),
            BoundarySearchWords.ToString(CultureInfo.InvariantCulture),
            MinimumWindowFillRatio.ToString("R", CultureInfo.InvariantCulture));
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }
}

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

public interface ITranscriptChunker
{
    IReadOnlyList<TranscriptChunk> Chunk(TranscriptSnapshot snapshot, TranscriptChunkingOptions? options = null);
}

public sealed class TranscriptChunker : ITranscriptChunker
{
    public IReadOnlyList<TranscriptChunk> Chunk(
        TranscriptSnapshot snapshot,
        TranscriptChunkingOptions? options = null)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        snapshot.EnsureWordAnalysisCompatible();
        options ??= new();
        ValidateOptions(options);

        var words = snapshot.Words;
        if (words.Count == 0) return [];

        var chunks = new List<TranscriptChunk>();
        var start = 0;
        while (start < words.Count)
        {
            var hardEnd = FindHardEnd(words, start, options);
            var end = PreferSentenceEnd(words, start, hardEnd, options);
            var selected = words.Skip(start).Take(end - start + 1).ToArray();
            chunks.Add(new(
                chunks.Count,
                selected[0].Index,
                selected[^1].Index,
                selected[0].StartSeconds,
                selected[^1].EndSeconds,
                selected.Sum(EstimateTokens),
                selected));

            if (end == words.Count - 1) break;
            start = FindNextStart(words, start, end, options);
        }

        return chunks;
    }

    private static int FindHardEnd(
        IReadOnlyList<TranscriptWordSnapshot> words,
        int start,
        TranscriptChunkingOptions options)
    {
        var tokens = 0;
        var end = start;
        for (var index = start; index < words.Count; index++)
        {
            var nextTokens = tokens + EstimateTokens(words[index]);
            var duration = words[index].EndSeconds - words[start].StartSeconds;
            if (index > start && (nextTokens > options.MaximumEstimatedTokens ||
                                  duration > options.MaximumDurationSeconds))
                break;
            tokens = nextTokens;
            end = index;
        }
        return end;
    }

    private static int PreferSentenceEnd(
        IReadOnlyList<TranscriptWordSnapshot> words,
        int start,
        int hardEnd,
        TranscriptChunkingOptions options)
    {
        if (hardEnd == words.Count - 1 || IsSentenceEnd(words, hardEnd)) return hardEnd;
        var hardLength = hardEnd - start + 1;
        var minimumEnd = start + Math.Max(0, (int)Math.Ceiling(hardLength * options.MinimumWindowFillRatio) - 1);
        var searchStart = Math.Max(minimumEnd, hardEnd - options.BoundarySearchWords + 1);
        for (var index = hardEnd - 1; index >= searchStart; index--)
            if (IsSentenceEnd(words, index)) return index;
        return hardEnd;
    }

    private static int FindNextStart(
        IReadOnlyList<TranscriptWordSnapshot> words,
        int previousStart,
        int end,
        TranscriptChunkingOptions options)
    {
        if (end == previousStart || options.OverlapSeconds == 0)
            return end + 1;

        var target = words[end].EndSeconds - options.OverlapSeconds;
        var candidate = previousStart + 1;
        while (candidate < end && words[candidate].StartSeconds < target) candidate++;

        var earliest = Math.Max(previousStart + 1, candidate - options.BoundarySearchWords);
        for (var index = candidate; index >= earliest; index--)
            if (words[index].StartSeconds <= target && IsSentenceStart(words, index)) return index;

        return Math.Max(previousStart + 1, Math.Min(candidate, end));
    }

    private static bool IsSentenceStart(IReadOnlyList<TranscriptWordSnapshot> words, int index) =>
        index == 0 || IsSentenceEnd(words, index - 1) || words[index].StartSeconds - words[index - 1].EndSeconds >= 0.75;

    private static bool IsSentenceEnd(IReadOnlyList<TranscriptWordSnapshot> words, int index)
    {
        var text = words[index].Text.TrimEnd();
        return text.EndsWith('.') || text.EndsWith('!') || text.EndsWith('?');
    }

    private static int EstimateTokens(TranscriptWordSnapshot word) =>
        Math.Max(1, (int)Math.Ceiling(word.Text.Trim().Length / 4d));

    private static void ValidateOptions(TranscriptChunkingOptions options)
    {
        if (!double.IsFinite(options.MaximumDurationSeconds) || options.MaximumDurationSeconds <= 0)
            throw new ArgumentOutOfRangeException(nameof(options), "A duração máxima deve ser positiva.");
        if (!double.IsFinite(options.OverlapSeconds) || options.OverlapSeconds < 0 ||
            options.OverlapSeconds >= options.MaximumDurationSeconds)
            throw new ArgumentOutOfRangeException(nameof(options), "A sobreposição deve ser não negativa e menor que a janela.");
        if (options.MaximumEstimatedTokens <= 0 || options.BoundarySearchWords < 0 ||
            options.MinimumWindowFillRatio is <= 0 or > 1)
            throw new ArgumentOutOfRangeException(nameof(options), "As opções de chunking são inválidas.");
    }
}
