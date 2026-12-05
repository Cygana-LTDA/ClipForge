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
            catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
            catch (DownloadBatchConflictException ex) { return Results.Conflict(new { error = ex.Message }); }
        }).WithMetadata(new RequestSizeLimitAttribute(128 * 1024));

        routes.MapGet("", async (DownloadBatchService batches, CancellationToken ct) =>
            Results.Ok(await batches.ListAsync(ct)));

        routes.MapGet("/{id:guid}", async (Guid id, DownloadBatchService batches, CancellationToken ct) =>
            await batches.GetAsync(id, ct) is { } batch ? Results.Ok(batch) : Results.NotFound());

        routes.MapPost("/{id:guid}/items/{index:int}/retry", async (Guid id, int index, DownloadBatchService batches, CancellationToken ct) =>
        {
            try
            {
                return await batches.RetryAsync(id, index, ct)
                    ? Results.Accepted($"/api/downloads/batches/{id}")
                    : Results.NotFound();
            }
            catch (DownloadBatchConflictException ex) { return Results.Conflict(new { error = ex.Message }); }
        });
    }
}
