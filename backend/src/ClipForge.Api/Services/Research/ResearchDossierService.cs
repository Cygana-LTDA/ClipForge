using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using static ClipForge.Api.Services.Research.ResearchDossierValidation;

namespace ClipForge.Api.Services.Research;

public sealed class ResearchDossierService(
    IDbContextFactory<AppDbContext> dbFactory, VideoPlanService planning, TimeProvider timeProvider)
{
    private const string ImportAction = "import_research";

    public Task<ResearchDossierDetail> GetAsync(Guid id, CancellationToken ct) =>
        ReadSnapshotAsync((db, token) => ReadDetailAsync(db, id, token), ct);

    public async Task<ResearchDossierRevisionDetail> GetRevisionAsync(Guid id, Guid revisionId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        return await ReadRevisionAsync(db, id, revisionId, ct);
    }

    public async Task<ResearchExportPackage> ExportAsync(Guid id, CancellationToken ct)
    {
        var snapshot = await ReadSnapshotAsync(async (db, token) =>
        {
            var state = await FindBriefAsync(db, id, token);
            var current = await GetCurrentRevisionAsync(db, id, token);
            var revision = state.Revision;
            return new ResearchExportPackage(id, revision.Id,
                new ProductionBrief(revision.Title, revision.Language, revision.Audience, revision.Format, revision.TargetDurationSeconds),
                current?.Id, current, PlanningSource: null);
        }, ct);
        return snapshot with { PlanningSource = await ReadPlanningSourceAsync(planning, id, ct) };
    }

    // The planning link and its content are created with the project and immutable.
    internal static async Task<VideoPlanProductionSource?> ReadPlanningSourceAsync(
        VideoPlanService plans, Guid projectId, CancellationToken ct)
    {
        try { return await plans.GetProductionSourceAsync(projectId, ct); }
        catch (ProductionRequestException error) when (error.Code == "video_plan_link_not_found") { return null; }
    }

    public Task<ResearchDossierPreview> PreviewImportAsync(Guid id, ImportResearchDossierRequest input, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(input.Actor);
        var document = Validate(id, input.Package, timeProvider.GetUtcNow());
        var package = input.Package!;
        return ReadSnapshotAsync(async (db, token) =>
        {
            await CheckImportStateAsync(db, id, package, token);
            return new ResearchDossierPreview(ImportAction, package.BriefRevisionId, package.ExpectedResearchRevisionId,
                document.Sources.Count, document.Claims.Count, document.Gaps.Count, ApprovalBlockers(document));
        }, ct);
    }

    public Task<ResearchDossierDetail> ImportAsync(Guid id, ImportResearchDossierRequest input, string key, CancellationToken ct)
    {
        var document = Validate(id, input.Package, timeProvider.GetUtcNow());
        var package = input.Package!;
        return MutateAsync(ImportAction, id, package, input.Actor, key, null, null, async (db, now, token) =>
        {
            var current = await CheckImportStateAsync(db, id, package, token);
            var documentJson = JsonSerializer.Serialize(document, ProductionJson.Options);
            if (current is not null && current.BriefRevisionId == package.BriefRevisionId && current.DocumentJson == documentJson)
                throw Conflict("no_research_changes", "Este dossiê já está salvo na revisão corrente.");
            var revision = new ResearchDossierRevision
            {
                Id = Guid.NewGuid(), ProductionProjectId = id, BriefRevisionId = package.BriefRevisionId,
                Number = (current?.Number ?? 0) + 1, CreatedAt = now, DocumentJson = documentJson,
            };
            db.Set<ResearchDossierRevision>().Add(revision);
            return revision.Id;
        }, ct);
    }

    public Task<ResearchDossierDetail> ReviewAsync(Guid id, Guid revisionId, ReviewResearchDossierRequest input,
        string key, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(input.Actor);
        if (input.Actor?.IsAgent == true)
            throw new ProductionRequestException(StatusCodes.Status403Forbidden, "human_review_required",
                "Somente uma pessoa pode registrar a decisão factual.");
        ProductionProjectService.ValidateConfirmation(input.Confirmed, input.Reason);
        if (input.Decision is not (Approved or Rejected))
            throw BadRequest("invalid_research_decision", "Informe approved ou rejected.");
        var action = input.Decision == Approved ? "approve_research" : "reject_research";
        return MutateAsync(action, id, new { revisionId, input.Decision, input.Reason }, input.Actor, key, true, input.Reason,
            async (db, now, token) =>
            {
                var brief = await RequireCurrentApprovedBriefAsync(db, id, token);
                var current = await CurrentRow(db, id).FirstOrDefaultAsync(token);
                if (current?.Id != revisionId || current.BriefRevisionId != brief.Id)
                    throw Conflict("stale_research_revision", "A revisão corrente ou seu briefing mudou. Leia o estado atual.");
                if (current.Review is not null)
                    throw Conflict("research_already_reviewed", "A revisão da pesquisa já tem uma decisão registrada.");
                if (input.Decision == Approved)
                {
                    var blockers = ApprovalBlockers(ReadDocument(current));
                    if (blockers.Count > 0)
                        throw Conflict("research_approval_blocked", string.Join(" ", blockers));
                }
                db.Set<ResearchDossierReview>().Add(new ResearchDossierReview
                {
                    ResearchRevisionId = revisionId, Decision = input.Decision!, Reason = input.Reason, ReviewedAt = now,
                });
                return revisionId;
            }, ct);
    }

    internal static async Task<ProductionRevision> RequireCurrentApprovedBriefAsync(
        AppDbContext db, Guid productionProjectId, CancellationToken ct)
    {
        var brief = await FindBriefAsync(db, productionProjectId, ct);
        if (!brief.Active)
            throw Conflict("project_cancelled", "A produção narrativa está cancelada.");
        if (brief.Revision.Review?.Decision != Approved)
            throw Conflict("brief_approval_required", "Aprove o briefing atual antes de avançar.");
        return brief.Revision;
    }

    internal static async Task<ResearchDossierRevisionDetail> RequireCurrentApprovedRevisionAsync(
        AppDbContext db, Guid productionProjectId, Guid researchRevisionId, CancellationToken ct)
    {
        var brief = await RequireCurrentApprovedBriefAsync(db, productionProjectId, ct);
        var current = await GetCurrentRevisionAsync(db, productionProjectId, ct);
        if (current?.Id != researchRevisionId || current.BriefRevisionId != brief.Id || current.Review?.Decision != Approved)
            throw Conflict("research_approval_required", "Use a revisão factual aprovada e corrente do briefing atual.");
        return current;
    }

    internal static async Task<ResearchDossierRevisionDetail?> GetCurrentRevisionAsync(
        AppDbContext db, Guid productionProjectId, CancellationToken ct)
    {
        var current = await CurrentRow(db, productionProjectId).FirstOrDefaultAsync(ct);
        return current is null ? null : ToDetail(current);
    }

    internal static async Task<ResearchDossierRevisionDetail> ReadRevisionAsync(
        AppDbContext db, Guid productionProjectId, Guid researchRevisionId, CancellationToken ct)
    {
        var revision = await Revisions(db, productionProjectId).SingleOrDefaultAsync(item => item.Id == researchRevisionId, ct)
            ?? throw NotFound("research_revision_not_found", "Revisão de pesquisa não encontrada nesta produção.");
        return ToDetail(revision);
    }

    private async Task<ResearchDossierDetail> MutateAsync(
        string action, Guid id, object body, ProductionActor? actor, string key, bool? confirmed, string? reason,
        Func<AppDbContext, DateTimeOffset, CancellationToken, Task<Guid>> apply, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(actor);
        if (!ProductionProjectService.IsIdentifier(key))
            throw BadRequest("invalid_idempotency_key", "Informe um Idempotency-Key válido de até 128 caracteres.");
        var fingerprint = ProductionArtifactStore.GetHash(
            JsonSerializer.SerializeToUtf8Bytes(new { version = 1, action, id, body }, ProductionJson.Options));
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // A concurrent review/import cannot slip between checking the active brief and recording this revision.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: false);
        await db.Database.UseTransactionAsync(transaction, ct);
        var previous = await db.Set<ResearchDossierOperation>().AsNoTracking().SingleOrDefaultAsync(item => item.IdempotencyKey == key, ct);
        if (previous is not null)
        {
            if (previous.Fingerprint != fingerprint)
                throw Conflict("idempotency_conflict", "O Idempotency-Key já foi usado para outra operação de pesquisa.");
            return await ReadDetailAsync(db, id, ct);
        }

        var now = timeProvider.GetUtcNow();
        var revisionId = await apply(db, now, ct);
        db.Set<ResearchDossierOperation>().Add(new ResearchDossierOperation
        {
            ProductionProjectId = id, RevisionId = revisionId, Action = action, IdempotencyKey = key, Fingerprint = fingerprint,
            RequestId = actor?.RequestId ?? key, AgentRunId = actor?.AgentRunId, Skill = actor?.Skill, SkillVersion = actor?.SkillVersion,
            Confirmed = confirmed, Reason = reason, CreatedAt = now,
        });
        await db.SaveChangesAsync(ct);
        var detail = await ReadDetailAsync(db, id, ct);
        await transaction.CommitAsync(ct);
        return detail;
    }

    private async Task<T> ReadSnapshotAsync<T>(Func<AppDbContext, CancellationToken, Task<T>> read, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: true);
        await db.Database.UseTransactionAsync(transaction, ct);
        return await read(db, ct);
    }

    private static async Task<ResearchDossierRevision?> CheckImportStateAsync(
        AppDbContext db, Guid id, ResearchImportPackage package, CancellationToken ct)
    {
        var brief = await RequireCurrentApprovedBriefAsync(db, id, ct);
        if (brief.Id != package.BriefRevisionId)
            throw Conflict("stale_brief_revision", "O pacote referencia outro briefing. Exporte um novo pacote.");
        var current = await CurrentRow(db, id).FirstOrDefaultAsync(ct);
        if (current?.Id != package.ExpectedResearchRevisionId)
            throw Conflict("stale_research_revision", "A revisão atual do dossiê mudou. Exporte um novo pacote.");
        return current;
    }

    private static async Task<ResearchDossierDetail> ReadDetailAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var brief = await FindBriefAsync(db, id, ct);
        var current = await GetCurrentRevisionAsync(db, id, ct);
        var revisions = await Revisions(db, id).OrderBy(item => item.Number).Select(item =>
            new ResearchDossierRevisionSummary(item.Id, item.Number, item.BriefRevisionId, item.CreatedAt, item.Review == null ? null
                : new ResearchDossierDecision(item.Review.Decision, item.Review.Reason, item.Review.ReviewedAt))).ToListAsync(ct);
        var audit = await db.Set<ResearchDossierOperation>().AsNoTracking().Where(item => item.ProductionProjectId == id)
            .OrderBy(item => item.Id).Select(item => new ResearchDossierAudit(item.Action, item.RevisionId, item.RequestId,
                item.AgentRunId, item.Skill, item.SkillVersion, item.CreatedAt, item.Confirmed, item.Reason)).ToListAsync(ct);

        List<string> blockers = [];
        if (!brief.Active)
            blockers.Add("A produção narrativa está cancelada.");
        if (brief.Revision.Review?.Decision != Approved)
            blockers.Add("Aprove o briefing atual antes de avançar.");
        if (current is not null && current.BriefRevisionId != brief.Revision.Id)
            blockers.Add("Importe um dossiê baseado no briefing atual.");
        if (current is not null)
            blockers.AddRange(ApprovalBlockers(current.Document));

        var canImport = brief.Active && brief.Revision.Review?.Decision == Approved;
        var canReview = canImport && current is not null && current.BriefRevisionId == brief.Revision.Id && current.Review is null;
        var approved = revisions.LastOrDefault(revision => revision.Review?.Decision == Approved);
        return new ResearchDossierDetail(id, brief.Revision.Id, current?.Id, approved?.Id, current, revisions, audit,
            new ResearchDossierCapabilities(canImport, canReview, canReview && blockers.Count == 0), blockers);
    }

    private static async Task<BriefState> FindBriefAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var project = await db.ProductionProjects.AsNoTracking().Include(item => item.Revisions).ThenInclude(item => item.Review)
            .SingleOrDefaultAsync(item => item.Id == id, ct)
            ?? throw NotFound("project_not_found", "Produção narrativa não encontrada.");
        var revision = project.Revisions.MaxBy(item => item.Number)
            ?? throw new InvalidOperationException("Uma produção persistida deve ter uma revisão de briefing.");
        return new BriefState(revision, project.Status == "active");
    }

    private static IQueryable<ResearchDossierRevision> Revisions(AppDbContext db, Guid id) =>
        db.Set<ResearchDossierRevision>().AsNoTracking().Include(item => item.Review)
            .Where(item => item.ProductionProjectId == id);

    private static IOrderedQueryable<ResearchDossierRevision> CurrentRow(AppDbContext db, Guid id) =>
        Revisions(db, id).OrderByDescending(item => item.Number);

    private static ResearchDossierDocument ReadDocument(ResearchDossierRevision revision) =>
        JsonSerializer.Deserialize<ResearchDossierDocument>(revision.DocumentJson, ProductionJson.Options)
        ?? throw new InvalidOperationException("A revisão persistida não contém um dossiê.");

    private static ResearchDossierRevisionDetail ToDetail(ResearchDossierRevision revision) => new(
        revision.Id, revision.Number, revision.BriefRevisionId, revision.CreatedAt, ReadDocument(revision),
        revision.Review is { } review ? new ResearchDossierDecision(review.Decision, review.Reason, review.ReviewedAt) : null);

    private sealed record BriefState(ProductionRevision Revision, bool Active);
}
