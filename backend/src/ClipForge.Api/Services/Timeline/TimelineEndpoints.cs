using System.Text.Json;
using ClipForge.Api.Services.Production;
using Microsoft.AspNetCore.Http.Features;
using Microsoft.Net.Http.Headers;

namespace ClipForge.Api.Services.Timeline;

internal static class TimelineEndpoints
{
    internal static void MapTimelineEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/production-projects/{id:guid}/timeline");
        group.MapGet("", (Guid id, TimelineService timeline, CancellationToken ct) => ProductionEditorialHttp.ReadAsync(() => timeline.GetAsync(id, ct)));
        group.MapGet("/template", (Guid id, TimelineService timeline, CancellationToken ct) => ProductionEditorialHttp.ReadAsync(() => timeline.GetTemplateAsync(id, ct)));
        group.MapGet("/revisions/{revisionId:guid}", (Guid id, Guid revisionId, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => timeline.GetRevisionAsync(id, revisionId, ct)));
        group.MapGet("/revisions/{revisionId:guid}/document", (Guid id, Guid revisionId, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(async () => (await timeline.GetRevisionAsync(id, revisionId, ct)).Document,
                document => ProductionEditorialHttp.ExportJson(document, $"clipforge-timeline-{revisionId:N}.json")));
        group.MapGet("/outputs/{outputId:guid}/video", (Guid id, Guid outputId, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => timeline.ReadVideoAsync(id, outputId, ct),
                file => Results.File(file.AbsolutePath, "video/mp4", entityTag: new EntityTagHeaderValue($"\"{file.Sha256}\""), enableRangeProcessing: true)));
        group.MapPost("/revisions", (Guid id, HttpRequest request, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.WriteAsync<CreateTimelineRevisionRequest, TimelineRevisionDetail>(request,
                (input, key) => timeline.CreateRevisionAsync(id, input, key, ct), ct)).Accepts<CreateTimelineRevisionRequest>("application/json");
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
                }, ct)).Accepts<EnqueueTimelineJobRequest>("application/json");
        group.MapPost("/outputs/{outputId:guid}/review", (Guid id, Guid outputId, HttpRequest request, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.WriteAsync<ReviewTimelineOutputRequest, TimelineOutputDetail>(request,
                (input, key) => timeline.ReviewOutputAsync(id, outputId, input, key, ct), ct)).Accepts<ReviewTimelineOutputRequest>("application/json");
        group.MapPost("/music", (Guid id, HttpRequest request, TimelineService timeline, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => ImportMusicAsync(id, request, timeline, ct)));
    }

    private static async Task<TimelineMusicAssetDetail> ImportMusicAsync(Guid id, HttpRequest request, TimelineService service, CancellationToken ct)
    {
        if (!request.Headers.TryGetValue("Idempotency-Key", out var keys) || keys.Count != 1 || !ProductionProjectService.IsIdentifier(keys[0]))
            throw new ProductionRequestException(400, "invalid_idempotency_key", "Informe um único Idempotency-Key válido de até 128 caracteres.");
        if (!request.HasFormContentType || request.ContentType?.StartsWith("multipart/form-data", StringComparison.OrdinalIgnoreCase) != true)
            throw new ProductionRequestException(415, "invalid_timeline_music_type", "Envie multipart/form-data com file e metadata.");
        const long limit = TimelineService.MaximumMusicBytes + 64 * 1024;
        if (request.ContentLength > limit)
            throw new ProductionRequestException(413, "music_file_too_large", "O arquivo musical não pode exceder 96 MiB.");
        if (request.HttpContext.Features.Get<IHttpMaxRequestBodySizeFeature>() is { IsReadOnly: false } feature)
            feature.MaxRequestBodySize = limit;

        IFormCollection form;
        try { form = await request.ReadFormAsync(ct); }
        catch (BadHttpRequestException error) when (error.StatusCode == 413)
        { throw new ProductionRequestException(413, "music_file_too_large", "O arquivo musical não pode exceder 96 MiB."); }
        catch (InvalidDataException)
        { throw new ProductionRequestException(400, "invalid_timeline_music_form", "Envie um multipart válido com file e metadata."); }
        if (form.Count != 1 || form.Files.Count != 1 || form.Files.GetFile("file") is not { } file
            || !form.TryGetValue("metadata", out var fields) || fields.Count != 1 || fields[0] is not { Length: > 0 and <= 8192 } metadata)
            throw new ProductionRequestException(400, "invalid_timeline_music_form", "Envie um campo file e um campo metadata JSON.");
        if (file.Length > TimelineService.MaximumMusicBytes)
            throw new ProductionRequestException(413, "music_file_too_large", "O arquivo musical não pode exceder 96 MiB.");
        ImportTimelineMusicRequest? input;
        try { input = JsonSerializer.Deserialize<ImportTimelineMusicRequest>(metadata, ProductionJson.Options); }
        catch (JsonException)
        { throw new ProductionRequestException(400, "invalid_timeline_music_metadata", "Envie os metadados como um objeto JSON válido."); }
        if (input is null)
            throw new ProductionRequestException(400, "invalid_timeline_music_metadata", "Informe os metadados de música.");
        await using var audio = file.OpenReadStream();
        return await service.ImportMusicAsync(id, input, audio, keys[0]!, ct);
    }
}
