using ClipForge.Api.Models;

namespace ClipForge.Api.Services.Jobs;

public static class JobEndpoints
{
    /// <summary>The list, the state and the cancellation of the jobs of the queue, whatever their kind (<c>/api/jobs</c>).</summary>
    public static IEndpointRouteBuilder MapJobEndpoints(this IEndpointRouteBuilder endpoints)
    {
        endpoints.MapGet("/api/jobs", async (string[]? status, string[]? kind, string? projectId, int? limit, JobList jobs, CancellationToken ct) =>
            Refused("status", status, JobList.Statuses) ?? Refused("kind", kind, jobs.Kinds)
                ?? (projectId is not null && string.IsNullOrWhiteSpace(projectId) ? InvalidFilter("O filtro projectId veio vazio. Envie o identificador de um projeto.")
                    : limit is < 1 or > JobList.MostEnded ? InvalidFilter($"O filtro limit vai de 1 a {JobList.MostEnded}.")
                    : Results.Ok(await jobs.ReadAsync(status ?? [], kind ?? [], projectId, limit ?? JobList.UsualEnded, ct))))
            .WithSummary("Diz o que está rodando e esperando agora, de qualquer tipo, com o andamento, o projeto e o motivo da espera. Só traz o que já terminou se status pedir.");
        endpoints.MapGet("/api/jobs/{id:guid}", async (Guid id, JobList jobs, CancellationToken ct) =>
            await jobs.FindAsync(id, ct) is { } job ? Results.Ok(job) : JobNotFound())
            .WithSummary("Lê o estado, o progresso, o projeto e a falha de um trabalho da fila e, se ele espera, por quê.");
        // 202, not 200: a running job only received the signal; its final state comes from the GET above.
        endpoints.MapPost("/api/jobs/{id:guid}/cancel", async (Guid id, JobQueue queue, DownloadProgressStore progress, CancellationToken ct) =>
        {
            var job = await queue.CancelAsync(id, ct);
            return job is null ? JobNotFound() : Results.Accepted($"/api/jobs/{id}", JobDto.From(job, progress.Get(id)));
        })
            .WithSummary("Pede o cancelamento de qualquer trabalho da fila. O estado final vem da leitura do trabalho.");
        return endpoints;
    }

    /// <summary>A name that does not exist is refused: an empty list would say that there is nothing.</summary>
    private static IResult? Refused(string filter, string[]? asked, IEnumerable<string> accepted) =>
        asked?.Except(accepted).FirstOrDefault() is { } unknown ? InvalidFilter($"O filtro {filter} não aceita «{unknown}». Use: {string.Join(", ", accepted)}.", accepted) : null;

    private static IResult InvalidFilter(string error, IEnumerable<string>? accepted = null) => ApiError.Invalid(error, "invalid_job_filter", accepted is null ? null : new { accepted });

    private static IResult JobNotFound() => ApiError.NotFound("job_not_found", "Trabalho não encontrado.");
}
