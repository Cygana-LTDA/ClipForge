
namespace ClipForge.Api.Services.Research;

internal static class ResearchDossierEndpoints
{
    internal static void MapResearchDossierEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/production-projects/{id:guid}/research");
        group.MapGet("", (Guid id, ResearchDossierService research, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => research.GetAsync(id, ct)))
            .WithSummary("Lê a pesquisa da produção: dossiê atual, fontes, afirmações e decisões.");
        group.MapGet("/package", (Guid id, ResearchDossierService research, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => research.ExportAsync(id, ct),
                package => ProductionEditorialHttp.ExportJson(package, $"research-{id:D}.json")))
            .WithSummary("Exporta o briefing e o dossiê atual para um GPT ou Claude fazer a pesquisa.");
        group.MapGet("/revisions/{revisionId:guid}", (Guid id, Guid revisionId, ResearchDossierService research, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => research.GetRevisionAsync(id, revisionId, ct)))
            .WithSummary("Lê uma revisão do dossiê de pesquisa.");
        group.MapPost("/imports", (Guid id, HttpRequest request, bool? dryRun, ResearchDossierService research, CancellationToken ct) =>
            dryRun == true
                ? ProductionEditorialHttp.WithBodyAsync<ImportResearchDossierRequest>(request,
                    async input => Results.Ok(await research.PreviewImportAsync(id, input, ct)), ct)
                : ProductionEditorialHttp.WriteAsync<ImportResearchDossierRequest, ResearchDossierDetail>(request,
                    (input, key) => research.ImportAsync(id, input, key, ct), ct))
            .WithSummary("Grava um dossiê de pesquisa como revisão nova. Com dryRun, só confere. Não pesquisa nada.")
            .Accepts<ImportResearchDossierRequest>("application/json");
        group.MapPost("/revisions/{revisionId:guid}/review",
            (Guid id, Guid revisionId, HttpRequest request, ResearchDossierService research, CancellationToken ct) =>
                ProductionEditorialHttp.WriteAsync<ReviewResearchDossierRequest, ResearchDossierDetail>(request,
                    (input, key) => research.ReviewAsync(id, revisionId, input, key, ct), ct))
            .WithSummary("Grava a decisão de uma pessoa sobre os fatos do dossiê. Agente não deve chamar: peça a decisão à pessoa.")
            .Accepts<ReviewResearchDossierRequest>("application/json");
    }
}
