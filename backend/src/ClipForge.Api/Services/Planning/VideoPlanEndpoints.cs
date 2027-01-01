using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Http.Features;

namespace ClipForge.Api.Services.Planning;

internal static class VideoPlanEndpoints
{
    private const string BaseRoute = "/api/video-plans";
    private const int MaximumBodyBytes = 4 * 1024 * 1024;

    public static void MapVideoPlanEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup(BaseRoute);
        group.MapGet("", (string? q, string? status, string? series, DateOnly? targetFrom, DateOnly? targetTo,
            VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.ListAsync(q, status, series, targetFrom, targetTo, ct)))
            .WithSummary("Lista e filtra as pautas do planejamento.");
        group.MapGet("/{id:guid}", (Guid id, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.GetAsync(id, ct)))
            .WithSummary("Lê uma pauta com revisões, decisões e produção ligada a ela.");
        group.MapGet("/{id:guid}/revisions/{revisionId:guid}", (Guid id, Guid revisionId, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.GetRevisionAsync(id, revisionId, ct)))
            .WithSummary("Lê uma revisão da pauta.");
        group.MapGet("/{id:guid}/package", (Guid id, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.ExportPackageAsync(id, ct), package => Results.File(
                JsonSerializer.SerializeToUtf8Bytes(package, ProductionJson.Options), "application/json", $"video-plan-{id:D}.json")))
            .WithSummary("Exporta a pauta em JSON para um GPT ou Claude preencher.");
        group.MapGet("/{id:guid}/context", (Guid id, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.ExportContextAsync(id, ct), text => Results.File(
                Encoding.UTF8.GetBytes(text), "text/markdown; charset=utf-8", $"video-plan-{id:D}.md")))
            .WithSummary("Exporta a pauta como texto, para ler ou colar numa conversa.");
        endpoints.MapGet("/api/production-projects/{id:guid}/video-plan", (Guid id, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.GetProductionSourceAsync(id, ct)))
            .WithSummary("Lê a pauta de onde a produção veio. Uma produção criada direto não tem.");

