using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>What an export should take, before anybody asks for it.</summary>
/// <param name="Seconds">Only the order of magnitude: the wait in the queue is not in it.</param>
/// <param name="GrainBytes">What the grain adds to the file, as is usual; 0 without grain.</param>
/// <param name="GrainMostBytes">The same in the scenes where it weighs the most.</param>
public sealed record SequenceExportEstimate(long Frames, double Seconds, long GrainBytes, long GrainMostBytes);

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

    // The same clips, on top of what they took with only colours: the halation works at the size of the original, and the grain at the size of the screen.
    private const double HaloMegapixelS = .007, GrainFrameS = .011, PlateS = .2;

    /// <param name="document">Null, as when it cannot be read, takes a sequence without a grade.</param>
    /// <param name="megapixels">Of the original.</param>
    /// <param name="fps">Of the original. Zero is not known, and counts as 30.</param>
    internal static double Seconds(SequenceReviewSpec spec, SequenceDocument? document = null, double megapixels = 2.07, double fps = 30)
    {
        // The network looks at every frame of the recording, and the sequence counts 30 a second.
        var person = PersonFrameS * (fps > 0 && double.IsFinite(fps) ? fps / 30 : 1);
        if (spec.Frames.Count > 0) return StartS + spec.Frames.Count * ImageS;
        var frames = Math.Max(0, spec.EndFrame - spec.StartFrame);
        if (spec.Mode == SequenceMaskReview.PersonMode) return StartS + frames * person;
        if (SoundOnly(spec.Mode)) return StartS + frames * SoundFrameS;
        // The light video of the colour preview has no colour: the browser puts it.
        if (document is null || spec.Mode == SequenceColorPreview.SourceMode || !SequenceGrades.Acts(document)) return StartS + frames * PictureFrameS;
        var starts = document.Segments.ToDictionary(segment => segment.Id);
        long Drawn(AssemblySegment segment) => Math.Max(0, Math.Min(spec.EndFrame, starts[segment.Input.Id].EndFrame) - Math.Max(spec.StartFrame, starts[segment.Input.Id].StartFrame));
        var grades = document.Assembly!.Segments.SelectMany(segment => new[] { segment.VideoFinish?.Settings.Grade, document.Assembly.Grade }
            .OfType<GradeDocument>().Where(SequenceGrades.Acts).Select(grade => (Grade: grade, Frames: Drawn(segment)))).ToArray();
        var grained = document.Assembly.Segments.Select(segment => (Grain: SequenceEffects.Grain(document, segment), Frames: Drawn(segment))).Where(entry => entry.Grain is not null && entry.Frames > 0).ToArray();
        var film = grades.Where(entry => GradeEffects.Halates(entry.Grade)).Sum(entry => entry.Frames) * megapixels * HaloMegapixelS + grained.Sum(entry => entry.Frames) * GrainFrameS +
            grained.DistinctBy(entry => SequenceEffects.Identity(entry.Grain!)).Count() * PlateS;
        return StartS + film + frames * PictureFrameS * (grades.Length > 0 ? GradedTimes : 1) + grades.Where(entry => Grading.IsAnimated(entry.Grade)).Sum(entry => entry.Frames) * GradeTableS +
            grades.Count(entry => entry.Frames > 0 && SequenceGrades.Converts(entry.Grade)) * ConversionS +
            // The cut-out is counted as if it still had to be made: whether it is ready is not in the document.
            grades.Sum(entry => entry.Frames * (Masks(entry.Grade) + (GradeMasks.NeedsPerson(entry.Grade) ? person : 0)));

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
            var size = await db.Projects.AsNoTracking().Where(p => p.Id == work.ProjectId).Select(p => new { p.Width, p.Height, p.VideoCodec, p.Fps }).SingleOrDefaultAsync(ct);
            return (size is { Width: > 0, Height: > 0 } ? Seconds(asked, document, size.Width * (double)size.Height / 1e6, size.Fps) : Seconds(asked, document, fps: size?.Fps ?? 0), IsPreview(asked),
                document is null || size is null ? null : SequenceReviewMemory.MiB(document, asked, size.Width, size.Height, size.VideoCodec), asked.Mode);
        }
        catch (Exception error) when (error is JsonException or InvalidDataException) { return null; }
    }

    private static async Task<SequenceDocument?> DocumentAsync(AppDbContext db, Guid revisionId, CancellationToken ct)
    {
        var row = await db.EditingSequenceRevisions.AsNoTracking().SingleOrDefaultAsync(r => r.Id == revisionId, ct);
        try { return row is null ? null : SequenceService.ToRevision(row).Document; }
        catch (Exception error) when (error is JsonException or InvalidDataException) { return null; }
    }

    private static bool SoundOnly(string mode) => mode is "audio" or SequenceReviewRequest.AudioRecoveryMode or
        SequenceReviewRequest.AudioLevelMode or SequenceReviewRequest.PauseMode or SequenceReviewRequest.VoiceComparisonMode;
}

public sealed partial class SequenceReviewService
{
    internal async Task<SequenceExportEstimate> ExportEstimateAsync(SequenceDocument document, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var size = await db.Projects.AsNoTracking().Where(row => row.Id == document.Source.ProjectId).Select(row => new { row.Width, row.Height, row.Fps }).SingleAsync(ct);
        var (usual, most) = SequenceEffects.Grown(document);
        return new(document.DurationFrames, Math.Round(SequenceReviewEstimate.Seconds(new("export", 0, document.DurationFrames, [], null, null, null), document, size.Width * (double)size.Height / 1e6, size.Fps)), usual, most);
    }
}
