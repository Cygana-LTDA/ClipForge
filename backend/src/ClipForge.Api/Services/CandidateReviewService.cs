using System.Data;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record CandidateReviewResult(ClipCandidate Candidate, Guid? CurrentRevisionId);
public sealed record CandidatePromotionResult(Clip Clip, bool AlreadyPromoted);

public sealed class CandidateReviewService(
    IDbContextFactory<AppDbContext> factory,
    ITranscriptSnapshotReader snapshotReader)
{
    private readonly SemaphoreSlim _promotionLock = new(1, 1);

    public async Task<CandidateReviewResult> UpdateAsync(
        Guid candidateId,
        UpdateCandidateReviewRequest request,
        CancellationToken ct)
    {
        var state = string.IsNullOrWhiteSpace(request.State) ? "" : request.State.Trim().ToLowerInvariant();
        if (state is not (CandidateReviewStates.Pending or CandidateReviewStates.Approved or CandidateReviewStates.Rejected))
            throw new ArgumentException("Estado de revisão inválido.", nameof(request));

        await using var db = await factory.CreateDbContextAsync(ct);
        var candidate = await db.ClipCandidates
            .Include(item => item.AnalysisRun)
            .Include(item => item.TranscriptRevision)
            .FirstOrDefaultAsync(item => item.Id == candidateId, ct)
            ?? throw new KeyNotFoundException(NotFoundSentences.NoCandidate);
        var project = await db.Projects.FindAsync([candidate.AnalysisRun.ProjectId], ct)
            ?? throw new InvalidOperationException("O projeto do candidato não existe mais.");

        if (candidate.PromotedClipId is not null &&
            (state != CandidateReviewStates.Approved ||
             Math.Abs(request.StartSeconds - candidate.StartSeconds) > 0.001 ||
             Math.Abs(request.EndSeconds - candidate.EndSeconds) > 0.001))
            throw new InvalidOperationException("Um candidato já promovido não pode mais ser alterado.");

        var intervalError = ProjectValidation.ValidateInterval(request.StartSeconds, request.EndSeconds, project.DurationSeconds);
        if (intervalError is not null) throw new ArgumentException(intervalError, nameof(request));

        var snapshot = await snapshotReader.ReadAsync(ToSource(candidate.TranscriptRevision), ct);
        var range = SnapToWords(snapshot, request.StartSeconds, request.EndSeconds);
        var timestamps = WordTimestampMapper.Map(snapshot, range);
        intervalError = ProjectValidation.ValidateInterval(timestamps.StartSeconds, timestamps.EndSeconds, project.DurationSeconds);
        if (intervalError is not null) throw new ArgumentException(intervalError, nameof(request));

        db.CandidateReviewEvents.Add(new CandidateReviewEvent
        {
            Id = Guid.NewGuid(),
            ClipCandidateId = candidate.Id,
            PreviousState = candidate.ReviewState,
            NewState = state,
            PreviousStartWordIndex = candidate.StartWordIndex,
            PreviousEndWordIndex = candidate.EndWordIndex,
            NewStartWordIndex = range.StartWordIndex,
            NewEndWordIndex = range.EndWordIndex,
            PreviousStartSeconds = candidate.StartSeconds,
            PreviousEndSeconds = candidate.EndSeconds,
            NewStartSeconds = timestamps.StartSeconds,
            NewEndSeconds = timestamps.EndSeconds
        });

        candidate.StartWordIndex = range.StartWordIndex;
        candidate.EndWordIndex = range.EndWordIndex;
        candidate.StartSeconds = timestamps.StartSeconds;
        candidate.EndSeconds = timestamps.EndSeconds;
        candidate.ReviewState = state;
        await db.SaveChangesAsync(ct);

        var currentRevisionId = await db.TranscriptRevisions
            .Where(item => item.ProjectId == project.Id && item.IsCurrent)
            .Select(item => (Guid?)item.Id)
            .FirstOrDefaultAsync(ct);
        return new(candidate, currentRevisionId);
    }

    public async Task<CandidatePromotionResult> PromoteAsync(
        Guid candidateId,
        PromoteCandidateRequest request,
        CancellationToken ct)
    {
        await _promotionLock.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, ct);
            var candidate = await db.ClipCandidates
                .Include(item => item.AnalysisRun)
                .FirstOrDefaultAsync(item => item.Id == candidateId, ct)
                ?? throw new KeyNotFoundException(NotFoundSentences.NoCandidate);

            if (candidate.PromotedClipId is Guid existingId)
            {
                var existing = await db.Clips.FindAsync([existingId], ct)
                    ?? throw new InvalidOperationException("O corte promovido não existe mais.");
                await transaction.CommitAsync(ct);
                return new(existing, true);
            }

            var currentRevisionId = await db.TranscriptRevisions
                .Where(item => item.ProjectId == candidate.AnalysisRun.ProjectId && item.IsCurrent)
                .Select(item => (Guid?)item.Id)
                .FirstOrDefaultAsync(ct);
            if (currentRevisionId != candidate.TranscriptRevisionId)
                throw new InvalidOperationException("Este candidato pertence a uma revisão antiga da transcrição e não pode ser promovido.");
            if (candidate.ReviewState != CandidateReviewStates.Approved)
                throw new InvalidOperationException("Aprove o candidato antes de transformá-lo em corte.");

            var project = await db.Projects.FirstOrDefaultAsync(item => item.Id == candidate.AnalysisRun.ProjectId, ct)
                ?? throw new InvalidOperationException("O projeto do candidato não existe mais.");
            var intervalError = ProjectValidation.ValidateInterval(candidate.StartSeconds, candidate.EndSeconds, project.DurationSeconds);
            if (intervalError is not null) throw new InvalidOperationException(intervalError);

            var sequenceNumber = (await db.Clips.Where(item => item.ProjectId == project.Id)
                .Select(item => (int?)item.SequenceNumber).MaxAsync(ct) ?? 0) + 1;
            var metadata = await TranscriptService.CreateClipMetadataAsync(
                project.TranscriptJsonPath, candidate.StartSeconds, candidate.EndSeconds, candidate.Title, ct);
            var candidateDescription = string.Join(" ", new[] { candidate.Hook, candidate.Justification }
                .Where(value => !string.IsNullOrWhiteSpace(value)).Select(value => value.Trim()));
            var captionStyle = CaptionStyles.Normalize(request.CaptionStyle);
            var captionStyleOptions = CaptionStyles.NormalizeOptions(captionStyle, request.CaptionStyleOptions);

            var clip = new Clip
            {
                Id = Guid.NewGuid(),
                ProjectId = candidate.AnalysisRun.ProjectId,
                SequenceNumber = sequenceNumber,
                Title = metadata.Title,
                Description = string.IsNullOrWhiteSpace(candidateDescription) ? metadata.Description : candidateDescription[..Math.Min(1000, candidateDescription.Length)],
                CaptionStyle = captionStyle,
                CaptionStyleOptionsJson = CaptionStyles.SerializeOptions(captionStyleOptions),
                AppearanceJson = ClipAppearance.Serialize(request.Appearance),
                StartSeconds = candidate.StartSeconds,
                EndSeconds = candidate.EndSeconds,
                SubtitlesEnabled = request.SubtitlesEnabled,
                Status = "draft"
            };
            db.Clips.Add(clip);
            candidate.PromotedClip = clip;
            candidate.PromotedClipId = clip.Id;
            await db.SaveChangesAsync(ct);
            await transaction.CommitAsync(ct);
            return new(clip, false);
        }
        finally
        {
            _promotionLock.Release();
        }
    }

    private static WordRange SnapToWords(TranscriptSnapshot snapshot, double startSeconds, double endSeconds)
    {
        snapshot.EnsureWordAnalysisCompatible();
        var start = snapshot.Words.FirstOrDefault(word => word.EndSeconds > startSeconds);
        var end = snapshot.Words.LastOrDefault(word => word.StartSeconds < endSeconds);
        if (start is null || end is null || end.Index < start.Index)
            throw new ArgumentException("O intervalo ajustado precisa conter ao menos uma palavra transcrita.");
        return new(start.Index, end.Index);
    }

    private static TranscriptRevisionSource ToSource(TranscriptRevision revision) => new(
        revision.SchemaVersion,
        revision.JsonPath,
        revision.DurationSeconds,
        revision.WordCount,
        revision.IsWordAnalysisCompatible,
        revision.IncompatibilityReason,
        revision.ContentHash);
}
