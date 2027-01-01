using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record EditorialQualityEvaluationDto(
    Guid Id,
    Guid ClipCandidateId,
    int SchemaVersion,
    string Cohort,
    string Evaluator,
    int CompletenessScore,
    int HookStrengthScore,
    int PayoffScore,
    int BoundaryScore,
    string RedundancyState,
    Guid? RedundantWithCandidateId,
    IReadOnlyList<string> ReasonCodes,
    string? Notes,
    DateTimeOffset CreatedAt)
{
    public static EditorialQualityEvaluationDto From(EditorialQualityEvaluation evaluation) => new(
        evaluation.Id,
        evaluation.ClipCandidateId,
        evaluation.SchemaVersion,
        evaluation.Cohort,
        evaluation.Evaluator,
        evaluation.CompletenessScore,
        evaluation.HookStrengthScore,
        evaluation.PayoffScore,
        evaluation.BoundaryScore,
        evaluation.RedundancyState,
        evaluation.RedundantWithCandidateId,
        ReadReasonCodes(evaluation.ReasonCodesJson),
        evaluation.Notes,
        evaluation.CreatedAt);

    private static IReadOnlyList<string> ReadReasonCodes(string json)
    {
        try { return JsonSerializer.Deserialize<string[]>(json) ?? []; }
        catch (JsonException) { return []; }
    }
}

public sealed record EditorialVersionMetrics(
    string SkillVersion,
    string RubricVersion,
    int EvaluationCount,
    int CandidateCount,
    int ProjectCount,
    int TranscriptRevisionCount,
    int ApprovedCount,
    int RejectedCount,
    int PendingCount,
    double HumanDecisionCoverage,
    double MeanCompleteness,
    double MeanHookStrength,
    double MeanPayoff,
    double MeanBoundaryQuality,
    int DistinctCount,
    int RedundantCount,
    int UncertainRedundancyCount,
    double? RedundancyRate,
    int BoundaryAdjustmentCoverage,
    double? MeanAbsoluteStartAdjustmentSeconds,
    double? MeanAbsoluteEndAdjustmentSeconds);

public sealed record EditorialQualityReport(
    int SchemaVersion,
    string Cohort,
    int EvaluationCount,
    int CandidateCount,
    int ProjectCount,
    int TranscriptRevisionCount,
    int SharedTranscriptRevisionCount,
    bool IsPairedVersionComparison,
    IReadOnlyList<EditorialVersionMetrics> Versions,
    IReadOnlyList<string> Warnings);

public sealed class EditorialQualityService(IDbContextFactory<AppDbContext> factory)
{
    public const int EvaluationSchemaVersion = 1;
    private static readonly Regex CohortPattern = new("^[a-z0-9][a-z0-9._-]{0,99}$", RegexOptions.CultureInvariant);
    private static readonly HashSet<string> ReasonCodes = new(StringComparer.Ordinal)
    {
        "missing_context", "weak_hook", "missing_payoff", "start_too_early", "start_too_late",
        "end_too_early", "end_too_late", "redundant", "unclear", "low_value", "other"
    };

    public async Task<EditorialQualityEvaluation> SubmitAsync(
        Guid candidateId,
        SubmitEditorialQualityEvaluationRequest request,
        CancellationToken ct)
    {
        Validate(request);
        await using var db = await factory.CreateDbContextAsync(ct);
        var candidate = await db.ClipCandidates.AsNoTracking()
            .Include(item => item.AnalysisRun)
            .FirstOrDefaultAsync(item => item.Id == candidateId, ct)
            ?? throw new KeyNotFoundException(NotFoundSentences.NoCandidate);

        if (request.RedundantWithCandidateId == candidateId)
            throw new ArgumentException("Um candidato não pode ser redundante consigo mesmo.", nameof(request));
        if (request.RedundancyState == EditorialRedundancyStates.Redundant && request.RedundantWithCandidateId is Guid otherId)
        {
            var other = await db.ClipCandidates.AsNoTracking().Include(item => item.AnalysisRun)
                .FirstOrDefaultAsync(item => item.Id == otherId, ct)
                ?? throw new ArgumentException("O candidato redundante de referência não existe.", nameof(request));
            if (other.AnalysisRun.ProjectId != candidate.AnalysisRun.ProjectId ||
                other.TranscriptRevisionId != candidate.TranscriptRevisionId)
                throw new ArgumentException("A redundância deve apontar para um candidato do mesmo vídeo e revisão.", nameof(request));
        }

        var evaluation = new EditorialQualityEvaluation
        {
            Id = Guid.NewGuid(),
            ClipCandidateId = candidateId,
            SchemaVersion = request.SchemaVersion,
            Cohort = request.Cohort.Trim(),
            Evaluator = request.Evaluator.Trim(),
            CompletenessScore = request.CompletenessScore,
            HookStrengthScore = request.HookStrengthScore,
            PayoffScore = request.PayoffScore,
            BoundaryScore = request.BoundaryScore,
            RedundancyState = request.RedundancyState,
            RedundantWithCandidateId = request.RedundancyState == EditorialRedundancyStates.Redundant
                ? request.RedundantWithCandidateId
                : null,
            ReasonCodesJson = JsonSerializer.Serialize(request.ReasonCodes.Distinct(StringComparer.Ordinal).Order()),
            Notes = string.IsNullOrWhiteSpace(request.Notes) ? null : request.Notes.Trim()
        };
        db.EditorialQualityEvaluations.Add(evaluation);
        await db.SaveChangesAsync(ct);
        return evaluation;
    }

