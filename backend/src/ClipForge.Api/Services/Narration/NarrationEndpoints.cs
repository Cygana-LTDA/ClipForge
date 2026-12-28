using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Narration;

internal static class NarrationEndpoints
{
    internal static void MapNarrationEndpoints(this IEndpointRouteBuilder endpoints)
    {
        // wait=false is for a screen: the first verification of the weights takes longer than it waits for an answer.
        endpoints.MapGet("/api/narration-models", (bool? wait, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => wait == false ? service.PeekCatalogAsync(ct) : service.GetCatalogAsync(ct)));
        MapNarrationTestEndpoints(endpoints.MapGroup("/api/narration-tests"));
        var group = endpoints.MapGroup("/api/production-projects/{id:guid}/narration");
        group.MapGet("", (Guid id, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetAsync(id, ct)));
        group.MapGet("/revisions/{revisionId:guid}", (Guid id, Guid revisionId, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetRevisionAsync(id, revisionId, ct)));
        group.MapGet("/revisions/{revisionId:guid}/transcript", (Guid id, Guid revisionId, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetTranscriptAsync(id, revisionId, ct)));
        group.MapGet("/revisions/{revisionId:guid}/takes", (Guid id, Guid revisionId, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetTakesAsync(id, revisionId, ct)));
        group.MapGet("/revisions/{revisionId:guid}/spelling", (Guid id, Guid revisionId, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetSpellingAsync(id, revisionId, ct)));
        group.MapPost("/revisions/{revisionId:guid}/transcription",
            (Guid id, Guid revisionId, HttpRequest request, NarrationService service, JobQueue queue, CancellationToken ct) =>
                ProductionEditorialHttp.WriteAsync<TranscribeNarrationRequest, NarrationTranscriptStatus>(request,
                    async (input, key) =>
                    {
                        var status = await service.RequestTranscriptionAsync(id, revisionId, input, key, ct);
                        // Persisted before dispatch; a repeated request dispatches the same queued job again harmlessly.
                        if (status is { Status: Models.JobStatus.Queued, JobId: { } jobId })
                            queue.Enqueue(jobId);
                        return status;
                    }, ct))
            .Accepts<TranscribeNarrationRequest>("application/json");
        group.MapGet("/revisions/{revisionId:guid}/audio", (Guid id, Guid revisionId, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetAudioAsync(id, revisionId, null, ct), AudioResult));
        group.MapGet("/revisions/{revisionId:guid}/segments/{segmentId:guid}/audio",
            (Guid id, Guid revisionId, Guid segmentId, NarrationService service, CancellationToken ct) =>
                ProductionEditorialHttp.ReadAsync(() => service.GetAudioAsync(id, revisionId, segmentId, ct), AudioResult));
        group.MapPost("/profiles", (Guid id, HttpRequest request, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.WriteAsync<CreateNarrationProfileRequest, NarrationVoiceProfile>(request,
                (input, key) => service.CreateProfileAsync(id, input, key, ct), ct))
            .Accepts<CreateNarrationProfileRequest>("application/json");
        group.MapPost("/jobs", (Guid id, HttpRequest request, bool? dryRun, NarrationService service, JobQueue queue, CancellationToken ct) =>
            dryRun == true
                ? ProductionEditorialHttp.WithBodyAsync<EnqueueNarrationRequest>(request,
                    async input => Results.Ok(await service.PreviewJobAsync(id, input, ct)), ct)
                : ProductionEditorialHttp.WriteAsync<EnqueueNarrationRequest, NarrationJobDetail>(request,
                    async (input, key) =>
                    {
                        var job = await service.EnqueueAsync(id, input, key, ct);
                        // Persist before dispatch. An interrupted response can safely dispatch its queued receipt again.
                        if (job.Status == Models.JobStatus.Queued)
                            queue.Enqueue(job.Id);
                        return job;
                    }, ct))
            .Accepts<EnqueueNarrationRequest>("application/json");
        group.MapPost("/revisions/{revisionId:guid}/review",
            (Guid id, Guid revisionId, HttpRequest request, NarrationService service, CancellationToken ct) =>
                ProductionEditorialHttp.WriteAsync<ReviewNarrationRequest, NarrationState>(request,
                    (input, key) => service.ReviewAsync(id, revisionId, null, input, key, ct), ct))
            .Accepts<ReviewNarrationRequest>("application/json");
        group.MapPost("/revisions/{revisionId:guid}/segments/{segmentId:guid}/review",
            (Guid id, Guid revisionId, Guid segmentId, HttpRequest request, NarrationService service, CancellationToken ct) =>
                ProductionEditorialHttp.WriteAsync<ReviewNarrationRequest, NarrationState>(request,
                    (input, key) => service.ReviewAsync(id, revisionId, segmentId, input, key, ct), ct))
            .Accepts<ReviewNarrationRequest>("application/json");
    }

    /// <summary>Voice tests live outside every production (docs/index.html#narracao-teste).</summary>
    private static void MapNarrationTestEndpoints(RouteGroupBuilder tests)
    {
        tests.MapGet("", (NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.ListTestsAsync(ct)));
        tests.MapPost("", (HttpRequest request, NarrationService service, JobQueue queue, CancellationToken ct) =>
            ProductionEditorialHttp.WriteAsync<CreateNarrationTestRequest, NarrationTestDetail>(request,
                async (input, key) =>
                {
                    var test = await service.CreateTestAsync(input, key, ct);
                    if (test.Job.Status == Models.JobStatus.Queued)
                        queue.Enqueue(test.Job.Id);
                    return test;
                }, ct))
            .Accepts<CreateNarrationTestRequest>("application/json");
        tests.MapGet("/{testId:guid}", (Guid testId, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetTestAsync(testId, ct)));
        tests.MapDelete("/{testId:guid}", (Guid testId, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.DeleteTestAsync(testId, ct)));
        tests.MapGet("/{testId:guid}/audio", (Guid testId, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetTestAudioAsync(testId, null, ct), AudioResult));
        tests.MapGet("/{testId:guid}/segments/{number:int}/audio", (Guid testId, int number, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetTestAudioAsync(testId, number, ct), AudioResult));
        tests.MapGet("/{testId:guid}/transcript", (Guid testId, NarrationService service, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => service.GetTestTranscriptAsync(testId, ct)));
    }

    private static IResult AudioResult(NarrationAudioFile file) => Results.File(file.Path, "audio/wav",
        entityTag: new Microsoft.Net.Http.Headers.EntityTagHeaderValue($"\"{file.Sha256}\""), enableRangeProcessing: true);
}
