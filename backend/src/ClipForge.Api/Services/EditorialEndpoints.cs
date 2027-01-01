using System.Text;
using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Services;

/// <summary>What the person thought of a candidate, how the published clips did, and the batches to prepare.</summary>
public static class EditorialEndpoints
{
    public static IEndpointRouteBuilder MapEditorialEndpoints(this IEndpointRouteBuilder endpoints)
    {
        endpoints.MapPost("/api/candidates/{id:guid}/quality-evaluations", async (
            Guid id,
            SubmitEditorialQualityEvaluationRequest input,
            EditorialQualityService quality,
            CancellationToken ct) =>
        {
            try
            {
                var evaluation = await quality.SubmitAsync(id, input, ct);
                return Results.Created($"/api/candidates/{id}/quality-evaluations/{evaluation.Id}",
                    EditorialQualityEvaluationDto.From(evaluation));
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "candidate_not_found"); }
            catch (ArgumentException ex) { return ApiError.Invalid(ex.Message); }
        })
            .WithSummary("Registra as notas de qualidade de um candidato. Não aprova nem rejeita.");

        endpoints.MapGet("/api/candidates/{id:guid}/quality-evaluations", async (
            Guid id,
            EditorialQualityService quality,
            CancellationToken ct) =>
        {
            try { return Results.Ok(await quality.GetCandidateHistoryAsync(id, ct)); }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "candidate_not_found"); }
        })
            .WithSummary("Lista as notas de qualidade que uma pessoa deu a um candidato.");

        endpoints.MapGet("/api/editorial-quality/cohorts", async (EditorialQualityService quality, CancellationToken ct) =>
            Results.Ok(await quality.ListCohortsAsync(ct)))
            .WithSummary("Lista os nomes dos grupos de avaliação de qualidade que existem.");

        endpoints.MapGet("/api/editorial-quality/cohorts/{cohort}", async (
            string cohort,
            EditorialQualityService quality,
            CancellationToken ct) =>
        {
            try { return Results.Ok(await quality.BuildReportAsync(cohort, ct)); }
            catch (ArgumentException ex) { return ApiError.Invalid(ex.Message); }
        })
            .WithSummary("Compara a qualidade dos candidatos de um grupo de avaliação, por versão da Skill.");

        endpoints.MapPost("/api/performance-imports", async (
            HttpRequest request,
            PerformanceImportService performance,
            CancellationToken ct) =>
        {
            if (request.ContentType is null || !request.ContentType.StartsWith("application/json", StringComparison.OrdinalIgnoreCase))
                return ApiError.Invalid("Envie as métricas como application/json.", "invalid_content_type");
            if (request.ContentLength > PerformanceImportContract.MaximumCharacters * 4L)
                return ApiError.Invalid("O arquivo de métricas excede o limite permitido.", "request_too_large");
            using var reader = new StreamReader(request.Body, Encoding.UTF8, true, leaveOpen: true);
            var json = await reader.ReadToEndAsync(ct);
            try
            {
                var result = await performance.ImportAsync(json, ct);
                var body = new { batchId = result.Batch.Id, observationCount = result.Batch.Observations.Count, result.AlreadyImported };
                return result.AlreadyImported ? Results.Ok(body) : Results.Created($"/api/performance-imports/{result.Batch.Id}", body);
            }
            catch (PerformanceImportRejectedException ex)
            {
                return InvalidMetrics(ex);
            }
        })
            .WithSummary("Importa um arquivo de métricas dos cortes publicados. Não busca métricas nas redes.");

        endpoints.MapGet("/api/clips/{id:guid}/performance", async (Guid id, PerformanceImportService performance, CancellationToken ct) =>
        {
            try { return Results.Ok(await performance.GetClipHistoryAsync(id, ct)); }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "clip_not_found"); }
        })
            .WithSummary("Lista as métricas de publicação importadas para um corte.");

        endpoints.MapPost("/api/test-providers/sandbox/performance-imports", async (
            CreateSandboxPerformanceRequest input,
            SandboxPerformanceProviderService sandbox,
            CancellationToken ct) =>
        {
            try
            {
                var result = await sandbox.GenerateAsync(input, ct);
                return result.AlreadyImported
                    ? Results.Ok(result)
                    : Results.Created($"/api/performance-imports/{result.BatchId}", result);
            }
            catch (ArgumentException ex) { return ApiError.Invalid(ex.Message); }
            catch (PerformanceImportRejectedException ex)
            {
                return InvalidMetrics(ex);
            }
        })
            .WithSummary("Cria métricas inventadas para testar a área de desempenho. Nunca use como resultado real.");

        endpoints.MapGet("/api/editorial-preparation/proposals", async (EditorialPreparationService preparation, CancellationToken ct) =>
            Results.Ok(await preparation.ProposeAsync(ct)))
            .WithSummary("Lista os projetos e diz quais têm transcrição pronta para virar pacote de análise. Não prepara nada.");

        endpoints.MapPost("/api/editorial-preparation/batches", async (
            PrepareEditorialBatchRequest input,
            EditorialPreparationService preparation,
            HttpResponse response,
            CancellationToken ct) =>
        {
            try
            {
                var batch = await preparation.PrepareAsync(input, ct);
                response.Headers["X-ClipForge-Preparation-Milliseconds"] = batch.PreparationMilliseconds.ToString();
                return Results.File(batch.Content, "application/zip", batch.FileName);
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "project_not_found"); }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or TranscriptValidationException)
            {
                return ApiError.Invalid(ex.Message, ex is ArgumentException ? "invalid_request" : "editorial_batch_refused");
            }
        })
            .WithSummary("Junta num ZIP os pacotes de análise de até 20 projetos. Exige a aprovação do usuário e não cria cortes.");

        return endpoints;
    }

    private static IResult InvalidMetrics(PerformanceImportRejectedException error) =>
        ApiError.Result(StatusCodes.Status422UnprocessableEntity, "invalid_metrics", error.Message, more: new { error.Errors });
}
