using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Core.Timeline;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Timeline;

public sealed partial class TimelineService
{
    private static IQueryable<TimelineRevision> Revisions(AppDbContext db, Guid id) =>
        db.Set<TimelineRevision>().AsNoTracking().Where(row => row.ProductionProjectId == id);

    private static Task<TimelineRevision?> CurrentRevisionAsync(AppDbContext db, Guid id, CancellationToken ct) =>
        Revisions(db, id).OrderByDescending(row => row.Number).FirstOrDefaultAsync(ct);

    private static async Task<TimelineRevision> FindRevisionAsync(AppDbContext db, Guid id, Guid revisionId, CancellationToken ct) =>
        await Revisions(db, id).SingleOrDefaultAsync(row => row.Id == revisionId, ct)
        ?? throw NotFound("timeline_revision_not_found", "Revisão da timeline não encontrada para esta produção.");

    private static IQueryable<TimelineOutput> Outputs(AppDbContext db, Guid id) =>
        from output in db.Set<TimelineOutput>().AsNoTracking().Include(row => row.Review)
        join revision in Revisions(db, id) on output.RevisionId equals revision.Id select output;

    private static async Task<TimelineOutput> FindOutputAsync(AppDbContext db, Guid id, Guid outputId, CancellationToken ct) =>
        await Outputs(db, id).SingleOrDefaultAsync(row => row.Id == outputId, ct)
        ?? throw NotFound("timeline_output_not_found", "Vídeo da timeline não encontrado para esta produção.");

    private static Task<TimelineWork> FindWorkAsync(AppDbContext db, Guid jobId, CancellationToken ct) =>
        db.Set<TimelineWork>().AsNoTracking().Include(row => row.Job).SingleAsync(row => row.JobId == jobId, ct);

    private async Task<TimelineRevisionDetail> RevisionDetailAsync(AppDbContext db, TimelineRevision row, CancellationToken ct)
    {
        var document = ReadDocument(row);
        var spans = SceneSpans(await ResolveRevisionAsync(db, row, document, ct));
        return new TimelineRevisionDetail(row.Id, row.Number, row.NarrationRevisionId, row.ScriptRevisionId, row.DocumentSha256, row.CreatedAt, document, spans);
    }

    private static TimelineRevisionSummary Summary(TimelineRevision row) =>
        new(row.Id, row.Number, row.NarrationRevisionId, row.ScriptRevisionId, row.DocumentSha256, row.CreatedAt);

    private static TimelineJobDetail JobDetail(TimelineWork row) => new(row.JobId, row.RevisionId, row.Mode, row.Job.Status, row.Job.Progress,
        row.Job.ErrorMessage, row.OutputId, row.Job.CreatedAt, row.Job.CompletedAt);

    private static TimelineOutputDetail OutputDetail(TimelineOutput row) => new(row.Id, row.RevisionId, row.Mode, row.VideoSha256, row.DurationFrames,
        TimelineDocument.FramesPerSecond, row.Width, row.Height, row.ReusedScenes, row.CreatedAt,
        row.Review is { } review ? new TimelineOutputDecision(review.Decision, review.Reason, review.ReviewedAt) : null);

    private static TimelineMusicAssetDetail MusicDetail(TimelineMusicAsset row) =>
        new(row.Id, row.Title, row.Creator, row.License, row.Authorization, row.SourceUrl, row.Sha256, row.CreatedAt);

    private async Task<TimelineState> ReadStateAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var revisions = await Revisions(db, id).OrderByDescending(row => row.Number).ToListAsync(ct);
        var current = revisions.FirstOrDefault();
        var currentDetail = current is null ? null : await RevisionDetailAsync(db, current, ct);
        var jobs = await (from work in db.Set<TimelineWork>().AsNoTracking().Include(row => row.Job)
                          join revision in Revisions(db, id) on work.RevisionId equals revision.Id select work).ToListAsync(ct);
        var outputs = await Outputs(db, id).ToListAsync(ct);
        var music = await db.Set<TimelineMusicAsset>().AsNoTracking().Where(row => row.ProductionProjectId == id).ToListAsync(ct);
        var audit = await db.Set<TimelineOperation>().AsNoTracking().Where(row => row.ProductionProjectId == id).OrderBy(row => row.Id)
            .Select(row => new TimelineAudit(row.Action, row.RequestId, row.AgentRunId, row.Skill, row.SkillVersion, row.CreatedAt,
                row.RevisionId, row.JobId, row.OutputId, row.MusicId, row.Confirmed, row.Reason)).ToListAsync(ct);

        NarrationRevision? narration = null;
        List<string> blockers = [];
        var canCreate = false;
        var canUseCurrent = false;
        try
        {
            narration = await CurrentNarrationAsync(db, id, ct);
            await TemplateAsync(db, id, narration, ct);
            canCreate = true;
            if (current is not null)
            {
                await RequireCurrentRevisionAsync(db, id, current.Id, ct);
                canUseCurrent = true;
            }
        }
        catch (ProductionRequestException error) when (error.StatusCode is 400 or 409)
        {
            blockers.Add(error.Message);
        }

        var approved = canUseCurrent ? outputs.SingleOrDefault(row => row.RevisionId == current!.Id && row.Mode == Final
            && row.Review?.Decision == Approved && File.Exists(OutputPath(row)))?.Id : null;
        return new TimelineState(id, narration?.Id, narration?.ScriptRevisionId, current?.Id, currentDetail, revisions.Select(Summary).ToArray(),
            jobs.OrderByDescending(row => row.Job.CreatedAt).ThenBy(row => row.JobId).Select(JobDetail).ToArray(),
            outputs.OrderByDescending(row => row.CreatedAt).ThenBy(row => row.Id).Select(OutputDetail).ToArray(), approved,
            music.OrderByDescending(row => row.CreatedAt).ThenBy(row => row.Id).Select(MusicDetail).ToArray(), canCreate, blockers, audit);
    }
}
