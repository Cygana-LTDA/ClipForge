namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewService
{
    /// <summary>The checks whose result is the composition itself: a frame, a board, a comparison, a stretch, its sound or its quality control.</summary>
    private class DrawnSteps : ReviewSteps
    {
        internal override async Task<(string Name, string Type)> MakeAsync(ReviewRun run)
        {
            var (name, type) = await DrawAsync(run);
            File.Move(Path.Combine(run.Scratch, name), Path.Combine(run.Publish, name));
            return (name, type);
        }

        protected virtual Task<(string Name, string Type)> DrawAsync(ReviewRun run) =>
            run.Renderer.RenderAsync(run.Plan, run.ReferencePlan, run.Spec, run.Source, run.Scratch, run.ProgressAsync, run.Ct, run.DrawnFrom);
    }

    /// <summary>The finished video, which goes out in pieces when it is long.</summary>
    private sealed class ExportSteps : DrawnSteps
    {
        // FFmpeg gives up when a write fails, with less than one block free. This is far above that and far below what an export needs.
        private const long DiskFullBytes = 50_000_000;

        protected override async Task<(string Name, string Type)> DrawAsync(ReviewRun run)
        {
            if (!run.Found.Pieces) return await base.DrawAsync(run);
            var folder = run.Service.PiecesFolder(run.ProjectId, run.Signature);
            SequencePieces.RemoveOld(Path.GetDirectoryName(folder)!, folder, DateTimeOffset.UtcNow, run.Service.RemoveScratch);
            try
            {
                return await run.Renderer.ExportPiecesAsync(run.Plan, run.Spec, run.Source, run.Scratch, new(folder), run.ProgressAsync, run.Ct, run.DrawnFrom);
            }
            catch (Exception error) when (error is SequenceDiskException or InvalidDataException ||
                error is ProcessFailedException or IOException && run.Renderer.FreeBytes(run.Scratch) < DiskFullBytes)
            {
                // A full disk gets its space back, and a video that failed its check is not joined again from the same pieces.
                run.Service.RemoveScratch(folder);
                if (error is SequenceDiskException or InvalidDataException) throw;
                throw new SequenceDiskException("O disco encheu durante a exportação. Libere espaço e peça de novo.");
            }
        }
    }
}
