using System.Text.Json;
using static ClipForge.Api.Services.Opportunities.OpportunityRules;

namespace ClipForge.Api.Services.Opportunities;

internal static class OpportunityEndpoints
{
    private const int MaximumCommandBytes = 16 * 1024;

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
            ExecuteAsync(() => service.ListAsync(search, status, source, region, language, limit ?? 30, offset ?? 0, ct)))
            .WithSummary("Lista e filtra os temas guardados, do mais forte para o mais fraco.");
        group.MapGet("/{id:guid}", (Guid id, OpportunityService service, CancellationToken ct) =>
            ExecuteAsync(() => service.GetAsync(id, ct)))
            .WithSummary("Lê um tema com as fontes, as medidas e as decisões.");
        group.MapPost("", (HttpRequest request, OpportunityService service, CancellationToken ct) =>
            ExecuteAsync(async () => await service.CreateManualAsync(
                await ReadAsync<ManualOpportunityInput>(request, ct), Key(request), ct)))
            .WithSummary("Cadastra um tema à mão, de preferência com o link da fonte e a data da consulta.")
            .Accepts<ManualOpportunityInput>("application/json");
        group.MapPost("/{id:guid}/review", (Guid id, HttpRequest request, OpportunityService service, CancellationToken ct) =>
            ExecuteAsync(async () => await service.ReviewAsync(id, await ReadAsync<OpportunityReviewInput>(request, ct), Key(request), ct)))
            .WithSummary("Grava a decisão de uma pessoa, aprovar ou rejeitar o tema. Agente não deve chamar: peça a decisão à pessoa.")
            .Accepts<OpportunityReviewInput>("application/json");
        // The vidIQ package (clipforge.opportunity-import v1) is no longer accepted. The two routes stay to say what replaced it.
        group.MapPost("/imports/preview", RefuseImport)
            .WithSummary("Desligada: sempre recusa. Cadastre o tema à mão.");
        group.MapPost("/imports/apply", RefuseImport)
            .WithSummary("Desligada: sempre recusa. Cadastre o tema à mão.");
        group.MapGet("/trends/status", (TrendsDiscoveryService service) => Results.Ok(service.Status))
            .WithSummary("Diz se a busca automática no Google Trends está ligada, com os países e o intervalo. Não busca nada.");
        group.MapPost("/trends/collect", (HttpRequest request, TrendsDiscoveryService service, CancellationToken ct) =>
            ExecuteAsync(async () => await service.CollectAsync((await ReadAsync<TrendsCollectionInput>(request, ct)).Region, ct)))
            .WithSummary("Busca agora, na internet, os temas em alta de um país no Google Trends e guarda.")
            .Accepts<TrendsCollectionInput>("application/json");
    }

    private static IResult RefuseImport() => ApiError.Result(StatusCodes.Status410Gone, "opportunity_import_removed",
        "A importação de pacotes do vidIQ saiu do programa. Cadastre o tema manualmente, com o link da fonte e a data da consulta.");

    private static bool HasValidRegions(TrendsDiscoveryOptions options) => options.ConfiguredRegions.Length is >= 1 and <= 20
        && options.ConfiguredRegions.All(region => region is { Length: 2 } && region.All(char.IsAsciiLetter));

    private static async Task<IResult> ExecuteAsync<T>(Func<Task<T>> execute)
    {
        try { return Results.Ok(await execute()); }
        catch (OpportunityRequestException ex) { return ApiError.Result(ex.Status, ex.Code, ex.Message); }
        catch (JsonException) { return ApiError.Invalid("Envie um objeto JSON válido para esta operação.", "invalid_json"); }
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
        if (!request.Headers.TryGetValue("Idempotency-Key", out var keys) || keys.Count != 1 || !RequestIdentifier.IsIdentifier(keys[0]))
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
