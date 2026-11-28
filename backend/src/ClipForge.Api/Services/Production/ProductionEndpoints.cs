using System.Text.Json;
using Microsoft.AspNetCore.Http.Features;

namespace ClipForge.Api.Services.Production;

internal static class ProductionEndpoints
{
    private const string BaseRoute = "/api/production-projects";
    private const int MaximumBodyBytes = 32 * 1024;

    public static void MapProductionEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup(BaseRoute);
        group.MapGet("", async (ProductionProjectService projects, CancellationToken ct) => Results.Ok(await projects.ListAsync(ct)));
        group.MapGet("/{id:guid}", (Guid id, ProductionProjectService projects, CancellationToken ct) =>
            ReadAsync(() => projects.GetAsync(id, ct)));
        group.MapGet("/{id:guid}/state", (Guid id, ProductionProjectService projects, CancellationToken ct) =>
            ReadAsync(() => projects.GetStateAsync(id, ct)));

        group.MapPost("", (HttpRequest request, ProductionProjectService projects, CancellationToken ct) =>
            WriteAsync<CreateProductionRequest>(request, (input, key) => projects.CreateAsync(input, key, ct), ct,
                detail => $"{BaseRoute}/{detail.Id}"))
            .Accepts<CreateProductionRequest>("application/json");
        group.MapPost("/{id:guid}/revisions",
            (Guid id, HttpRequest request, ProductionProjectService projects, CancellationToken ct) =>
                WriteAsync<CreateProductionRevisionRequest>(request,
                    (input, key) => projects.CreateRevisionAsync(id, input, key, ct), ct,
                    detail => $"{BaseRoute}/{detail.Id}"))
            .Accepts<CreateProductionRevisionRequest>("application/json");
        group.MapPost("/{id:guid}/revisions/{revisionId:guid}/review",
            (Guid id, Guid revisionId, HttpRequest request, ProductionProjectService projects, CancellationToken ct) =>
                WriteAsync<ReviewProductionRevisionRequest>(request,
                    (input, key) => projects.ReviewAsync(id, revisionId, input, key, ct), ct))
            .Accepts<ReviewProductionRevisionRequest>("application/json");
        group.MapPost("/{id:guid}/cancel",
            (Guid id, HttpRequest request, ProductionProjectService projects, CancellationToken ct) =>
                WriteAsync<CancelProductionRequest>(request, (input, key) => projects.CancelAsync(id, input, key, ct), ct))
            .Accepts<CancelProductionRequest>("application/json");
    }

    private static async Task<IResult> ReadAsync<T>(Func<Task<T>> read)
    {
        try { return Results.Ok(await read()); }
        catch (ProductionRequestException ex) { return Error(ex.StatusCode, ex.Code, ex.Message); }
    }

    private static async Task<IResult> WriteAsync<T>(HttpRequest request, Func<T, string, Task<ProductionMutation>> mutate,
        CancellationToken ct, Func<ProductionDetail, string>? createdLocation = null) where T : class
    {
        if (!request.Headers.TryGetValue("Idempotency-Key", out var keys) || keys.Count != 1)
            return Error(StatusCodes.Status400BadRequest, "invalid_idempotency_key", "Informe um único Idempotency-Key.");
        if (!request.HasJsonContentType())
            return Error(StatusCodes.Status415UnsupportedMediaType, "invalid_content_type", "Envie um objeto application/json.");
        if (request.ContentLength > MaximumBodyBytes)
            return BodyTooLarge();
        if (request.HttpContext.Features.Get<IHttpMaxRequestBodySizeFeature>() is { IsReadOnly: false } limit)
            limit.MaxRequestBodySize = MaximumBodyBytes;

        try
        {
            var input = await request.ReadFromJsonAsync<T>(ProductionJson.Options, ct);
            if (input is null)
                return InvalidJson();
            var result = await mutate(input, keys[0] ?? "");
            return createdLocation is not null && !result.Replayed
                ? Results.Created(createdLocation(result.Detail), result.Detail)
                : Results.Ok(result.Detail);
        }
        catch (ProductionRequestException ex) { return Error(ex.StatusCode, ex.Code, ex.Message); }
        catch (JsonException) { return InvalidJson(); }
        catch (BadHttpRequestException ex) when (ex.StatusCode == StatusCodes.Status413PayloadTooLarge)
        {
            return BodyTooLarge();
        }
    }

    private static IResult Error(int status, string code, string error) => Results.Json(new { code, error }, statusCode: status);
    private static IResult InvalidJson() =>
        Error(StatusCodes.Status400BadRequest, "invalid_json", "Envie um objeto JSON válido para esta operação.");
    private static IResult BodyTooLarge() =>
        Error(StatusCodes.Status413PayloadTooLarge, "request_too_large", "O conteúdo da operação excede 32 KiB.");
}
