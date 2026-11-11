using System.Security.Cryptography;
using System.Text.Json;

namespace ClipForge.Core.Transcripts;

public interface ITranscriptSnapshotReader
{
    Task<TranscriptSnapshot> ReadAsync(TranscriptRevisionSource revision, CancellationToken cancellationToken = default);
}

public sealed class TranscriptSnapshotReader : ITranscriptSnapshotReader
{
    private const int SupportedSchemaVersion = 1;
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    public async Task<TranscriptSnapshot> ReadAsync(
        TranscriptRevisionSource revision,
        CancellationToken cancellationToken = default)
    {
        ValidateRevision(revision);

        byte[] content;
        try
        {
            content = await File.ReadAllBytesAsync(revision.JsonPath, cancellationToken);
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
        {
            throw new TranscriptValidationException("Não foi possível ler o JSON da revisão de transcrição.", exception);
        }

        var actualHash = Convert.ToHexString(SHA256.HashData(content)).ToLowerInvariant();
        if (!string.IsNullOrWhiteSpace(revision.ContentHash) &&
            !string.Equals(actualHash, revision.ContentHash, StringComparison.OrdinalIgnoreCase))
            throw new TranscriptValidationException("O hash do JSON não corresponde ao hash registrado na revisão.");

        JsonTranscriptDocument document;
        try
        {
            document = JsonSerializer.Deserialize<JsonTranscriptDocument>(content, JsonOptions)
                ?? throw new TranscriptValidationException("O JSON da transcrição está vazio.");
        }
        catch (JsonException exception)
        {
            throw new TranscriptValidationException("O JSON da transcrição é inválido.", exception);
        }

        ValidateDocument(document, revision);
        var words = new List<TranscriptWordSnapshot>();
        var segments = new List<TranscriptSegmentSnapshot>(document.Segments!.Count);
        var previousSegmentStart = -1d;
        var previousWordStart = -1d;

        foreach (var segment in document.Segments)
        {
            ValidateTimeRange(segment.Start, segment.End, document.Duration, "segmento");
            if (segment.Start + TranscriptTimingContract.TimestampToleranceSeconds < previousSegmentStart)
                throw new TranscriptValidationException("Os segmentos da transcrição estão fora de ordem.");
            previousSegmentStart = segment.Start;

            int? firstWordIndex = null;
            int? lastWordIndex = null;
            foreach (var word in segment.Words ?? [])
            {
                ValidateTimeRange(word.Start, word.End, document.Duration, "palavra");
                if (word.Start + TranscriptTimingContract.TimestampToleranceSeconds < previousWordStart)
                    throw new TranscriptValidationException("As palavras da transcrição estão fora de ordem.");
                if (string.IsNullOrWhiteSpace(word.Text))
                    throw new TranscriptValidationException("A transcrição contém uma palavra sem texto utilizável.");
                if (!double.IsFinite(word.Probability) || word.Probability is < 0 or > 1)
                    throw new TranscriptValidationException("A transcrição contém probabilidade de palavra inválida.");

                previousWordStart = word.Start;
                var index = words.Count;
                firstWordIndex ??= index;
                lastWordIndex = index;
                words.Add(new(index, word.Start, word.End, word.Text, word.Probability));
            }

            segments.Add(new(segment.Start, segment.End, segment.Text ?? "", firstWordIndex, lastWordIndex));
        }

        if (revision.WordCount != words.Count)
            throw new TranscriptValidationException(
                $"A revisão declara {revision.WordCount} palavras, mas o JSON contém {words.Count}.");

        var hasUsableWords = document.WordTimestamps && words.Count > 0;
        var compatible = revision.IsWordAnalysisCompatible && hasUsableWords;
        var incompatibilityReason = compatible
            ? null
            : revision.IncompatibilityReason ?? "Transcrição legada sem timestamps por palavra.";

        return new(
            revision.SchemaVersion,
            document.Language,
            document.Duration,
            segments,
            words,
            actualHash,
            compatible,
            incompatibilityReason);
    }

    private static void ValidateRevision(TranscriptRevisionSource revision)
    {
        if (revision.SchemaVersion != SupportedSchemaVersion)
            throw new TranscriptValidationException($"Versão de schema de transcrição não suportada: {revision.SchemaVersion}.");
        if (string.IsNullOrWhiteSpace(revision.JsonPath))
            throw new TranscriptValidationException("A revisão não informa o caminho do JSON.");
        if (!double.IsFinite(revision.DurationSeconds) || revision.DurationSeconds < 0)
            throw new TranscriptValidationException("A revisão possui duração inválida.");
        if (revision.WordCount < 0)
            throw new TranscriptValidationException("A revisão possui quantidade de palavras inválida.");
    }

    private static void ValidateDocument(JsonTranscriptDocument document, TranscriptRevisionSource revision)
    {
        if (document.Segments is null)
            throw new TranscriptValidationException("O JSON da transcrição não contém segmentos.");
        if (!double.IsFinite(document.Duration) || document.Duration < 0)
            throw new TranscriptValidationException("O JSON da transcrição possui duração inválida.");
        if (Math.Abs(document.Duration - revision.DurationSeconds) > TranscriptTimingContract.TimestampToleranceSeconds)
            throw new TranscriptValidationException("A duração do JSON não corresponde à duração registrada na revisão.");
    }

    private static void ValidateTimeRange(double start, double end, double duration, string kind)
    {
        if (!double.IsFinite(start) || !double.IsFinite(end) || start < 0 || end < start ||
            end > duration + TranscriptTimingContract.TimestampToleranceSeconds)
            throw new TranscriptValidationException($"A transcrição contém timestamp de {kind} inválido.");
    }

    private sealed record JsonTranscriptDocument(
        string? Language,
        double Duration,
        List<JsonTranscriptSegment>? Segments,
        bool WordTimestamps = false);

    private sealed record JsonTranscriptSegment(
        double Start,
        double End,
        string? Text,
        List<JsonTranscriptWord>? Words = null);

    private sealed record JsonTranscriptWord(
        double Start,
        double End,
        string? Text,
        double Probability = 1);
}
