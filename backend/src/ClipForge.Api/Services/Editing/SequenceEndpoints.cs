using System.Text.Json;
using ClipForge.Core.Editing;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Editing.Color;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Net.Http.Headers;
using TranscriptValidationException = ClipForge.Core.Transcripts.TranscriptValidationException;

namespace ClipForge.Api.Services.Editing;

public static class SequenceEndpoints
{
    public static void MapEditingSequences(this WebApplication app)
    {
        var group = app.MapGroup("/api/projects/{projectId:guid}/sequence");
        var broll = group.MapGroup("/broll-assets");
        broll.MapGet("", (Guid projectId, SequenceBrollAssets service, CancellationToken ct) =>
            RunAsync(() => service.ListAsync(projectId, ct)))
            .WithSummary("Lista as imagens e os vídeos que o projeto pode pôr por cima da fala.");
        broll.MapPost("", (Guid projectId, HttpRequest request, SequenceBrollAssets service, CancellationToken ct) =>
            RunAsync(() => service.ImportAsync(projectId, request, ct)))
            .WithSummary("Importa uma imagem ou vídeo para usar por cima da fala, com fonte e licença. Não põe na sequência.")
            .WithMetadata(new RequestSizeLimitAttribute(VisualAssets.VisualAssetStorage.MaximumBytes + 64 * 1024));
        broll.MapGet("/{assetId}/content", (Guid projectId, string assetId, SequenceBrollAssets service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, contentType) = await service.OpenContentAsync(projectId, assetId, ct);
                return Results.File(stream, contentType, enableRangeProcessing: true);
            }))
            .WithSummary("Devolve o arquivo de uma imagem ou vídeo importado para a sequência.");
        var music = group.MapGroup("/music-assets");
        music.MapGet("", (Guid projectId, SequenceMusicAssets service, CancellationToken ct) =>
            RunAsync(() => service.ListAsync(projectId, ct)))
            .WithSummary("Lista as músicas que o projeto pode usar na sequência.");
        music.MapPost("", (Guid projectId, HttpRequest request, SequenceMusicAssets service, CancellationToken ct) =>
            RunAsync(() => service.ImportAsync(projectId, request, ct)))
            .WithSummary("Importa uma música local com licença e autorização. Não põe na sequência.")
            .WithMetadata(new RequestSizeLimitAttribute(VisualAssets.VisualAssetStorage.MaximumBytes + 64 * 1024));
        music.MapGet("/{assetId}/content", (Guid projectId, string assetId, SequenceMusicAssets service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, contentType) = await service.OpenContentAsync(projectId, assetId, ct);
                return Results.File(stream, contentType, enableRangeProcessing: true);
            }))
            .WithSummary("Devolve o arquivo de uma música importada para a sequência.");
        group.MapGet("", (Guid projectId, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.GetStateAsync(projectId, ct)))
            .WithSummary("Lê o histórico da sequência da Edição e diz qual versão é a atual. Não traz o documento.");
        group.MapGet("/revisions/{revisionId:guid}", (Guid projectId, Guid revisionId, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.GetRevisionAsync(projectId, revisionId, ct)))
            .WithSummary("Lê uma versão da sequência com o documento inteiro.");
        group.MapPost("/revisions", (Guid projectId, SaveSequenceRequest input, HttpRequest request, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.SaveAsync(projectId, input, ct, RequestClient.ClientOf(request))))
            .WithSummary("Cria a primeira versão da sequência ou junta cortes salvos numa versão nova. Para editar por dentro, use operations.");
        group.MapPut("/current", (Guid projectId, SelectSequenceRequest input, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.SelectAsync(projectId, input, ct)))
            .WithSummary("Torna atual uma versão da sequência que já existe, para desfazer ou refazer. Não cria versão.");

        group.MapGet("/capabilities", async (Guid projectId, IConfiguration configuration, VoiceCleaner cleaner, SequenceService service, CancellationToken ct) =>
            Results.Ok(SequenceAssemblyContract.Capabilities(SequenceAudioDeliveryProfile.Local(configuration), cleaner.Installed,
                SequenceAudioDeliveryProfile.Local(configuration, ClipForge.Core.FrameFormat.Horizontal.Name), await service.ReadRecordingAsync(projectId, ct))))
            .WithSummary("Lista as operações, os campos e os limites da montagem. Consulte antes de escrever um lote. Não confere se o projeto existe.");
        group.MapGet("/revisions/{revisionId:guid}/transcripts",
            (Guid projectId, Guid revisionId, SequenceService service, CancellationToken ct) =>
                RunAsync(() => service.GetAssemblyTranscriptsAsync(projectId, revisionId, ct)))
            .WithSummary("Lista as transcrições que servem para os trechos desta versão.");
        group.MapGet("/revisions/{revisionId:guid}/transcripts/{transcriptId:guid}/words",
            (Guid projectId, Guid revisionId, Guid transcriptId, int? startIndex, int? count, SequenceService service, CancellationToken ct) =>
                RunAsync(() => service.GetAssemblyWordsAsync(projectId, revisionId, transcriptId, startIndex ?? 0, count ?? 50, ct)))
            .WithSummary("Lê as palavras de uma transcrição com índice e tempo, por partes, para montar por palavra.");
        group.MapGet("/revisions/{revisionId:guid}/review-context",
            (Guid projectId, Guid revisionId, long? startFrame, long? endFrame, Guid? baseRevisionId, Guid? transcriptId,
                Guid? jobId, SequenceReviewService reviews, SequenceService sequences, CancellationToken ct) =>
                RunAsync(() => reviews.ReadContextAsync(projectId, revisionId,
                    new(startFrame, endFrame, baseRevisionId, transcriptId, jobId), sequences, ct)))
            .WithSummary("Reúne num pacote pequeno a fala, os quadros, as mudanças e as conferências de uma janela, para um agente revisar.");
        group.MapGet("/revisions/{revisionId:guid}/export-estimate", (Guid projectId, Guid revisionId, SequenceService service, SequenceReviewService reviews, CancellationToken ct) =>
            RunAsync(async () => await reviews.ExportEstimateAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ct)))
            .WithSummary("Estima quanto demora a exportação e quanto o grão aumenta o arquivo. Não exporta.");
        group.MapGet("/revisions/{revisionId:guid}/segments/{segmentId:guid}/caption-background",
            (Guid projectId, Guid revisionId, Guid segmentId, SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunResultAsync(async () =>
                Results.File(await reviews.CaptionBackgroundAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, segmentId, ct), "image/jpeg")))
            .WithSummary("Mostra o que há atrás da legenda de um trecho, para escolher a cor do texto.");
        ColorEndpoints.Map(app, group);
        group.MapPost("/operations/preview", (Guid projectId, JsonElement input, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.AssembleAsync(projectId, SequenceAssemblyContract.Parse(input), dryRun: true, ct)))
            .WithSummary("Simula um lote de operações e mostra o que mudaria, sem gravar.")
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
            }))
            .WithSummary("Desenha antes, durante e depois de um zoom do lote, sem gravar.").WithMetadata(new RequestSizeLimitAttribute(196_608));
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
            }))
            .WithSummary("Desenha a legenda antes e depois de uma operação do lote, sem gravar.").WithMetadata(new RequestSizeLimitAttribute(196_608));
        group.MapPost("/operations/apply", (Guid projectId, JsonElement input, HttpRequest request, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.AssembleAsync(projectId, SequenceAssemblyContract.Parse(input), dryRun: false, ct,
                RequestClient.ClientOf(request))))
            .WithSummary("Aplica um lote de operações (cortar, legendar, cor, música) e grava uma versão só, ou nenhuma.")
            .WithMetadata(new RequestSizeLimitAttribute(196_608));
        group.MapPost("/montage/preview", (Guid projectId, JsonElement input, SequenceService service, SequenceReviewService reviews, CancellationToken ct) =>
            RunAsync(async () => await reviews.WithPictureWarningsAsync(await service.MontageAsync(projectId, SequenceMontageContract.Parse(input), dryRun: true, ct), ct)))
            .WithSummary("Confere a montagem de um clipe inteiro e mostra avisos, sem gravar.")
            .WithMetadata(new RequestSizeLimitAttribute(SequenceMontageContract.MaxBytes));
        group.MapPost("/montage/preview/frames", (Guid projectId, string frames, JsonElement input, SequenceService service, SequenceReviewService reviews,
            CancellationToken ct) => RunAsync(async () =>
            {
                var wanted = SequenceStills.Read(frames);
                var montage = SequenceMontageContract.Parse(input);
                var document = await service.SavedMontageAsync(projectId, montage, ct)
                    ?? (await service.MontageAsync(projectId, montage, dryRun: true, ct)).Document;
                var pictures = await reviews.FinishedFramesAsync(document, wanted, ct);
                return new { frames = wanted.Zip(pictures, (frame, png) => new { frame, png }).ToArray() };
            }))
            .WithSummary("Desenha quadros prontos de uma montagem ainda não gravada, com legenda e títulos.").WithMetadata(new RequestSizeLimitAttribute(SequenceMontageContract.MaxBytes));
        group.MapPost("/montage/apply", (Guid projectId, JsonElement input, HttpRequest request, SequenceService service, SequenceReviewService reviews, CancellationToken ct) =>
            RunAsync(async () => await reviews.WithPictureWarningsAsync(await service.MontageAsync(projectId, SequenceMontageContract.Parse(input), dryRun: false, ct,
                RequestClient.ClientOf(request)), ct)))
            .WithSummary("Monta um clipe inteiro a partir de um só documento e grava uma versão. Serve também para projeto ainda sem sequência.")
            .WithMetadata(new RequestSizeLimitAttribute(SequenceMontageContract.MaxBytes));
        group.MapPost("/operations/preview/broll/{insertionId:guid}", (Guid projectId, Guid insertionId, JsonElement input,
            SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunResultAsync(async () =>
            {
                var result = await service.AssembleAsync(projectId, SequenceAssemblyContract.Parse(input), dryRun: true, ct);
                var item = result.Document.Broll?.Items.SingleOrDefault(item => item.Id == insertionId)
                    ?? throw new KeyNotFoundException("Inserção de B-roll ausente na proposta.");
                return Results.File(await reviews.RenderBrollPreviewAsync(result.Document, item, ct), "image/png");
            }))
            .WithSummary("Desenha o começo e o fim de uma imagem por cima da fala, num lote ainda não aplicado.").WithMetadata(new RequestSizeLimitAttribute(196_608));

        group.MapPost("/operations/preview/graphics/{itemId:guid}", (Guid projectId, Guid itemId, JsonElement input,
            SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunResultAsync(async () =>
            {
                var result = await service.AssembleAsync(projectId, SequenceAssemblyContract.Parse(input), dryRun: true, ct);
                var item = result.Document.Graphics?.Items.SingleOrDefault(item => item.Id == itemId)
                    ?? throw new KeyNotFoundException("Item de gráfico ausente na proposta.");
                return Results.File(await reviews.RenderGraphicsPreviewAsync(result.Document, item, ct), "image/png");
            }))
            .WithSummary("Desenha o começo e o fim de um gráfico animado, num lote ainda não aplicado.").WithMetadata(new RequestSizeLimitAttribute(196_608));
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
        })
            .WithSummary("Pede uma prévia, uma conferência ou a exportação do MP4, conforme mode. Devolve o trabalho.");
        reviews.MapGet("", (Guid projectId, Guid revisionId, SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.ListAsync(projectId, revisionId, ct)))
            .WithSummary("Lista as prévias, conferências e exportações pedidas para uma versão.");
        reviews.MapGet("/{jobId:guid}", (Guid projectId, Guid revisionId, Guid jobId, SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.ReadAsync(projectId, revisionId, jobId, ct)))
            .WithSummary("Lê o estado e o resultado de uma prévia, conferência ou exportação. O arquivo está em /artifact.");
        reviews.MapGet("/{jobId:guid}/wait", (Guid projectId, Guid revisionId, Guid jobId, string? afterStatus, int? afterProgress,
            int? timeoutSeconds, SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.WaitAsync(projectId, revisionId, jobId, afterStatus, afterProgress, timeoutSeconds ?? 20, ct)))
            .WithSummary("Espera até 30 s o estado do pedido mudar e devolve o estado.");
        var alerts = reviews.MapGroup("/{jobId:guid}/alerts");
        alerts.MapGet("", (Guid projectId, Guid revisionId, Guid jobId, SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.ListAlertsAsync(projectId, revisionId, jobId, ct)))
            .WithSummary("Lista o que a conferência automática achou (cortes, silêncios e vazios) e a última decisão de cada alerta.");
        alerts.MapGet("/{alertId}", (Guid projectId, Guid revisionId, Guid jobId, string alertId,
            SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.ReadAlertAsync(projectId, revisionId, jobId, alertId, ct)))
            .WithSummary("Lê um alerta da conferência automática com todas as decisões.");
        alerts.MapPost("/{alertId}/decisions", (Guid projectId, Guid revisionId, Guid jobId, string alertId, JsonElement input,
            SequenceReviewService service, CancellationToken ct) =>
            RunAsync(() => service.DecideAsync(projectId, revisionId, jobId, alertId, SequenceAlertDecisionRequest.Parse(input), ct)))
            .WithSummary("Grava se um alerta foi confirmado, descartado ou ficou pendente. Não muda o vídeo.");
        alerts.MapGet("/{alertId}/frames/{frame:long}", (Guid projectId, Guid revisionId, Guid jobId, string alertId, long frame,
            SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, evidence) = await service.OpenAlertFrameAsync(projectId, revisionId, jobId, alertId, frame, ct);
                return Results.File(stream, "image/png", enableRangeProcessing: true,
                    entityTag: new EntityTagHeaderValue($"\"{evidence.Sha256}\""));
            }))
            .WithSummary("Devolve um quadro que mostra o motivo do alerta.");
        reviews.MapGet("/{jobId:guid}/artifact", (Guid projectId, Guid revisionId, Guid jobId, bool? download,
            SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, receipt) = await service.OpenAsync(projectId, revisionId, jobId, ct);
                var name = download == true || receipt.Spec.Mode == "export" ? receipt.Artifact.Name : null;
                return Results.File(stream, receipt.Artifact.ContentType, name,
                    enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{receipt.Artifact.Sha256}\""));
            }))
            .WithSummary("Devolve o arquivo pronto do pedido: o MP4 exportado, a prévia, a imagem ou o relatório.");
        reviews.MapGet("/{jobId:guid}/audio-recovery/{side}", (Guid projectId, Guid revisionId, Guid jobId, string side,
            bool? download, SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, artifact) = await service.OpenAudioRecoveryAsync(projectId, revisionId, jobId, side, ct);
                return Results.File(stream, artifact.ContentType, download == true ? artifact.Name : null,
                    enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{artifact.Sha256}\""));
            }))
            .WithSummary("Devolve o som de antes ou de depois da redução de ruído, para comparar.");
        reviews.MapGet("/{jobId:guid}/voice-comparison/{side}", (Guid projectId, Guid revisionId, Guid jobId, string side,
            bool? download, SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, artifact) = await service.OpenVoiceComparisonAsync(projectId, revisionId, jobId, side, ct);
                return Results.File(stream, artifact.ContentType, download == true ? artifact.Name : null,
                    enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{artifact.Sha256}\""));
            }))
            .WithSummary("Devolve o som de antes ou de depois do tratamento de voz, para comparar.");
        reviews.MapGet("/{jobId:guid}/reframing/frames/{frame:long}/{side}", (Guid projectId, Guid revisionId, Guid jobId,
            long frame, string side, SequenceReviewService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var (stream, artifact) = await service.OpenReframeEvidenceAsync(projectId, revisionId, jobId, frame, side, ct);
                return Results.File(stream, artifact.ContentType, enableRangeProcessing: true,
                    entityTag: new EntityTagHeaderValue($"\"{artifact.Sha256}\""));
            }))
            .WithSummary("Devolve um quadro do reenquadramento: o original, o enquadramento atual ou o proposto.");
        foreach (var (mode, summary) in new[]
        {
            (SequenceReviewRequest.AudioLevelMode, "Devolve um dos arquivos da comparação de volume: o som de antes, o de depois ou o MP4 ajustado."),
            (SequenceReviewRequest.PauseMode, "Devolve o som de antes ou de depois de encurtar uma pausa, para comparar."),
        })
            reviews.MapGet($"/{{jobId:guid}}/{mode}/{{side}}", (Guid projectId, Guid revisionId, Guid jobId,
                string side, bool? download, SequenceReviewService service, CancellationToken ct) =>
                RunResultAsync(async () =>
                {
                    var (stream, artifact) = await service.OpenAudioFinishingAsync(projectId, revisionId, jobId, mode, side, ct);
                    return Results.File(stream, artifact.ContentType, download == true ? artifact.Name : null,
                        enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{artifact.Sha256}\""));
                })).WithSummary(summary);
        var variants = group.MapGroup("/revisions/{revisionId:guid}/variants");
        variants.MapPost("/preview", (Guid projectId, Guid revisionId, JsonElement input, SequenceAccountVariantService service,
            CancellationToken ct) => RunAsync(() => service.PreviewAsync(projectId, revisionId, SequenceVariantRequest.Parse(input, confirm: false), ct)))
            .WithSummary("Confere o pacote de uma conta e dá o código para confirmar. Não grava.");
        variants.MapPost("", (Guid projectId, Guid revisionId, JsonElement input, SequenceAccountVariantService service, CancellationToken ct) =>
            RunResultAsync(async () =>
            {
                var result = await service.CreateAsync(projectId, revisionId, SequenceVariantRequest.Parse(input, confirm: true), ct);
                return result.Replayed ? Results.Ok(result) : Results.Created(
                    $"/api/projects/{projectId}/sequence/revisions/{revisionId}/variants/{result.Manifest.Id}", result);
            }))
            .WithSummary("Grava o pacote de uma conta (MP4, capa e textos) a partir de uma prévia confirmada. Não publica.");
        variants.MapGet("", (Guid projectId, Guid revisionId, int? offset, int? limit, SequenceAccountVariantService service, CancellationToken ct) =>
            RunAsync(() => service.ListAsync(projectId, revisionId, offset ?? 0, limit ?? 30, ct)))
            .WithSummary("Lista os pacotes por conta já feitos desta versão.");
        variants.MapGet("/{id:guid}", (Guid projectId, Guid revisionId, Guid id, SequenceAccountVariantService service, CancellationToken ct) =>
            RunAsync(() => service.ReadAsync(projectId, revisionId, id, ct)))
            .WithSummary("Lê os dados de um pacote por conta.");
        variants.MapGet("/{id:guid}/files/{name}", (Guid projectId, Guid revisionId, Guid id, string name, bool? download,
            SequenceAccountVariantService service, CancellationToken ct) => RunResultAsync(async () =>
            {
                var (stream, file) = await service.OpenAsync(projectId, revisionId, id, name, ct);
                return Results.File(stream, file.MediaType, download == true ? file.Path : null,
                    enableRangeProcessing: true, entityTag: new EntityTagHeaderValue($"\"{file.Sha256}\""));
            }))
            .WithSummary("Devolve um arquivo do pacote por conta: o MP4, a capa ou o manifesto.");
        group.WithMetadata(new RequestSizeLimitAttribute(32_768));
    }

    internal static Task<IResult> RunAsync<T>(Func<Task<T>> operation) =>
        RunResultAsync(async () => Results.Ok(await operation()));

    /// <summary>What the message says as data, for a screen with names of its own (docs/index.html#cor-recusas). Only when there is any.</summary>
    private static object? Refusal(Exception error) => EditRefusal.Find(error) is { } refusal ? new { refusal } : null;

    internal static async Task<IResult> RunResultAsync(Func<Task<IResult>> operation)
    {
        try { return await operation(); }
        // The first problem stays in «error», where every client already looks; the list is for fixing them in one go.
        catch (MontageException error) { return ApiError.Invalid(error.Problems[0].Sentence, "invalid_montage", new { error.Problems }); }
        catch (AssemblyOperationException error)
        {
            object more = error.InnerException is SequenceChoiceException choice ? new { operationIndex = error.Index, choice.Field, choice.Reason, choice.Accepts }
                : EditRefusal.Find(error) is { } refusal ? new { operationIndex = error.Index, refusal } : new { operationIndex = error.Index };
            return ApiError.Invalid($"Operação {error.Index + 1}: {error.Message}", "invalid_operation", more);
        }
        catch (SequenceChoiceException error) { return ApiError.Invalid(error.Message, "invalid_choice", new { error.Field, error.Reason, error.Accepts }); }
        catch (ArgumentException error) { return ApiError.Invalid(error.Message, more: Refusal(error)); }
        catch (KeyNotFoundException error) { return ApiError.NotFound(error, "sequence_item_not_found", Refusal(error)); }
        catch (SequenceConflictException error) { return ApiError.Conflict("sequence_conflict", error.Message); }
        catch (SequenceMediaException error)
        {
            return ApiError.Result(StatusCodes.Status422UnprocessableEntity, error is SequenceDiskException ? "disk_full" : "media_unusable", error.Message, more: Refusal(error));
        }
        catch (ProductionRequestException error) { return ApiError.Result(error.StatusCode, error.Code, error.Message); }
        catch (TranscriptValidationException error) { return ApiError.Result(StatusCodes.Status422UnprocessableEntity, "invalid_transcript", error.Message); }
    }
}
