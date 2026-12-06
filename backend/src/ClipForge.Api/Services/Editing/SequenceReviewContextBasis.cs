using System.Security.Cryptography;
using System.Text;
using ClipForge.Api.Models;
using ClipForge.Core.Editing;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

internal sealed record ReviewContextWindow(long StartFrame, long EndFrame)
{
    internal const int DefaultFrames = 300;

    internal static ReviewContextWindow Resolve(long duration, long? start, long? end)
    {
        if (duration == 0) throw new SequenceMediaException("A sequência vazia não tem um trecho para revisar.");
        var from = start ?? 0;
        if (from < 0 || from >= duration)
            throw new ArgumentException("O quadro inicial está fora da versão.");
        var to = end ?? from + Math.Min(DefaultFrames, duration - from);
        if (to <= from || to > duration || to - from > SequenceReviewRequest.MaxPreviewFrames)
            throw new ArgumentException("Escolha uma janela de 1 a 900 quadros dentro da versão.");
        return new(from, to);
    }

    internal long Overlap(long start, long end) => Math.Max(0, Math.Min(end, EndFrame) - Math.Max(start, StartFrame));
}

internal sealed record ReviewContextRequest(long? StartFrame, long? EndFrame, Guid? BaseRevisionId, Guid? TranscriptId, Guid? JobId);
internal sealed record ReviewContextRevision(Guid Id, int Number, string Name, string Sha256, long DurationFrames);
internal sealed record ReviewContextSource(string FileName, string Sha256, SequenceRate FrameRate, int AudioSampleRate);
internal sealed record ReviewContextBroll(Guid Id, string AssetId, string Sha256, long StartFrame, long EndFrame,
    string Title, string Creator, string License);
internal sealed record ReviewContextChanges(Guid BaseRevisionId, string BaseRevisionSha256, AssemblyDiff Diff);
internal sealed record ReviewContextWord(int Index, string Text);
internal sealed record ReviewContextSpeech(Guid SegmentId, long StartFrame, long EndFrame, decimal SourceStartSeconds,
    decimal SourceEndSeconds, Guid? TranscriptRevisionId, string? TranscriptSha256, string Status,
    int? FirstWordIndex, int? LastWordIndex, int OmittedWords, string? WordsHref, IReadOnlyList<ReviewContextWord> Words);
internal sealed record ReviewContextBasis(ReviewContextRevision Revision, ReviewContextSource Source, ReviewContextWindow Window,
    ReviewContextChanges? Changes, ReviewContextSpeech[] Speech, long[] SequenceChanges, ReviewContextBroll[] Broll);

public sealed partial class SequenceService
{
    internal const int ReviewContextWordLimit = 240;

