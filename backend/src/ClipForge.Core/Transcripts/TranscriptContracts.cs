namespace ClipForge.Core.Transcripts;

public static class TranscriptTimingContract
{
    public const double TimestampToleranceSeconds = 0.05;
}

public sealed record TranscriptRevisionSource(
    int SchemaVersion,
    string JsonPath,
    double DurationSeconds,
    int WordCount,
    bool IsWordAnalysisCompatible,
    string? IncompatibilityReason = null,
    string? ContentHash = null);

public sealed record TranscriptSnapshot(
    int SchemaVersion,
    string? Language,
    double DurationSeconds,
    IReadOnlyList<TranscriptSegmentSnapshot> Segments,
    IReadOnlyList<TranscriptWordSnapshot> Words,
    string ContentHash,
    bool IsWordAnalysisCompatible,
    string? IncompatibilityReason)
{
    public void EnsureWordAnalysisCompatible()
    {
        if (!IsWordAnalysisCompatible)
            throw new TranscriptIncompatibleException(IncompatibilityReason ?? "A transcrição não é compatível com análise por palavra.");
    }
}

public sealed record TranscriptSegmentSnapshot(
    double StartSeconds,
    double EndSeconds,
    string Text,
    int? FirstWordIndex,
    int? LastWordIndex);

public sealed record TranscriptWordSnapshot(
    int Index,
    double StartSeconds,
    double EndSeconds,
    string Text,
    double Probability);

public readonly record struct WordRange(int StartWordIndex, int EndWordIndex)
{
    public int Length => EndWordIndex - StartWordIndex + 1;
}

public readonly record struct TimestampRange(double StartSeconds, double EndSeconds)
{
    public double DurationSeconds => EndSeconds - StartSeconds;
}

public sealed class TranscriptValidationException(string message, Exception? innerException = null)
    : Exception(message, innerException);

public sealed class TranscriptIncompatibleException(string message) : InvalidOperationException(message);
