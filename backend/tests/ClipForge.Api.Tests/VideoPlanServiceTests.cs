using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class VideoPlanServiceTests
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private static readonly VideoPlanDocument Initial = new("Marés do Atlântico", "Por que as marés variam?");
    private static readonly ProductionActor Agent = new("planning-request-1", "agent-run", "clipforge-video-planner", "1.0.0");

    [Fact]
    public async Task Manual_plan_is_searchable_and_its_ordered_content_and_history_survive_reopening()
    {
        using var store = new PlanningSandbox();
        await store.MigrateAsync();
        var service = store.OpenPlans();
        var initial = (await service.CreateAsync(new(Initial), "create", Ct)).Detail;
        Assert.Null(initial.OpportunityId);
        Assert.Equal("idea", initial.Status);
        Assert.False(initial.Capabilities.Handoff);
        var file = new VideoPlanMaterial(Guid.NewGuid(), "Mapa", "local_file", Reference: @"C:\sandbox\mapa.png", Source: "Arquivo pessoal");
        var source = new VideoPlanMaterial(Guid.NewGuid(), "Fonte", "link", Reference: "https://example.test/",
            Source: "Acervo aberto", License: "CC BY 4.0");
        var nextStep = new VideoPlanChecklistItem(Guid.NewGuid(), "Verificar o mapa", false);
        var done = new VideoPlanChecklistItem(Guid.NewGuid(), "Reler a referência", true);
        var document = Initial with
        {
            Series = "Ciência", TargetDate = new(2026, 12, 3), Priority = "high", Status = "planning",
            Script = "O roteiro começa aqui.\r\n\nSegunda cena.", Notes = "Revisar o gancho.",
            Materials = [file, source], Checklist = [done, nextStep],
        };
        var revision = new ReviseVideoPlanRequest(initial.CurrentRevisionId, document, Agent);
        var preview = await service.PreviewRevisionAsync(initial.Id, revision, Ct);
        Assert.Contains("Roteiro de trabalho", preview.Changes);
        Assert.Single((await service.GetAsync(initial.Id, Ct)).Revisions);
        var updated = await service.ReviseAsync(initial.Id, revision, "revise", Ct);
        var restarted = store.OpenPlans();
        var resumed = await restarted.GetAsync(initial.Id, Ct);
        Assert.Equal(updated.Detail.CurrentRevisionId, resumed.CurrentRevisionId);
        Assert.Equal(document.Script, resumed.CurrentRevision.Document.Script);
        Assert.Equal(document.Materials!, resumed.CurrentRevision.Document.Materials!);
        Assert.Equal(document.Checklist!, resumed.CurrentRevision.Document.Checklist!);
        Assert.Equal(nextStep, Assert.Single(resumed.PendingChecklist));
        Assert.Equal(Agent.AgentRunId, resumed.Audit[^1].AgentRunId);
        Assert.Equal(initial.CurrentRevisionId, resumed.Revisions[0].Id);
        Assert.Null((await restarted.GetRevisionAsync(initial.Id, initial.CurrentRevisionId, Ct)).Document.Script);

        var byText = await restarted.ListAsync("MARES", "planning", "ciencia", new(2026, 12, 1), new(2026, 12, 3), Ct);
        Assert.Equal(initial.Id, Assert.Single(byText).Id);
        Assert.Equal(initial.Id, Assert.Single(await restarted.ListAsync(initial.Id.ToString(), null, null, null, null, Ct)).Id);
        Assert.Empty(await restarted.ListAsync(null, "idea", null, null, null, Ct));
        Assert.Empty(await restarted.ListAsync(null, null, null, new(2026, 12, 4), null, Ct));
        var markdown = await restarted.ExportContextAsync(initial.Id, Ct);
        Assert.Contains("O roteiro começa aqui.", markdown);
        Assert.Contains("Proveniência ou autorização a conferir", markdown);
        Assert.Contains(initial.Id.ToString(), markdown);
        Assert.Contains(resumed.CurrentRevisionId.ToString(), markdown);
    }

    [Fact]
    public async Task Concurrent_edits_have_one_winner_and_retries_keep_a_single_revision()
    {
        using var store = new PlanningSandbox();
        await store.MigrateAsync();
        var creates = await Task.WhenAll(
            Task.Run(() => store.OpenPlans().CreateAsync(new(Initial, Agent), "same-create", Ct), Ct),
            Task.Run(() => store.OpenPlans().CreateAsync(new(Initial, Agent), "same-create", Ct), Ct));
        Assert.Single(creates, item => item.Replayed);
        Assert.Equal(creates[0].Detail.Id, creates[1].Detail.Id);
        var current = creates[0].Detail;
        var a = new ReviseVideoPlanRequest(current.CurrentRevisionId, Initial with { Script = "A" }, Agent);
        var b = new ReviseVideoPlanRequest(current.CurrentRevisionId, Initial with { Script = "B" }, Agent);
        var outcomes = await Task.WhenAll(Attempt(a, "a"), Attempt(b, "b"));
        Assert.Single(outcomes, result => result == "stale_revision");
        Assert.Single(outcomes, result => result == "written");
        var (winner, winningKey) = outcomes[0] == "written" ? (a, "a") : (b, "b");
        var restarted = store.OpenPlans();
        var replay = await restarted.ReviseAsync(current.Id, winner with { Actor = Agent with { AgentRunId = "retry" } }, winningKey, Ct);
        Assert.True(replay.Replayed);
        Assert.Equal(2, replay.Detail.Revisions.Count);
        Assert.Equal(winner.Document!.Script, replay.Detail.CurrentRevision.Document.Script);
        var usedKey = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            restarted.ReviseAsync(current.Id, winner with { Document = Initial with { Script = "other" } }, winningKey, Ct));
        Assert.Equal("idempotency_conflict", usedKey.Code);
        Assert.Null((await restarted.GetRevisionAsync(current.Id, current.CurrentRevisionId, Ct)).Document.Script);

        async Task<string> Attempt(ReviseVideoPlanRequest command, string key)
        {
            try
            {
                await Task.Run(() => store.OpenPlans().ReviseAsync(current.Id, command, key, Ct), Ct);
                return "written";
            }
            catch (ProductionRequestException exception) { return exception.Code; }
        }
    }

    [Fact]
    public async Task Package_requires_preview_for_exact_document_and_replay_survives_api_restart()
    {
        using var store = new PlanningSandbox();
        await store.MigrateAsync();
        var service = store.OpenPlans();
        var plan = (await service.CreateAsync(new(Initial), "create", Ct)).Detail;
        var exported = await service.ExportPackageAsync(plan.Id, Ct);
        Assert.Equal("clipforge.video-plan-package", exported.Contract);
        Assert.Equal(1, exported.Version);
        Assert.Equal(plan.CurrentRevisionId, exported.ExpectedRevisionId);
        var changed = exported with { Document = exported.Document! with { Script = "Roteiro proposto." } };
        var command = new ApplyVideoPlanPackageRequest(changed, Agent);
        var missing = await Assert.ThrowsAsync<ProductionRequestException>(() => service.ApplyPackageAsync(plan.Id, command, "apply", Ct));
        Assert.Equal("package_preview_required", missing.Code);
        var unknown = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.PreviewPackageAsync(plan.Id, command with { Package = changed with { Version = 2 } }, Ct));
        Assert.Equal("invalid_video_plan_package", unknown.Code);
        var preview = await service.PreviewPackageAsync(plan.Id, command, Ct);
        Assert.Equal(["Roteiro de trabalho"], preview.Changes);
        Assert.NotNull(preview.PreviewToken);
        Assert.Single((await service.GetAsync(plan.Id, Ct)).Audit);

        var mismatchedContent = changed with { Document = changed.Document! with { Notes = "Não consta na prévia." } };
        var mismatch = await Assert.ThrowsAsync<ProductionRequestException>(() => service.ApplyPackageAsync(plan.Id,
            new(mismatchedContent, Agent, preview.PreviewToken), "mismatched", Ct));
        Assert.Equal("package_preview_required", mismatch.Code);

        var confirmed = command with { PreviewToken = preview.PreviewToken };
        var expiredToken = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            store.OpenPlans().ApplyPackageAsync(plan.Id, confirmed, "apply", Ct));
        Assert.Equal("package_preview_required", expiredToken.Code);
        var applied = await service.ApplyPackageAsync(plan.Id, confirmed, "apply", Ct);
        Assert.Equal("apply_package", applied.Detail.Audit[^1].Action);
        var replay = await store.OpenPlans().ApplyPackageAsync(plan.Id, confirmed, "apply", Ct);
        Assert.True(replay.Replayed);
        Assert.Equal(applied.Detail.CurrentRevisionId, replay.Detail.CurrentRevisionId);
        Assert.Equal(2, replay.Detail.Revisions.Count);
        var stale = await Assert.ThrowsAsync<ProductionRequestException>(() => service.PreviewPackageAsync(plan.Id, command, Ct));
        Assert.Equal("stale_revision", stale.Code);
    }

    [Fact]
    public async Task Handoff_requires_current_human_decision_and_retains_source_of_single_production()
    {
        using var store = new PlanningSandbox();
        await store.MigrateAsync();
        var service = store.OpenPlans();
        var ready = Initial with { Audience = "Curiosos", TargetDurationSeconds = 420, Status = "ready_for_review" };
        var initial = (await service.CreateAsync(new(ready), "create", Ct)).Detail;
        var approval = new ReviewVideoPlanThemeRequest(initial.CurrentRevisionId, "approved", true);
        var agent = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewThemeAsync(initial.Id, approval with { Actor = Agent }, "agent-review", Ct));
        Assert.Equal("human_review_required", agent.Code);
        var unconfirmed = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewThemeAsync(initial.Id, approval with { Confirmed = false }, "missing-confirmation", Ct));
        Assert.Equal("confirmation_required", unconfirmed.Code);
        await service.ReviewThemeAsync(initial.Id, approval, "first-approval", Ct);
        var handedDocument = ready with { Script = "Rascunho encaminhado." };
        var next = (await service.ReviseAsync(initial.Id, new(initial.CurrentRevisionId, handedDocument), "revise", Ct)).Detail;
        var handoff = new HandoffVideoPlanRequest(next.CurrentRevisionId, true);
        var oldApproval = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.HandoffAsync(initial.Id, handoff, "old-approval", Ct));
        Assert.Equal("handoff_blocked", oldApproval.Code);
        await service.ReviewThemeAsync(initial.Id, approval with { ExpectedRevisionId = next.CurrentRevisionId }, "confirm-theme", Ct);
        var agentHandoff = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.HandoffAsync(initial.Id, handoff with { Actor = Agent }, "agent-handoff", Ct));
        Assert.Equal("human_review_required", agentHandoff.Code);

        var results = await Task.WhenAll(
            Task.Run(() => store.OpenPlans().HandoffAsync(initial.Id, handoff, "handoff-first", Ct), Ct),
            Task.Run(() => store.OpenPlans().HandoffAsync(initial.Id, handoff, "handoff-second", Ct), Ct));
        Assert.All(results, item => Assert.False(item.Replayed));
        Assert.Single(results.SelectMany(result => result.Detail.Audit.TakeLast(1)), item => item.Action == "recover_handoff");
        var link = Assert.IsType<VideoPlanLink>(results[0].Detail.Link);
        Assert.Equal(next.CurrentRevisionId, link.RevisionId);
        Assert.Equal(link, results[1].Detail.Link);
        var production = Assert.Single(await store.OpenProduction().ListAsync(Ct));
        Assert.Equal(link.ProductionProjectId, production.Id);
        Assert.Equal("pending_review", production.StageStatus);
        Assert.Equal(ready.Audience, production.Brief.Audience);

        var postHandoff = await service.ReviseAsync(initial.Id,
            new(next.CurrentRevisionId, handedDocument with { Script = "Versão de trabalho posterior." }), "post-handoff", Ct);
        Assert.Equal("in_production", postHandoff.Detail.Status);
        Assert.Equal(initial.Id, Assert.Single(await service.ListAsync(null, "in_production", null, null, null, Ct)).Id);
        var source = await store.OpenPlans().GetProductionSourceAsync(production.Id, Ct);
        Assert.Equal(link.RevisionId, source.Revision.Id);
        Assert.Equal(handedDocument.Script, source.Revision.Document.Script);
        var wrong = await Assert.ThrowsAsync<ProductionRequestException>(() => service.HandoffAsync(initial.Id,
            handoff with { ExpectedRevisionId = postHandoff.Detail.CurrentRevisionId }, "different-handoff", Ct));
        Assert.Equal("production_already_linked", wrong.Code);
        Assert.True((await store.OpenPlans().HandoffAsync(initial.Id, handoff, "handoff-first", Ct)).Replayed);
    }

    [Fact]
    public async Task Optional_opportunity_and_materials_are_validated_before_writing()
    {
        using var store = new PlanningSandbox();
        await store.MigrateAsync();
        var service = store.OpenPlans();
        var opportunityId = Guid.NewGuid();
        var nonexistent = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CreateAsync(new(Initial with { OpportunityId = opportunityId }), "unknown-opportunity", Ct));
        Assert.Equal("invalid_opportunity", nonexistent.Code);
        var deceptiveLink = new VideoPlanMaterial(Guid.NewGuid(), "Fonte", "link", Reference: "https://user:password@example.test/");
        var material = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CreateAsync(new(Initial with { Materials = [deceptiveLink] }), "invalid-link", Ct));
        Assert.Equal("invalid_material", material.Code);
        Assert.Empty(await service.ListAsync(null, null, null, null, null, Ct));
        await using (var db = store.OpenDb())
        {
            db.Set<Opportunity>().Add(new Opportunity
            {
                Id = opportunityId, Fingerprint = "fixture", Source = "manual", Term = "marés",
                NormalizedTerm = "mares", Status = "pending_review",
            });
            await db.SaveChangesAsync(Ct);
        }

        var linked = (await service.CreateAsync(new(Initial with { OpportunityId = opportunityId }), "link-opportunity", Ct)).Detail;
        Assert.Equal(opportunityId, linked.OpportunityId);
        Assert.Null(linked.CurrentRevision.ThemeReview);
    }

    private sealed class PlanningSandbox : IDisposable
    {
        private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-video-plans-");
        private readonly AppPaths paths;
        private readonly SandboxFactory factory;

        internal PlanningSandbox()
        {
            paths = new AppPaths(Path.Combine(root.FullName, "data"));
            var dbPath = Path.Combine(paths.Root, "database", "clipforge.db");
            var connection = new SqliteConnectionStringBuilder { DataSource = dbPath, Pooling = false, ForeignKeys = true };
            factory = new SandboxFactory(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(connection.ToString()).Options);
        }

        internal AppDbContext OpenDb() => factory.CreateDbContext();
        internal ProductionProjectService OpenProduction() => new(factory, new ProductionArtifactStore(paths), TimeProvider.System);
        internal VideoPlanService OpenPlans() => new(factory, OpenProduction(), TimeProvider.System);

        internal async Task MigrateAsync()
        {
            await using var db = OpenDb();
            await db.Database.MigrateAsync(Ct);
        }

        public void Dispose() => root.Delete(recursive: true);
    }

    private sealed class SandboxFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }
}
