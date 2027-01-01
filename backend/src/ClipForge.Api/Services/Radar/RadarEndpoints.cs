
using System.Text.Json;
using ClipForge.Api.Services.Opportunities;

namespace ClipForge.Api.Services.Radar;

public static class RadarEndpoints
{
    public static void MapRadar(this WebApplication app)
    {
        var routes = app.MapGroup("/api/radar");
        routes.MapGet("", (RadarStore store, CancellationToken ct) => Handle(async () => Results.Ok(await store.GetAsync(ct))))
            .WithSummary("Lê o Radar: banco de ideias e pesquisas já importadas.");
        routes.MapGet("/ideas/export", (RadarStore store, CancellationToken ct) => Handle(async () => Results.File(
            JsonSerializer.SerializeToUtf8Bytes(new
            {
                Contract = "clipforge.radar-idea-bank",
                Version = 1,
                (await store.GetAsync(ct)).Ideas,
            }, RadarContract.Json), "application/json", "radar-banco-de-ideias.json")))
            .WithSummary("Exporta o banco de ideias inteiro do Radar, em JSON.");
        routes.MapPost("/imports/preview", (HttpRequest request, RadarStore store, CancellationToken ct) =>
            Handle(async () => Results.Ok(await store.ImportAsync(await ReadAsync(request, RadarContract.MaxImportBytes, ct), true, ct))))
            .WithSummary("Confere uma pesquisa pronta e diz quais ideias são novas. Não grava.");
        routes.MapPost("/imports/apply", (HttpRequest request, RadarStore store, CancellationToken ct) =>
            Handle(async () => Results.Ok(await store.ImportAsync(await ReadAsync(request, RadarContract.MaxImportBytes, ct), false, ct))))
            .WithSummary("Grava no Radar uma pesquisa pronta. Não faz a pesquisa.");
        routes.MapPut("/ideas/{mode}/{key}/status",
            (string mode, string key, HttpRequest request, RadarStore store, CancellationToken ct) => Handle(async () =>
            {
                var input = JsonSerializer.Deserialize<RadarStatusUpdate>(await ReadAsync(request, 1024, ct), RadarContract.Json)
                    ?? throw new InvalidDataException("Informe o status da ideia.");
                return Results.Ok(new { status = await store.SetStatusAsync(mode, key, input, ct) });
            }))
            .WithSummary("Muda a situação de produção de uma ideia do Radar.");

        var references = routes.MapGroup("/runs/{id:guid}/references");
        references.MapGet("", async (Guid id, RadarReferenceService downloads, CancellationToken ct) =>
            await downloads.GetAsync(id, ct) is { } result ? Results.Ok(result) : RunNotFound())
            .WithSummary("Lista os links citados numa pesquisa do Radar e o que já foi baixado deles.");
        references.MapPost("", (Guid id, HttpRequest request, RadarReferenceService downloads, CancellationToken ct) =>
            Handle(async () =>
            {
                var input = JsonSerializer.Deserialize<RadarReferenceRequest>(await ReadAsync(request, 128 * 1024, ct), RadarContract.Json)
                    ?? throw new InvalidDataException("Informe as referências autorizadas.");
                return Results.Accepted($"/api/radar/runs/{id}/references", await downloads.CreateAsync(id, input, ct));
            }, missing: "radar_run_not_found"))
            .WithSummary("Baixa os vídeos ou áudios citados numa pesquisa, escolhidos e autorizados pelo usuário. Não cria projetos.");
        references.MapPost("/{batchId:guid}/items/{index:int}/retry",
            (Guid id, Guid batchId, int index, RadarReferenceService downloads, CancellationToken ct) =>
                Handle(async () => await downloads.RetryAsync(id, batchId, index, ct) is { } result
                    ? Results.Ok(result) : ApiError.NotFound("radar_reference_not_found", "Este lote de referências não existe ou não tem este item.")))
            .WithSummary("Tenta de novo uma referência que falhou ou foi cancelada. O primeiro item é o zero.");
        references.MapGet("/{batchId:guid}/briefing", (Guid id, Guid batchId, RadarReferenceService downloads) =>
            Download(downloads.BriefingPath(id, batchId), "text/markdown; charset=utf-8", "briefing.md", BatchNotFound))
            .WithSummary("Baixa o resumo, em texto, de um lote de referências do Radar.");
        references.MapGet("/{batchId:guid}/manifest", (Guid id, Guid batchId, RadarReferenceService downloads) =>
            Download(downloads.ManifestPath(id, batchId), "application/json", "manifesto.json", BatchNotFound))
            .WithSummary("Baixa o registro, em JSON, de um lote de referências do Radar.");
        references.MapGet("/{batchId:guid}/items/{index:int}/media",
            async (Guid id, Guid batchId, int index, RadarReferenceService downloads, CancellationToken ct) =>
                await downloads.MediaAsync(id, batchId, index, ct) is { } file
                    ? Results.File(file.Path, file.Mime, file.Name, enableRangeProcessing: true)
                    : ApiError.NotFound("radar_reference_not_found", "Esta referência não existe ou ainda não foi baixada."))
            .WithSummary("Devolve o vídeo ou áudio baixado de uma referência. O primeiro item é o zero.");

        routes.MapGet("/runs/{id:guid}/package", (Guid id, RadarStore store) =>
            Download(store.PackagePath(id), "application/json", $"radar-{id:N}.json", RunNotFound))
            .WithSummary("Baixa o pacote original de uma pesquisa do Radar.");
        routes.MapGet("/runs/{id:guid}/report", (Guid id, RadarStore store) =>
            Download(store.ReportPath(id), "text/markdown; charset=utf-8", $"radar-{id:N}.md", RunNotFound))
            .WithSummary("Baixa o relatório, em texto, de uma pesquisa do Radar.");
        routes.MapGet("/runs/{id:guid}/scripts/{key}", async (Guid id, string key, RadarStore store, CancellationToken ct) =>
            Download(await store.ScriptPathAsync(id, key, ct), "text/markdown; charset=utf-8", $"roteiro-{key}.md",
                () => ApiError.NotFound("radar_script_not_found", "Esta pesquisa não existe ou não tem roteiro desta ideia.")))
            .WithSummary("Baixa o roteiro que uma pesquisa escreveu para uma ideia.");
        routes.MapGet("/runs/{id:guid}/captures/{name}", async (Guid id, string name, RadarStore store, CancellationToken ct) =>
            Download(await store.CapturePathAsync(id, name, ct), "application/octet-stream", name,
                () => ApiError.NotFound("radar_capture_not_found", "Esta pesquisa não existe ou não tem esta captura.")))
            .WithSummary("Baixa uma captura guardada numa pesquisa do Radar.");
    }