        group.MapPost("", (HttpRequest request, bool? dryRun, VideoPlanService plans, CancellationToken ct) =>
            WriteOrPreviewAsync<CreateVideoPlanRequest>(request, dryRun, (input, key) => plans.CreateAsync(input, key, ct),
                input => plans.PreviewCreateAsync(input, ct), ct, created: true))
            .WithSummary("Cria uma pauta. Com dryRun, só confere. Não cria produção.")
            .Accepts<CreateVideoPlanRequest>("application/json");
        group.MapPost("/{id:guid}/revisions", (Guid id, HttpRequest request, bool? dryRun, VideoPlanService plans, CancellationToken ct) =>
            WriteOrPreviewAsync<ReviseVideoPlanRequest>(request, dryRun, (input, key) => plans.ReviseAsync(id, input, key, ct),
                input => plans.PreviewRevisionAsync(id, input, ct), ct))
            .WithSummary("Salva uma revisão nova da pauta. Com dryRun, só confere.")
            .Accepts<ReviseVideoPlanRequest>("application/json");
        group.MapPost("/{id:guid}/theme-review", (Guid id, HttpRequest request, bool? dryRun, VideoPlanService plans, CancellationToken ct) =>
            WriteOrPreviewAsync<ReviewVideoPlanThemeRequest>(request, dryRun, (input, key) => plans.ReviewThemeAsync(id, input, key, ct),
                input => plans.PreviewThemeReviewAsync(id, input, ct), ct))
            .WithSummary("Grava a decisão de uma pessoa sobre o tema da pauta. Agente não deve chamar: peça a decisão à pessoa.")
            .Accepts<ReviewVideoPlanThemeRequest>("application/json");
        group.MapPost("/{id:guid}/handoff", (Guid id, HttpRequest request, bool? dryRun, VideoPlanService plans, CancellationToken ct) =>
            WriteOrPreviewAsync<HandoffVideoPlanRequest>(request, dryRun, (input, key) => plans.HandoffAsync(id, input, key, ct),
                input => plans.PreviewHandoffAsync(id, input, ct), ct))
            .WithSummary("Transforma a pauta em produção narrativa, com a confirmação de uma pessoa. Agente não deve chamar: peça a decisão à pessoa.")
            .Accepts<HandoffVideoPlanRequest>("application/json");
        group.MapPost("/{id:guid}/package/preview", (Guid id, HttpRequest request, VideoPlanService plans, CancellationToken ct) =>
            WithBodyAsync<ApplyVideoPlanPackageRequest>(request, async input => Results.Ok(await plans.PreviewPackageAsync(id, input, ct)), ct))
            .WithSummary("Confere a pauta devolvida por um GPT ou Claude e dá o código para gravar. Não grava.")
            .Accepts<ApplyVideoPlanPackageRequest>("application/json");
        group.MapPost("/{id:guid}/package/apply", (Guid id, HttpRequest request, VideoPlanService plans, CancellationToken ct) =>
            WriteAsync<ApplyVideoPlanPackageRequest>(request, (input, key) => plans.ApplyPackageAsync(id, input, key, ct), ct))
            .WithSummary("Grava a pauta devolvida por um GPT ou Claude como revisão nova. Exige o código da prévia.")
            .Accepts<ApplyVideoPlanPackageRequest>("application/json");
    }

    private static async Task<IResult> ReadAsync<T>(Func<Task<T>> read, Func<T, IResult>? render = null)
    {
        try
        {
            var value = await read();
            return render is null ? Results.Ok(value) : render(value);
        }
        catch (ProductionRequestException ex)
        {
            return ApiError.Result(ex.StatusCode, ex.Code, ex.Message);
        }
    }

    private static Task<IResult> WriteOrPreviewAsync<T>(HttpRequest request, bool? dryRun,
        Func<T, string, Task<VideoPlanMutation>> write, Func<T, Task<VideoPlanPreview>> preview,
        CancellationToken ct, bool created = false) where T : class =>
        dryRun == true
            ? WithBodyAsync<T>(request, async input => Results.Ok(await preview(input)), ct)
            : WriteAsync(request, write, ct, created);

    private static Task<IResult> WriteAsync<T>(HttpRequest request, Func<T, string, Task<VideoPlanMutation>> write,
        CancellationToken ct, bool created = false) where T : class
    {
        if (!request.Headers.TryGetValue("Idempotency-Key", out var keys) || keys.Count != 1)
            return Task.FromResult(ApiError.Result(StatusCodes.Status400BadRequest, "invalid_idempotency_key", "Informe um único Idempotency-Key."));
        return WithBodyAsync<T>(request, async input =>
        {
            var result = await write(input, keys[0] ?? "");
            request.HttpContext.Response.Headers["Idempotency-Replayed"] = result.Replayed ? "true" : "false";
            return created && !result.Replayed
                ? Results.Created($"{BaseRoute}/{result.Detail.Id:D}", result.Detail)
                : Results.Ok(result.Detail);
        }, ct);
    }

    private static async Task<IResult> WithBodyAsync<T>(HttpRequest request, Func<T, Task<IResult>> operate,
        CancellationToken ct) where T : class
    {
        if (!request.HasJsonContentType())
            return ApiError.Result(StatusCodes.Status415UnsupportedMediaType, "invalid_content_type", "Envie um objeto application/json.");
        if (request.ContentLength > MaximumBodyBytes)
            return BodyTooLarge();
        if (request.HttpContext.Features.Get<IHttpMaxRequestBodySizeFeature>() is { IsReadOnly: false } limit)
            limit.MaxRequestBodySize = MaximumBodyBytes;

        try
        {
            var input = await request.ReadFromJsonAsync<T>(ProductionJson.Options, ct);
            return input is null ? InvalidJson() : await operate(input);
        }
        catch (ProductionRequestException ex)
        {
            return ApiError.Result(ex.StatusCode, ex.Code, ex.Message);
        }
        catch (JsonException)
        {
            return InvalidJson();
        }
        catch (BadHttpRequestException ex) when (ex.StatusCode == StatusCodes.Status413PayloadTooLarge)
        {
            return BodyTooLarge();
        }
    }

    private static IResult InvalidJson() =>
        ApiError.Result(StatusCodes.Status400BadRequest, "invalid_json", "Envie um objeto JSON válido para esta operação.");
    private static IResult BodyTooLarge() =>
        ApiError.Result(StatusCodes.Status413PayloadTooLarge, "request_too_large", "O conteúdo da operação excede 4 MiB.");
}
