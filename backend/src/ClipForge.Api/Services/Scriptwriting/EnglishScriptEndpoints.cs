
namespace ClipForge.Api.Services.Scriptwriting;

internal static class EnglishScriptEndpoints
{
    public static void MapEnglishScriptEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/production-projects/{id:guid}/script");
        group.MapGet("", (Guid id, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => scripts.GetAsync(id, ct)))
            .WithSummary("Lê o roteiro da produção: revisão atual, decisões e duração estimada. Serve para inglês e português.");
        group.MapGet("/package", (Guid id, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => scripts.ExportPackageAsync(id, ct),
                package => ProductionEditorialHttp.ExportJson(package, $"script-package-{id:D}.json")))
            .WithSummary("Exporta o briefing e a pesquisa aprovados para um GPT ou Claude escrever o roteiro.");
        group.MapGet("/revisions/{revisionId:guid}", (Guid id, Guid revisionId, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => scripts.GetRevisionAsync(id, revisionId, ct)))
            .WithSummary("Lê uma revisão do roteiro.");
        group.MapPost("/imports/preview", (Guid id, HttpRequest request, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.WithBodyAsync<EnglishScriptImport>(request,
                async input => Results.Ok(await scripts.PreviewAsync(id, input, ct)), ct))
            .WithSummary("Confere um roteiro e estima a duração antes de importar. Não grava nada.")
            .Accepts<EnglishScriptImport>("application/json");
        group.MapPost("/imports/apply", (Guid id, HttpRequest request, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.WriteAsync<EnglishScriptImport, EnglishScriptMutation>(request,
                (input, key) => scripts.ImportAsync(id, input, key, ct), ct))
            .WithSummary("Grava um roteiro escrito por um GPT ou Claude como revisão nova.")
            .Accepts<EnglishScriptImport>("application/json");
        group.MapPost("/revisions/{revisionId:guid}/review",
            (Guid id, Guid revisionId, HttpRequest request, EnglishScriptService scripts, CancellationToken ct) =>
                ProductionEditorialHttp.WriteAsync<ReviewEnglishScriptRequest, EnglishScriptMutation>(request,
                    (input, key) => scripts.ReviewAsync(id, revisionId, input, key, ct), ct))
            .WithSummary("Grava a decisão de uma pessoa sobre o roteiro. Agente não deve chamar: peça a decisão à pessoa.")
            .Accepts<ReviewEnglishScriptRequest>("application/json");
    }
}
