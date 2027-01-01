using ClipForge.Api.Data;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

/// <summary>The local selection of candidates (<see cref="JobKinds.Analyze"/>), removed. Databases of that time may still have it queued or running.</summary>
internal static class RetiredAnalysisJob
{
    internal static readonly JobDefinition Definition = new(JobKinds.Analyze, null, null)
    {
        Retired = "A seleção editorial local foi removida; este job histórico não será retomado.",
        CleanupAsync = CloseRunAsync,
        ProjectsAsync = RecordedJobProjects.Find,
    };

    private static async Task CloseRunAsync(AppDbContext db, Job job, string status, string error, CancellationToken ct)
    {
        if (job.AnalysisRunId is not { } runId) return;
        var run = await db.AnalysisRuns.FindAsync([runId], ct);
        if (run is null) return;
        run.Status = AnalysisStatuses.Cancelled;
        run.ErrorMessage = error;
        run.CompletedAt = DateTimeOffset.UtcNow;
        run.UpdatedAt = DateTimeOffset.UtcNow;
    }
}
