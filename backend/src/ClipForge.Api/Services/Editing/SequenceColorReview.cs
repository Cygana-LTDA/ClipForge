using ClipForge.Api.Services.Editing.Color;

namespace ClipForge.Api.Services.Editing;

/// <summary>The checks of the colour page that read one segment of the original, and nothing of the composition.</summary>
public sealed partial class SequenceReviewService
{
    /// <summary>The light video that the colour preview plays.</summary>
    private sealed class ColorSourceSteps : DrawnSteps
    {
        protected override Task<(string Name, string Type)> DrawAsync(ReviewRun run) => run.Service.colorFrames.ColorSourceAsync(run.Plan, run.Spec, run.Source, run.Scratch,
            new ProgressSpan(run.ProgressAsync, run.DrawnFrom, ProgressSpan.Drawn).AtAsync, run.Ct);
    }

    /// <summary>The window of a mask that goes after a face.</summary>
    private sealed class FollowFaceSteps : ReviewSteps
    {
        internal override async Task<(string Name, string Type)> MakeAsync(ReviewRun run) => await run.WriteReportAsync(SequenceMaskReview.FollowFile,
            await run.Renderer.FollowFaceAsync(run.Plan, run.Spec, run.Detector!, run.Source, run.Scratch, share => run.ProgressAsync(20 + (int)(75 * share)), run.Ct));
    }

    /// <summary>The person cut out for the masks: the report cites pictures that stay in the folder of the project.</summary>
    private sealed class PersonSteps : ReviewSteps
    {
        internal override async Task<(string Name, string Type)> MakeAsync(ReviewRun run) => await run.WriteReportAsync(SequenceMaskReview.PersonFile,
            await run.Service.colorFrames.CutPersonAsync(run.Plan with { Recording = await run.Renderer.RecordingAsync(run.Plan, run.Source, run.Ct) }, run.Spec, run.Source,
                PersonCut.Folder(run.Service.Paths, run.ProjectId), run.Scratch, share => run.ProgressAsync(20 + (int)(75 * share)), run.Ct));

        internal override Task<bool> IsWholeAsync(SequenceReviewService service, SequenceReviewReceipt receipt, Stream file, CancellationToken ct) =>
            PersonCut.StillThereAsync(file, PersonCut.Folder(service.Paths, receipt.ProjectId), ct);
    }
}
