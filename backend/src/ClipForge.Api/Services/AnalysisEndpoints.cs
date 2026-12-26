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
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (Exception ex) when (ex is InvalidOperationException or TranscriptValidationException)
            {
                return Results.BadRequest(new { error = ex.Message });
            }
        });

        endpoints.MapPost("/api/projects/{id:guid}/candidate-imports", async (
            Guid id, HttpRequest request, AnalysisExchangeService exchange, CancellationToken ct) =>
        {
            if (request.ContentType is null || !request.ContentType.StartsWith("application/json", StringComparison.OrdinalIgnoreCase))
                return Results.BadRequest(new { error = "Envie o arquivo de candidatos como application/json." });
            if (request.ContentLength > AnalysisExchangeContract.MaximumImportCharacters * 4L)
                return Results.BadRequest(new { error = "O arquivo de candidatos excede o limite permitido." });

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
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (CandidateImportRejectedException ex)
            {
                return Results.UnprocessableEntity(new { error = ex.Message, errors = ex.Errors });
            }
            catch (Exception ex) when (ex is InvalidOperationException or TranscriptValidationException)
            {
                return Results.BadRequest(new { error = ex.Message });
            }
        });

        endpoints.MapGet("/api/projects/{id:guid}/analyses", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var runs = await db.AnalysisRuns.AsNoTracking().AsSplitQuery().Where(run => run.ProjectId == id)
                .Include(run => run.Chunks).ThenInclude(chunk => chunk.InferenceAttempts)
                .Include(run => run.Candidates).ToListAsync(ct);
            return Results.Ok(runs.OrderByDescending(run => run.CreatedAt).Select(AnalysisRunDto.From));
        });

        endpoints.MapGet("/api/analyses/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var run = await db.AnalysisRuns.AsNoTracking().AsSplitQuery()
                .Include(item => item.Chunks).ThenInclude(chunk => chunk.InferenceAttempts)
                .Include(item => item.Candidates)
                .FirstOrDefaultAsync(item => item.Id == id, ct);
            return run is null ? Results.NotFound() : Results.Ok(AnalysisRunDto.From(run));
        });

        endpoints.MapGet("/api/analyses/{id:guid}/candidates", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var run = await db.AnalysisRuns.AsNoTracking().FirstOrDefaultAsync(item => item.Id == id, ct);
            if (run is null) return Results.NotFound();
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
        });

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
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or TranscriptValidationException)
            {
                return Results.BadRequest(new { error = ex.Message });
            }
        });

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
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException)
            {
                return Results.BadRequest(new { error = ex.Message });
            }
        });

        return endpoints;
    }
}
