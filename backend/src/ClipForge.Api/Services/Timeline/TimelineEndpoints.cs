using Microsoft.Net.Http.Headers;

namespace ClipForge.Api.Services.Timeline;

internal static class TimelineEndpoints
{
    internal static void MapTimelineEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/production-projects/{id:guid}/timeline");
        group.MapGet("", (Guid id, TimelineService timeline, CancellationToken ct) => ProductionEditorialHttp.ReadAsync(() => timeline.GetAsync(id, ct)))
            .WithSummary("Lê a montagem da produção: revisões, trabalhos, vídeos prontos e decisões.");
        group.MapGet("/template", (Guid id, TimelineService timeline, CancellationToken ct) => ProductionEditorialHttp.ReadAsync(() => timeline.GetTemplateAsync(id, ct)))
            .WithSummary("Propõe uma montagem inicial com a narração e as imagens escolhidas. Não grava.");
        group.MapGet("/revisions/{revisionId:guid}", (Guid id, Guid revisionId, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => timeline.GetRevisionAsync(id, revisionId, ct)))
            .WithSummary("Lê uma revisão da montagem, com os dados e o documento.");
        group.MapGet("/revisions/{revisionId:guid}/document", (Guid id, Guid revisionId, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(async () => (await timeline.GetRevisionAsync(id, revisionId, ct)).Document,
                document => ProductionEditorialHttp.ExportJson(document, $"clipforge-timeline-{revisionId:N}.json")))
            .WithSummary("Baixa só o documento da montagem, em JSON.");
        group.MapGet("/outputs/{outputId:guid}/video", (Guid id, Guid outputId, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => timeline.ReadVideoAsync(id, outputId, ct),
                file => Results.File(file.AbsolutePath, "video/mp4", entityTag: new EntityTagHeaderValue($"\"{file.Sha256}\""), enableRangeProcessing: true)))
            .WithSummary("Devolve o MP4 de uma prévia ou de um final da montagem.");
        group.MapPost("/revisions", (Guid id, HttpRequest request, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.WriteAsync<CreateTimelineRevisionRequest, TimelineRevisionDetail>(request,
                (input, key) => timeline.CreateRevisionAsync(id, input, key, ct), ct))
            .WithSummary("Salva o documento da montagem como revisão nova e atual. Não renderiza.").Accepts<CreateTimelineRevisionRequest>("application/json");
        group.MapPost("/jobs", (Guid id, HttpRequest request, bool? dryRun, TimelineService timeline, JobQueue queue, CancellationToken ct) =>
            dryRun == true
                ? ProductionEditorialHttp.WithBodyAsync<EnqueueTimelineJobRequest>(request,
                    async input => Results.Ok(await timeline.PreviewJobAsync(id, input, ct)), ct)
                : ProductionEditorialHttp.WriteAsync<EnqueueTimelineJobRequest, TimelineJobDetail>(request, async (input, key) =>
                {
                    var job = await timeline.EnqueueAsync(id, input, key, ct);
                    // The write transaction has committed before dispatch. Replays after a crash can safely requeue the original job.
                    if (job.Status == Models.JobStatus.Queued)
                        queue.Enqueue(job.Id);
                    return job;
                }, ct))
            .WithSummary("Pede o render da montagem, como prévia ou final. Com dryRun, só confere.").Accepts<EnqueueTimelineJobRequest>("application/json");
        group.MapPost("/outputs/{outputId:guid}/review", (Guid id, Guid outputId, HttpRequest request, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.WriteAsync<ReviewTimelineOutputRequest, TimelineOutputDetail>(request,
                (input, key) => timeline.ReviewOutputAsync(id, outputId, input, key, ct), ct))
            .WithSummary("Grava a decisão de uma pessoa sobre o vídeo final. Não publica. Agente não deve chamar: peça a decisão à pessoa.").Accepts<ReviewTimelineOutputRequest>("application/json");
        group.MapPost("/music", () => ApiError.Result(StatusCodes.Status410Gone, "timeline_music_retired",
            "A timeline narrativa não recebe novas faixas. Revisões e saídas históricas continuam disponíveis."))
            .WithSummary("Desligada: sempre recusa. A montagem narrativa não recebe mais música.");
    }
}
