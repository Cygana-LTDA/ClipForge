using System.Text;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>The analysis of a transcript that goes out as a package and comes back as candidates, and the decision about each one.</summary>
public static class AnalysisEndpoints
{
    public static IEndpointRouteBuilder MapAnalysisEndpoints(this IEndpointRouteBuilder endpoints)
    {
        endpoints.MapGet("/api/projects/{id:guid}/analysis-package", async (
            Guid id, double? minimumDurationSeconds, double? maximumDurationSeconds, int? minimumSpokenWordCount,
            double? minimumSpeechCoverageRatio, AnalysisExchangeService exchange, CancellationToken ct) =>
        {
            try
            {
                // Any limit given makes this a package with chosen limits; the ones left out keep the program's values.
                var known = CandidateLimits.Default;
                var chosen = minimumDurationSeconds is null && maximumDurationSeconds is null && minimumSpokenWordCount is null
                    && minimumSpeechCoverageRatio is null ? null : new CandidateLimits(
                        minimumDurationSeconds ?? known.MinimumDurationSeconds, maximumDurationSeconds ?? known.MaximumDurationSeconds,
                        minimumSpokenWordCount ?? known.MinimumSpokenWordCount, minimumSpeechCoverageRatio ?? known.MinimumSpeechCoverageRatio);
                var package = await exchange.ExportPackageAsync(id, chosen, ct);
                return Results.File(package.Content, "application/json; charset=utf-8", package.FileName);
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "project_not_found"); }
            catch (Exception ex) when (ex is InvalidOperationException or TranscriptValidationException)
            {
                return ApiError.Invalid(ex.Message, "analysis_package_refused");
            }
        })
            .WithSummary("Exporta a transcrição com as regras para um GPT ou Claude escolher os trechos.");

