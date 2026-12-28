using System.Text.Json.Serialization;
using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Narration;

/// <summary>
/// The spelling of the approved script proposed for the captions of a narration (docs/index.html#animacao-legendas). It is
/// read from the revision and its transcript each time and stored nowhere: what counts is what the document carries.
/// </summary>
/// <param name="CaptionFixes">Ready for <c>audio.narration.captionFixes</c> of an animation document.</param>
/// <param name="Left">Stretches where something else may have been said: nothing is proposed for them.</param>
/// <param name="DifferentBefore">Words of the caption that differ from the script as heard, and with the fixes.</param>
public sealed record NarrationSpelling(
    Guid NarrationRevisionId, Guid TranscriptRevisionId, string Model, IReadOnlyList<NarrationCaptionFix> CaptionFixes,
    IReadOnlyList<SpellingDifference> Left, int ScriptWords, int DifferentBefore, int DifferentAfter);

/// <summary>One entry of <c>captionFixes</c>, exactly as the document writes it: <c>text</c> or <c>hide</c>.</summary>
public sealed record NarrationCaptionFix(
    int Word, [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Text,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Hide);

public sealed partial class NarrationService
{
    public async Task<NarrationSpelling> GetSpellingAsync(Guid id, Guid revisionId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var revision = await FindRevisionAsync(db, id, revisionId, ct);
        var row = await FindTranscriptAsync(db, revision.Id, ct);
        var words = (await ReadWordsAsync(row, ct)).Select(word =>
            new TranscriptWordSnapshot(word.Index, word.StartSeconds, word.EndSeconds, word.Text, word.Probability)).ToArray();
        var paragraphs = new List<SpokenParagraph>();
        var at = 0d;
        foreach (var segment in revision.Segments.OrderBy(segment => segment.Number))
        {
            // The master is the segments one after the other with their pauses, so the time of each is known exactly.
            var end = at + segment.Frames / (double)segment.SampleRate;
            paragraphs.Add(new(segment.ParagraphId, segment.Text, at, end));
            at = end + segment.PauseAfterMilliseconds / 1000d;
        }
        var spelling = ScriptSpelling.Propose(paragraphs, words);
        return new(revision.Id, row.Id, row.Model, [.. spelling.Fixes.Select(fix => new NarrationCaptionFix(fix.Word, fix.Text, fix.Text is null))],
            spelling.Left, spelling.ScriptWords, spelling.DifferentBefore, spelling.DifferentAfter);
    }

    private static async Task<NarrationTranscript> FindTranscriptAsync(Data.AppDbContext db, Guid revisionId, CancellationToken ct) =>
        await db.Set<NarrationTranscript>().AsNoTracking().SingleOrDefaultAsync(item => item.NarrationRevisionId == revisionId, ct)
            ?? throw NotFound("narration_transcript_not_found", "Esta revisão de narração ainda não tem transcrição.");
}
