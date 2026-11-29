using System.Text.Json;
using ClipForge.Api.Services.Production;
using static ClipForge.Api.Services.Opportunities.OpportunityRules;

namespace ClipForge.Api.Services.Opportunities;

internal static class OpportunityEndpoints
{
    private const int MaximumCommandBytes = 16 * 1024;
    private const int MaximumImportBytes = 256 * 1024;

    public static IServiceCollection AddOpportunities(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddOptions<TrendsDiscoveryOptions>().Bind(configuration.GetSection("OpportunityDiscovery"))
            .Validate(options => options.IntervalMinutes is >= 15 and <= 1440, "IntervalMinutes deve estar entre 15 e 1440.")
            .Validate(HasValidRegions, "Regions deve conter de 1 a 20 códigos de países com duas letras.")
            .ValidateOnStart();
        services.AddHttpClient(TrendsDiscoveryService.ClientName)
            .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false });
        services.AddSingleton<OpportunityService>();
        services.AddSingleton<TrendsDiscoveryService>();
        services.AddHostedService<TrendsDiscoveryScheduler>();
        return services;
    }

    public static void MapOpportunityEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/opportunities");
        group.MapGet("", (string? search, string? status, string? source, string? region, string? language, int? limit, int? offset,
            OpportunityService service, CancellationToken ct) =>
            ExecuteAsync(() => service.ListAsync(search, status, source, region, language, limit ?? 30, offset ?? 0, ct)));
        group.MapGet("/{id:guid}", (Guid id, OpportunityService service, CancellationToken ct) =>
            ExecuteAsync(() => service.GetAsync(id, ct)));
        group.MapPost("", (HttpRequest request, OpportunityService service, CancellationToken ct) =>
            ExecuteAsync(async () => await service.CreateManualAsync(
                await ReadAsync<ManualOpportunityInput>(request, ct), Key(request), ct)))
            .Accepts<ManualOpportunityInput>("application/json");
        group.MapPost("/{id:guid}/review", (Guid id, HttpRequest request, OpportunityService service, CancellationToken ct) =>
            ExecuteAsync(async () => await service.ReviewAsync(id, await ReadAsync<OpportunityReviewInput>(request, ct), Key(request), ct)))
            .Accepts<OpportunityReviewInput>("application/json");
        group.MapPost("/imports/preview", (HttpRequest request, OpportunityService service, CancellationToken ct) =>
            ExecuteAsync(async () => await service.ImportAsync(await ReadBytesAsync(request, MaximumImportBytes, ct), key: null, ct)))
            .Accepts<OpportunityImportInput>("application/json");
        group.MapPost("/imports/apply", (HttpRequest request, OpportunityService service, CancellationToken ct) =>
            ExecuteAsync(async () => await service.ImportAsync(await ReadBytesAsync(request, MaximumImportBytes, ct), Key(request), ct)))
            .Accepts<OpportunityImportInput>("application/json");
        group.MapGet("/trends/status", (TrendsDiscoveryService service) => Results.Ok(service.Status));
        group.MapPost("/trends/collect", (HttpRequest request, TrendsDiscoveryService service, CancellationToken ct) =>
            ExecuteAsync(async () => await service.CollectAsync((await ReadAsync<TrendsCollectionInput>(request, ct)).Region, ct)))
            .Accepts<TrendsCollectionInput>("application/json");
    }

    private static bool HasValidRegions(TrendsDiscoveryOptions options) => options.ConfiguredRegions.Length is >= 1 and <= 20
        && options.ConfiguredRegions.All(region => region is { Length: 2 } && region.All(char.IsAsciiLetter));

    private static async Task<IResult> ExecuteAsync<T>(Func<Task<T>> execute)
    {
        try { return Results.Ok(await execute()); }
        catch (OpportunityRequestException ex)
        {
            return Results.Json(new { code = ex.Code, error = ex.Message }, statusCode: ex.Status);
        }
        catch (JsonException)
        {
            return Results.BadRequest(new { code = "invalid_json", error = "Envie um objeto JSON válido para esta operação." });
        }
    }

    private static async Task<T> ReadAsync<T>(HttpRequest request, CancellationToken ct) where T : class =>
        JsonSerializer.Deserialize<T>(await ReadBytesAsync(request, MaximumCommandBytes, ct), ProductionJson.Options)
        ?? throw Invalid("invalid_json", "Envie um objeto JSON válido para esta operação.");

    private static Task<byte[]> ReadBytesAsync(HttpRequest request, int limit, CancellationToken ct)
    {
        if (!request.HasJsonContentType())
            throw new OpportunityRequestException(415, "invalid_content_type", "Envie um objeto application/json.");
        if (request.ContentLength > limit)
            throw TooLarge();
        return OpportunityBody.ReadBoundedAsync(request.Body, limit, TooLarge, ct);
    }

    private static OpportunityRequestException TooLarge() =>
        new(413, "request_too_large", "O conteúdo excede o limite de tamanho da operação.");

    private static string Key(HttpRequest request)
    {
        if (!request.Headers.TryGetValue("Idempotency-Key", out var keys) || keys.Count != 1 || !IsIdentifier(keys[0]))
            throw Invalid("invalid_idempotency_key", "Informe um único Idempotency-Key válido.");
        return keys[0]!;
    }
}

internal static class OpportunityBody
{
    public static async Task<byte[]> ReadBoundedAsync(Stream stream, int limit, Func<Exception> limitError, CancellationToken ct)
    {
        using var output = new MemoryStream();
        var buffer = new byte[8192];
        int read;
        while ((read = await stream.ReadAsync(buffer, ct)) > 0)
        {
            if (output.Length + read > limit)
                throw limitError();
            output.Write(buffer, 0, read);
        }
        return output.ToArray();
    }
}