    public async Task<IReadOnlyList<EditorialQualityEvaluationDto>> GetCandidateHistoryAsync(
        Guid candidateId,
        CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        if (!await db.ClipCandidates.AsNoTracking().AnyAsync(item => item.Id == candidateId, ct))
            throw new KeyNotFoundException(NotFoundSentences.NoCandidate);
        return (await db.EditorialQualityEvaluations.AsNoTracking()
                .Where(item => item.ClipCandidateId == candidateId)
                .ToListAsync(ct))
            .OrderByDescending(item => item.CreatedAt)
            .Select(EditorialQualityEvaluationDto.From)
            .ToArray();
    }

    public async Task<IReadOnlyList<string>> ListCohortsAsync(CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        return await db.EditorialQualityEvaluations.AsNoTracking().Select(item => item.Cohort)
            .Distinct().OrderBy(item => item).ToListAsync(ct);
    }

    public async Task<EditorialQualityReport> BuildReportAsync(string cohort, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(cohort) || !CohortPattern.IsMatch(cohort))
            throw new ArgumentException("A coorte deve usar apenas letras minúsculas, números, ponto, hífen ou sublinhado.", nameof(cohort));

        await using var db = await factory.CreateDbContextAsync(ct);
        var all = (await db.EditorialQualityEvaluations.AsNoTracking()
            .Where(item => item.Cohort == cohort)
            .Include(item => item.ClipCandidate).ThenInclude(candidate => candidate.AnalysisRun)
            .ToListAsync(ct)).OrderBy(item => item.CreatedAt).ToList();
        var latest = all.GroupBy(item => new { item.ClipCandidateId, item.Evaluator })
            .Select(group => group.OrderByDescending(item => item.CreatedAt).ThenByDescending(item => item.Id).First())
            .ToArray();
        var candidateIds = latest.Select(item => item.ClipCandidateId).Distinct().ToArray();
        var events = candidateIds.Length == 0
            ? []
            : (await db.CandidateReviewEvents.AsNoTracking()
                .Where(item => candidateIds.Contains(item.ClipCandidateId))
                .ToListAsync(ct)).OrderBy(item => item.CreatedAt).ToList();

        var versionGroups = latest.GroupBy(item => new
        {
            SkillVersion = item.ClipCandidate.AnalysisRun.PromptVersion,
            RubricVersion = item.ClipCandidate.AnalysisRun.RubricVersion
        }).OrderBy(group => group.Key.SkillVersion, StringComparer.Ordinal).ToArray();
        var summaries = versionGroups.Select(group => BuildVersion(group.Key.SkillVersion, group.Key.RubricVersion,
            group.ToArray(), events)).ToArray();
        var revisionSets = versionGroups.Select(group => group.Select(item => item.ClipCandidate.TranscriptRevisionId).ToHashSet()).ToArray();
        var sharedRevisionCount = revisionSets.Length < 2
            ? 0
            : revisionSets.Skip(1).Aggregate(new HashSet<Guid>(revisionSets[0]), (shared, next) =>
            {
                shared.IntersectWith(next);
                return shared;
            }).Count;
        var warnings = new List<string>();
        if (latest.Length == 0) warnings.Add("A coorte ainda não possui avaliações humanas.");
        if (versionGroups.Length < 2) warnings.Add("São necessárias ao menos duas versões da Skill para comparação.");
        else if (sharedRevisionCount == 0) warnings.Add("As versões não compartilham revisões de transcrição; a comparação não é pareada.");
        if (latest.Select(item => item.ClipCandidateId).Distinct().Count() < 10)
            warnings.Add("A amostra possui menos de 10 candidatos; trate os resultados como calibração inicial.");

