using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Scheduling;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Jobs;

public static class JobEndpoints
{
    /// <summary>State and cancellation of any job of the queue, whatever its kind (<c>/api/jobs</c>).</summary>
    public static IEndpointRouteBuilder MapJobEndpoints(this IEndpointRouteBuilder endpoints)
    {
        endpoints.MapGet("/api/jobs/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, DownloadProgressStore progress,
            [FromServices] MachineScheduler? machine, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var job = await db.Jobs.AsNoTracking().FirstOrDefaultAsync(row => row.Id == id, ct);
            return job is null ? JobNotFound() : Results.Ok(JobDto.From(job, progress.Get(job.Id)) with
            {
                WaitReason = await JobWaitReasons.ForAsync(db, job, machine, ct),
            });
        })
            .WithSummary("Lê o estado, o progresso e a falha de qualquer trabalho da fila e, se ele espera, por quê.");
        // 202, not 200: a running job only received the signal; its final state comes from the GET above.
        endpoints.MapPost("/api/jobs/{id:guid}/cancel", async (Guid id, JobQueue queue, DownloadProgressStore progress, CancellationToken ct) =>
        {
            var job = await queue.CancelAsync(id, ct);
            return job is null ? JobNotFound() : Results.Accepted($"/api/jobs/{id}", JobDto.From(job, progress.Get(id)));
        })
            .WithSummary("Pede o cancelamento de qualquer trabalho da fila. O estado final vem da leitura do trabalho.");
        return endpoints;
    }

    private static IResult JobNotFound() => ApiError.NotFound("job_not_found", "Trabalho não encontrado.");
}
