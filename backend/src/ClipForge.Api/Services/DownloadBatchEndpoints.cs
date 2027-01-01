using Microsoft.AspNetCore.Mvc;

namespace ClipForge.Api.Services;

public static class DownloadBatchEndpoints
{
    public static void MapDownloadBatchEndpoints(this WebApplication app)
    {
        var routes = app.MapGroup("/api/downloads/batches");
        routes.MapPost("", async (DownloadBatchRequest request, DownloadBatchService batches, CancellationToken ct) =>
        {
            try { return Results.Accepted($"/api/downloads/batches/{request.Id}", await batches.CreateAsync(request, ct)); }
            catch (ArgumentException ex) { return ApiError.Invalid(ex.Message); }
            catch (DownloadBatchConflictException ex) { return ApiError.Conflict("download_batch_conflict", ex.Message); }
        })
            .WithSummary("Baixa de 1 a 20 links autorizados de uma vez. Repetir o mesmo id e os mesmos links devolve o mesmo lote.").WithMetadata(new RequestSizeLimitAttribute(128 * 1024));

        routes.MapGet("", (DownloadBatchService batches, CancellationToken ct) => ReadAsync(async () => Results.Ok(await batches.ListAsync(ct))))
            .WithSummary("Lista os 30 lotes de downloads mais novos, só com data e número de itens.");

        routes.MapGet("/{id:guid}", (Guid id, DownloadBatchService batches, CancellationToken ct) => ReadAsync(async () =>
            await batches.GetAsync(id, ct) is { } batch ? Results.Ok(batch) : ApiError.NotFound("download_batch_not_found", "Lote de downloads não encontrado.")))
            .WithSummary("Lê um lote de downloads com a situação de cada link.");

        routes.MapPost("/{id:guid}/items/{index:int}/retry", async (Guid id, int index, DownloadBatchService batches, CancellationToken ct) =>
        {
            try
            {
                return await batches.RetryAsync(id, index, ct)
                    ? Results.Accepted($"/api/downloads/batches/{id}")
                    : ApiError.NotFound("download_item_not_found", "Este lote de downloads não existe ou não tem este item.");
            }
            catch (DownloadBatchConflictException ex) { return ApiError.Conflict("download_batch_conflict", ex.Message); }
        })
            .WithSummary("Tenta de novo um link do lote que falhou ou foi cancelado. O primeiro item é o zero.");
    }

    /// <summary>A reader waits for who writes, and another ClipForge may have stopped in the middle.</summary>
    private static async Task<IResult> ReadAsync(Func<Task<IResult>> read)
    {
        try { return await read(); }
        catch (DownloadBatchConflictException ex) { return ApiError.Conflict("download_batch_conflict", ex.Message); }
    }
}
