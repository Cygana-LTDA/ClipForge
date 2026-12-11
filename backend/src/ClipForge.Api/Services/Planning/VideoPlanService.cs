using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using static ClipForge.Api.Services.Planning.VideoPlanValidation;

namespace ClipForge.Api.Services.Planning;

public sealed class VideoPlanService(
    IDbContextFactory<AppDbContext> dbFactory, ProductionProjectService production, TimeProvider timeProvider)
{
    private const string CreatePlan = "create_plan";
    private const string RevisePlan = "revise_plan";
    private const string ApplyPackage = "apply_package";
    private const string Handoff = "handoff";
    private const string RecoverHandoff = "recover_handoff";

    // Previews leave no database writes. A pending preview may be reissued after a process restart.
    private readonly byte[] previewKey = RandomNumberGenerator.GetBytes(32);

    public async Task<IReadOnlyList<VideoPlanSummary>> ListAsync(
        string? q, string? status, string? series, DateOnly? targetFrom, DateOnly? targetTo, CancellationToken ct)
    {
        Filters(q, status, series, targetFrom, targetTo);
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var revisions = db.Set<VideoPlanRevision>().AsNoTracking();
        var query = from plan in db.Set<VideoPlan>().AsNoTracking()
                    join revision in revisions on plan.Id equals revision.VideoPlanId
                    where !revisions.Any(other => other.VideoPlanId == plan.Id && other.Number > revision.Number)
                    select new { Plan = plan, Revision = revision };
        if (q is not null)
        {
            var search = q.Trim();
            if (Guid.TryParse(search, out var id))
                query = query.Where(item => item.Plan.Id == id);
            else
            {
                var key = SearchKey(search);
                query = query.Where(item => item.Revision.SearchText.Contains(key));
            }
        }
        if (series is not null)
        {
            var key = SearchKey(series.Trim());
            query = query.Where(item => item.Revision.SeriesKey == key);
        }
        if (targetFrom is not null)
            query = query.Where(item => item.Revision.TargetDate >= targetFrom);
        if (targetTo is not null)
            query = query.Where(item => item.Revision.TargetDate <= targetTo);
        if (status == InProduction)
            query = query.Where(item => item.Plan.Link != null && item.Revision.Status != Archived);
        else if (status == Archived)
            query = query.Where(item => item.Revision.Status == Archived);
        else if (status is not null)
            query = query.Where(item => item.Plan.Link == null && item.Revision.Status == status);

        var matches = await query.Select(item => new
        {
            item.Plan.Id, item.Revision.Title, item.Revision.Theme, item.Revision.Series, item.Revision.Priority,
            item.Revision.TargetDate, item.Revision.Status, item.Revision.OpportunityId,
            ProductionId = item.Plan.Link == null ? (Guid?)null : item.Plan.Link.ProductionProjectId,
            CurrentRevisionId = item.Revision.Id, item.Plan.CreatedAt, item.Plan.UpdatedAt,
        }).ToListAsync(ct);
        return matches.OrderByDescending(item => item.UpdatedAt).ThenBy(item => item.Id)
            .Select(item => new VideoPlanSummary(item.Id, item.Title, item.Theme, item.Series, item.Priority,
                item.TargetDate, EffectiveStatus(item.Status, item.ProductionId is not null), item.OpportunityId,
                item.ProductionId, item.CurrentRevisionId, item.CreatedAt, item.UpdatedAt))
            .ToArray();
    }

    public Task<VideoPlanDetail> GetAsync(Guid id, CancellationToken ct) =>
        ReadSnapshotAsync((db, token) => ReadDetailAsync(db, id, token), ct);

    public async Task<VideoPlanRevisionDetail> GetRevisionAsync(Guid id, Guid revisionId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        return ToRevisionDetail(await FindRevisionAsync(db, id, revisionId, ct));
    }

    public async Task<VideoPlanProductionSource> GetProductionSourceAsync(Guid productionProjectId, CancellationToken ct)
    {
        return await ReadSnapshotAsync(async (db, token) =>
        {
            var link = await db.Set<VideoPlanProductionLink>().AsNoTracking()
                .SingleOrDefaultAsync(item => item.ProductionProjectId == productionProjectId, token)
                ?? throw NotFound("video_plan_link_not_found", "A produção não possui uma pauta vinculada.");
            var revision = await FindRevisionAsync(db, link.VideoPlanId, link.VideoPlanRevisionId, token);
            return new VideoPlanProductionSource(link.VideoPlanId, link.VideoPlanRevisionId, link.ProductionProjectId,
                link.CreatedAt, ToRevisionDetail(revision));
        }, ct);
    }

    public async Task<VideoPlanPackage> ExportPackageAsync(Guid id, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var plan = await FindCurrentPlanAsync(db, id, ct);
        return new VideoPlanPackage(VideoPlanPackage.ContractName, VideoPlanPackage.CurrentVersion, id,
            plan.Revision.Id, ReadDocument(plan.Revision));
    }

    public async Task<string> ExportContextAsync(Guid id, CancellationToken ct) =>
        VideoPlanMarkdown.Write(await GetAsync(id, ct));

    public Task<VideoPlanMutation> CreateAsync(CreateVideoPlanRequest input, string key, CancellationToken ct)
    {
        var document = Document(input.Document);
        return MutateAsync(CreatePlan, null, document, input.Actor, key, null, null,
            async (db, now, _, token) =>
            {
                await CheckOpportunityAsync(db, document, token);
                var plan = new VideoPlan { Id = Guid.NewGuid(), CreatedAt = now, UpdatedAt = now };
                var revision = NewRevision(plan.Id, 1, document, now);
                db.Set<VideoPlan>().Add(plan);
                db.Set<VideoPlanRevision>().Add(revision);
                return new MutationTarget(plan.Id, revision.Id);
            }, ct);
    }

    public async Task<VideoPlanPreview> PreviewCreateAsync(CreateVideoPlanRequest input, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(input.Actor);
        var document = Document(input.Document);
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await CheckOpportunityAsync(db, document, ct);
        return new VideoPlanPreview(CreatePlan, null, null, [$"Criar pauta «{document.Title}» como primeira revisão."]);
    }

    public Task<VideoPlanMutation> ReviseAsync(Guid id, ReviseVideoPlanRequest input, string key, CancellationToken ct) =>
        ChangeDocumentAsync(RevisePlan, id, input.ExpectedRevisionId, input.Document, input.Actor, key, null, ct);

    public Task<VideoPlanPreview> PreviewRevisionAsync(Guid id, ReviseVideoPlanRequest input, CancellationToken ct) =>
        PreviewChangeAsync(RevisePlan, id, input.ExpectedRevisionId, input.Document, input.Actor, ct);

    public Task<VideoPlanPreview> PreviewPackageAsync(Guid id, ApplyVideoPlanPackageRequest input, CancellationToken ct)
    {
        var package = CheckPackage(id, input.Package);
        return PreviewChangeAsync(ApplyPackage, id, package.ExpectedRevisionId, package.Document, input.Actor, ct);
    }

    public Task<VideoPlanMutation> ApplyPackageAsync(Guid id, ApplyVideoPlanPackageRequest input, string key, CancellationToken ct)
    {
        var package = CheckPackage(id, input.Package);
        return ChangeDocumentAsync(ApplyPackage, id, package.ExpectedRevisionId, package.Document,
            input.Actor, key, input.PreviewToken, ct);
    }

    private Task<VideoPlanMutation> ChangeDocumentAsync(string action, Guid id, Guid expected, VideoPlanDocument? input,
        ProductionActor? actor, string key, string? previewToken, CancellationToken ct)
    {
        ExpectedRevision(expected);
        var document = Document(input);
        return MutateAsync(action, id, new { expectedRevisionId = expected, document }, actor, key, null, null,
            async (db, now, fingerprint, token) =>
            {
                var (plan, current) = await FindCurrentPlanAsync(db, id, token);
                EnsureCurrent(current, expected);
                await CheckOpportunityAsync(db, document, token);
                if (action == ApplyPackage)
                    ValidatePreview(previewToken, fingerprint);
                var revision = NewRevision(id, current.Number + 1, document, now);
                // A new content revision requires a deliberate change after approval.
                if (revision.DocumentJson == current.DocumentJson)
                    throw Conflict("no_changes", "O documento já está salvo nesta revisão.");
                db.Set<VideoPlanRevision>().Add(revision);
                plan.UpdatedAt = now;
                return new MutationTarget(id, revision.Id);
            }, ct);
    }

    private Task<VideoPlanPreview> PreviewChangeAsync(string action, Guid id, Guid expected, VideoPlanDocument? input,
        ProductionActor? actor, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(actor);
        ExpectedRevision(expected);
        var document = Document(input);
        return ReadSnapshotAsync(async (db, token) =>
        {
            var (_, current) = await FindCurrentPlanAsync(db, id, token);
            EnsureCurrent(current, expected);
            await CheckOpportunityAsync(db, document, token);
            var changes = DocumentChanges(ReadDocument(current), document);
            var previewToken = action == ApplyPackage ? Sign(Fingerprint(action, id, new { expectedRevisionId = expected, document })) : null;
            return new VideoPlanPreview(action, id, expected, changes, PreviewToken: previewToken);
        }, ct);
    }

    public Task<VideoPlanMutation> ReviewThemeAsync(Guid id, ReviewVideoPlanThemeRequest input, string key, CancellationToken ct)
    {
        ExpectedRevision(input.ExpectedRevisionId);
        ReviewInput(input.Decision, input.Reason);
        Human(input.Actor);
        ProductionProjectService.ValidateConfirmation(input.Confirmed, input.Reason);
        var action = ThemeReviewAction(input.Decision!);
        return MutateAsync(action, id, new { input.ExpectedRevisionId, input.Decision, input.Reason }, input.Actor, key, true, input.Reason,
            async (db, now, _, token) =>
            {
                var (plan, current) = await FindCurrentPlanAsync(db, id, token);
                EnsureCurrent(current, input.ExpectedRevisionId);
                EnsureReviewAllowed(plan, current);
                db.Set<VideoPlanThemeReview>().Add(new VideoPlanThemeReview
                {
                    VideoPlanRevisionId = current.Id, Decision = input.Decision!, Reason = input.Reason, ReviewedAt = now,
                });
                plan.UpdatedAt = now;
                return new MutationTarget(id, current.Id);
            }, ct);
    }

    public Task<VideoPlanPreview> PreviewThemeReviewAsync(Guid id, ReviewVideoPlanThemeRequest input, CancellationToken ct)
    {
        ExpectedRevision(input.ExpectedRevisionId);
        ReviewInput(input.Decision, input.Reason);
        ProductionProjectService.ValidateActor(input.Actor);
        return ReadSnapshotAsync(async (db, token) =>
        {
            var (plan, current) = await FindCurrentPlanAsync(db, id, token);
            EnsureCurrent(current, input.ExpectedRevisionId);
            EnsureReviewAllowed(plan, current);
            return new VideoPlanPreview(ThemeReviewAction(input.Decision!), id, current.Id,
                [$"Registrar a decisão humana «{input.Decision}» para o tema da revisão {current.Number}."]);
        }, ct);
    }

    public Task<VideoPlanMutation> HandoffAsync(Guid id, HandoffVideoPlanRequest input, string key, CancellationToken ct)
    {
        ExpectedRevision(input.ExpectedRevisionId);
        Human(input.Actor);
        ProductionProjectService.ValidateConfirmation(input.Confirmed, null);
        return MutateAsync(Handoff, id, new { input.ExpectedRevisionId }, input.Actor, key, true, null,
            async (db, now, fingerprint, token) =>
            {
                var (plan, current) = await FindCurrentPlanAsync(db, id, token);
                if (AlreadyForwarded(plan, input.ExpectedRevisionId))
                    return new MutationTarget(id, input.ExpectedRevisionId, RecoverHandoff);
                EnsureCurrent(current, input.ExpectedRevisionId);
                var brief = GetHandoffBrief(current);
                var revision = await production.StageInitialProjectAsync(db, brief, now, token);
                db.Set<VideoPlanProductionLink>().Add(new VideoPlanProductionLink
                {
                    VideoPlanId = id, VideoPlanRevisionId = current.Id, ProductionProjectId = revision.ProductionProjectId, CreatedAt = now,
                });
                db.ProductionOperations.Add(new ProductionOperation
                {
                    ProductionProjectId = revision.ProductionProjectId, RevisionId = revision.Id,
                    // The internal key prefix is outside the public production key alphabet.
                    IdempotencyKey = $"!video-plan:{id:N}", Fingerprint = fingerprint, Action = "create_project",
                    RequestId = input.Actor?.RequestId ?? key, Confirmed = true, CreatedAt = now,
                });
                plan.UpdatedAt = now;
                return new MutationTarget(id, current.Id);
            }, ct);
    }

    public Task<VideoPlanPreview> PreviewHandoffAsync(Guid id, HandoffVideoPlanRequest input, CancellationToken ct)
    {
        ExpectedRevision(input.ExpectedRevisionId);
        ProductionProjectService.ValidateActor(input.Actor);
        return ReadSnapshotAsync(async (db, token) =>
        {
            var (plan, current) = await FindCurrentPlanAsync(db, id, token);
            if (AlreadyForwarded(plan, input.ExpectedRevisionId))
                return new VideoPlanPreview(RecoverHandoff, id, input.ExpectedRevisionId, ["Abrir a produção vinculada à revisão."]);
            EnsureCurrent(current, input.ExpectedRevisionId);
            return new VideoPlanPreview(Handoff, id, current.Id,
                [$"Após confirmação humana, criar a produção vinculada à revisão {current.Number}.",
                 "O briefing da nova produção ficará pendente de revisão."], GetHandoffBrief(current));
        }, ct);
    }

    private async Task<VideoPlanMutation> MutateAsync(
        string action, Guid? id, object payload, ProductionActor? actor, string key, bool? confirmed, string? reason,
        Func<AppDbContext, DateTimeOffset, string, CancellationToken, Task<MutationTarget>> apply, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(actor);
        if (!ProductionProjectService.IsIdentifier(key))
            throw BadRequest("invalid_idempotency_key", "Informe um Idempotency-Key válido de até 128 caracteres.");
        var fingerprint = Fingerprint(action, id, payload);
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // An immediate transaction keeps the replay check, expected revision, and handoff link atomic across hosts.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: false);
        await db.Database.UseTransactionAsync(transaction, ct);
        var previous = await db.Set<VideoPlanOperation>().AsNoTracking().SingleOrDefaultAsync(op => op.IdempotencyKey == key, ct);
        if (previous is not null)
        {
            if (previous.Fingerprint != fingerprint)
                throw Conflict("idempotency_conflict", "O Idempotency-Key já foi usado para outra operação.");
            return new VideoPlanMutation(await ReadDetailAsync(db, previous.VideoPlanId, ct), true);
        }

        var now = timeProvider.GetUtcNow();
        var target = await apply(db, now, fingerprint, ct);
        db.Set<VideoPlanOperation>().Add(new VideoPlanOperation
        {
            VideoPlanId = target.PlanId, RevisionId = target.RevisionId, IdempotencyKey = key,
            Fingerprint = fingerprint, Action = target.ActionOverride ?? action, RequestId = actor?.RequestId ?? key,
            AgentRunId = actor?.AgentRunId, Skill = actor?.Skill, SkillVersion = actor?.SkillVersion,
            Confirmed = confirmed, Reason = reason, CreatedAt = now,
        });
        await db.SaveChangesAsync(ct);
        var detail = await ReadDetailAsync(db, target.PlanId, ct);
        await transaction.CommitAsync(ct);
        return new VideoPlanMutation(detail, false);
    }

    private async Task<T> ReadSnapshotAsync<T>(Func<AppDbContext, CancellationToken, Task<T>> read, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // Keep capabilities, current content, and audit coherent if a writer commits between database reads.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: true);
        await db.Database.UseTransactionAsync(transaction, ct);
        return await read(db, ct);
    }

    private static async Task<(VideoPlan Plan, VideoPlanRevision Revision)> FindCurrentPlanAsync(
        AppDbContext db, Guid id, CancellationToken ct)
    {
        var plan = await db.Set<VideoPlan>().Include(item => item.Link).SingleOrDefaultAsync(item => item.Id == id, ct)
            ?? throw NotFound("video_plan_not_found", "Pauta não encontrada.");
        var revision = await db.Set<VideoPlanRevision>().Include(item => item.ThemeReview)
            .Where(item => item.VideoPlanId == id).OrderByDescending(item => item.Number).FirstAsync(ct);
        return (plan, revision);
    }

    private static async Task<VideoPlanRevision> FindRevisionAsync(AppDbContext db, Guid id, Guid revisionId, CancellationToken ct) =>
        await db.Set<VideoPlanRevision>().AsNoTracking().Include(item => item.ThemeReview)
            .SingleOrDefaultAsync(item => item.VideoPlanId == id && item.Id == revisionId, ct)
        ?? throw NotFound("video_plan_revision_not_found", "Revisão da pauta não encontrada.");

    private static async Task<VideoPlanDetail> ReadDetailAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var plan = await db.Set<VideoPlan>().AsNoTracking().Include(item => item.Link)
            .SingleOrDefaultAsync(item => item.Id == id, ct)
            ?? throw NotFound("video_plan_not_found", "Pauta não encontrada.");
        var current = await db.Set<VideoPlanRevision>().AsNoTracking().Include(item => item.ThemeReview)
            .Where(item => item.VideoPlanId == id).OrderByDescending(item => item.Number).FirstAsync(ct);
        var revisions = await db.Set<VideoPlanRevision>().AsNoTracking().Where(item => item.VideoPlanId == id)
            .OrderBy(item => item.Number)
            .Select(item => new VideoPlanRevisionSummary(item.Id, item.Number, item.CreatedAt,
                item.ThemeReview == null ? null : new VideoPlanThemeDecision(
                    item.ThemeReview.Decision, item.ThemeReview.Reason, item.ThemeReview.ReviewedAt)))
            .ToListAsync(ct);
        var audit = await db.Set<VideoPlanOperation>().AsNoTracking().Where(item => item.VideoPlanId == id)
            .OrderBy(item => item.Id)
            .Select(item => new VideoPlanAudit(item.Action, item.RevisionId, item.RequestId, item.AgentRunId,
                item.Skill, item.SkillVersion, item.CreatedAt, item.Confirmed, item.Reason)).ToListAsync(ct);
        var link = plan.Link is { } linked ? new VideoPlanLink(id, linked.VideoPlanRevisionId, linked.ProductionProjectId, linked.CreatedAt) : null;
        var summary = new VideoPlanSummary(id, current.Title, current.Theme, current.Series, current.Priority,
            current.TargetDate, EffectiveStatus(current.Status, link is not null), current.OpportunityId,
            link?.ProductionProjectId, current.Id, plan.CreatedAt, plan.UpdatedAt);
        var detail = ToRevisionDetail(current);
        var blockers = link is null ? HandoffBlockers(current, detail.Document) : [];
        var capabilities = new VideoPlanCapabilities(true, CanReview(plan, current), link is null && blockers.Count == 0, link is not null);
        return new VideoPlanDetail(summary, detail, revisions, link, audit,
            detail.Document.Checklist!.Where(item => !item.Done).ToArray(), capabilities, blockers);
    }

    private static VideoPlanRevision NewRevision(Guid id, int number, VideoPlanDocument document, DateTimeOffset now) => new()
    {
        Id = Guid.NewGuid(), VideoPlanId = id, Number = number, CreatedAt = now,
        DocumentJson = JsonSerializer.Serialize(document, ProductionJson.Options),
        Title = document.Title!, Theme = document.Theme!, Series = document.Series, Priority = document.Priority,
        SearchText = SearchKey($"{document.Title} {document.Theme}"),
        SeriesKey = document.Series is null ? null : SearchKey(document.Series.Trim()),
        Status = document.Status!, TargetDate = document.TargetDate, OpportunityId = document.OpportunityId,
    };

    private static VideoPlanDocument ReadDocument(VideoPlanRevision revision) =>
        JsonSerializer.Deserialize<VideoPlanDocument>(revision.DocumentJson, ProductionJson.Options)
        ?? throw new InvalidOperationException("A revisão persistida não contém um documento de pauta.");

    private static VideoPlanRevisionDetail ToRevisionDetail(VideoPlanRevision revision) => new(
        revision.Id, revision.Number, revision.CreatedAt, ReadDocument(revision), revision.ThemeReview is { } review
            ? new VideoPlanThemeDecision(review.Decision, review.Reason, review.ReviewedAt) : null);

    private static async Task CheckOpportunityAsync(AppDbContext db, VideoPlanDocument document, CancellationToken ct)
    {
        if (document.OpportunityId is { } id && !await db.Set<Opportunity>().AnyAsync(item => item.Id == id, ct))
            throw BadRequest("invalid_opportunity", "A oportunidade vinculada não foi encontrada.");
    }

    private static string EffectiveStatus(string status, bool linked) => linked && status != Archived ? InProduction : status;
    private static string ThemeReviewAction(string decision) => decision == Approved ? "approve_theme" : "reject_theme";
    private static bool CanReview(VideoPlan plan, VideoPlanRevision revision) =>
        plan.Link is null && revision.Status != Archived && revision.ThemeReview is null;

    private static void EnsureReviewAllowed(VideoPlan plan, VideoPlanRevision revision)
    {
        if (!CanReview(plan, revision))
            throw Conflict("theme_review_unavailable", "A revisão já recebeu uma decisão, foi arquivada ou está vinculada a uma produção.");
    }

    private static void EnsureCurrent(VideoPlanRevision revision, Guid expected)
    {
        if (revision.Id != expected)
            throw Conflict("stale_revision", "A revisão atual mudou. Consulte a pauta e compare a sua edição com a revisão salva.");
    }

    private static bool AlreadyForwarded(VideoPlan plan, Guid revision)
    {
        if (plan.Link is null)
            return false;
        if (plan.Link.VideoPlanRevisionId != revision)
            throw Conflict("production_already_linked", "A pauta já foi encaminhada em outra revisão. Abra a produção existente.");
        return true;
    }

    private static ProductionBrief GetHandoffBrief(VideoPlanRevision current)
    {
        var document = ReadDocument(current);
        var blockers = HandoffBlockers(current, document);
        if (blockers.Count > 0)
            throw Conflict("handoff_blocked", string.Join(" ", blockers));
        return new ProductionBrief(document.Title!, document.Language ?? "en", document.Audience!,
            document.Format ?? "16:9", document.TargetDurationSeconds!.Value);
    }

    private static IReadOnlyList<string> HandoffBlockers(VideoPlanRevision revision, VideoPlanDocument document)
    {
        List<string> blockers = [];
        if (revision.Status == Archived)
            blockers.Add("Reabra a pauta arquivada.");
        if (revision.ThemeReview?.Decision != Approved)
            blockers.Add("Aprovação humana do tema na revisão atual.");
        if (document.Audience is null)
            blockers.Add("Informe o público.");
        if (document.TargetDurationSeconds is null)
            blockers.Add("Informe a duração estimada.");
        if (document.Language is not (null or ProductionLanguages.English or ProductionLanguages.BrazilianPortuguese)
            || document.Format is not (null or "16:9"))
            blockers.Add("A produção narrativa aceita idioma en ou pt-BR e formato 16:9.");
        return blockers;
    }

    private static VideoPlanPackage CheckPackage(Guid id, VideoPlanPackage? input)
    {
        if (input is null || input.Contract != VideoPlanPackage.ContractName || input.Version != VideoPlanPackage.CurrentVersion)
            throw BadRequest("invalid_video_plan_package", "Use o contrato clipforge.video-plan-package v1.");
        if (id != input.PlanId)
            throw BadRequest("invalid_video_plan_package", "O ID da pauta no pacote deve corresponder ao da rota.");
        return input;
    }

    private static string Fingerprint(string action, Guid? id, object payload) => ProductionArtifactStore.GetHash(
        JsonSerializer.SerializeToUtf8Bytes(new { version = 1, action, id, payload }, ProductionJson.Options));

    private string Sign(string fingerprint) => Convert.ToHexStringLower(HMACSHA256.HashData(previewKey, Convert.FromHexString(fingerprint)));

    private void ValidatePreview(string? token, string fingerprint)
    {
        if (token is not { Length: 64 } || !CryptographicOperations.FixedTimeEquals(
            System.Text.Encoding.ASCII.GetBytes(token), System.Text.Encoding.ASCII.GetBytes(Sign(fingerprint))))
            throw Conflict("package_preview_required", "Faça uma prévia deste pacote e aplique com o previewToken recebido.");
    }

    private static IReadOnlyList<string> DocumentChanges(VideoPlanDocument current, VideoPlanDocument proposed)
    {
        List<string> changes = [];
        if (current.Title != proposed.Title) changes.Add("Título");
        if (current.Theme != proposed.Theme) changes.Add("Tema");
        if (current.Objective != proposed.Objective) changes.Add("Objetivo");
        if (current.Audience != proposed.Audience) changes.Add("Público");
        if (current.Format != proposed.Format) changes.Add("Formato");
        if (current.Language != proposed.Language) changes.Add("Idioma");
        if (current.TargetDurationSeconds != proposed.TargetDurationSeconds) changes.Add("Duração estimada");
        if (current.Series != proposed.Series) changes.Add("Série");
        if (current.Priority != proposed.Priority) changes.Add("Prioridade");
        if (current.TargetDate != proposed.TargetDate) changes.Add("Data-alvo");
        if (current.Owner != proposed.Owner) changes.Add("Responsável");
        if (current.Synopsis != proposed.Synopsis) changes.Add("Sinopse");
        if (current.Script != proposed.Script) changes.Add("Roteiro de trabalho");
        if (current.Notes != proposed.Notes) changes.Add("Notas");
        if (current.Status != proposed.Status) changes.Add("Estado");
        if (current.OpportunityId != proposed.OpportunityId) changes.Add("Oportunidade vinculada");
        if (!current.Materials!.SequenceEqual(proposed.Materials!))
            changes.Add($"Materiais ({current.Materials!.Count} → {proposed.Materials!.Count})");
        if (!current.Checklist!.SequenceEqual(proposed.Checklist!))
            changes.Add($"Checklist ({current.Checklist!.Count} → {proposed.Checklist!.Count})");
        return changes;
    }

    private sealed record MutationTarget(Guid PlanId, Guid RevisionId, string? ActionOverride = null);
}
