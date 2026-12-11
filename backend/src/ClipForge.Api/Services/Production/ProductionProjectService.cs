using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Production;

public sealed class ProductionProjectService(
    IDbContextFactory<AppDbContext> dbFactory,
    ProductionArtifactStore artifacts,
    TimeProvider timeProvider)
{
    private const string Active = "active";
    private const string Cancelled = "cancelled";
    private const string PendingReview = "pending_review";
    private const string Approved = "approved";
    private const string Rejected = "rejected";
    private const string Superseded = "superseded";

    public async Task<IReadOnlyList<ProductionState>> ListAsync(CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var projects = await ProjectsWithRevisions(db).AsNoTracking().ToListAsync(ct);
        return projects.OrderByDescending(project => project.UpdatedAt).ThenBy(project => project.Id)
            .Select(BuildState).ToArray();
    }

    public async Task<ProductionState> GetStateAsync(Guid id, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        return BuildState(await FindAsync(ProjectsWithRevisions(db).AsNoTracking(), id, ct));
    }

    public async Task<ProductionDetail> GetAsync(Guid id, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // The revision list and audit are read from the same snapshot while another request may write.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: true);
        await db.Database.UseTransactionAsync(transaction, ct);
        return await ReadDetailAsync(db, id, ct);
    }

    public Task<ProductionMutation> CreateAsync(CreateProductionRequest input, string key, CancellationToken ct)
    {
        var brief = ValidateBrief(input.Brief);
        return MutateAsync("create_project", key, null, brief, input.Actor, null, null,
            async (db, now, token) =>
            {
                var revision = await StageInitialProjectAsync(db, brief, now, token);
                return new MutationTarget(revision.ProductionProjectId, revision.Id);
            }, ct);
    }

    // Planning handoff participates in the same SQLite transaction as project creation and its source link.
    internal async Task<ProductionRevision> StageInitialProjectAsync(AppDbContext db, ProductionBrief brief,
        DateTimeOffset now, CancellationToken ct)
    {
        var project = new ProductionProject { Id = Guid.NewGuid(), Status = Active, CreatedAt = now, UpdatedAt = now };
        var revision = await MakeRevisionAsync(project.Id, 1, ValidateBrief(brief), now, ct);
        db.ProductionProjects.Add(project);
        db.ProductionRevisions.Add(revision);
        return revision;
    }

    public Task<ProductionMutation> CreateRevisionAsync(Guid id, CreateProductionRevisionRequest input, string key,
        CancellationToken ct)
    {
        var brief = ValidateBrief(input.Brief);
        if (input.ExpectedRevisionId == Guid.Empty)
            throw BadRequest("invalid_revision", "Informe a revisão atual em expectedRevisionId.");

        return MutateAsync("create_revision", key, id, new { input.ExpectedRevisionId, brief }, input.Actor, null, null,
            async (db, now, token) =>
            {
                var project = await FindAsync(ProjectsWithRevisions(db), id, token);
                EnsureActive(project);
                var current = GetCurrent(project);
                EnsureCurrent(current, input.ExpectedRevisionId);

                var revision = await MakeRevisionAsync(id, current.Number + 1, brief, now, token);
                db.ProductionRevisions.Add(revision);
                project.UpdatedAt = now;
                return new MutationTarget(id, revision.Id);
            }, ct);
    }

    public Task<ProductionMutation> ReviewAsync(Guid id, Guid revisionId, ReviewProductionRevisionRequest input,
        string key, CancellationToken ct)
    {
        ValidateConfirmation(input.Confirmed, input.Reason);
        ValidateActor(input.Actor);
        if (input.Actor?.IsAgent == true)
            throw new ProductionRequestException(StatusCodes.Status403Forbidden, "human_review_required",
                "Somente uma pessoa pode registrar a decisão sobre o brief.");
        if (input.Decision is not (Approved or Rejected))
            throw BadRequest("invalid_decision", "Informe a decisão approved ou rejected.");

        var decision = input.Decision;
        var action = decision == Approved ? "approve_revision" : "reject_revision";
        return MutateAsync(action, key, id, new { revisionId, decision, input.Reason }, input.Actor, true, input.Reason,
            async (db, now, token) =>
            {
                var project = await FindAsync(ProjectsWithRevisions(db), id, token);
                if (!project.Revisions.Any(revision => revision.Id == revisionId))
                    throw NotFound("revision_not_found", "Revisão narrativa não encontrada.");

                EnsureActive(project);
                var current = GetCurrent(project);
                EnsureCurrent(current, revisionId);
                if (current.Review is not null)
                    throw Conflict("revision_reviewed", "A decisão sobre esta revisão já foi registrada.");

                db.ProductionRevisionReviews.Add(new ProductionRevisionReview
                {
                    ProductionRevisionId = revisionId,
                    Decision = decision,
                });
                project.UpdatedAt = now;
                return new MutationTarget(id, revisionId);
            }, ct);
    }

    public Task<ProductionMutation> CancelAsync(Guid id, CancelProductionRequest input, string key, CancellationToken ct)
    {
        ValidateConfirmation(input.Confirmed, input.Reason);
        return MutateAsync("cancel_project", key, id, new { input.Reason }, input.Actor, true, input.Reason,
            async (db, now, token) =>
            {
                var project = await FindAsync(ProjectsWithRevisions(db), id, token);
                EnsureActive(project);
                project.Status = Cancelled;
                project.UpdatedAt = now;
                return new MutationTarget(id, GetCurrent(project).Id);
            }, ct);
    }

    private async Task<ProductionMutation> MutateAsync(
        string action, string key, Guid? projectId, object payload, ProductionActor? actor, bool? confirmed, string? reason,
        Func<AppDbContext, DateTimeOffset, CancellationToken, Task<MutationTarget>> apply, CancellationToken ct)
    {
        if (!IsIdentifier(key))
            throw BadRequest("invalid_idempotency_key", "Informe um Idempotency-Key válido de até 128 caracteres.");
        ValidateActor(actor);

        // A retry can come from a different request/run. Hash the intended effect and retain the first audit event.
        var canonical = JsonSerializer.SerializeToUtf8Bytes(new { version = 1, action, projectId, payload }, ProductionJson.Options);
        var fingerprint = ProductionArtifactStore.GetHash(canonical);
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // BEGIN IMMEDIATE serializes the idempotency and revision checks with their writes, across API processes.
        // A deferred transaction could let two requests see the same state before either acquires the write lock.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: false);
        await db.Database.UseTransactionAsync(transaction, ct);
        var previous = await db.ProductionOperations.AsNoTracking()
            .SingleOrDefaultAsync(operation => operation.IdempotencyKey == key, ct);
        if (previous is not null)
        {
            if (previous.Fingerprint != fingerprint)
                throw Conflict("idempotency_conflict", "O Idempotency-Key já foi usado para outra operação.");
            return new ProductionMutation(await ReadDetailAsync(db, previous.ProductionProjectId, ct), true);
        }

        var now = timeProvider.GetUtcNow();
        var target = await apply(db, now, ct);
        db.ProductionOperations.Add(new ProductionOperation
        {
            ProductionProjectId = target.ProjectId,
            RevisionId = target.RevisionId,
            IdempotencyKey = key,
            Fingerprint = fingerprint,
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
        var detail = await ReadDetailAsync(db, target.ProjectId, ct);
        await transaction.CommitAsync(ct);
        return new ProductionMutation(detail, false);
    }

    private async Task<ProductionRevision> MakeRevisionAsync(Guid id, int number, ProductionBrief brief,
        DateTimeOffset now, CancellationToken ct) => new()
    {
        Id = Guid.NewGuid(),
        ProductionProjectId = id,
        Number = number,
        Title = brief.Title,
        Language = brief.Language,
        Audience = brief.Audience,
        Format = brief.Format,
        TargetDurationSeconds = brief.TargetDurationSeconds,
        ArtifactSha256 = await artifacts.StoreBriefAsync(brief, ct),
        CreatedAt = now,
    };

    private static IQueryable<ProductionProject> ProjectsWithRevisions(AppDbContext db) =>
        db.ProductionProjects.Include(project => project.Revisions).ThenInclude(revision => revision.Review);

    private static async Task<ProductionProject> FindAsync(IQueryable<ProductionProject> projects, Guid id,
        CancellationToken ct) => await projects.SingleOrDefaultAsync(project => project.Id == id, ct)
        ?? throw NotFound("project_not_found", "Produção narrativa não encontrada.");

    private static async Task<ProductionDetail> ReadDetailAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var project = await FindAsync(ProjectsWithRevisions(db).AsNoTracking(), id, ct);
        var state = BuildState(project);
        var revisions = project.Revisions.OrderBy(revision => revision.Number)
            .Select(revision => new ProductionRevisionDetail(revision.Id, revision.Number, BriefFrom(revision),
                revision.Review?.Decision ?? (revision.Id == state.CurrentRevisionId ? PendingReview : Superseded),
                revision.CreatedAt, new ProductionArtifact(ProductionArtifactStore.RelativePath(revision.ArtifactSha256),
                    revision.ArtifactSha256)))
            .ToArray();
        var audit = await db.ProductionOperations.AsNoTracking().Where(operation => operation.ProductionProjectId == id)
            .OrderBy(operation => operation.Id)
            .Select(operation => new ProductionAudit(operation.Action, operation.RequestId, operation.AgentRunId,
                operation.Skill, operation.SkillVersion, operation.CreatedAt, operation.RevisionId, operation.Confirmed,
                operation.Reason)).ToListAsync(ct);
        return new ProductionDetail(state, revisions, audit);
    }

    private static ProductionState BuildState(ProductionProject project)
    {
        var current = GetCurrent(project);
        var approved = project.Revisions.Where(revision => revision.Review?.Decision == Approved)
            .MaxBy(revision => revision.Number);
        var active = project.Status == Active;
        var review = active && current.Review is null;
        return new ProductionState(project.Id, project.Status, current.Review?.Decision ?? PendingReview, project.CreatedAt,
            project.UpdatedAt, current.Id, approved?.Id, BriefFrom(current), new ProductionCapabilities(active, review, active),
            review ? new ProductionHumanGate("brief_review", current.Id) : null);
    }

    private static ProductionRevision GetCurrent(ProductionProject project) =>
        project.Revisions.MaxBy(revision => revision.Number)
        ?? throw new InvalidOperationException("Uma produção persistida deve ter uma revisão inicial do brief.");

    private static ProductionBrief BriefFrom(ProductionRevision revision) =>
        new(revision.Title, revision.Language, revision.Audience, revision.Format, revision.TargetDurationSeconds);

    private static ProductionBrief ValidateBrief(ProductionBrief? brief)
    {
        if (brief is null || !HasText(brief.Title, 160) || !HasText(brief.Audience, 400)
            || !ProductionLanguages.IsSupported(brief.Language) || brief.Format != "16:9" || brief.TargetDurationSeconds is < 1 or > 86400)
            throw BadRequest("invalid_brief",
                "Informe título (até 160), audiência (até 400), idioma en ou pt-BR, formato 16:9 e duração de 1 a 86400 segundos.");
        return brief;
    }

    internal static void ValidateActor(ProductionActor? actor)
    {
        if (actor is null)
            return;
        if (actor.RequestId is not null && !IsIdentifier(actor.RequestId))
            throw BadRequest("invalid_actor", "Informe um requestId válido de até 128 caracteres.");
        if (actor.IsAgent && (!IsIdentifier(actor.RequestId) || !IsIdentifier(actor.AgentRunId)
            || !IsIdentifier(actor.Skill) || !IsIdentifier(actor.SkillVersion, allowPlus: true)))
            throw BadRequest("invalid_actor", "Identifique a ação do agente com requestId, agentRunId, skill e skillVersion.");
    }

    internal static void ValidateConfirmation(bool confirmed, string? reason)
    {
        if (!confirmed)
            throw BadRequest("confirmation_required", "Confirme a ação com confirmed=true.");
        if (reason is not null && !HasText(reason, 1000))
            throw BadRequest("invalid_reason", "Quando informado, o motivo deve ter entre 1 e 1000 caracteres.");
    }

    private static bool HasText(string? value, int length) => !string.IsNullOrWhiteSpace(value) && value.Length <= length;

    internal static bool IsIdentifier(string? value, bool allowPlus = false) =>
        value is { Length: > 0 and <= 128 }
        && value.All(character => char.IsAsciiLetterOrDigit(character) || character is '.' or '_' or '-' or ':'
            || (allowPlus && character == '+'));

    private static void EnsureActive(ProductionProject project)
    {
        if (project.Status != Active)
            throw Conflict("project_cancelled", "A produção narrativa está cancelada.");
    }

    private static void EnsureCurrent(ProductionRevision current, Guid expectedRevisionId)
    {
        if (current.Id != expectedRevisionId)
            throw Conflict("stale_revision", "A revisão atual mudou. Consulte novamente o estado da produção.");
    }

    private static ProductionRequestException BadRequest(string code, string message) =>
        new(StatusCodes.Status400BadRequest, code, message);

    private static ProductionRequestException NotFound(string code, string message) =>
        new(StatusCodes.Status404NotFound, code, message);

    private static ProductionRequestException Conflict(string code, string message) =>
        new(StatusCodes.Status409Conflict, code, message);

    private sealed record MutationTarget(Guid ProjectId, Guid RevisionId);
}
