using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.NarrationVoices;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Narration;

public sealed partial class NarrationService
{
    private static async Task<NarrationState> ReadStateAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        if (!await db.ProductionProjects.AsNoTracking().AnyAsync(row => row.Id == id, ct))
            throw NotFound("project_not_found", "Produção narrativa não encontrada.");
        var scriptRow = await db.Set<EnglishScriptRevision>().AsNoTracking().Where(row => row.ProductionProjectId == id)
            .OrderByDescending(row => row.Number).Select(row => (Guid?)row.Id).FirstOrDefaultAsync(ct);
        var scriptId = (Guid?)null;
        List<string> blockers = [];
        if (scriptRow is null)
            blockers.Add("Importe e aprove um roteiro (en ou pt-BR) antes da narração.");
        else
        {
            try
            {
                var approvedScript = await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, id, scriptRow.Value, ct);
                scriptId = approvedScript.Id;
            }
            catch (ProductionRequestException error) when (error.StatusCode == StatusCodes.Status409Conflict)
            {
                blockers.Add(error.Message);
            }
        }

        var revisions = await db.Set<NarrationRevision>().AsNoTracking().Where(row => row.ProductionProjectId == id)
            .Include(row => row.Review).OrderBy(row => row.Number).ToListAsync(ct);
        var current = revisions.Count > 0 ? await FindRevisionAsync(db, id, revisions[^1].Id, ct) : null;
        var profiles = await db.Set<NarrationProfile>().AsNoTracking().Where(row => row.ProductionProjectId == id)
            .OrderBy(row => row.Number).ToListAsync(ct);
        var jobs = await db.Set<NarrationWork>().AsNoTracking().Include(row => row.Job)
            .Where(row => row.ProductionProjectId == id).ToListAsync(ct);
        var audit = await db.Set<NarrationOperation>().AsNoTracking().Where(row => row.ProductionProjectId == id)
            .OrderBy(row => row.Id)
            .Select(row => new NarrationAudit(row.Action, row.RequestId, row.RevisionId, row.SegmentId, row.JobId, row.ProfileId,
                row.CreatedAt, row.AgentRunId, row.Skill, row.SkillVersion, row.Confirmed, row.Reason)).ToListAsync(ct);

        var active = jobs.Any(row => row.Job.Status is JobStatus.Queued or JobStatus.Running);
        // As the request decides: one that was given up does not stop another (IsGeneratingAsync), and a review still waits for it.
        var generating = jobs.Any(row => row.Job.StillServes());
        var canReview = !active && current is not null && current.ScriptRevisionId == scriptId && current.Review is null;
        if (generating)
            blockers.Add("Há um job de narração em andamento.");
        else if (active)
            blockers.Add("A narração cancelada ainda está parando. Espere alguns segundos para revisar.");
        if (scriptId is not null && profiles.Count == 0)
            blockers.Add("Registre um perfil de voz para gerar a narração.");
        if (current is not null && current.ScriptRevisionId != scriptId)
            blockers.Add("A versão de narração se refere a um roteiro anterior.");
        if (canReview && !AllSegmentsApproved(current!))
            blockers.Add("Aprove cada trecho antes de aprovar a narração completa.");

        var approved = revisions.LastOrDefault(row => row.Review?.Decision == Approved);
        var effective = current is not null && current.ScriptRevisionId == scriptId && current.Review?.Decision == Approved ? current.Id : (Guid?)null;
        var capabilities = new NarrationCapabilities(scriptId is not null, scriptId is not null && profiles.Count > 0 && !generating,
            canReview && current!.Segments.Any(row => row.Review is null), canReview && AllSegmentsApproved(current!), canReview);
        return new NarrationState(id, scriptId, current?.Id, approved?.Id, effective, current is null ? null : await DetailAsync(db, current, ct),
            revisions.Select(Summary).ToArray(), profiles.Select(ProfileDetail).ToArray(),
            jobs.OrderByDescending(row => row.Job.CreatedAt).ThenBy(row => row.JobId).Select(JobDetail).ToArray(), capabilities, blockers, audit);
    }

    /// <summary>A generation that still serves who asks for another: one that was given up only takes the time of stopping.</summary>
    private static Task<bool> IsGeneratingAsync(AppDbContext db, Guid id, CancellationToken ct) =>
        db.Jobs.Where(JobRequests.Serves).AnyAsync(job => db.Set<NarrationWork>().Any(row => row.JobId == job.Id && row.ProductionProjectId == id), ct);

    private static Task<bool> HasActiveJobAsync(AppDbContext db, Guid id, CancellationToken ct) =>
        db.Set<NarrationWork>().AnyAsync(row => row.ProductionProjectId == id
            && (row.Job.Status == JobStatus.Queued || row.Job.Status == JobStatus.Running), ct);

    private static Task<NarrationRevision?> CurrentRevisionAsync(AppDbContext db, Guid id, CancellationToken ct) =>
        Revisions(db, id).OrderByDescending(row => row.Number).FirstOrDefaultAsync(ct);

    private static async Task<NarrationProfile> FindProfileAsync(AppDbContext db, Guid id, Guid profileId, CancellationToken ct) =>
        await db.Set<NarrationProfile>().AsNoTracking().SingleOrDefaultAsync(row => row.ProductionProjectId == id && row.Id == profileId, ct)
            ?? throw NotFound("narration_profile_not_found", "Perfil de voz não encontrado nesta produção.");

    private static async Task<NarrationRevision> FindRevisionAsync(AppDbContext db, Guid id, Guid revisionId, CancellationToken ct)
    {
        if (await Revisions(db, id).SingleOrDefaultAsync(row => row.Id == revisionId, ct) is { } revision)
            return revision;
        await NarrationTests.RefuseAsync(db, revisionId, ct);
        throw NotFound("narration_revision_not_found", "Revisão de narração não encontrada nesta produção.");
    }

    private static IQueryable<NarrationRevision> Revisions(AppDbContext db, Guid id) => db.Set<NarrationRevision>()
        .AsNoTracking().Include(row => row.Review).Include(row => row.Segments).ThenInclude(row => row.Review)
        .Where(row => row.ProductionProjectId == id);

    private static NarrationSegment FindSegment(NarrationRevision revision, Guid id) =>
        revision.Segments.SingleOrDefault(row => row.Id == id)
            ?? throw NotFound("narration_segment_not_found", "Trecho de narração não encontrado nesta revisão.");

    private static NarrationVoiceProfileDocument ReadProfile(NarrationProfile profile) =>
        JsonSerializer.Deserialize<NarrationVoiceProfileDocument>(profile.DocumentJson, ProductionJson.Options)
        ?? throw new InvalidOperationException("O perfil persistido não contém um documento de voz.");

    private static bool AllSegmentsApproved(NarrationRevision current) =>
        current.Segments.Count > 0 && current.Segments.All(row => row.Review?.Decision == Approved);

    private static NarrationVoiceProfile ProfileDetail(NarrationProfile profile) =>
        new(profile.Id, profile.Number, profile.CreatedAt, ReadProfile(profile));

    private static NarrationJobDetail JobDetail(NarrationWork work) =>
        new(work.JobId, work.Job.Status, work.Job.Progress, work.Job.ErrorMessage, work.Job.CreatedAt, work.Job.CompletedAt,
            work.ScriptRevisionId, work.ProfileId, work.ResultRevisionId);

    private static NarrationRevisionSummary Summary(NarrationRevision revision) => new(
        revision.Id, revision.Number, revision.ScriptRevisionId, revision.ProfileId, revision.CreatedAt,
        Duration(revision.Frames, revision.SampleRate), revision.LoudnessLufs, revision.TruePeakDb, revision.AudioSha256,
        revision.Review is { } review ? new NarrationReview(review.Decision, review.Reason, review.ReviewedAt) : null);

    private static async Task<NarrationRevisionDetail> DetailAsync(AppDbContext db, NarrationRevision revision, CancellationToken ct) =>
        new(Summary(revision),
            revision.Segments.OrderBy(row => row.Number).Select(row => new NarrationSegmentDetail(row.Id, row.ParagraphId, row.Number,
                row.Text, row.PauseAfterMilliseconds, row.InputSha256, row.AudioSha256, Duration(row.Frames, row.SampleRate), row.Reused,
                row.Review is { } review ? new NarrationReview(review.Decision, review.Reason, review.ReviewedAt, review.InheritedFromSegmentId) : null,
                row.Seed))
                .ToArray(),
            await TranscriptStatusAsync(db, revision.Id, ct));

    private static int Duration(long frames, int sampleRate) =>
        checked((int)decimal.Round(frames * 1000m / sampleRate, 0, MidpointRounding.AwayFromZero));
}