        return new(
            EvaluationSchemaVersion,
            cohort,
            latest.Length,
            latest.Select(item => item.ClipCandidateId).Distinct().Count(),
            latest.Select(item => item.ClipCandidate.AnalysisRun.ProjectId).Distinct().Count(),
            latest.Select(item => item.ClipCandidate.TranscriptRevisionId).Distinct().Count(),
            sharedRevisionCount,
            versionGroups.Length >= 2 && sharedRevisionCount > 0,
            summaries,
            warnings);
    }

    private static EditorialVersionMetrics BuildVersion(
        string skillVersion,
        string rubricVersion,
        IReadOnlyList<EditorialQualityEvaluation> evaluations,
        IReadOnlyList<CandidateReviewEvent> events)
    {
        var candidates = evaluations.Select(item => item.ClipCandidate).GroupBy(item => item.Id)
            .Select(group => group.First()).ToArray();
        var decisions = candidates.Select(item => item.ReviewState).ToArray();
        var distinct = evaluations.Count(item => item.RedundancyState == EditorialRedundancyStates.Distinct);
        var redundant = evaluations.Count(item => item.RedundancyState == EditorialRedundancyStates.Redundant);
        var uncertain = evaluations.Count(item => item.RedundancyState == EditorialRedundancyStates.Uncertain);
        var adjustments = candidates.Select(candidate =>
        {
            var history = events.Where(item => item.ClipCandidateId == candidate.Id)
                .OrderBy(item => item.CreatedAt).ThenBy(item => item.Id).ToArray();
            return history.Length == 0 ? null : new
            {
                Start = Math.Abs(history[^1].NewStartSeconds - history[0].PreviousStartSeconds),
                End = Math.Abs(history[^1].NewEndSeconds - history[0].PreviousEndSeconds)
            };
        }).Where(item => item is not null).ToArray();

        return new(
            skillVersion,
            rubricVersion,
            evaluations.Count,
            candidates.Length,
            candidates.Select(item => item.AnalysisRun.ProjectId).Distinct().Count(),
            candidates.Select(item => item.TranscriptRevisionId).Distinct().Count(),
            decisions.Count(item => item == CandidateReviewStates.Approved),
            decisions.Count(item => item == CandidateReviewStates.Rejected),
            decisions.Count(item => item == CandidateReviewStates.Pending),
            candidates.Length == 0 ? 0 : decisions.Count(item => item != CandidateReviewStates.Pending) / (double)candidates.Length,
            evaluations.Average(item => item.CompletenessScore),
            evaluations.Average(item => item.HookStrengthScore),
            evaluations.Average(item => item.PayoffScore),
            evaluations.Average(item => item.BoundaryScore),
            distinct,
            redundant,
            uncertain,
            distinct + redundant == 0 ? null : redundant / (double)(distinct + redundant),
            adjustments.Length,
            adjustments.Length == 0 ? null : adjustments.Average(item => item!.Start),
            adjustments.Length == 0 ? null : adjustments.Average(item => item!.End));
    }

    private static void Validate(SubmitEditorialQualityEvaluationRequest request)
    {
        if (request.SchemaVersion != EvaluationSchemaVersion)
            throw new ArgumentException("A versão do contrato de avaliação não é suportada.", nameof(request));
        if (string.IsNullOrWhiteSpace(request.Cohort) || !CohortPattern.IsMatch(request.Cohort.Trim()))
            throw new ArgumentException("A coorte deve usar apenas letras minúsculas, números, ponto, hífen ou sublinhado.", nameof(request));
        if (string.IsNullOrWhiteSpace(request.Evaluator) || request.Evaluator.Trim().Length > 100)
            throw new ArgumentException("Informe um identificador de avaliador com até 100 caracteres.", nameof(request));
        if (request.Notes?.Length > 2000)
            throw new ArgumentException("As observações devem ter no máximo 2000 caracteres.", nameof(request));
        foreach (var score in new[] { request.CompletenessScore, request.HookStrengthScore, request.PayoffScore, request.BoundaryScore })
            if (score is < 1 or > 5)
                throw new ArgumentException("Todas as notas humanas devem ficar entre 1 e 5.", nameof(request));
        if (request.RedundancyState is not (EditorialRedundancyStates.Distinct or EditorialRedundancyStates.Redundant or EditorialRedundancyStates.Uncertain))
            throw new ArgumentException("O estado de redundância é inválido.", nameof(request));
        if (request.RedundancyState != EditorialRedundancyStates.Redundant && request.RedundantWithCandidateId is not null)
            throw new ArgumentException("A referência redundante só é permitida quando o estado é redundant.", nameof(request));
        var unknownReasons = request.ReasonCodes.Where(code => !ReasonCodes.Contains(code)).Distinct().ToArray();
        if (unknownReasons.Length > 0)
            throw new ArgumentException($"Códigos de motivo desconhecidos: {string.Join(", ", unknownReasons)}.", nameof(request));
    }
}
