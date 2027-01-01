
namespace ClipForge.Api.Services.Publication;

internal static class PublicationEndpoints
{
    internal static IServiceCollection AddProductionPublication(this IServiceCollection services) => services
        .AddSingleton<PublicationArchive>().AddSingleton<PublicationService>();

    internal static IEndpointRouteBuilder MapProductionPublication(this IEndpointRouteBuilder routes)
    {
        var group = routes.MapGroup("/api/production-projects/{id:guid}/publication");
        group.MapGet("", (Guid id, PublicationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetAsync(id, ct)))
            .WithSummary("Lê o pacote editorial da produção: título, descrição, capítulos, decisões e o que falta. Não publica nada.");
        group.MapGet("/proposals", (Guid id, PublicationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetProposalsAsync(id, ct)))
            .WithSummary("Sugere textos de publicação a partir do roteiro e mostra as fontes e os créditos. Não grava.");
        group.MapGet("/revisions/{revisionId:guid}", (Guid id, Guid revisionId, PublicationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetRevisionAsync(id, revisionId, ct)))
            .WithSummary("Lê uma revisão dos textos de publicação.");
        group.MapGet("/revisions/{revisionId:guid}/thumbnail/{outputId:guid}.png",
            (Guid id, Guid revisionId, Guid outputId, PublicationService service, CancellationToken ct) =>
                ProductionEditorialHttp.ReadAsync(() => service.GetThumbnailAsync(id, revisionId, outputId, ct),
                    bytes => Results.File(bytes, "image/png")))
            .WithSummary("Desenha a capa proposta na revisão, tirada do vídeo final aprovado.");
        group.MapGet("/outputs/{outputId:guid}/provenance", (Guid id, Guid outputId, PublicationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetProvenanceAsync(id, outputId, ct)))
            .WithSummary("Lê de onde veio tudo o que está no vídeo final aprovado: fontes, imagens, vozes e licenças.");
        group.MapGet("/packages/{packageId:guid}", (Guid id, Guid packageId, PublicationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetPackageAsync(id, packageId, ct)))
            .WithSummary("Lê a lista do que há dentro de um pacote de publicação.");
        group.MapGet("/packages/{packageId:guid}/download", (Guid id, Guid packageId, PublicationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.OpenPackageAsync(id, packageId, ct),
                stream => Results.File(stream, "application/zip", $"clipforge-publication-{packageId:D}.zip", enableRangeProcessing: true)))
            .WithSummary("Baixa o ZIP de um pacote de publicação.");

        group.MapPost("/revisions", (Guid id, bool? dryRun, HttpRequest request, PublicationService service, CancellationToken ct) =>
            dryRun == true ? ProductionEditorialHttp.WithBodyAsync<CreatePublicationRevisionRequest>(request,
                    async input => Results.Ok(await service.PreviewRevisionAsync(id, input, ct)), ct)
                : ProductionEditorialHttp.WriteAsync<CreatePublicationRevisionRequest, PublicationRevisionMutation>(request,
                    (input, key) => service.CreateRevisionAsync(id, input, key, ct), ct))
            .WithSummary("Salva título, descrição, capítulos e capa como revisão nova. Com dryRun, só confere.")
            .Accepts<CreatePublicationRevisionRequest>("application/json");
        group.MapPost("/revisions/{revisionId:guid}/review",
            (Guid id, Guid revisionId, HttpRequest request, PublicationService service, CancellationToken ct) =>
                ProductionEditorialHttp.WriteAsync<ReviewPublicationRevisionRequest, PublicationRevisionMutation>(request,
                    (input, key) => service.ReviewAsync(id, revisionId, input, key, ct), ct))
            .WithSummary("Grava a decisão de uma pessoa sobre os textos de publicação. Não publica. Agente não deve chamar: peça a decisão à pessoa.")
            .Accepts<ReviewPublicationRevisionRequest>("application/json");
        group.MapPost("/packages", (Guid id, bool? dryRun, HttpRequest request, PublicationService service, CancellationToken ct) =>
            dryRun == true ? ProductionEditorialHttp.WithBodyAsync<ExportPublicationPackageRequest>(request,
                    async input => Results.Ok(await service.PreviewPackageAsync(id, input, ct)), ct)
                : ProductionEditorialHttp.WriteAsync<ExportPublicationPackageRequest, PublicationPackageMutation>(request,
                    (input, key) => service.ExportPackageAsync(id, input, key, ct), ct))
            .WithSummary("Monta o ZIP para o usuário publicar à mão. Com dryRun, só confere. Não publica.")
            .Accepts<ExportPublicationPackageRequest>("application/json");
        return routes;
    }
}
