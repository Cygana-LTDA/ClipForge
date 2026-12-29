using System.Data.Common;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Jobs;

/// <summary>Writes how far a job has gone while its program works, for the bar on the screen.</summary>
internal sealed class JobBar(AppDbContext db, Job job, ILogger logger, CancellationToken ct)
{
    private bool warned;

    internal async Task AtAsync(int progress)
    {
        // It never goes back: steps with a bar of their own may start before the point where another one ended.
        job.Progress = Math.Max(job.Progress, progress);
        try { await db.SaveChangesAsync(ct); }
        // An hour of drawing is not lost because the bar could not be written: the row stays changed, and the next step writes it. A row that is no longer
        // there is another matter. The end of the job is written by the queue, and that one has to work.
        catch (Exception error) when (error is DbUpdateException and not DbUpdateConcurrencyException or DbException)
        {
            ct.ThrowIfCancellationRequested();
            // One warning for each job: the bar moves many times.
            if (!warned) logger.LogWarning(error, "O progresso do trabalho {JobId} não foi gravado. O trabalho continua.", job.Id);
            warned = true;
        }
    }
}