    internal async Task<ReviewContextBasis> ReadContextBasisAsync(Guid projectId, Guid revisionId,
        ReviewContextRequest input, string revisionPath, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var row = await FindRevisionAsync(db, projectId, revisionId, ct);
        var document = ToRevision(row).Document;
        var window = ReviewContextWindow.Resolve(document.DurationFrames, input.StartFrame, input.EndFrame);
        var baseRow = (input.BaseRevisionId ?? row.ParentRevisionId) is Guid baseId
            ? await FindRevisionAsync(db, projectId, baseId, ct) : null;
        var baseRevision = baseRow is null ? null : ToRevision(baseRow);
        var changes = baseRevision is null ? null : new ReviewContextChanges(baseRevision.Revision.Id, Digest(baseRow!.DocumentJson),
            Compare(baseRevision.Document, document));

        var selection = document.Segments.Where(s => window.Overlap(s.StartFrame, s.EndFrame) > 0)
            .OrderBy(s => s.StartFrame).ToArray();
        var transcriptIds = selection.Select(s => s.Transcript?.RevisionId ?? input.TranscriptId)
            .Append(input.TranscriptId).OfType<Guid>().Distinct().ToArray();
        var rows = await TranscriptRows(db, document.Source).Where(r => transcriptIds.Contains(r.Id)).ToDictionaryAsync(r => r.Id, ct);
        if (input.TranscriptId is Guid requested && !rows.ContainsKey(requested))
            throw new KeyNotFoundException("Revisão de transcrição incompatível com a fonte da sequência.");

        var wordsRemaining = ReviewContextWordLimit;
        var snapshots = new Dictionary<Guid, AssemblyTranscript?>();
        var speech = new List<ReviewContextSpeech>(selection.Length);
        foreach (var segment in selection)
        {
            ct.ThrowIfCancellationRequested();
            var start = Math.Max(segment.StartFrame, window.StartFrame);
            var end = Math.Min(segment.EndFrame, window.EndFrame);
            // Both the immutable cut and the output grid bound the speech window. The final
            // fractional frame may be padded, so it cannot extend the source-side text.
            var sourceStart = Math.Min(segment.SourceEndSeconds, segment.SourceStartSeconds +
                document.FrameRate.SecondsFor(start - segment.StartFrame));
            var sourceEnd = Math.Min(segment.SourceEndSeconds, segment.SourceStartSeconds +
                document.FrameRate.SecondsFor(end - segment.StartFrame));
            var id = segment.Transcript?.RevisionId ?? input.TranscriptId;
            var hash = segment.Transcript?.ContentHash ??
                (id is Guid selected && rows.TryGetValue(selected, out var selectedRow) ? selectedRow.ContentHash : null);

            if (id is not Guid transcriptId || !rows.TryGetValue(transcriptId, out var transcriptRow) ||
                transcriptRow.ContentHash != hash)
            {
                speech.Add(new(segment.Id, start, end, sourceStart, sourceEnd, id, hash,
                    id is null ? "unlinked" : "unavailable", null, null, 0, null, []));
                continue;
            }

            if (!snapshots.TryGetValue(transcriptId, out var snapshot))
            {
                try { snapshot = await LoadWordsAsync(transcriptRow, ct); }
                catch (TranscriptValidationException) { snapshot = null; }
                snapshots.Add(transcriptId, snapshot);
            }
            if (snapshot is null)
            {
                speech.Add(new(segment.Id, start, end, sourceStart, sourceEnd, id, hash,
                    "unavailable", null, null, 0, null, []));
                continue;
            }
            var matching = sourceEnd <= sourceStart ? [] :
                snapshot.Words.Where(word => word.StartSeconds < sourceEnd && word.EndSeconds > sourceStart).ToArray();
            var emitted = matching.Take(wordsRemaining).Select(word => new ReviewContextWord(word.Index, word.Text)).ToArray();
            wordsRemaining -= emitted.Length;
            var first = matching.FirstOrDefault()?.Index;
            var last = matching.LastOrDefault()?.Index;
            var path = first is int from
                ? $"{revisionPath}/transcripts/{transcriptId}/words?startIndex={from}&count={Math.Min(last!.Value - from + 1, SequenceAssemblyContract.MaxWordPage)}"
                : $"{revisionPath}/transcripts/{transcriptId}/words";
            speech.Add(new(segment.Id, start, end, sourceStart, sourceEnd, id, hash, "available",
                first, last, matching.Length - emitted.Length, path, emitted));
        }

        // Boundaries from video routes remain available when scene measurement has not run.
        var boundaries = document.Tracks.Where(t => t.Kind == "video").SelectMany(t => t.Items)
            .SelectMany(i => new[] { i.Start, i.End }).Where(frame => frame > window.StartFrame && frame < window.EndFrame - 1)
            .Distinct().Order().ToArray();
        return new(new(revisionId, row.Number, row.Name, Digest(row.DocumentJson), document.DurationFrames),
            new(document.Source.FileName, document.Source.Sha256, document.FrameRate, document.AudioSampleRate),
            window, changes, speech.ToArray(), boundaries,
            (document.Broll?.Items ?? []).Where(item => window.Overlap(item.StartFrame, item.EndFrame) > 0)
                .Select(item => new ReviewContextBroll(item.Id, item.Asset.Id, item.Asset.Media.Sha256,
                    item.StartFrame, item.EndFrame, item.Asset.Credit.Title, item.Asset.Credit.Creator, item.Asset.Credit.License))
                .ToArray());
    }

    private static string Digest(string json) => Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(json)));
}
