using System.Text.Json;
using ClipForge.Core.Editing;
using ClipForge.Api.Models;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Net.Http.Headers;
using TranscriptValidationException = ClipForge.Core.Transcripts.TranscriptValidationException;

namespace ClipForge.Api.Services.Editing;

public static partial class SequenceEndpoints
{
    public static void MapEditingSequences(this WebApplication app)
    {
        var group = app.MapGroup("/api/projects/{projectId:guid}/sequence");
        var broll = group.MapGroup("/broll-assets");
        broll.MapGet("", (Guid projectId, SequenceBrollAssets service, CancellationToken ct) =>
            RunAsync(() => service.ListAsync(projectId, ct)));
        broll.MapPost("", (Guid projectId, HttpRequest request, SequenceBrollAssets service, CancellationToken ct) =>
            RunAsync(() => service.ImportAsync(projectId, request, ct)))
            .WithMetadata(new RequestSizeLimitAttribute(VisualAssets.VisualAssetStorage.MaximumBytes + 64 * 1024));
        broll.MapGet("/{assetId}/content", (Guid projectId, string assetId, SequenceBrollAssets service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, contentType) = await service.OpenContentAsync(projectId, assetId, ct);
                return Results.File(stream, contentType, enableRangeProcessing: true);
            }));
        var music = group.MapGroup("/music-assets");
        music.MapGet("", (Guid projectId, SequenceMusicAssets service, CancellationToken ct) =>
            RunAsync(() => service.ListAsync(projectId, ct)));
        music.MapPost("", (Guid projectId, HttpRequest request, SequenceMusicAssets service, CancellationToken ct) =>
            RunAsync(() => service.ImportAsync(projectId, request, ct)))
            .WithMetadata(new RequestSizeLimitAttribute(VisualAssets.VisualAssetStorage.MaximumBytes + 64 * 1024));
        music.MapGet("/{assetId}/content", (Guid projectId, string assetId, SequenceMusicAssets service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, contentType) = await service.OpenContentAsync(projectId, assetId, ct);
                return Results.File(stream, contentType, enableRangeProcessing: true);
            }));
        group.MapGet("", (Guid projectId, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.GetStateAsync(projectId, ct)));
        group.MapGet("/revisions/{revisionId:guid}", (Guid projectId, Guid revisionId, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.GetRevisionAsync(projectId, revisionId, ct)));
        group.MapPost("/revisions", (Guid projectId, SaveSequenceRequest input, HttpRequest request, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.SaveAsync(projectId, input, ct, EditorActivityService.ClientOf(request))));
        group.MapPut("/current", (Guid projectId, SelectSequenceRequest input, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.SelectAsync(projectId, input, ct)));

        group.MapGet("/capabilities", (IConfiguration configuration, VoiceCleaner cleaner) =>
            Results.Ok(SequenceAssemblyContract.Capabilities(SequenceAudioDeliveryProfile.Local(configuration), cleaner.Installed,
                SequenceAudioDeliveryProfile.Local(configuration, ClipForge.Core.FrameFormat.Horizontal.Name))));
        group.MapGet("/revisions/{revisionId:guid}/transcripts",
            (Guid projectId, Guid revisionId, SequenceService service, CancellationToken ct) =>
                RunAsync(() => service.GetAssemblyTranscriptsAsync(projectId, revisionId, ct)));
        group.MapGet("/revisions/{revisionId:guid}/transcripts/{transcriptId:guid}/words",
            (Guid projectId, Guid revisionId, Guid transcriptId, int? startIndex, int? count, SequenceService service, CancellationToken ct) =>
                RunAsync(() => service.GetAssemblyWordsAsync(projectId, revisionId, transcriptId, startIndex ?? 0, count ?? 50, ct)));
        group.MapGet("/revisions/{revisionId:guid}/review-context",
            (Guid projectId, Guid revisionId, long? startFrame, long? endFrame, Guid? baseRevisionId, Guid? transcriptId,
                Guid? jobId, SequenceReviewService reviews, SequenceService sequences, CancellationToken ct) =>
                RunAsync(() => reviews.ReadContextAsync(projectId, revisionId,
                    new(startFrame, endFrame, baseRevisionId, transcriptId, jobId), sequences, ct)));
        group.MapGet("/revisions/{revisionId:guid}/export-estimate", (Guid projectId, Guid revisionId, SequenceService service, SequenceReviewService reviews, CancellationToken ct) =>
            RunAsync(async () => await reviews.ExportEstimateAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ct)));
        group.MapGet("/revisions/{revisionId:guid}/segments/{segmentId:guid}/caption-background",
            (Guid projectId, Guid revisionId, Guid segmentId, SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunResultAsync(async () =>
                Results.File(await reviews.CaptionBackgroundAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, segmentId, ct), "image/jpeg")));
        group.MapGet("/revisions/{revisionId:guid}/segments/{segmentId:guid}/color/frame",
            (Guid projectId, Guid revisionId, Guid segmentId, long frame, bool? final, SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunResultAsync(async () =>
            {
                var document = (await service.GetRevisionAsync(projectId, revisionId, ct)).Document;
                return Results.File(final == true ? await reviews.FinalColorFrameAsync(document, segmentId, frame, null, ct)
                    : await reviews.ColorFrameAsync(document, segmentId, frame, null, null, ct), "image/png");
            }));
        group.MapPost("/revisions/{revisionId:guid}/segments/{segmentId:guid}/color/frame", (Guid projectId, Guid revisionId, Guid segmentId, long frame, long? clock,
            bool? final, JsonElement grade, SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunResultAsync(async () =>
            {
                if (final == true && clock is not null) throw new ArgumentException("clock: com final=true, o relógio é o do trecho naquele quadro. Tire clock.");
                var document = (await service.GetRevisionAsync(projectId, revisionId, ct)).Document;
                var chosen = SequenceColorPreview.ReadBoth(grade);
                return Results.File(final == true ? await reviews.FinalColorFrameAsync(document, segmentId, frame, chosen, ct)
                    : await reviews.ColorFrameAsync(document, segmentId, frame, chosen.Segment, clock, ct, chosen.Sequence), "image/png");
            }))
            // Two grades, each as large as one may be.
            .WithMetadata(new RequestSizeLimitAttribute(2 * GradeBytes));
        group.MapPost("/revisions/{revisionId:guid}/segments/{segmentId:guid}/color/mask", (Guid projectId, Guid revisionId, Guid segmentId, long frame, string layer, long? clock,
            JsonElement grade, SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunResultAsync(async () =>
                Results.File(await reviews.MaskFrameAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, segmentId, frame,
                    SequenceColorPreview.Read(grade), layer, clock, ct), "image/png")))
            .WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        MapSequenceColor(group);
        MapColorProposals(group);
        app.MapColorLibrary();
        group.MapPost("/color/white", (Guid projectId, JsonElement input, SequenceReviewService reviews, CancellationToken ct) => RunAsync(() => reviews.ColorWhiteAsync(projectId, input, ct)))
            .WithMetadata(new RequestSizeLimitAttribute(196_608));
        group.MapPost("/operations/preview", (Guid projectId, JsonElement input, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.AssembleAsync(projectId, SequenceAssemblyContract.Parse(input), dryRun: true, ct)))
            .WithMetadata(new RequestSizeLimitAttribute(196_608));
        group.MapPost("/operations/preview/zoom/{operationIndex:int}", (Guid projectId, int operationIndex, JsonElement input,
            SequenceService service, SequenceReviewService reviews, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                if (operationIndex is < 0 or >= SequenceAssembler.MaxOperations)
                    throw new ArgumentException("O índice da operação está fora dos limites de um lote.");
                var result = await service.AssembleAsync(projectId, SequenceAssemblyContract.Parse(input), dryRun: true, ct);
                var sample = result.ZoomPreviews?.SingleOrDefault(preview => preview.OperationIndex == operationIndex)
                    ?? throw new AssemblyOperationException(operationIndex, "O lote não tem quadros para este zoom.");
                return Results.File(await reviews.RenderZoomPreviewAsync(result.Document, sample.Frames, ct), "image/png");
            })).WithMetadata(new RequestSizeLimitAttribute(196_608));
        group.MapPost("/operations/preview/caption/{operationIndex:int}", (Guid projectId, int operationIndex, long? frame,
            JsonElement input, SequenceService service, SequenceReviewService reviews, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                if (operationIndex is < 0 or >= SequenceAssembler.MaxOperations)
                    throw new ArgumentException("O índice da operação está fora dos limites de um lote.");
                var request = SequenceAssemblyContract.Parse(input);
                var result = await service.AssembleAsync(projectId, request, dryRun: true, ct);
                var sample = result.CaptionPreviews?.SingleOrDefault(preview => preview.OperationIndex == operationIndex)
                    ?? throw new AssemblyOperationException(operationIndex, "O lote não tem quadros comparáveis para esta legenda.");
                var selected = frame ?? sample.StartFrame + (sample.EndFrame - sample.StartFrame) / 2;
                if (selected < sample.StartFrame || selected >= sample.EndFrame)
                    throw new AssemblyOperationException(operationIndex, "Escolha um quadro dentro do intervalo comparável da legenda.");
                var basis = await service.GetRevisionAsync(projectId, request.ExpectedCurrentRevisionId, ct);
                return Results.File(await reviews.RenderCaptionPreviewAsync(basis.Document, result.Document, selected, ct), "image/png");
            })).WithMetadata(new RequestSizeLimitAttribute(196_608));
        group.MapPost("/operations/apply", (Guid projectId, JsonElement input, HttpRequest request, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.AssembleAsync(projectId, SequenceAssemblyContract.Parse(input), dryRun: false, ct,
                EditorActivityService.ClientOf(request))))
            .WithMetadata(new RequestSizeLimitAttribute(196_608));
        group.MapPost("/montage/preview", (Guid projectId, JsonElement input, SequenceService service, SequenceReviewService reviews, CancellationToken ct) =>
            RunAsync(async () => await reviews.WithContrastAsync(await service.MontageAsync(projectId, SequenceMontageContract.Parse(input), dryRun: true, ct), ct)))
            .WithMetadata(new RequestSizeLimitAttribute(SequenceMontageContract.MaxBytes));
        group.MapPost("/montage/preview/frame", (Guid projectId, long frame, JsonElement input, SequenceService service, SequenceReviewService reviews,
            CancellationToken ct) => RunResultAsync(async () =>
            {
                var result = await service.MontageAsync(projectId, SequenceMontageContract.Parse(input), dryRun: true, ct);
                return Results.File(await reviews.FinishedFrameAsync(result.Document, frame, ct), "image/png");
            })).WithMetadata(new RequestSizeLimitAttribute(SequenceMontageContract.MaxBytes));
        group.MapPost("/montage/apply", (Guid projectId, JsonElement input, HttpRequest request, SequenceService service, SequenceReviewService reviews, CancellationToken ct) =>
            RunAsync(async () => await reviews.WithContrastAsync(await service.MontageAsync(projectId, SequenceMontageContract.Parse(input), dryRun: false, ct,
                EditorActivityService.ClientOf(request)), ct)))
            .WithMetadata(new RequestSizeLimitAttribute(SequenceMontageContract.MaxBytes));
        group.MapPost("/operations/preview/broll/{insertionId:guid}", (Guid projectId, Guid insertionId, JsonElement input,
            SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunResultAsync(async () =>
            {
                var result = await service.AssembleAsync(projectId, SequenceAssemblyContract.Parse(input), dryRun: true, ct);
                var item = result.Document.Broll?.Items.SingleOrDefault(item => item.Id == insertionId)
                    ?? throw new KeyNotFoundException("Inserção de B-roll ausente na proposta.");
                return Results.File(await reviews.RenderBrollPreviewAsync(result.Document, item, ct), "image/png");
            })).WithMetadata(new RequestSizeLimitAttribute(196_608));

        group.MapPost("/operations/preview/graphics/{itemId:guid}", (Guid projectId, Guid itemId, JsonElement input,
            SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunResultAsync(async () =>
            {
                var result = await service.AssembleAsync(projectId, SequenceAssemblyContract.Parse(input), dryRun: true, ct);
                var item = result.Document.Graphics?.Items.SingleOrDefault(item => item.Id == itemId)
                    ?? throw new KeyNotFoundException("Item de gráfico ausente na proposta.");
                return Results.File(await reviews.RenderGraphicsPreviewAsync(result.Document, item, ct), "image/png");
            })).WithMetadata(new RequestSizeLimitAttribute(196_608));
        var reviews = group.MapGroup("/revisions/{revisionId:guid}/reviews");
        reviews.MapPost("", async (Guid projectId, Guid revisionId, JsonElement input,
            SequenceReviewService service, JobQueue queue, CancellationToken ct) =>
        {
            return await RunResultAsync(async () =>
            {
                var job = await service.ScheduleAsync(projectId, revisionId, SequenceReviewRequest.Parse(input), ct);
                if (job.Status == JobStatus.Queued) queue.Enqueue(job.Id);
                return Results.Accepted($"/api/projects/{projectId}/sequence/revisions/{revisionId}/reviews/{job.Id}", job);
            });
        });
        reviews.MapGet("", (Guid projectId, Guid revisionId, SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.ListAsync(projectId, revisionId, ct)));
        reviews.MapGet("/{jobId:guid}", (Guid projectId, Guid revisionId, Guid jobId, SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.ReadAsync(projectId, revisionId, jobId, ct)));
        reviews.MapGet("/{jobId:guid}/wait", (Guid projectId, Guid revisionId, Guid jobId, string? afterStatus, int? afterProgress,
            int? timeoutSeconds, SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.WaitAsync(projectId, revisionId, jobId, afterStatus, afterProgress, timeoutSeconds ?? 20, ct)));
        var alerts = reviews.MapGroup("/{jobId:guid}/alerts");
        alerts.MapGet("", (Guid projectId, Guid revisionId, Guid jobId, SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.ListAlertsAsync(projectId, revisionId, jobId, ct)));
        alerts.MapGet("/{alertId}", (Guid projectId, Guid revisionId, Guid jobId, string alertId,
            SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.ReadAlertAsync(projectId, revisionId, jobId, alertId, ct)));
        alerts.MapPost("/{alertId}/decisions", (Guid projectId, Guid revisionId, Guid jobId, string alertId, JsonElement input,
            SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.DecideAsync(projectId, revisionId, jobId, alertId, SequenceAlertDecisionRequest.Parse(input), ct)));
        alerts.MapGet("/{alertId}/frames/{frame:long}", (Guid projectId, Guid revisionId, Guid jobId, string alertId, long frame,
            SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, evidence) = await service.OpenAlertFrameAsync(projectId, revisionId, jobId, alertId, frame, ct);
                return Results.File(stream, "image/png", enableRangeProcessing: true,
                    entityTag: new EntityTagHeaderValue($"\"{evidence.Sha256}\""));
            }));
        reviews.MapGet("/{jobId:guid}/artifact", (Guid projectId, Guid revisionId, Guid jobId, bool? download,
            SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, receipt) = await service.OpenAsync(projectId, revisionId, jobId, ct);
                var name = download == true || receipt.Spec.Mode == "export" ? receipt.Artifact.Name : null;
                return Results.File(stream, receipt.Artifact.ContentType, name,
                    enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{receipt.Artifact.Sha256}\""));
            }));
        reviews.MapGet("/{jobId:guid}/audio-recovery/{side}", (Guid projectId, Guid revisionId, Guid jobId, string side,
            bool? download, SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, artifact) = await service.OpenAudioRecoveryAsync(projectId, revisionId, jobId, side, ct);
                return Results.File(stream, artifact.ContentType, download == true ? artifact.Name : null,
                    enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{artifact.Sha256}\""));
            }));
        reviews.MapGet("/{jobId:guid}/voice-comparison/{side}", (Guid projectId, Guid revisionId, Guid jobId, string side,
            bool? download, SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, artifact) = await service.OpenVoiceComparisonAsync(projectId, revisionId, jobId, side, ct);
                return Results.File(stream, artifact.ContentType, download == true ? artifact.Name : null,
                    enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{artifact.Sha256}\""));
            }));
        reviews.MapGet("/{jobId:guid}/reframing/frames/{frame:long}/{side}", (Guid projectId, Guid revisionId, Guid jobId,
            long frame, string side, SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, artifact) = await service.OpenReframeEvidenceAsync(projectId, revisionId, jobId, frame, side, ct);
                return Results.File(stream, artifact.ContentType, enableRangeProcessing: true,
                    entityTag: new EntityTagHeaderValue($"\"{artifact.Sha256}\""));
            }));
        foreach (var mode in new[] { SequenceReviewRequest.AudioLevelMode, SequenceReviewRequest.PauseMode })
            reviews.MapGet($"/{{jobId:guid}}/{mode}/{{side}}", (Guid projectId, Guid revisionId, Guid jobId,
                string side, bool? download, SequenceReviewService service, CancellationToken ct) =>
                RunResultAsync(async () =>
                {
                    var (stream, artifact) = await service.OpenAudioFinishingAsync(projectId, revisionId, jobId, mode, side, ct);
                    return Results.File(stream, artifact.ContentType, download == true ? artifact.Name : null,
                        enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{artifact.Sha256}\""));
                }));
        var variants = group.MapGroup("/revisions/{revisionId:guid}/variants");
        variants.MapPost("/preview", (Guid projectId, Guid revisionId, JsonElement input, SequenceAccountVariantService service,
            CancellationToken ct) => RunAsync(() => service.PreviewAsync(projectId, revisionId, SequenceVariantRequest.Parse(input, confirm: false), ct)));
        variants.MapPost("", (Guid projectId, Guid revisionId, JsonElement input, SequenceAccountVariantService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var result = await service.CreateAsync(projectId, revisionId, SequenceVariantRequest.Parse(input, confirm: true), ct);
                return result.Replayed ? Results.Ok(result) : Results.Created(
                    $"/api/projects/{projectId}/sequence/revisions/{revisionId}/variants/{result.Manifest.Id}", result);
            }));
        variants.MapGet("", (Guid projectId, Guid revisionId, int? offset, int? limit, SequenceAccountVariantService service, CancellationToken ct) =>
            RunAsync(() => service.ListAsync(projectId, revisionId, offset ?? 0, limit ?? 30, ct)));
        variants.MapGet("/{id:guid}", (Guid projectId, Guid revisionId, Guid id, SequenceAccountVariantService service, CancellationToken ct) =>
            RunAsync(() => service.ReadAsync(projectId, revisionId, id, ct)));
        variants.MapGet("/{id:guid}/files/{name}", (Guid projectId, Guid revisionId, Guid id, string name, bool? download,
            SequenceAccountVariantService service, CancellationToken ct) => RunResultAsync(async () =>
            {
                var (stream, file) = await service.OpenAsync(projectId, revisionId, id, name, ct);
                return Results.File(stream, file.MediaType, download == true ? file.Path : null,
                    enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{file.Sha256}\""));
            }));
        group.WithMetadata(new RequestSizeLimitAttribute(32_768));
    }

    private static Task<IResult> RunAsync<T>(Func<Task<T>> operation) =>
        RunResultAsync(async () => Results.Ok(await operation()));

    private static async Task<IResult> RunResultAsync(Func<Task<IResult>> operation)
    {
        try { return await operation(); }
        // The first problem stays in «error», where every client already looks; the list is for fixing them in one go.
        catch (MontageException error) { return Results.BadRequest(new
            { code = "invalid_montage", error = error.Problems[0].Sentence, problems = error.Problems }); }
        catch (AssemblyOperationException error) when (error.InnerException is SequenceChoiceException choice) { return Results.BadRequest(new
            { code = "invalid_operation", error = $"Operação {error.Index + 1}: {error.Message}", operationIndex = error.Index, choice.Field, choice.Reason, choice.Accepts }); }
        catch (AssemblyOperationException error) { return Results.BadRequest(new
            { code = "invalid_operation", error = $"Operação {error.Index + 1}: {error.Message}", operationIndex = error.Index }); }
        catch (SequenceChoiceException error) { return Results.BadRequest(new { code = "invalid_choice", error = error.Message, error.Field, error.Reason, error.Accepts }); }
        catch (ArgumentException error) { return Results.BadRequest(new { error = error.Message }); }
        catch (KeyNotFoundException error) { return Results.NotFound(new { error = error.Message }); }
        catch (SequenceConflictException error) { return Results.Conflict(new { error = error.Message }); }
        catch (SequenceMediaException error) { return Results.UnprocessableEntity(new { error = error.Message }); }
        catch (Production.ProductionRequestException error) { return Results.Json(new { code = error.Code, error = error.Message }, statusCode: error.StatusCode); }
        catch (TranscriptValidationException error) { return Results.UnprocessableEntity(new { error = error.Message }); }
    }
}
