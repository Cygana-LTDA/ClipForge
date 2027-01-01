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
        group.MapGet("", async (ProductionProjectService projects, CancellationToken ct) => Results.Ok(await projects.ListAsync(ct)))
            .WithSummary("Lista as produções narrativas (vídeos com pauta, pesquisa e roteiro) com o estado de cada uma.");
        group.MapGet("/{id:guid}", (Guid id, ProductionProjectService projects, CancellationToken ct) =>
            ReadAsync(() => projects.GetAsync(id, ct)))
            .WithSummary("Lê uma produção narrativa inteira: briefings, decisões e registro do que foi feito.");
        group.MapGet("/{id:guid}/state", (Guid id, ProductionProjectService projects, CancellationToken ct) =>
            ReadAsync(() => projects.GetStateAsync(id, ct)))
            .WithSummary("Lê só o estado atual da produção e o que já pode ser feito, sem o histórico.");

        group.MapPost("", (HttpRequest request, ProductionProjectService projects, CancellationToken ct) =>
            WriteAsync<CreateProductionRequest>(request, (input, key) => projects.CreateAsync(input, key, ct), ct,
                detail => $"{BaseRoute}/{detail.Id}"))
            .WithSummary("Cria uma produção narrativa a partir de um briefing. Uma pauta aprovada entra por handoff.")
            .Accepts<CreateProductionRequest>("application/json");
        group.MapPost("/{id:guid}/revisions",
            (Guid id, HttpRequest request, ProductionProjectService projects, CancellationToken ct) =>
                WriteAsync<CreateProductionRevisionRequest>(request,
                    (input, key) => projects.CreateRevisionAsync(id, input, key, ct), ct,
                    detail => $"{BaseRoute}/{detail.Id}"))
            .WithSummary("Grava um briefing novo na produção, que volta a esperar a decisão de uma pessoa.")
            .Accepts<CreateProductionRevisionRequest>("application/json");
        group.MapPost("/{id:guid}/revisions/{revisionId:guid}/review",
            (Guid id, Guid revisionId, HttpRequest request, ProductionProjectService projects, CancellationToken ct) =>
                WriteAsync<ReviewProductionRevisionRequest>(request,
                    (input, key) => projects.ReviewAsync(id, revisionId, input, key, ct), ct))
            .WithSummary("Grava a decisão de uma pessoa sobre o briefing. Agente não deve chamar: peça a decisão à pessoa.")
            .Accepts<ReviewProductionRevisionRequest>("application/json");
        group.MapPost("/{id:guid}/cancel",
            (Guid id, HttpRequest request, ProductionProjectService projects, CancellationToken ct) =>
                WriteAsync<CancelProductionRequest>(request, (input, key) => projects.CancelAsync(id, input, key, ct), ct))
            .WithSummary("Encerra a produção narrativa, sem volta. Para parar só um trabalho, use /api/jobs/{id}/cancel.")
            .Accepts<CancelProductionRequest>("application/json");
    }

    private static async Task<IResult> ReadAsync<T>(Func<Task<T>> read)
    {
        try { return Results.Ok(await read()); }
        catch (ProductionRequestException ex) { return ApiError.Result(ex.StatusCode, ex.Code, ex.Message); }
    }

    private static async Task<IResult> WriteAsync<T>(HttpRequest request, Func<T, string, Task<ProductionMutation>> mutate,
        CancellationToken ct, Func<ProductionDetail, string>? createdLocation = null) where T : class
    {
        if (!request.Headers.TryGetValue("Idempotency-Key", out var keys) || keys.Count != 1)
            return ApiError.Result(StatusCodes.Status400BadRequest, "invalid_idempotency_key", "Informe um único Idempotency-Key.");
        if (!request.HasJsonContentType())
            return ApiError.Result(StatusCodes.Status415UnsupportedMediaType, "invalid_content_type", "Envie um objeto application/json.");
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
        catch (ProductionRequestException ex) { return ApiError.Result(ex.StatusCode, ex.Code, ex.Message); }
        catch (JsonException) { return InvalidJson(); }
        catch (BadHttpRequestException ex) when (ex.StatusCode == StatusCodes.Status413PayloadTooLarge)
        {
            return BodyTooLarge();
        }
    }

    private static IResult InvalidJson() =>
        ApiError.Result(StatusCodes.Status400BadRequest, "invalid_json", "Envie um objeto JSON válido para esta operação.");
    private static IResult BodyTooLarge() =>
        ApiError.Result(StatusCodes.Status413PayloadTooLarge, "request_too_large", "O conteúdo da operação excede 32 KiB.");
}
