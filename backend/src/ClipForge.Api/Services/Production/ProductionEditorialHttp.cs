using System.Text.Json;
using Microsoft.AspNetCore.Http.Features;

namespace ClipForge.Api.Services.Production;

internal static class ProductionEditorialHttp
{
    private const int MaximumBodyBytes = 4 * 1024 * 1024;

    internal static async Task<IResult> ReadAsync<T>(Func<Task<T>> read, Func<T, IResult>? render = null)
    {
        try
        {
            var value = await read();
            return render is null ? Results.Ok(value) : render(value);
        }
        catch (ProductionRequestException error) { return Error(error); }
    }

    internal static Task<IResult> WriteAsync<T, TDetail>(HttpRequest request, Func<T, string, Task<TDetail>> mutate,
        CancellationToken ct) where T : class
    {
        if (!request.Headers.TryGetValue("Idempotency-Key", out var keys) || keys.Count != 1
            || !ProductionProjectService.IsIdentifier(keys[0]))
            return Task.FromResult(Error(StatusCodes.Status400BadRequest, "invalid_idempotency_key",
                "Informe um único Idempotency-Key válido de até 128 caracteres."));
        return WithBodyAsync<T>(request, async input => Results.Ok(await mutate(input, keys[0]!)), ct);
    }

    internal static async Task<IResult> WithBodyAsync<T>(HttpRequest request, Func<T, Task<IResult>> operate,
        CancellationToken ct) where T : class
    {
        if (!request.HasJsonContentType())
            return Error(StatusCodes.Status415UnsupportedMediaType, "invalid_content_type", "Envie um objeto application/json.");
        if (request.ContentLength > MaximumBodyBytes)
            return BodyTooLarge();
        if (request.HttpContext.Features.Get<IHttpMaxRequestBodySizeFeature>() is { IsReadOnly: false } limit)
            limit.MaxRequestBodySize = MaximumBodyBytes;
        T? input;
        try { input = await request.ReadFromJsonAsync<T>(ProductionJson.Options, ct); }
        catch (JsonException) { return InvalidJson(); }
        catch (InvalidOperationException) { return InvalidJson(); }
        catch (BadHttpRequestException error) when (error.StatusCode == StatusCodes.Status413PayloadTooLarge) { return BodyTooLarge(); }
        if (input is null)
            return InvalidJson();
        try { return await operate(input); }
        catch (ProductionRequestException error) { return Error(error); }
    }

    internal static IResult ExportJson<T>(T value, string filename) =>
        Results.File(JsonSerializer.SerializeToUtf8Bytes(value, ProductionJson.Options), "application/json", filename);

    private static IResult Error(ProductionRequestException error) => error.RetryAfter is not { } wait
        ? Error(error.StatusCode, error.Code, error.Message)
        : new RetryLaterResult(error, (int)Math.Ceiling(wait.TotalSeconds));

    private sealed class RetryLaterResult(ProductionRequestException error, int seconds) : IResult
    {
        public Task ExecuteAsync(HttpContext context)
        {
            context.Response.Headers.RetryAfter = seconds.ToString(System.Globalization.CultureInfo.InvariantCulture);
            return Results.Json(new { code = error.Code, error = error.Message, retryAfterSeconds = seconds }, statusCode: error.StatusCode)
                .ExecuteAsync(context);
        }
    }

    private static IResult Error(int status, string code, string error) => Results.Json(new { code, error }, statusCode: status);
    private static IResult InvalidJson() =>
        Error(StatusCodes.Status400BadRequest, "invalid_json", "Envie um objeto JSON válido para esta operação.");
    private static IResult BodyTooLarge() =>
        Error(StatusCodes.Status413PayloadTooLarge, "request_too_large", "O conteúdo da operação excede 4 MiB.");
}
