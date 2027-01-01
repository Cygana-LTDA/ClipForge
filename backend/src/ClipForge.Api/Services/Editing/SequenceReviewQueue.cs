using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing.Color;

namespace ClipForge.Api.Services.Editing;

/// <summary>The reviews and exports of a sequence in the queue.</summary>
internal static class SequenceReviewQueue
{
    private static readonly JobLane Lane = new("sequence-reviews");

    internal static JobDefinition Definition(SequenceReviewService reviews) => new(JobKinds.SequenceReview, Lane, reviews.ProcessAsync)
    {
        Demand = new(JobWeight.Slot, "api-ffmpeg-render", "sequence"),
        TurnAsync = async (db, job, ct) => await SequenceReviewEstimate.ReadAsync(db, job.Id, ct) is { } review ?
            new(review.Seconds, review.Preview, RamMiB: review.RamMiB, MemoryLabel: $"sequence-{review.Mode}",
                CpuPercent: review.Mode == SequenceMaskReview.PersonMode ? SequenceReviewMemory.PersonCpuPercent : null) : new(),
        ProjectsAsync = RecordedJobProjects.Find,
        // A failure keeps the pieces that are ready: asking again goes on from them.
        CleanupAsync = (db, job, status, _, ct) => status == JobStatus.Cancelled ? reviews.DiscardPiecesAsync(db, job, ct) : Task.CompletedTask,
    };
}
