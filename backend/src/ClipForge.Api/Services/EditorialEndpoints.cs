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
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
        });

        endpoints.MapGet("/api/candidates/{id:guid}/quality-evaluations", async (
            Guid id,
            EditorialQualityService quality,
            CancellationToken ct) =>
        {
            try { return Results.Ok(await quality.GetCandidateHistoryAsync(id, ct)); }
            catch (KeyNotFoundException) { return Results.NotFound(); }
        });

        endpoints.MapGet("/api/editorial-quality/cohorts", async (EditorialQualityService quality, CancellationToken ct) =>
            Results.Ok(await quality.ListCohortsAsync(ct)));

        endpoints.MapGet("/api/editorial-quality/cohorts/{cohort}", async (
            string cohort,
            EditorialQualityService quality,
            CancellationToken ct) =>
        {
            try { return Results.Ok(await quality.BuildReportAsync(cohort, ct)); }
            catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
        });

        endpoints.MapPost("/api/performance-imports", async (
            HttpRequest request,
            PerformanceImportService performance,
            CancellationToken ct) =>
        {
            if (request.ContentType is null || !request.ContentType.StartsWith("application/json", StringComparison.OrdinalIgnoreCase))
                return Results.BadRequest(new { error = "Envie as métricas como application/json." });
            if (request.ContentLength > PerformanceImportContract.MaximumCharacters * 4L)
                return Results.BadRequest(new { error = "O arquivo de métricas excede o limite permitido." });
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
                return Results.UnprocessableEntity(new { error = ex.Message, errors = ex.Errors });
            }
        });

        endpoints.MapGet("/api/clips/{id:guid}/performance", async (Guid id, PerformanceImportService performance, CancellationToken ct) =>
        {
            try { return Results.Ok(await performance.GetClipHistoryAsync(id, ct)); }
            catch (KeyNotFoundException) { return Results.NotFound(); }
        });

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
            catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
            catch (PerformanceImportRejectedException ex)
            {
                return Results.UnprocessableEntity(new { error = ex.Message, errors = ex.Errors });
            }
        });

        endpoints.MapGet("/api/editorial-preparation/proposals", async (EditorialPreparationService preparation, CancellationToken ct) =>
            Results.Ok(await preparation.ProposeAsync(ct)));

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
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or TranscriptValidationException)
            {
                return Results.BadRequest(new { error = ex.Message });
            }
        });

        return endpoints;
    }
}