    private static IResult RunNotFound() => ApiError.NotFound("radar_run_not_found", "Pesquisa não encontrada.");
    private static IResult BatchNotFound() => ApiError.NotFound("radar_batch_not_found", "Lote de referências não encontrado.");

    private static IResult Download(string? file, string type, string name, Func<IResult> missing) =>
        file is not null && File.Exists(file) ? Results.File(file, type, name) : missing();

    private static async Task<byte[]> ReadAsync(HttpRequest request, int limit, CancellationToken ct)
    {
        if (!request.HasJsonContentType())
            throw new BadHttpRequestException("Envie um objeto application/json.", StatusCodes.Status415UnsupportedMediaType);
        static Exception TooLarge() => new BadHttpRequestException("O arquivo excede o limite desta operação.", StatusCodes.Status413PayloadTooLarge);
        if (request.ContentLength > limit) throw TooLarge();
        return await OpportunityBody.ReadBoundedAsync(request.Body, limit, TooLarge, ct);
    }

    private static async Task<IResult> Handle(Func<Task<IResult>> action, string missing = "radar_idea_not_found")
    {
        try { return await action(); }
        catch (JsonException) { return ApiError.Invalid("JSON inválido ou incompatível com o contrato do Radar.", "invalid_json"); }
        catch (InvalidDataException ex) { return ApiError.Invalid(ex.Message); }
        catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, missing); }
        catch (RadarConflictException ex) { return ApiError.Conflict("radar_conflict", ex.Message); }
    }
}
