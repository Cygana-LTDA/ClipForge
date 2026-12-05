
using System.Text.Json;
using ClipForge.Api.Services.Opportunities;

namespace ClipForge.Api.Services.Radar;

public static class RadarEndpoints
{
    public static void MapRadar(this WebApplication app)
    {
        var routes = app.MapGroup("/api/radar");
        routes.MapGet("", async (RadarStore store, CancellationToken ct) => Results.Ok(await store.GetAsync(ct)));
        routes.MapGet("/ideas/export", async (RadarStore store, CancellationToken ct) => Results.File(
            JsonSerializer.SerializeToUtf8Bytes(new
            {
                Contract = "clipforge.radar-idea-bank",
                Version = 1,
                (await store.GetAsync(ct)).Ideas,
            }, RadarContract.Json), "application/json", "radar-banco-de-ideias.json"));
        routes.MapPost("/imports/preview", (HttpRequest request, RadarStore store, CancellationToken ct) =>
            Handle(async () => Results.Ok(await store.ImportAsync(await ReadAsync(request, RadarContract.MaxImportBytes, ct), true, ct))));
        routes.MapPost("/imports/apply", (HttpRequest request, RadarStore store, CancellationToken ct) =>
            Handle(async () => Results.Ok(await store.ImportAsync(await ReadAsync(request, RadarContract.MaxImportBytes, ct), false, ct))));
        routes.MapPut("/ideas/{mode}/{key}/status",
            (string mode, string key, HttpRequest request, RadarStore store, CancellationToken ct) => Handle(async () =>
            {
                var input = JsonSerializer.Deserialize<RadarStatusUpdate>(await ReadAsync(request, 1024, ct), RadarContract.Json)
                    ?? throw new InvalidDataException("Informe o status da ideia.");
                return Results.Ok(new { status = await store.SetStatusAsync(mode, key, input, ct) });
            }));

        var references = routes.MapGroup("/runs/{id:guid}/references");
        references.MapGet("", async (Guid id, RadarReferenceService downloads, CancellationToken ct) =>
            await downloads.GetAsync(id, ct) is { } result ? Results.Ok(result) : Results.NotFound());
        references.MapPost("", (Guid id, HttpRequest request, RadarReferenceService downloads, CancellationToken ct) =>
            Handle(async () =>
            {
                var input = JsonSerializer.Deserialize<RadarReferenceRequest>(await ReadAsync(request, 128 * 1024, ct), RadarContract.Json)
                    ?? throw new InvalidDataException("Informe as referências autorizadas.");
                return Results.Accepted($"/api/radar/runs/{id}/references", await downloads.CreateAsync(id, input, ct));
            }));
        references.MapPost("/{batchId:guid}/items/{index:int}/retry",
            (Guid id, Guid batchId, int index, RadarReferenceService downloads, CancellationToken ct) =>
                Handle(async () => await downloads.RetryAsync(id, batchId, index, ct) is { } result
                    ? Results.Ok(result) : Results.NotFound()));
        references.MapGet("/{batchId:guid}/briefing", (Guid id, Guid batchId, RadarReferenceService downloads) =>
            Download(downloads.BriefingPath(id, batchId), "text/markdown; charset=utf-8", "briefing.md"));
        references.MapGet("/{batchId:guid}/manifest", (Guid id, Guid batchId, RadarReferenceService downloads) =>
            Download(downloads.ManifestPath(id, batchId), "application/json", "manifesto.json"));
        references.MapGet("/{batchId:guid}/items/{index:int}/media",
            async (Guid id, Guid batchId, int index, RadarReferenceService downloads, CancellationToken ct) =>
                await downloads.MediaAsync(id, batchId, index, ct) is { } file
                    ? Results.File(file.Path, file.Mime, file.Name, enableRangeProcessing: true) : Results.NotFound());

        routes.MapGet("/runs/{id:guid}/package", (Guid id, RadarStore store) =>
            Download(store.PackagePath(id), "application/json", $"radar-{id:N}.json"));
        routes.MapGet("/runs/{id:guid}/report", (Guid id, RadarStore store) =>
            Download(store.ReportPath(id), "text/markdown; charset=utf-8", $"radar-{id:N}.md"));
        routes.MapGet("/runs/{id:guid}/scripts/{key}", async (Guid id, string key, RadarStore store, CancellationToken ct) =>
            Download(await store.ScriptPathAsync(id, key, ct), "text/markdown; charset=utf-8", $"roteiro-{key}.md"));
        routes.MapGet("/runs/{id:guid}/captures/{name}", async (Guid id, string name, RadarStore store, CancellationToken ct) =>
            Download(await store.CapturePathAsync(id, name, ct), "application/octet-stream", name));
    }

    private static IResult Download(string? file, string type, string name) =>
        file is not null && File.Exists(file) ? Results.File(file, type, name) : Results.NotFound();

    private static async Task<byte[]> ReadAsync(HttpRequest request, int limit, CancellationToken ct)
    {
        if (!request.HasJsonContentType())
            throw new BadHttpRequestException("Envie um objeto application/json.", StatusCodes.Status415UnsupportedMediaType);
        static Exception TooLarge() => new BadHttpRequestException("O arquivo excede o limite desta operação.", StatusCodes.Status413PayloadTooLarge);
        if (request.ContentLength > limit) throw TooLarge();
        return await OpportunityBody.ReadBoundedAsync(request.Body, limit, TooLarge, ct);
    }

    private static async Task<IResult> Handle(Func<Task<IResult>> action)
    {
        try { return await action(); }
        catch (JsonException) { return Results.BadRequest(new { error = "JSON inválido ou incompatível com o contrato do Radar." }); }
        catch (InvalidDataException ex) { return Results.BadRequest(new { error = ex.Message }); }
        catch (BadHttpRequestException ex) { return Results.Json(new { error = ex.Message }, statusCode: ex.StatusCode); }
        catch (KeyNotFoundException ex) { return Results.NotFound(new { error = ex.Message }); }
        catch (RadarConflictException ex) { return Results.Conflict(new { error = ex.Message }); }
    }
}
