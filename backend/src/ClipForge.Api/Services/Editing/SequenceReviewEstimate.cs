using System.Text.Json;
using ClipForge.Api.Data;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// How long a sequence review should take, by what was asked (docs/index.html#agendador-regras). The history of the machine
/// scheduler has one row for every render of the API, so after some previews of one frame a whole export entered the queue as
/// a job of one second, ahead of who was really short. It only orders the queue: the order of magnitude is enough.
/// </summary>
internal static class SequenceReviewEstimate
{
    // Desktop, December 2026: exports and QC of 1,070 to 1,079 frames took 73 to 79 s, and one still frame about 1 s.
    private const double StartS = 1;
    private const double ImageS = 1;
    private const double PictureFrameS = 0.07;
    private const double SoundFrameS = 0.01;        // not measured: the sound alone, without drawing a frame

    internal static double Seconds(SequenceReviewSpec spec) => StartS + (spec.Frames.Count > 0
        ? spec.Frames.Count * ImageS
        : Math.Max(0, spec.EndFrame - spec.StartFrame) * (SoundOnly(spec.Mode) ? SoundFrameS : PictureFrameS));

    /// <summary>Everything the user looks at or listens to while editing: images and a stretch of at most
    /// <see cref="SequenceReviewRequest.MaxPreviewFrames"/>. The export and its check draw the whole sequence.</summary>
    internal static bool IsPreview(SequenceReviewSpec spec) => spec.Mode is not ("export" or "qc") &&
        (spec.Frames.Count > 0 || spec.EndFrame - spec.StartFrame <= SequenceReviewRequest.MaxPreviewFrames);

    /// <summary>Null when the request cannot be read: the job itself says what is wrong with it, not the queue.</summary>
    internal static async Task<(double Seconds, bool Preview)?> ReadAsync(AppDbContext db, Guid jobId, CancellationToken ct)
    {
        var spec = await db.SequenceReviewWorks.AsNoTracking().Where(w => w.JobId == jobId).Select(w => w.SpecJson).SingleOrDefaultAsync(ct);
        try
        {
            if (spec is null) return null;
            var asked = SequenceReviewJson.Read<SequenceReviewSpec>(spec);
            return (Seconds(asked), IsPreview(asked));
        }
        catch (Exception error) when (error is JsonException or InvalidDataException) { return null; }
    }

    private static bool SoundOnly(string mode) => mode is "audio" or SequenceReviewRequest.AudioRecoveryMode or
        SequenceReviewRequest.AudioLevelMode or SequenceReviewRequest.PauseMode or SequenceReviewRequest.VoiceComparisonMode;
}
