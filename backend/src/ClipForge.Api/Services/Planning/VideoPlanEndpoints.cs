using System.Text;
using System.Text.Json;
using ClipForge.Api.Services.Production;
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
            ReadAsync(() => plans.ListAsync(q, status, series, targetFrom, targetTo, ct)));
        group.MapGet("/{id:guid}", (Guid id, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.GetAsync(id, ct)));
        group.MapGet("/{id:guid}/revisions/{revisionId:guid}", (Guid id, Guid revisionId, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.GetRevisionAsync(id, revisionId, ct)));
        group.MapGet("/{id:guid}/package", (Guid id, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.ExportPackageAsync(id, ct), package => Results.File(
                JsonSerializer.SerializeToUtf8Bytes(package, ProductionJson.Options), "application/json", $"video-plan-{id:D}.json")));
        group.MapGet("/{id:guid}/context", (Guid id, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.ExportContextAsync(id, ct), text => Results.File(
                Encoding.UTF8.GetBytes(text), "text/markdown; charset=utf-8", $"video-plan-{id:D}.md")));
        endpoints.MapGet("/api/production-projects/{id:guid}/video-plan", (Guid id, VideoPlanService plans, CancellationToken ct) =>
            ReadAsync(() => plans.GetProductionSourceAsync(id, ct)));

        group.MapPost("", (HttpRequest request, bool? dryRun, VideoPlanService plans, CancellationToken ct) =>
            WriteOrPreviewAsync<CreateVideoPlanRequest>(request, dryRun, (input, key) => plans.CreateAsync(input, key, ct),
                input => plans.PreviewCreateAsync(input, ct), ct, created: true))
            .Accepts<CreateVideoPlanRequest>("application/json");
        group.MapPost("/{id:guid}/revisions", (Guid id, HttpRequest request, bool? dryRun, VideoPlanService plans, CancellationToken ct) =>
            WriteOrPreviewAsync<ReviseVideoPlanRequest>(request, dryRun, (input, key) => plans.ReviseAsync(id, input, key, ct),
                input => plans.PreviewRevisionAsync(id, input, ct), ct))
            .Accepts<ReviseVideoPlanRequest>("application/json");
        group.MapPost("/{id:guid}/theme-review", (Guid id, HttpRequest request, bool? dryRun, VideoPlanService plans, CancellationToken ct) =>
            WriteOrPreviewAsync<ReviewVideoPlanThemeRequest>(request, dryRun, (input, key) => plans.ReviewThemeAsync(id, input, key, ct),
                input => plans.PreviewThemeReviewAsync(id, input, ct), ct))
            .Accepts<ReviewVideoPlanThemeRequest>("application/json");
        group.MapPost("/{id:guid}/handoff", (Guid id, HttpRequest request, bool? dryRun, VideoPlanService plans, CancellationToken ct) =>
            WriteOrPreviewAsync<HandoffVideoPlanRequest>(request, dryRun, (input, key) => plans.HandoffAsync(id, input, key, ct),
                input => plans.PreviewHandoffAsync(id, input, ct), ct))
            .Accepts<HandoffVideoPlanRequest>("application/json");
        group.MapPost("/{id:guid}/package/preview", (Guid id, HttpRequest request, VideoPlanService plans, CancellationToken ct) =>
            WithBodyAsync<ApplyVideoPlanPackageRequest>(request, async input => Results.Ok(await plans.PreviewPackageAsync(id, input, ct)), ct))
            .Accepts<ApplyVideoPlanPackageRequest>("application/json");
        group.MapPost("/{id:guid}/package/apply", (Guid id, HttpRequest request, VideoPlanService plans, CancellationToken ct) =>
            WriteAsync<ApplyVideoPlanPackageRequest>(request, (input, key) => plans.ApplyPackageAsync(id, input, key, ct), ct))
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
            return Error(ex.StatusCode, ex.Code, ex.Message);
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
            return Task.FromResult(Error(StatusCodes.Status400BadRequest, "invalid_idempotency_key", "Informe um único Idempotency-Key."));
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
            return Error(StatusCodes.Status415UnsupportedMediaType, "invalid_content_type", "Envie um objeto application/json.");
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
            return Error(ex.StatusCode, ex.Code, ex.Message);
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

    private static IResult Error(int status, string code, string error) => Results.Json(new { code, error }, statusCode: status);
    private static IResult InvalidJson() =>
        Error(StatusCodes.Status400BadRequest, "invalid_json", "Envie um objeto JSON válido para esta operação.");
    private static IResult BodyTooLarge() =>
        Error(StatusCodes.Status413PayloadTooLarge, "request_too_large", "O conteúdo da operação excede 4 MiB.");
}
