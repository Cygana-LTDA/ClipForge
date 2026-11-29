using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Scriptwriting;

internal static class EnglishScriptEndpoints
{
    public static void MapEnglishScriptEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/production-projects/{id:guid}/script");
        group.MapGet("", (Guid id, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => scripts.GetAsync(id, ct)));
        group.MapGet("/package", (Guid id, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => scripts.ExportPackageAsync(id, ct),
                package => ProductionEditorialHttp.ExportJson(package, $"script-package-{id:D}.json")));
        group.MapGet("/revisions/{revisionId:guid}", (Guid id, Guid revisionId, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => scripts.GetRevisionAsync(id, revisionId, ct)));
        group.MapPost("/imports/preview", (Guid id, HttpRequest request, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.WithBodyAsync<EnglishScriptImport>(request,
                async input => Results.Ok(await scripts.PreviewAsync(id, input, ct)), ct))
            .Accepts<EnglishScriptImport>("application/json");
        group.MapPost("/imports/apply", (Guid id, HttpRequest request, EnglishScriptService scripts, CancellationToken ct) =>
            ProductionEditorialHttp.WriteAsync<EnglishScriptImport, EnglishScriptMutation>(request,
                (input, key) => scripts.ImportAsync(id, input, key, ct), ct))
            .Accepts<EnglishScriptImport>("application/json");
        group.MapPost("/revisions/{revisionId:guid}/review",
            (Guid id, Guid revisionId, HttpRequest request, EnglishScriptService scripts, CancellationToken ct) =>
                ProductionEditorialHttp.WriteAsync<ReviewEnglishScriptRequest, EnglishScriptMutation>(request,
                    (input, key) => scripts.ReviewAsync(id, revisionId, input, key, ct), ct))
            .Accepts<ReviewEnglishScriptRequest>("application/json");
    }
}
