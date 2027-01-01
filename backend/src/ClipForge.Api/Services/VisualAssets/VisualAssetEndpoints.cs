using System.Text.Json;
using Microsoft.AspNetCore.Http.Features;
using static ClipForge.Api.Services.VisualAssets.VisualAssetValidation;

namespace ClipForge.Api.Services.VisualAssets;

internal static class VisualAssetEndpoints
{
    internal static IServiceCollection AddVisualAssets(this IServiceCollection services)
    {
        services.AddSingleton<VisualAssetStorage>();
        services.AddSingleton<VisualAssetService>();
        return services;
    }

    internal static void MapVisualAssetEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/production-projects/{id:guid}/assets");
        group.MapGet("", (Guid id, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => assets.GetAsync(id, ct)))
            .WithSummary("Lista as imagens e os vídeos da produção e o que cada cena usa.");
        group.MapGet("/credits", (Guid id, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => assets.GetCreditsAsync(id, ct)))
            .WithSummary("Lista autoria, fonte e licença do que as cenas da produção usam.");
        group.MapGet("/{assetId:guid}/content", (Guid id, Guid assetId, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => assets.GetContentAsync(id, assetId, ct),
                content => Results.File(content.AbsolutePath, content.ContentType, enableRangeProcessing: true)))
            .WithSummary("Devolve um arquivo de imagem ou vídeo da produção.");
        group.MapPost("/imports/local", (Guid id, HttpRequest request, VisualAssetService assets, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => ImportAsync(id, request, assets, ct)))
            .WithSummary("Importa um arquivo de imagem ou vídeo para a produção, com fonte e licença. Não põe em cena nenhuma.");
        group.MapPost("/scenes/{sceneId:guid}/selection",
            (Guid id, Guid sceneId, HttpRequest request, VisualAssetService assets, CancellationToken ct) =>
                ProductionEditorialHttp.WriteAsync<SelectVisualAssetInput, VisualSelectionMutation>(request,
                    (input, key) => assets.SelectAsync(id, sceneId, input, key, ct), ct))
            .WithSummary("Grava a escolha de uma pessoa para a imagem de uma cena, ou tira a que está lá. Agente não deve chamar: peça a decisão à pessoa.")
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
        var (json, file) = await ReadUploadAsync(request, VisualAssetStorage.MaximumBytes, TooLarge, ct);
        return (ParseMetadata(json), file);
    }

    /// <summary>One file and the text that goes with it, both not read yet.</summary>
    internal static async Task<(string Metadata, IFormFile File)> ReadUploadAsync(HttpRequest request, long maximumBytes,
        Func<ProductionRequestException> tooLarge, CancellationToken ct)
    {
        if (!request.HasFormContentType || request.ContentType?.StartsWith("multipart/form-data", StringComparison.OrdinalIgnoreCase) != true)
            throw Error(415, "invalid_content_type", "Envie multipart/form-data com file e metadata.");
        var bodyLimit = maximumBytes + 64 * 1024;
        if (request.ContentLength > bodyLimit)
            throw tooLarge();
        if (request.HttpContext.Features.Get<IHttpMaxRequestBodySizeFeature>() is { IsReadOnly: false } limit)
            limit.MaxRequestBodySize = bodyLimit;

        IFormCollection form;
        try
        {
            // The general multipart defaults can be smaller than the asset limit or allow much larger
            // metadata fields. Scope these limits to this endpoint before form buffering starts.
            var feature = new FormFeature(request, new FormOptions
            {
                // The file itself is measured below, so one just over the limit is told so and not called a broken form.
                MultipartBodyLengthLimit = bodyLimit,
                ValueLengthLimit = 16_384,
                ValueCountLimit = 2,
            });
            form = await feature.ReadFormAsync(ct);
        }
        catch (BadHttpRequestException error) when (error.StatusCode == 413) { throw tooLarge(); }
        catch (InvalidDataException) { throw Error(400, "invalid_asset_form", "Envie um multipart válido com file e metadata."); }
        if (form.Count != 1 || form.Files.Count != 1 || form.Files.GetFile("file") is not { } file
            || !form.TryGetValue("metadata", out var metadata) || metadata.Count != 1 || metadata[0] is not { Length: > 0 and <= 16_384 } json)
            throw Error(400, "invalid_asset_form", "Envie um campo file e um campo metadata JSON.");
        if (file.Length > maximumBytes)
            throw tooLarge();

        return (json, file);
    }

    /// <summary>
    /// Reads the metadata field and, when it is refused, names the field and what it expects. The exception text of
    /// <see cref="JsonException"/> is never forwarded: it carries .NET type names.
    /// </summary>
    internal static LocalVisualAssetInput ParseMetadata(string json)
    {
        // Syntax first: the serializer reports a broken value under the field's path, which would blame the field's type.
        try { using var _ = JsonDocument.Parse(json); }
        catch (JsonException error)
        {
            throw InvalidMetadata("Envie os metadados de proveniência como um objeto JSON válido. O erro de escrita está na "
                + $"linha {error.LineNumber + 1}, posição {error.BytePositionInLine + 1}.");
        }
        try
        {
            return JsonSerializer.Deserialize<LocalVisualAssetInput>(json, ProductionJson.Options)
                ?? throw InvalidMetadata("Informe os metadados de proveniência como um objeto JSON.");
        }
        catch (JsonException error) { throw InvalidMetadata(Explain(error.Path)); }
    }

    private static string Explain(string? path)
    {
        // "$.actor.requestId" or "$.reviewFlags[0]"; only names the caller sent, never a server path.
        var field = path is ['$', '.', ..] ? path[2..] : null;
        if (field is null)
            return "Os metadados de proveniência precisam ser um objeto JSON, sem campo repetido.";
        if (field.Length > 80)
            field = field[..80] + "…";
        var expected = field.Split('.', '[')[0] switch
        {
            "accessedAt" => "use a data da consulta no formato AAAA-MM-DD, entre aspas",
            "authorized" => "use true ou false, sem aspas",
            "reviewFlags" => "use uma lista de textos",
            "actor" => "use um objeto com requestId, agentRunId, skill e skillVersion, todos textos",
            "title" or "creator" or "sourceUrl" or "license" or "licenseUrl" or "authorization" or "restrictions" => "use um texto entre aspas",
            _ => "esse campo não existe. Os aceitos são title, creator, sourceUrl, license, licenseUrl, accessedAt, authorization, "
                + "authorized, restrictions, reviewFlags e actor",
        };
        return $"Metadados de proveniência: o campo {field} foi recusado; {expected}.";
    }

    private static ProductionRequestException InvalidMetadata(string message) => Error(400, "invalid_asset_metadata", message);

    private static ProductionRequestException TooLarge() =>
        Error(413, "asset_too_large", "O asset excede 256 MiB.");
}