        endpoints.MapPost("/api/projects/{id:guid}/candidate-imports", async (
            Guid id, HttpRequest request, AnalysisExchangeService exchange, CancellationToken ct) =>
        {
            if (request.ContentType is null || !request.ContentType.StartsWith("application/json", StringComparison.OrdinalIgnoreCase))
                return ApiError.Invalid("Envie o arquivo de candidatos como application/json.", "invalid_content_type");
            if (request.ContentLength > AnalysisExchangeContract.MaximumImportCharacters * 4L)
                return ApiError.Invalid("O arquivo de candidatos excede o limite permitido.", "request_too_large");

            using var reader = new StreamReader(request.Body, Encoding.UTF8, true, leaveOpen: true);
            var json = await reader.ReadToEndAsync(ct);
            try
            {
                var result = await exchange.ImportCandidatesAsync(id, json, ct);
                var body = new
                {
                    analysis = AnalysisRunDto.From(result.Run),
                    errors = result.Errors,
                    alreadyImported = result.AlreadyImported
                };
                return result.AlreadyImported
                    ? Results.Ok(body)
                    : Results.Created($"/api/analyses/{result.Run.Id}", body);
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "project_not_found"); }
            catch (CandidateImportRejectedException ex)
            {
                return ApiError.Result(StatusCodes.Status422UnprocessableEntity, "invalid_candidates", ex.Message, more: new { ex.Errors });
            }
            catch (Exception ex) when (ex is InvalidOperationException or TranscriptValidationException)
            {
                return ApiError.Invalid(ex.Message, "candidate_import_refused");
            }
        })
            .WithSummary("Importa os trechos escolhidos por um GPT ou Claude como candidatos. Não cria cortes.");

        endpoints.MapGet("/api/projects/{id:guid}/analyses", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var runs = await db.AnalysisRuns.AsNoTracking().AsSplitQuery().Where(run => run.ProjectId == id)
                .Include(run => run.Chunks).ThenInclude(chunk => chunk.InferenceAttempts)
                .Include(run => run.Candidates).ToListAsync(ct);
            return Results.Ok(runs.OrderByDescending(run => run.CreatedAt).Select(AnalysisRunDto.From));
        })
            .WithSummary("Lista as análises do projeto, da mais nova para a mais antiga. Projeto inexistente devolve lista vazia.");

        endpoints.MapGet("/api/analyses/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var run = await db.AnalysisRuns.AsNoTracking().AsSplitQuery()
                .Include(item => item.Chunks).ThenInclude(chunk => chunk.InferenceAttempts)
                .Include(item => item.Candidates)
                .FirstOrDefaultAsync(item => item.Id == id, ct);
            return run is null ? AnalysisNotFound() : Results.Ok(AnalysisRunDto.From(run));
        })
            .WithSummary("Lê uma análise: origem, estado, contagens e o que foi recusado na importação. Os candidatos estão em /candidates.");

        endpoints.MapGet("/api/analyses/{id:guid}/candidates", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var run = await db.AnalysisRuns.AsNoTracking().FirstOrDefaultAsync(item => item.Id == id, ct);
            if (run is null) return AnalysisNotFound();
            var currentRevisionId = await db.TranscriptRevisions.Where(item => item.ProjectId == run.ProjectId && item.IsCurrent)
                .Select(item => (Guid?)item.Id).FirstOrDefaultAsync(ct);
            var candidates = await db.ClipCandidates.AsNoTracking().Where(item => item.AnalysisRunId == id).ToListAsync(ct);
            return Results.Ok(candidates.OrderBy(item => item.RankingState switch
                {
                    CandidateRankingStates.Selected => 0,
                    CandidateRankingStates.NotSelected => 1,
                    CandidateRankingStates.Rejected => 2,
                    CandidateRankingStates.Suppressed => 3,
                    _ => 4
                }).ThenBy(item => item.RankingPosition ?? int.MaxValue)
                .ThenByDescending(item => item.EditorialScore).ThenBy(item => item.StartSeconds)
                .Select(item => ClipCandidateDto.From(item, currentRevisionId)));
        })
            .WithSummary("Lista os candidatos de uma análise, dos escolhidos para os descartados, e diz se cada um ainda vale para a transcrição atual.");

        endpoints.MapPut("/api/candidates/{id:guid}/review", async (Guid id, UpdateCandidateReviewRequest input,
            CandidateReviewService reviews, ClipProductionService production, CancellationToken ct) =>
        {
            try
            {
                var result = await reviews.UpdateAsync(id, input, ct);
                if (result.Candidate.ReviewState == CandidateReviewStates.Approved)
                {
                    var promotion = await reviews.PromoteAsync(id,
                        new PromoteCandidateRequest(input.SubtitlesEnabled, input.CaptionStyle, input.CaptionStyleOptions, input.Appearance), ct);
                    await production.ScheduleRenderAsync(promotion.Clip.Id, ct);
                    result.Candidate.PromotedClipId = promotion.Clip.Id;
                }
                return Results.Ok(ClipCandidateDto.From(result.Candidate, result.CurrentRevisionId));
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "candidate_not_found"); }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or TranscriptValidationException)
            {
                return ApiError.Invalid(ex.Message, ex is ArgumentException ? "invalid_request" : "candidate_refused");
            }
        })
            .WithSummary("Aprova, rejeita ou ajusta o início e o fim de um candidato. Aprovar já cria o corte e pede o render.");

        endpoints.MapPost("/api/candidates/{id:guid}/promote", async (Guid id, PromoteCandidateRequest input,
            CandidateReviewService reviews, ClipProductionService production, CancellationToken ct) =>
        {
            try
            {
                var result = await reviews.PromoteAsync(id, input, ct);
                await production.ScheduleRenderAsync(result.Clip.Id, ct);
                return result.AlreadyPromoted
                    ? Results.Ok(ClipDto.From(result.Clip))
                    : Results.Created($"/api/clips/{result.Clip.Id}", ClipDto.From(result.Clip));
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "candidate_not_found"); }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException)
            {
                return ApiError.Invalid(ex.Message, ex is ArgumentException ? "invalid_request" : "candidate_refused");
            }
        })
            .WithSummary("Transforma um candidato aprovado em corte e já pede o render. Repetir devolve o mesmo corte e pede o render de novo, se não houver um em andamento.");

        return endpoints;
    }

    private static IResult AnalysisNotFound() => ApiError.NotFound("analysis_not_found", "Análise não encontrada.");
}
