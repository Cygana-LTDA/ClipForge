using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// How long a sequence review should take and the memory it needs, by what was asked (docs/index.html#agendador-regras). The history of the machine
/// scheduler has one row for every render of the API, so after some previews of one frame a whole export entered the queue as
/// a job of one second, ahead of who was really short. The time only orders the queue: the order of magnitude is enough.
/// </summary>
internal static class SequenceReviewEstimate
{
    // Desktop, December 2026: exports and QC of 1,070 to 1,079 frames took 73 to 79 s, and one still frame about 1 s.
    private const double StartS = 1;
    private const double ImageS = 1;
    private const double PictureFrameS = 0.07;
    private const double SoundFrameS = 0.01;        // not measured: the sound alone, without drawing a frame

    // Desktop, 26/12/2026, 90 frames in 1080p and in 4K: a grade makes the drawing 4 to 23% longer, and writing the tables of an animated
    // one takes 1 to 23 ms each.
    private const double GradedTimes = 1.2;
    private const double GradeTableS = 0.02;
    /// <summary>What FFmpeg takes to read the table of a conversion, 58 MB of text, in each segment that has one.</summary>
    private const double ConversionS = 0.7;
    // Desktop, 26/12/2026, 90 frames in 1080p and in 4K: what each masked layer adds to a frame, and a range that is cleaned or softened.
    private const double MaskedFrameS = 0.012;
    private const double RangeFrameS = 0.02;
    /// <summary>The network over one frame of the recording, with 30 a second. One of 60 takes twice as long.</summary>
    private const double PersonFrameS = 0.1;

    /// <param name="document">Null, as when it cannot be read, takes a sequence without a grade.</param>
    internal static double Seconds(SequenceReviewSpec spec, SequenceDocument? document = null)
    {
        if (spec.Frames.Count > 0) return StartS + spec.Frames.Count * ImageS;
        var frames = Math.Max(0, spec.EndFrame - spec.StartFrame);
        if (spec.Mode == SequenceMaskReview.PersonMode) return StartS + frames * PersonFrameS;
        if (SoundOnly(spec.Mode)) return StartS + frames * SoundFrameS;
        // The light video of the colour preview has no colour: the browser puts it.
        if (document is null || spec.Mode == SequenceColorPreview.SourceMode || !SequenceGrades.Acts(document)) return StartS + frames * PictureFrameS;
        var starts = document.Segments.ToDictionary(segment => segment.Id);
        long Drawn(AssemblySegment segment) => Math.Max(0, Math.Min(spec.EndFrame, starts[segment.Input.Id].EndFrame) - Math.Max(spec.StartFrame, starts[segment.Input.Id].StartFrame));
        var grades = document.Assembly!.Segments.SelectMany(segment => new[] { segment.VideoFinish?.Settings.Grade, document.Assembly.Grade }
            .OfType<GradeDocument>().Where(SequenceGrades.Acts).Select(grade => (Grade: grade, Frames: Drawn(segment)))).ToArray();
        return StartS + frames * PictureFrameS * GradedTimes + grades.Where(entry => Grading.IsAnimated(entry.Grade)).Sum(entry => entry.Frames) * GradeTableS +
            grades.Count(entry => entry.Frames > 0 && SequenceGrades.Converts(entry.Grade)) * ConversionS +
            // The cut-out is counted as if it still had to be made: whether it is ready is not in the document.
            grades.Sum(entry => entry.Frames * (Masks(entry.Grade) + (GradeMasks.NeedsPerson(entry.Grade) ? PersonFrameS : 0)));

        static double Masks(GradeDocument grade) => GradeSteps.Placed(grade)
            .Sum(layer => MaskedFrameS + (layer.Mask!.Parts.Any(part => part.Type == GradeMasks.Range && part.Strength != 0) ? RangeFrameS : 0));
    }

    /// <summary>Everything the user looks at or listens to while editing: images and a stretch of at most
    /// <see cref="SequenceReviewRequest.MaxPreviewFrames"/>. The export and its check draw the whole sequence.</summary>
    internal static bool IsPreview(SequenceReviewSpec spec) => spec.Mode is not ("export" or "qc") &&
        (spec.Frames.Count > 0 || spec.EndFrame - spec.StartFrame <= SequenceReviewRequest.MaxPreviewFrames);

    /// <summary>Null when the request cannot be read: the job itself says what is wrong with it, not the queue.</summary>
    internal static async Task<(double Seconds, bool Preview, double? RamMiB, string Mode)?> ReadAsync(AppDbContext db, Guid jobId, CancellationToken ct)
    {
        var work = await db.SequenceReviewWorks.AsNoTracking().Where(w => w.JobId == jobId)
            .Select(w => new { w.SpecJson, w.RevisionId, w.Job.ProjectId }).SingleOrDefaultAsync(ct);
        try
        {
            if (work is null) return null;
            var asked = SequenceReviewJson.Read<SequenceReviewSpec>(work.SpecJson);
            var document = await DocumentAsync(db, work.RevisionId, ct);
            return (Seconds(asked, document), IsPreview(asked), await MemoryAsync(db, document, work.ProjectId, asked, ct), asked.Mode);
        }
        catch (Exception error) when (error is JsonException or InvalidDataException) { return null; }
    }

    private static async Task<SequenceDocument?> DocumentAsync(AppDbContext db, Guid revisionId, CancellationToken ct)
    {
        var row = await db.EditingSequenceRevisions.AsNoTracking().SingleOrDefaultAsync(r => r.Id == revisionId, ct);
        try { return row is null ? null : SequenceService.ToRevision(row).Document; }
        catch (Exception error) when (error is JsonException or InvalidDataException) { return null; }
    }

    private static async Task<double?> MemoryAsync(AppDbContext db, SequenceDocument? document, Guid? projectId, SequenceReviewSpec asked, CancellationToken ct)
    {
        if (document is null) return null;
        var size = await db.Projects.AsNoTracking().Where(p => p.Id == projectId).Select(p => new { p.Width, p.Height, p.VideoCodec }).SingleOrDefaultAsync(ct);
        return size is null ? null : SequenceReviewMemory.MiB(document, asked, size.Width, size.Height, size.VideoCodec);
    }

    private static bool SoundOnly(string mode) => mode is "audio" or SequenceReviewRequest.AudioRecoveryMode or
        SequenceReviewRequest.AudioLevelMode or SequenceReviewRequest.PauseMode or SequenceReviewRequest.VoiceComparisonMode;
}
