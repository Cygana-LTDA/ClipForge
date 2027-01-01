using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record PerformanceImportResult(PerformanceImportBatch Batch, bool AlreadyImported);
public sealed record ClipPerformanceObservationDto(
    Guid Id,
    Guid BatchId,
    Guid ClipId,
    string Provider,
    string? CampaignId,
    string? AssetId,
    DateTimeOffset ObservedAt,
    long Views,
    long Impressions,
    long Clicks,
    long Likes,
    long Comments,
    long Shares,
    double? WatchTimeSeconds,
    decimal? Spend,
    string? Currency,
    Guid? OriginCandidateId,
    string? OriginSkillVersion);

public sealed class PerformanceImportRejectedException(
    string message,
    IReadOnlyList<CandidateValidationError> errors) : InvalidOperationException(message)
{
    public IReadOnlyList<CandidateValidationError> Errors { get; } = errors;
}

public sealed class PerformanceImportService(IDbContextFactory<AppDbContext> factory)
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public async Task<PerformanceImportResult> ImportAsync(string json, CancellationToken ct)
    {
        var parsed = PerformanceImportParser.Parse(json);
        if (!parsed.IsValid)
            throw new PerformanceImportRejectedException("O arquivo de métricas é inválido.", parsed.Errors);
        var document = parsed.Document!;
        var canonical = JsonSerializer.Serialize(document, JsonOptions);
        var fingerprint = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
        await using var db = await factory.CreateDbContextAsync(ct);
        var existing = await db.PerformanceImportBatches.AsSplitQuery().Include(item => item.Observations)
            .FirstOrDefaultAsync(item => item.Fingerprint == fingerprint, ct);
        if (existing is not null) return new(existing, true);

        var clipIds = document.Observations.Select(item => item.ClipId).Distinct().ToArray();
        var existingClipIds = await db.Clips.AsNoTracking().Where(item => clipIds.Contains(item.Id))
            .Select(item => item.Id).ToListAsync(ct);
        var missing = clipIds.Except(existingClipIds).ToArray();
        if (missing.Length > 0)
        {
            var errors = document.Observations.Select((item, index) => new { item.ClipId, index })
                .Where(item => missing.Contains(item.ClipId))
                .Select(item => new CandidateValidationError("clip_not_found", $"$.observations[{item.index}].clipId", "O corte não existe neste ClipForge."))
                .ToArray();
            throw new PerformanceImportRejectedException("O arquivo referencia cortes desconhecidos.", errors);
        }

        var batch = new PerformanceImportBatch
        {
            Id = Guid.NewGuid(),
            Provider = document.Source.Provider.Trim(),
            AccountReference = document.Source.AccountReference.Trim(),
            AuthorizationReference = document.Source.AuthorizationReference.Trim(),
            Fingerprint = fingerprint
        };
        foreach (var item in document.Observations)
        {
            batch.Observations.Add(new ClipPerformanceObservation
            {
                Id = Guid.NewGuid(),
                ClipId = item.ClipId,
                CampaignId = EmptyToNull(item.CampaignId),
                AssetId = EmptyToNull(item.AssetId),
                ObservedAt = item.ObservedAt,
                Views = item.Metrics.Views,
                Impressions = item.Metrics.Impressions,
                Clicks = item.Metrics.Clicks,
                Likes = item.Metrics.Likes,
                Comments = item.Metrics.Comments,
                Shares = item.Metrics.Shares,
                WatchTimeSeconds = item.Metrics.WatchTimeSeconds,
                Spend = item.Metrics.Spend,
                Currency = item.Metrics.Currency?.ToUpperInvariant()
            });
        }
        db.PerformanceImportBatches.Add(batch);
        try { await db.SaveChangesAsync(ct); }
        catch (DbUpdateException)
        {
            db.ChangeTracker.Clear();
            var concurrent = await db.PerformanceImportBatches.AsSplitQuery().Include(item => item.Observations)
                .FirstOrDefaultAsync(item => item.Fingerprint == fingerprint, ct);
            if (concurrent is null) throw;
            return new(concurrent, true);
        }
        return new(batch, false);
    }

    public async Task<IReadOnlyList<ClipPerformanceObservationDto>> GetClipHistoryAsync(Guid clipId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        if (!await db.Clips.AsNoTracking().AnyAsync(item => item.Id == clipId, ct))
            throw new KeyNotFoundException(NotFoundSentences.NoClip);
        var origin = await db.ClipCandidates.AsNoTracking().Include(item => item.AnalysisRun)
            .Where(item => item.PromotedClipId == clipId)
            .Select(item => new { CandidateId = (Guid?)item.Id, SkillVersion = item.AnalysisRun.PromptVersion })
            .FirstOrDefaultAsync(ct);
        return (await db.ClipPerformanceObservations.AsNoTracking().Include(item => item.PerformanceImportBatch)
                .Where(item => item.ClipId == clipId).ToListAsync(ct))
            .OrderBy(item => item.ObservedAt)
            .Select(item => new ClipPerformanceObservationDto(
                item.Id, item.PerformanceImportBatchId, item.ClipId, item.PerformanceImportBatch.Provider,
                item.CampaignId, item.AssetId, item.ObservedAt, item.Views, item.Impressions, item.Clicks,
                item.Likes, item.Comments, item.Shares, item.WatchTimeSeconds, item.Spend, item.Currency,
                origin?.CandidateId, origin?.SkillVersion)).ToArray();
    }

    private static string? EmptyToNull(string? value) => string.IsNullOrWhiteSpace(value) ? null : value.Trim();
}
