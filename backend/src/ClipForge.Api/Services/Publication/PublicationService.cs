using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.Timeline;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using static ClipForge.Api.Services.Publication.PublicationEditorial;

namespace ClipForge.Api.Services.Publication;

public sealed partial class PublicationService(IDbContextFactory<AppDbContext> dbFactory, IApprovedTimelineOutput timeline,
    PublicationArchive archive, TimeProvider timeProvider)
{
    public Task<PublicationState> GetAsync(Guid projectId, CancellationToken ct) => InTransactionAsync(false, async (db, token) =>
    {
        var project = await FindProjectAsync(db, projectId, token);
        var revisions = await Revisions(db, projectId).OrderByDescending(row => row.Number).ToArrayAsync(token);
        var latest = revisions.FirstOrDefault();
        var packages = await db.Set<PublicationPackageRecord>().AsNoTracking()
            .Where(row => row.ProductionProjectId == projectId).OrderBy(row => row.Id).ToArrayAsync(token);
        var audit = await db.Set<PublicationOperation>().AsNoTracking()
            .Where(row => row.ProductionProjectId == projectId).OrderBy(row => row.Id).ToArrayAsync(token);
        var blockers = new List<string>();
        var script = project.Status == "active" ? await CurrentScriptOrNullAsync(db, projectId, blockers, token) : null;
        if (project.Status != "active") blockers.Add("A produção foi cancelada.");
        var output = script is null ? null : await CurrentOutputOrNullAsync(db, projectId, blockers, token);
        var canReview = script is not null && latest is not null && latest.ScriptRevisionId == script.Id && latest.Review is null;
        var canApprove = canReview && output is not null;
        var canExport = script is not null && output is not null && latest?.ScriptRevisionId == script.Id
            && latest.Review is { Decision: Approved } review && review.OutputId == output.Id;
        if (script is not null && latest is not null && latest.ScriptRevisionId != script.Id)
            blockers.Add("A revisão editorial anterior usa outro roteiro. Prepare uma variante para o roteiro vigente.");
        else if (output is not null && latest?.Review is { Decision: Approved } previous && previous.OutputId != output.Id)
            blockers.Add("O vídeo aprovado mudou. Salve uma nova revisão editorial e confira o checklist para o vídeo vigente.");
        IReadOnlyList<PublicationTimedChapter> chapters = [];
        IReadOnlyList<string> warnings = [];
        if (output is not null && latest is not null && latest.ScriptRevisionId == output.ScriptRevisionId)
        {
            var document = Detail(latest).Document;
            chapters = PublicationChapters.Resolve(output, document);
            warnings = [.. PublicationChapters.Warnings(output, document, chapters), .. DisclosureWarnings(document)];
        }
        return new PublicationState(projectId, script?.Id, latest is null ? null : Detail(latest),
            output is null ? null : new(output.Id, output.TimelineRevisionId, output.ScriptRevisionId, output.VideoSha256),
            revisions.Select(Summary).ToArray(), packages.OrderByDescending(row => row.CreatedAt).ThenBy(row => row.Id).Select(Summary).ToArray(),
            audit.Select(row => new PublicationAudit(row.Action, row.RevisionId, row.PackageId, row.RequestId, row.AgentRunId,
                row.Skill, row.SkillVersion, row.Confirmed, row.Reason, row.CreatedAt)).ToArray(),
            new(script is not null, canReview, canApprove, canExport), blockers, chapters, warnings);
    }, ct);

    public Task<PublicationProposals> GetProposalsAsync(Guid projectId, CancellationToken ct) => InTransactionAsync(false, async (db, token) =>
    {
        var script = await CurrentScriptAsync(db, projectId, null, token);
        var research = await ResearchAsync(db, projectId, script.ResearchRevisionId, token);
        var selections = await db.Set<VisualSceneSelection>().AsNoTracking()
            .Where(row => row.ScriptRevisionId == script.Id).ToArrayAsync(token);
        var currentChoices = selections.GroupBy(item => item.SceneId).Select(group => group.MaxBy(row => row.Number)!)
            .Where(row => row.AssetId.HasValue).OrderBy(row => row.SceneId).ToArray();
        return new PublicationProposals(script.Id, script.ResearchRevisionId, Propose(script.Document), research.Sources,
            await CreditsAsync(db, projectId, currentChoices, token), ScriptParagraphs(script.Document));
    }, ct);

    public Task<PublicationRevisionDetail> GetRevisionAsync(Guid projectId, Guid revisionId, CancellationToken ct) =>
        InTransactionAsync(false, async (db, token) => Detail(await FindRevisionAsync(db, projectId, revisionId, token)), ct);

    public Task<PublicationRevisionPreview> PreviewRevisionAsync(Guid projectId, CreatePublicationRevisionRequest input, CancellationToken ct) =>
        InTransactionAsync(false, async (db, token) =>
        {
            ProductionProjectService.ValidateActor(input.Actor);
            var draft = await PrepareRevisionAsync(db, projectId, input, token);
            return new PublicationRevisionPreview(projectId, input.ExpectedScriptRevisionId, input.ExpectedRevisionId, draft.Number, draft.Sha256);
        }, ct);

    public Task<PublicationRevisionMutation> CreateRevisionAsync(Guid projectId, CreatePublicationRevisionRequest input, string key,
        CancellationToken ct) => InTransactionAsync(true, async (db, token) =>
    {
        const string action = "create_publication_revision";
        var fingerprint = Fingerprint(projectId, action, new { input.ExpectedRevisionId, input.ExpectedScriptRevisionId, input.Document }, input.Actor, key);
        if (await ReceiptAsync(db, key, fingerprint, token) is { } replay)
            return new PublicationRevisionMutation(Detail(await FindRevisionAsync(db, projectId, replay.RevisionId, token)), true);
        var draft = await PrepareRevisionAsync(db, projectId, input, token);
        var revision = new PublicationEditorialRevision
        {
            Id = Guid.NewGuid(), ProductionProjectId = projectId, ScriptRevisionId = input.ExpectedScriptRevisionId,
            Number = draft.Number, CreatedAt = timeProvider.GetUtcNow(), DocumentJson = draft.Json, DocumentSha256 = draft.Sha256,
        };
        db.Add(revision);
        Record(db, projectId, revision.Id, null, key, fingerprint, action, input.Actor);
        await db.SaveChangesAsync(token);
        return new PublicationRevisionMutation(Detail(revision), false);
    }, ct);

    public Task<PublicationRevisionMutation> ReviewAsync(Guid projectId, Guid revisionId, ReviewPublicationRevisionRequest input,
        string key, CancellationToken ct)
    {
        ProductionProjectService.ValidateConfirmation(input.Confirmed, input.Reason);
        if (input.Actor?.IsAgent == true)
            throw new ProductionRequestException(403, "human_review_required", "Uma pessoa deve registrar o checklist editorial.");
        if (input.Checklist is null || input.Decision is not (Approved or Rejected))
            throw BadRequest("invalid_publication_review", "Informe uma decisão approved ou rejected e os quatro itens do checklist.");
        if (input.Decision == Approved && (input.ExpectedOutputId is null || input.ExpectedOutputId == Guid.Empty || !input.Checklist.Complete))
            throw BadRequest("publication_checklist_incomplete", "Confirme copyright, factualidade, thumbnail e metadados para a saída aprovada.");
        var action = input.Decision == Approved ? "approve_publication_revision" : "reject_publication_revision";
        var fingerprint = Fingerprint(projectId, action, new { revisionId, input.ExpectedOutputId, input.Checklist, input.Reason }, input.Actor, key);
        return InTransactionAsync(true, async (db, token) =>
        {
            if (await ReceiptAsync(db, key, fingerprint, token) is not null)
                return new PublicationRevisionMutation(Detail(await FindRevisionAsync(db, projectId, revisionId, token)), true);
            var revision = await RequireCurrentRevisionAsync(db, projectId, revisionId, token);
            var script = await CurrentScriptAsync(db, projectId, revision.ScriptRevisionId, token);
            if (revision.Review is not null)
                throw Conflict("publication_already_reviewed", "Esta revisão editorial já recebeu uma decisão.");
            if (input.ExpectedOutputId.HasValue)
            {
                var output = await timeline.RequireCurrentApprovedOutputAsync(db, projectId, input.ExpectedOutputId, token);
                RequireMatchingOutput(revision, output);
                if (input.Decision == Approved)
                {
                    var document = Detail(revision).Document;
                    _ = ThumbnailFrame(output, document);
                    _ = PublicationChapters.Resolve(output, document);
                    _ = await ProvenanceAsync(db, projectId, script, output, document.Disclosure, token);
                }
            }
            var recorded = new PublicationEditorialReview
            {
                RevisionId = revision.Id, OutputId = input.ExpectedOutputId, Decision = input.Decision,
                ChecklistJson = JsonSerializer.Serialize(input.Checklist, ProductionJson.Options),
                Reason = input.Reason, ReviewedAt = timeProvider.GetUtcNow(),
            };
            db.Add(recorded);
            Record(db, projectId, revision.Id, null, key, fingerprint, action, input.Actor, true, input.Reason);
            await db.SaveChangesAsync(token);
            return new PublicationRevisionMutation(Detail(revision) with { Review = Detail(recorded) }, false);
        }, ct);
    }

    private static async Task<PreparedRevision> PrepareRevisionAsync(AppDbContext db, Guid id, CreatePublicationRevisionRequest input,
        CancellationToken ct)
    {
        if (input.ExpectedScriptRevisionId == Guid.Empty)
            throw BadRequest("invalid_publication_script", "Informe a revisão de roteiro aprovada que orientou as variantes.");
        var script = await CurrentScriptAsync(db, id, input.ExpectedScriptRevisionId, ct);
        var current = await CurrentAsync(db, id, ct);
        if (current?.Id != input.ExpectedRevisionId)
            throw Conflict("stale_publication_revision", "A revisão editorial mudou. Recarregue os metadados atuais.");
        Validate(input.Document, script.Document);
        var json = JsonSerializer.Serialize(input.Document, ProductionJson.Options);
        return new PreparedRevision((current?.Number ?? 0) + 1, json, PublicationArchive.HashText(json));
    }

    private async Task<T> InTransactionAsync<T>(bool write, Func<AppDbContext, CancellationToken, Task<T>> execute, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // The immediate reservation makes expected revision, downstream gate and idempotency checks atomic across requests.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: !write);
        await db.Database.UseTransactionAsync(transaction, ct);
        var result = await execute(db, ct);
        await transaction.CommitAsync(ct);
        return result;
    }

    private static async Task<ProductionProject> FindProjectAsync(AppDbContext db, Guid projectId, CancellationToken ct) =>
        await db.ProductionProjects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == projectId, ct)
        ?? throw NotFound("project_not_found", "Produção narrativa não encontrada.");

    private static async Task<EnglishScriptRevisionDetail> CurrentScriptAsync(AppDbContext db, Guid projectId, Guid? expected, CancellationToken ct)
    {
        var project = await FindProjectAsync(db, projectId, ct);
        if (project.Status != "active") throw Conflict("project_cancelled", "A produção foi cancelada.");
        var current = await db.Set<EnglishScriptRevision>().AsNoTracking().Where(row => row.ProductionProjectId == projectId)
            .OrderByDescending(row => row.Number).Select(row => (Guid?)row.Id).FirstOrDefaultAsync(ct);
        if (current is null || expected.HasValue && current != expected)
            throw Conflict("publication_script_required", "Consulte a revisão vigente aprovada do roteiro para preparar os metadados.");
        return await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, projectId, current.Value, ct);
    }

    private static async Task<EnglishScriptRevisionDetail?> CurrentScriptOrNullAsync(AppDbContext db, Guid projectId,
        List<string> blockers, CancellationToken ct)
    {
        try { return await CurrentScriptAsync(db, projectId, null, ct); }
        catch (ProductionRequestException ex) when (ex.StatusCode == 409) { blockers.Add(ex.Message); return null; }
    }

    private async Task<TimelineApprovedOutput?> CurrentOutputOrNullAsync(AppDbContext db, Guid projectId,
        List<string> blockers, CancellationToken ct)
    {
        try { return await timeline.RequireCurrentApprovedOutputAsync(db, projectId, null, ct); }
        catch (ProductionRequestException ex) when (ex.StatusCode == 409) { blockers.Add(ex.Message); return null; }
    }

    private static IQueryable<PublicationEditorialRevision> Revisions(AppDbContext db, Guid projectId) => db.Set<PublicationEditorialRevision>()
        .AsNoTracking().Include(row => row.Review).Where(row => row.ProductionProjectId == projectId);

    private static Task<PublicationEditorialRevision?> CurrentAsync(AppDbContext db, Guid projectId, CancellationToken ct) =>
        Revisions(db, projectId).OrderByDescending(row => row.Number).FirstOrDefaultAsync(ct);

    private static async Task<PublicationEditorialRevision> FindRevisionAsync(AppDbContext db, Guid projectId, Guid revisionId, CancellationToken ct) =>
        await Revisions(db, projectId).SingleOrDefaultAsync(row => row.Id == revisionId, ct)
        ?? throw NotFound("publication_revision_not_found", "Revisão editorial não encontrada.");

    private static async Task<PublicationEditorialRevision> RequireCurrentRevisionAsync(AppDbContext db, Guid projectId, Guid revisionId,
        CancellationToken ct)
    {
        var revision = await CurrentAsync(db, projectId, ct);
        if (revision?.Id != revisionId)
            throw Conflict("stale_publication_revision", "A revisão editorial mudou. Recarregue os metadados atuais.");
        return revision;
    }

    private static async Task<PublicationOperation?> ReceiptAsync(AppDbContext db, string key, string fingerprint, CancellationToken ct)
    {
        var receipt = await db.Set<PublicationOperation>().AsNoTracking().SingleOrDefaultAsync(row => row.IdempotencyKey == key, ct);
        if (receipt is not null && receipt.Fingerprint != fingerprint)
            throw Conflict("idempotency_conflict", "O Idempotency-Key já foi usado para outra operação.");
        return receipt;
    }

    private static string Fingerprint(Guid projectId, string action, object request, ProductionActor? actor, string key)
    {
        if (!ProductionProjectService.IsIdentifier(key))
            throw BadRequest("invalid_idempotency_key", "Informe um Idempotency-Key válido de até 128 caracteres.");
        ProductionProjectService.ValidateActor(actor);
        return PublicationArchive.HashText(JsonSerializer.Serialize(new { version = 1, projectId, action, request }, ProductionJson.Options));
    }

    private void Record(AppDbContext db, Guid projectId, Guid revisionId, Guid? packageId, string key, string fingerprint, string action,
        ProductionActor? actor, bool? confirmed = null, string? reason = null) => db.Add(new PublicationOperation
    {
        ProductionProjectId = projectId, RevisionId = revisionId, PackageId = packageId, IdempotencyKey = key, Fingerprint = fingerprint,
        Action = action, RequestId = actor?.RequestId ?? key, AgentRunId = actor?.AgentRunId, Skill = actor?.Skill,
        SkillVersion = actor?.SkillVersion, Confirmed = confirmed, Reason = reason, CreatedAt = timeProvider.GetUtcNow(),
    });

    private static void RequireMatchingOutput(PublicationEditorialRevision revision, TimelineApprovedOutput output)
    {
        if (output.ProductionProjectId != revision.ProductionProjectId || output.ScriptRevisionId != revision.ScriptRevisionId)
            throw Conflict("publication_output_source_mismatch", "O vídeo aprovado pertence a outra revisão de roteiro.");
    }

    private static T Read<T>(string json) where T : class => JsonSerializer.Deserialize<T>(json, ProductionJson.Options)
        ?? throw new InvalidDataException("Documento editorial persistido inválido.");

    private static PublicationReviewDetail? Detail(PublicationEditorialReview? review) => review is null ? null :
        new(review.OutputId, review.Decision, Read<PublicationChecklist>(review.ChecklistJson), review.Reason, review.ReviewedAt);
    private static PublicationRevisionDetail Detail(PublicationEditorialRevision revision) => new(revision.Id, revision.ScriptRevisionId,
        revision.Number, Read<PublicationEditorialDocument>(revision.DocumentJson), revision.DocumentSha256, revision.CreatedAt, Detail(revision.Review));
    private static PublicationRevisionSummary Summary(PublicationEditorialRevision revision) => new(revision.Id, revision.ScriptRevisionId,
        revision.Number, revision.DocumentSha256, revision.CreatedAt, Detail(revision.Review));
    private static PublicationPackageSummary Summary(PublicationPackageRecord package) => new(package.Id, package.RevisionId, package.OutputId,
        package.TimelineRevisionId, package.ArchiveSha256, package.ArchiveLength, package.CreatedAt);
    private sealed record PreparedRevision(int Number, string Json, string Sha256);
}
