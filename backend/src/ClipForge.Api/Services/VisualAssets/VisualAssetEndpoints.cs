using System.Text.Json;
using ClipForge.Api.Services.Production;
using Microsoft.AspNetCore.Http.Features;
using static ClipForge.Api.Services.VisualAssets.VisualAssetValidation;

namespace ClipForge.Api.Services.VisualAssets;

internal static class VisualAssetEndpoints
{
    internal static IServiceCollection AddVisualAssets(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddOptions<VisualAssetProviderOptions>().Bind(configuration.GetSection("VisualAssetProviders"));
        // Pixabay receives its credential in a query string. Default HTTP client logging must not record that URI.
        services.AddHttpClient(VisualAssetProviderService.ClientName).RemoveAllLoggers()
            .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false });
        services.AddSingleton<VisualAssetProviderService>();
        services.AddSingleton<VisualAssetStorage>();
        services.AddSingleton<VisualAssetService>();
        return services;
    }

    internal static void MapVisualAssetEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/production-projects/{id:guid}/assets");
        group.MapGet("", (Guid id, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => assets.GetAsync(id, ct)));
        group.MapGet("/credits", (Guid id, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => assets.GetCreditsAsync(id, ct)));
        group.MapGet("/{assetId:guid}/content", (Guid id, Guid assetId, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => assets.GetContentAsync(id, assetId, ct),
                content => Results.File(content.AbsolutePath, content.ContentType, enableRangeProcessing: true)));
        group.MapGet("/search", (Guid id, string? provider, string? kind, string? q, string? orientation, int? minWidth,
            int? minHeight, double? minDurationSeconds, double? maxDurationSeconds, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => assets.SearchAsync(id,
                new(provider, kind, q, orientation, minWidth, minHeight, minDurationSeconds, maxDurationSeconds), ct)));
        group.MapPost("/imports/local", (Guid id, HttpRequest request, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => ImportAsync(id, request, assets, ct)));
        group.MapPost("/downloads", (Guid id, HttpRequest request, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.WriteAsync<DownloadVisualAssetInput, VisualAssetMutation>(request,
                (input, key) => assets.DownloadAsync(id, input, key, ct), ct))
            .Accepts<DownloadVisualAssetInput>("application/json");
        group.MapPost("/scenes/{sceneId:guid}/selection",
            (Guid id, Guid sceneId, HttpRequest request, VisualAssetService assets, CancellationToken ct) =>
                ProductionEditorialHttp.WriteAsync<SelectVisualAssetInput, VisualSelectionMutation>(request,
                    (input, key) => assets.SelectAsync(id, sceneId, input, key, ct), ct))
            .Accepts<SelectVisualAssetInput>("application/json");
    }

    private static async Task<VisualAssetMutation> ImportAsync(Guid id, HttpRequest request, VisualAssetService assets, CancellationToken ct)
    {
        if (!request.Headers.TryGetValue("Idempotency-Key", out var keys) || keys.Count != 1 || keys[0] is not { } key)
            throw Error(400, "invalid_idempotency_key", "Informe um único Idempotency-Key válido.");
        RequireKey(key);
        var (input, file) = await ReadLocalUploadAsync(request, ct);
        await using var stream = file.OpenReadStream();
        return await assets.ImportLocalAsync(id, input, stream, key, ct);
    }

    internal static async Task<(LocalVisualAssetInput Input, IFormFile File)> ReadLocalUploadAsync(HttpRequest request, CancellationToken ct)
    {
        if (!request.HasFormContentType || request.ContentType?.StartsWith("multipart/form-data", StringComparison.OrdinalIgnoreCase) != true)
            throw Error(415, "invalid_content_type", "Envie multipart/form-data com file e metadata.");
        const long bodyLimit = VisualAssetStorage.MaximumBytes + 64 * 1024;
        if (request.ContentLength > bodyLimit)
            throw TooLarge();
        if (request.HttpContext.Features.Get<IHttpMaxRequestBodySizeFeature>() is { IsReadOnly: false } limit)
            limit.MaxRequestBodySize = bodyLimit;

        IFormCollection form;
        try
        {
            // The general multipart defaults can be smaller than the asset limit or allow much larger
            // metadata fields. Scope these limits to this endpoint before form buffering starts.
            var feature = new FormFeature(request, new FormOptions
            {
                MultipartBodyLengthLimit = VisualAssetStorage.MaximumBytes,
                ValueLengthLimit = 16_384,
                ValueCountLimit = 2,
            });
            form = await feature.ReadFormAsync(ct);
        }
        catch (BadHttpRequestException error) when (error.StatusCode == 413) { throw TooLarge(); }
        catch (InvalidDataException) { throw Error(400, "invalid_asset_form", "Envie um multipart válido com file e metadata."); }
        if (form.Count != 1 || form.Files.Count != 1 || form.Files.GetFile("file") is not { } file
            || !form.TryGetValue("metadata", out var metadata) || metadata.Count != 1 || metadata[0] is not { Length: > 0 and <= 16_384 } json)
            throw Error(400, "invalid_asset_form", "Envie um campo file e um campo metadata JSON.");
        if (file.Length > VisualAssetStorage.MaximumBytes)
            throw TooLarge();

        LocalVisualAssetInput? input;
        try { input = JsonSerializer.Deserialize<LocalVisualAssetInput>(json, ProductionJson.Options); }
        catch (JsonException) { throw Error(400, "invalid_asset_metadata", "Envie os metadados de proveniência como um objeto JSON válido."); }
        if (input is null)
            throw Error(400, "invalid_asset_metadata", "Informe os metadados de proveniência.");
        return (input, file);
    }

    private static ProductionRequestException TooLarge() =>
        Error(413, "asset_too_large", "O asset excede 256 MiB.");
}
