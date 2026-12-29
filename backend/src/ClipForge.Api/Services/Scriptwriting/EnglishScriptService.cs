using System.Text;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.NarrationVoices;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using static ClipForge.Api.Services.Scriptwriting.EnglishScriptValidation;

namespace ClipForge.Api.Services.Scriptwriting;

public sealed class EnglishScriptService(
    IDbContextFactory<AppDbContext> dbFactory, VideoPlanService plans, TimeProvider timeProvider)
{
    public Task<EnglishScriptState> GetAsync(Guid id, CancellationToken ct) =>
        ReadSnapshotAsync((db, token) => ReadStateAsync(db, id, token), ct);

    public Task<EnglishScriptRevisionDetail> GetRevisionAsync(Guid id, Guid revisionId, CancellationToken ct) =>
        ReadSnapshotAsync(async (db, token) => Detail(await FindRevisionAsync(db, id, revisionId, token)), ct);

    public async Task<EnglishScriptPackage> ExportPackageAsync(Guid id, CancellationToken ct)
    {
        var snapshot = await ReadSnapshotAsync(async (db, token) =>
        {
            var sources = await GetApprovedSourcesAsync(db, id, token);
            var current = await GetCurrentAsync(db, id, token);
            var brief = sources.Brief;
            return new EnglishScriptPackage(id, brief.Id, sources.Research.Id, current?.Id,
                new ProductionBrief(brief.Title, brief.Language, brief.Audience, brief.Format, brief.TargetDurationSeconds),
                sources.Research, WorkingDraft: null, current is null ? null : Detail(current), DurationModelFor(brief.Language));
        }, ct);
        // The handoff links an immutable planning revision and already exists when the project is created.
        return snapshot with { WorkingDraft = await ResearchDossierService.ReadPlanningSourceAsync(plans, id, ct) };
    }

    public Task<EnglishScriptImportPreview> PreviewAsync(Guid id, EnglishScriptImport input, CancellationToken ct)
    {
        var document = ValidateEnvelope(id, input);
        return ReadSnapshotAsync(async (db, token) =>
        {
            var validated = await ValidateImportAsync(db, id, input, document, token);
            return new EnglishScriptImportPreview(id, input.ExpectedRevisionId, input.BriefRevisionId, input.ResearchRevisionId,
                validated.Number, validated.Duration, validated.ContentHash);
        }, ct);
    }

    public Task<EnglishScriptMutation> ImportAsync(Guid id, EnglishScriptImport input, string key, CancellationToken ct)
    {
        var document = ValidateEnvelope(id, input);
        return MutateAsync(id, key, "import_script", new { input.BriefRevisionId, input.ResearchRevisionId,
            input.ExpectedRevisionId, document }, input.Actor, null, null, async (db, now, token) =>
        {
            var validated = await ValidateImportAsync(db, id, input, document, token);
            var revision = new EnglishScriptRevision
            {
                Id = Guid.NewGuid(),
                ProductionProjectId = id,
                BriefRevisionId = input.BriefRevisionId,
                ResearchRevisionId = input.ResearchRevisionId,
                Number = validated.Number,
                CreatedAt = now,
                DocumentJson = validated.DocumentJson,
                DocumentSha256 = validated.ContentHash,
                DurationJson = JsonSerializer.Serialize(validated.Duration, ProductionJson.Options),
            };
            db.Set<EnglishScriptRevision>().Add(revision);
            return revision.Id;
        }, ct);
    }

    public Task<EnglishScriptMutation> ReviewAsync(Guid id, Guid revisionId, ReviewEnglishScriptRequest input, string key,
        CancellationToken ct)
    {
        ProductionProjectService.ValidateConfirmation(input.Confirmed, input.Reason);
        ProductionProjectService.ValidateActor(input.Actor);
        if (input.Actor?.IsAgent == true)
            throw new ProductionRequestException(403, "human_review_required", "Uma pessoa deve registrar a revisão editorial.");
        if (input.Decision is not (Approved or Rejected))
            throw Invalid("invalid_script_decision", "Informe approved ou rejected.");

        var decision = input.Decision;
        var action = decision == Approved ? "approve_script" : "reject_script";
        return MutateAsync(id, key, action, new { revisionId, decision, input.Reason }, input.Actor, input.Confirmed, input.Reason,
            async (db, now, token) =>
            {
                var revision = await FindRevisionAsync(db, id, revisionId, token);
                if ((await GetCurrentAsync(db, id, token))?.Id != revisionId)
                    throw Conflict("stale_script", "O roteiro atual mudou. Consulte a revisão mais recente.");
                var sources = await GetApprovedSourcesAsync(db, id, token);
                EnsureSourcesMatch(revision.BriefRevisionId, revision.ResearchRevisionId, sources);
                if (revision.Review is not null)
                    throw Conflict("script_already_reviewed", "Esta revisão de roteiro já recebeu uma decisão.");
                db.Set<EnglishScriptReview>().Add(new EnglishScriptReview
                {
                    EnglishScriptRevisionId = revisionId,
                    Decision = decision,
                    Reason = input.Reason,
                    ReviewedAt = now,
                });
                return revisionId;
            }, ct);
    }

    // Narration must pin this returned document and revision. Historical approval is preserved for
    // audit, but downstream work needs the currently approved script and its currently approved inputs.
    internal static async Task<EnglishScriptRevisionDetail> RequireCurrentApprovedRevisionAsync(AppDbContext db, Guid id,
        Guid revisionId, CancellationToken ct)
    {
        var revision = await GetCurrentAsync(db, id, ct);
        if (revision is null || revision.Id != revisionId || revision.Review?.Decision != Approved)
            throw Conflict("approved_script_required", "A narração exige a revisão atual do roteiro aprovada.");
        var sources = await GetApprovedSourcesAsync(db, id, ct);
        EnsureSourcesMatch(revision.BriefRevisionId, revision.ResearchRevisionId, sources);
        return Detail(revision);
    }

    private static async Task<EnglishScriptState> ReadStateAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var project = await db.ProductionProjects.AsNoTracking()
            .SingleOrDefaultAsync(row => row.Id == id, ct)
            ?? throw NotFound("project_not_found", "Produção narrativa não encontrada.");
        var brief = await db.ProductionRevisions.AsNoTracking().Include(row => row.Review)
            .Where(row => row.ProductionProjectId == id).OrderByDescending(row => row.Number).FirstAsync(ct);
        var research = await ResearchDossierService.GetCurrentRevisionAsync(db, id, ct);
        var revisions = await Revisions(db, id).OrderByDescending(row => row.Number).ToListAsync(ct);
        var current = revisions.FirstOrDefault();
        var lastApproved = revisions.FirstOrDefault(row => row.Review?.Decision == Approved);
        var blockers = new List<string>(3);
        if (project.Status != "active")
            blockers.Add("A produção está cancelada.");
        if (brief.Review?.Decision != Approved)
            blockers.Add("O briefing atual precisa de aprovação.");
        if (research?.Review?.Decision != Approved || research.BriefRevisionId != brief.Id)
            blockers.Add("A pesquisa atual vinculada ao briefing atual precisa de aprovação.");

        var canImport = blockers.Count == 0;
        var sourcesMatch = current is not null && current.BriefRevisionId == brief.Id && current.ResearchRevisionId == research?.Id;
        if (current is not null && !sourcesMatch)
            blockers.Add("O roteiro atual foi criado a partir de outra revisão de briefing ou pesquisa. Importe uma nova revisão.");
        var canReview = canImport && sourcesMatch && current!.Review is null;
        var effectiveApproved = canImport && sourcesMatch && current!.Review?.Decision == Approved ? current.Id : (Guid?)null;
        var revisionIds = Revisions(db, id).Select(row => row.Id);
        var operations = await db.Set<EnglishScriptOperation>().AsNoTracking()
            .Where(row => revisionIds.Contains(row.RevisionId)).OrderBy(row => row.Id).ToListAsync(ct);
        return new EnglishScriptState(id, brief.Id, research?.Id, current?.Id, lastApproved?.Id, effectiveApproved,
            new EnglishScriptCapabilities(canImport, canReview),
            canReview ? new EnglishScriptHumanGate("script_review", current!.Id) : null, current is null ? null : Detail(current),
            revisions.Select(Summary).ToArray(), operations.Select(operation => new EnglishScriptAudit(operation.Action,
                operation.RevisionId, operation.RequestId, operation.AgentRunId, operation.Skill, operation.SkillVersion,
                operation.CreatedAt, operation.Confirmed, operation.Reason)).ToArray(), blockers,
            current is null ? null : await VoiceDurationAsync(db, id, current, ct));
    }

    /// <summary>Null while no narration profile was made for the script's language: the stored estimate is the only one.</summary>
    private static async Task<EnglishScriptVoiceDuration?> VoiceDurationAsync(AppDbContext db, Guid id, EnglishScriptRevision script,
        CancellationToken ct)
    {
        var json = await db.Set<NarrationProfile>().AsNoTracking().Where(row => row.ProductionProjectId == id)
            .OrderByDescending(row => row.Number).Select(row => row.DocumentJson).FirstOrDefaultAsync(ct);
        if (json is null)
            return null;
        var voice = Deserialize<NarrationVoiceProfileDocument>(json);
        var language = Document(script).Language;
        // A profile left from another language of the briefing will not read this script.
        return voice.Language.StartsWith(language == ProductionLanguages.English ? "en" : "pt", StringComparison.OrdinalIgnoreCase)
            ? DurationFor(Duration(script), language, voice) : null;
    }

    private static async Task<ValidatedImport> ValidateImportAsync(AppDbContext db, Guid id, EnglishScriptImport input,
        EnglishScriptDocument document, CancellationToken ct)
    {
        var sources = await GetApprovedSourcesAsync(db, id, ct);
        EnsureSourcesMatch(input.BriefRevisionId, input.ResearchRevisionId, sources);
        var current = await GetCurrentAsync(db, id, ct);
        if (input.ExpectedRevisionId != current?.Id)
            throw Conflict("stale_script", "O roteiro atual mudou. Exporte um novo pacote antes de importar.");
        var duration = ValidateDocument(document, sources.Research.Document.Claims, sources.Brief.Language, input.Version);
        var json = JsonSerializer.Serialize(document, ProductionJson.Options);
        return new ValidatedImport((current?.Number ?? 0) + 1, duration, json,
            ProductionArtifactStore.GetHash(Encoding.UTF8.GetBytes(json)));
    }

    private static async Task<ApprovedSources> GetApprovedSourcesAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var brief = await ResearchDossierService.RequireCurrentApprovedBriefAsync(db, id, ct);
        var current = await ResearchDossierService.GetCurrentRevisionAsync(db, id, ct);
        if (current?.Review?.Decision != Approved || current.BriefRevisionId != brief.Id)
            throw Conflict("approved_research_required", "O roteiro exige pesquisa atual aprovada para o briefing atual.");
        return new ApprovedSources(brief, current);
    }

    private static void EnsureSourcesMatch(Guid briefId, Guid researchId, ApprovedSources sources)
    {
        if (sources.Brief.Id != briefId || sources.Research.Id != researchId)
            throw Conflict("stale_script_sources", "O briefing ou a pesquisa aprovados mudaram. Exporte um novo pacote do roteiro.");
    }

    private async Task<EnglishScriptMutation> MutateAsync(Guid id, string key, string action, object effect, ProductionActor? actor,
        bool? confirmed, string? reason, Func<AppDbContext, DateTimeOffset, CancellationToken, Task<Guid>> apply, CancellationToken ct)
    {
        if (!ProductionProjectService.IsIdentifier(key))
            throw Invalid("invalid_idempotency_key", "Informe um Idempotency-Key válido de até 128 caracteres.");
        var hash = ProductionArtifactStore.GetHash(
            JsonSerializer.SerializeToUtf8Bytes(new { version = 1, id, action, effect }, ProductionJson.Options));
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // Reserve the SQLite writer before checking the receipt and all source revisions. An import
        // or approval cannot race another process moving the briefing or research gate.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: false);
        await db.Database.UseTransactionAsync(transaction, ct);
        var receipt = await db.Set<EnglishScriptOperation>().AsNoTracking().SingleOrDefaultAsync(row => row.IdempotencyKey == key, ct);
        if (receipt is not null)
        {
            if (receipt.Fingerprint != hash)
                throw Conflict("idempotency_conflict", "O Idempotency-Key já foi usado para outra operação.");
            return new EnglishScriptMutation(Detail(await FindRevisionAsync(db, id, receipt.RevisionId, ct)), true);
        }

        var now = timeProvider.GetUtcNow();
        var revisionId = await apply(db, now, ct);
        db.Set<EnglishScriptOperation>().Add(new EnglishScriptOperation
        {
            RevisionId = revisionId,
            IdempotencyKey = key,
            Fingerprint = hash,
            Action = action,
            RequestId = actor?.RequestId ?? key,
            AgentRunId = actor?.AgentRunId,
            Skill = actor?.Skill,
            SkillVersion = actor?.SkillVersion,
            Confirmed = confirmed,
            Reason = reason,
            CreatedAt = now,
        });
        await db.SaveChangesAsync(ct);
        var detail = Detail(await FindRevisionAsync(db, id, revisionId, ct));
        await transaction.CommitAsync(ct);
        return new EnglishScriptMutation(detail, false);
    }

    private async Task<T> ReadSnapshotAsync<T>(Func<AppDbContext, CancellationToken, Task<T>> read, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: true);
        await db.Database.UseTransactionAsync(transaction, ct);
        return await read(db, ct);
    }

    private static IQueryable<EnglishScriptRevision> Revisions(AppDbContext db, Guid id) =>
        db.Set<EnglishScriptRevision>().AsNoTracking().Include(row => row.Review).Where(row => row.ProductionProjectId == id);

    private static Task<EnglishScriptRevision?> GetCurrentAsync(AppDbContext db, Guid id, CancellationToken ct) =>
        Revisions(db, id).OrderByDescending(row => row.Number).FirstOrDefaultAsync(ct);

    private static async Task<EnglishScriptRevision> FindRevisionAsync(AppDbContext db, Guid id, Guid revisionId, CancellationToken ct) =>
        await Revisions(db, id).SingleOrDefaultAsync(row => row.Id == revisionId, ct)
        ?? throw NotFound("script_revision_not_found", "Revisão de roteiro não encontrada nesta produção.");

    private static EnglishScriptDocument Document(EnglishScriptRevision row) =>
        Deserialize<EnglishScriptDocument>(row.DocumentJson);
    private static EnglishScriptDuration Duration(EnglishScriptRevision row) =>
        Deserialize<EnglishScriptDuration>(row.DurationJson);

    private static T Deserialize<T>(string json) where T : class =>
        JsonSerializer.Deserialize<T>(json, ProductionJson.Options)
        ?? throw new InvalidOperationException("Revisão persistida não contém os dados de roteiro esperados.");

    private static EnglishScriptReviewDetail? Review(EnglishScriptReview? review) =>
        review is null ? null : new EnglishScriptReviewDetail(review.Decision, review.Reason, review.ReviewedAt);

    private static EnglishScriptRevisionDetail Detail(EnglishScriptRevision row) =>
        new(row.Id, row.Number, row.BriefRevisionId, row.ResearchRevisionId, row.CreatedAt, Document(row), row.DocumentSha256,
            Duration(row), Review(row.Review));

    private static EnglishScriptRevisionSummary Summary(EnglishScriptRevision row) =>
        new(row.Id, row.Number, row.BriefRevisionId, row.ResearchRevisionId, row.CreatedAt, Document(row).Title,
            row.DocumentSha256, Duration(row), Review(row.Review));

    private sealed record ApprovedSources(ProductionRevision Brief, ResearchDossierRevisionDetail Research);
    private sealed record ValidatedImport(int Number, EnglishScriptDuration Duration, string DocumentJson, string ContentHash);
}
