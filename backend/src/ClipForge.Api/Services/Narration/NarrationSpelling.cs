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
/// <param name="Left">Stretches where something else may have been said: nothing is proposed for them, and a person listens.</param>
/// <param name="Checked">Whether a pass without a hint heard the voice. Without one no word is changed, only its case, accents and punctuation, and nothing says the speech is right.</param>
/// <param name="DifferentBefore">Words of the caption that differ from the script as heard, and with the fixes.</param>
public sealed record NarrationSpelling(
    Guid NarrationRevisionId, Guid TranscriptRevisionId, string Model, IReadOnlyList<NarrationCaptionFix> CaptionFixes,
    IReadOnlyList<SpellingDifference> Left, int ScriptWords, int DifferentBefore, int DifferentAfter, bool Checked);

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
        var transcript = await ReadWordsAsync(row, ct);
        var check = await SpeechCheckAsync(row, transcript, ct);
        var words = Snapshots(transcript);
        // A transcript that checks itself is the same list, not an equal one.
        var spoken = check.Words is null ? null : ReferenceEquals(check.Words, transcript) ? words : Snapshots(check.Words);
        var paragraphs = SpokenParagraphs(revision.Segments);
        var spelling = ScriptSpelling.Propose(paragraphs, words, spoken);
        return new(revision.Id, row.Id, row.Model, [.. spelling.Fixes.Select(fix => new NarrationCaptionFix(fix.Word, fix.Text, fix.Text is null))],
            spelling.Left, spelling.ScriptWords, spelling.DifferentBefore, spelling.DifferentAfter, spoken is not null);

        static TranscriptWordSnapshot[] Snapshots(IReadOnlyList<NarrationTranscriptWord> words) =>
            [.. words.Select(word => new TranscriptWordSnapshot(word.Index, word.StartSeconds, word.EndSeconds, word.Text, word.Probability))];
    }

    /// <summary>The master is the segments one after the other with their pauses, so the time of each is known exactly.</summary>
    private static List<SpokenParagraph> SpokenParagraphs(IEnumerable<NarrationSegment> segments)
    {
        var paragraphs = new List<SpokenParagraph>();
        var at = 0d;
        foreach (var segment in segments.OrderBy(segment => segment.Number))
        {
            var end = at + segment.Frames / (double)segment.SampleRate;
            paragraphs.Add(new(segment.ParagraphId, segment.Text, at, end));
            at = end + segment.PauseAfterMilliseconds / 1000d;
        }
        return paragraphs;
    }

    private static async Task<NarrationTranscript> FindTranscriptAsync(Data.AppDbContext db, Guid revisionId, CancellationToken ct) =>
        await db.Set<NarrationTranscript>().AsNoTracking().SingleOrDefaultAsync(item => item.NarrationRevisionId == revisionId, ct)
            ?? throw NotFound("narration_transcript_not_found", "Esta revisão de narração ainda não tem transcrição.");
}
