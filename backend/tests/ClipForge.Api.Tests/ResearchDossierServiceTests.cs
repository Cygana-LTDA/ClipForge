using ClipForge.Api.Data;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class ResearchDossierServiceTests
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private static readonly ProductionBrief Brief = new("An example town", "en", "Curious viewers", "16:9", 500);
    private static readonly ProductionActor Agent = new("request-001", "run-1", "clipforge-research-dossier", "1.0.0");
    private static readonly ResearchSource Source = new(Guid.Parse("33333333-3333-4333-8333-333333333333"), "Town map",
        "https://example.test/town", new(2026, 1, 1));
    private static readonly ResearchClaim Claim = new(Guid.Parse("44444444-4444-4444-8444-444444444444"), "The town has two bridges.",
        "verified", [new(Source.Id, "The map marks two bridges.")]);
    private static readonly ResearchDossierDocument Dossier = new([Source], [Claim], []);

    /// <summary>The history of a company and a calculation have no address (docs/index.html#contratos).</summary>
    [Fact]
    public void A_source_without_a_page_says_what_it_is_and_a_page_keeps_its_bytes()
    {
        ResearchDossierDocument Validate(ResearchSource source) => ResearchDossierValidation.Validate(Claim.Id, new(ResearchImportPackage.ContractName,
            ResearchImportPackage.CurrentVersion, Claim.Id, Source.Id, null, new([source], [Claim], [])), DateTimeOffset.UtcNow);
        string Json(ResearchSource source) => System.Text.Json.JsonSerializer.Serialize(source, ProductionJson.Options);
        var own = Source with { Url = null, Origin = "document", Note = "Ata de fundação, página 2" };

        Assert.Equal(own, Assert.Single(Validate(own).Sources));
        Assert.Equal(own with { Origin = "calculation" }, Assert.Single(Validate(own with { Origin = "calculation" }).Sources));
        foreach (var wrong in new[] { own with { Note = null }, own with { Note = " " }, own with { Origin = "memory" }, own with { Url = Source.Url },
                     own with { Origin = null }, Source with { Url = null } })
            Assert.Throws<ProductionRequestException>(() => Validate(wrong));
        Assert.DoesNotContain("url", Json(own));
        Assert.DoesNotContain("origin", Json(Source));
        Assert.Equal(own, System.Text.Json.JsonSerializer.Deserialize<ResearchSource>(Json(own), ProductionJson.Options));
    }

    [Theory]
    [InlineData("valid", "https://example.test/fictional-source", null)]
    [InlineData("source-without-page", null, "document")]
    public void The_examples_of_the_Skill_are_valid(string name, string? url, string? origin)
    {
        var file = Path.Combine(RepositoryRoot.Find()!, "skills", "clipforge-narrative-production", "fixtures", $"research-import.{name}.json");
        var package = System.Text.Json.JsonSerializer.Deserialize<ResearchImportPackage>(File.ReadAllText(file), ProductionJson.Options)!;
        var source = Assert.Single(ResearchDossierValidation.Validate(package.ProductionProjectId, package, DateTimeOffset.UtcNow).Sources);
        Assert.Equal((url, origin), (source.Url, source.Origin));
    }

    [Fact]
    public async Task Preview_and_invalid_imports_leave_no_partial_dossier_and_success_resumes_idempotently()
    {
        using var sandbox = new Sandbox();
        await sandbox.MigrateAsync();
        var service = sandbox.OpenResearch();
        var production = await sandbox.CreateApprovedProductionAsync();
        var input = Input(production, Dossier);
        var exported = await service.ExportAsync(production.Id, Ct);
        Assert.Equal("clipforge.research-package", exported.Contract);
        Assert.Equal(1, exported.Version);
        Assert.Equal(production.CurrentRevisionId, exported.BriefRevisionId);
        Assert.Null(exported.PlanningSource);
        var preview = await service.PreviewImportAsync(production.Id, input, Ct);
        Assert.Equal(1, preview.ClaimCount);
        Assert.Empty(preview.Blockers);

        var invalid = Input(production, Dossier with { Sources = [] });
        var badEvidence = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ImportAsync(production.Id, invalid, "invalid", Ct));
        Assert.Equal("invalid_research_evidence", badEvidence.Code);
        var unsupported = await Assert.ThrowsAsync<ProductionRequestException>(() => service.ImportAsync(production.Id,
            input with { Package = input.Package! with { Version = 2 } }, "unsupported", Ct));
        Assert.Equal("invalid_research_contract", unsupported.Code);
        var empty = await service.GetAsync(production.Id, Ct);
        Assert.Empty(empty.Revisions);
        Assert.Empty(empty.Audit);

        var applied = await service.ImportAsync(production.Id, input, "same", Ct);
        var restarted = sandbox.OpenResearch();
        var replay = await restarted.ImportAsync(production.Id, input with { Actor = Agent with { RequestId = "retry-2" } }, "same", Ct);
        Assert.Equal(applied.CurrentRevisionId, replay.CurrentRevisionId);
        var audited = Assert.Single(replay.Audit);
        Assert.Equal(Agent.RequestId, audited.RequestId);
        Assert.Equal(Agent.AgentRunId, audited.AgentRunId);
        Assert.Equal("import_research", audited.Action);
        var detail = await restarted.GetRevisionAsync(production.Id, audited.RevisionId, Ct);
        var claim = Assert.Single(detail.Document.Claims);
        Assert.Equal(Source.Id, Assert.Single(claim.Evidence).SourceId);
        Assert.Equal(Source, Assert.Single(detail.Document.Sources));
        var keyConflict = await Assert.ThrowsAsync<ProductionRequestException>(() => restarted.ImportAsync(production.Id,
            Input(production, Dossier with { Claims = [Claim with { Text = "A change to the command." }] }), "same", Ct));
        Assert.Equal("idempotency_conflict", keyConflict.Code);
    }

    [Fact]
    public async Task Conflicts_and_gaps_block_approval_until_revised_and_old_decisions_remain_visible()
    {
        using var sandbox = new Sandbox();
        await sandbox.MigrateAsync();
        var service = sandbox.OpenResearch();
        var production = await sandbox.CreateApprovedProductionAsync();
        var conflicting = Dossier with
        {
            Claims = [Claim with
            {
                Classification = "conflicting",
                Evidence = [new(Source.Id, "One map marks two bridges."), new(Source.Id, "Another map marks three bridges.")],
            }],
            Gaps = [new(Guid.NewGuid(), "Check the publication dates of the maps.")],
        };
        var pending = await service.ImportAsync(production.Id, Input(production, conflicting), "import-problems", Ct);
        var first = pending.CurrentRevision!.Id;
        Assert.True(pending.Capabilities.Review);
        Assert.False(pending.Capabilities.Approve);
        Assert.Equal(2, pending.Blockers.Count);
        var blocked = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(production.Id, first, new("approved", true), "blocked", Ct));
        Assert.Equal("research_approval_blocked", blocked.Code);
        var agent = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(production.Id, first, new("rejected", true, Actor: Agent), "agent", Ct));
        Assert.Equal("human_review_required", agent.Code);
        var unconfirmed = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(production.Id, first, new("rejected", false), "unconfirmed", Ct));
        Assert.Equal("confirmation_required", unconfirmed.Code);
        await service.ReviewAsync(production.Id, first, new("rejected", true, "Resolve the mismatch."), "reject", Ct);

        var second = await service.ImportAsync(production.Id, Input(production, Dossier, first), "import-fixed", Ct);
        var stale = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(production.Id, first, new("approved", true), "stale", Ct));
        Assert.Equal("stale_research_revision", stale.Code);
        var reviewed = await service.ReviewAsync(production.Id, second.CurrentRevision!.Id, new("approved", true), "approve", Ct);
        Assert.Equal(second.CurrentRevisionId, reviewed.ApprovedRevisionId);
        Assert.Equal("rejected", reviewed.Revisions[0].Review?.Decision);
        Assert.Equal("approved", reviewed.Revisions[1].Review?.Decision);
        Assert.Equal("conflicting", Assert.Single((await service.GetRevisionAsync(production.Id, first, Ct)).Document.Claims).Classification);

        var reformulated = await sandbox.OpenProduction().CreateRevisionAsync(production.Id,
            new(Brief with { Audience = "A new audience" }, production.CurrentRevisionId, null), "new-brief", Ct);
        var afterBriefChange = await service.GetAsync(production.Id, Ct);
        Assert.False(afterBriefChange.Capabilities.Import);
        Assert.Equal(reviewed.ApprovedRevisionId, afterBriefChange.ApprovedRevisionId);
        await sandbox.OpenProduction().ReviewAsync(production.Id, reformulated.Detail.CurrentRevisionId,
            new("approved", true, null, null), "approve-new-brief", Ct);
        var oldBrief = await Assert.ThrowsAsync<ProductionRequestException>(() => service.PreviewImportAsync(production.Id,
            Input(production, Dossier, reviewed.CurrentRevisionId), Ct));
        Assert.Equal("stale_brief_revision", oldBrief.Code);
    }

    [Fact]
    public async Task Export_cites_the_plan_handoff_revision_and_concurrent_packages_cannot_both_apply()
    {
        using var sandbox = new Sandbox();
        await sandbox.MigrateAsync();
        var plans = sandbox.OpenPlanning();
        var planningDocument = new VideoPlanDocument(Brief.Title, "A working idea", Audience: Brief.Audience,
            TargetDurationSeconds: Brief.TargetDurationSeconds, Script: "Original working draft.");
        var plan = (await plans.CreateAsync(new(planningDocument), "plan", Ct)).Detail;
        await plans.ReviewThemeAsync(plan.Id, new(plan.CurrentRevisionId, "approved", true), "approve-plan", Ct);
        var handed = await plans.HandoffAsync(plan.Id, new(plan.CurrentRevisionId, true), "handoff-plan", Ct);
        var projectId = handed.Detail.Link!.ProductionProjectId;
        await plans.ReviseAsync(plan.Id, new(plan.CurrentRevisionId, planningDocument with { Script = "Later notes." }), "later-plan", Ct);
        var production = await sandbox.OpenProduction().GetAsync(projectId, Ct);
        var service = sandbox.OpenResearch();
        var package = await service.ExportAsync(projectId, Ct);
        Assert.Equal(plan.Id, package.PlanningSource?.PlanId);
        Assert.Equal(plan.CurrentRevisionId, package.PlanningSource?.Revision.Id);
        Assert.Equal(planningDocument.Script, package.PlanningSource?.Revision.Document.Script);

        var before = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ImportAsync(projectId, Input(production, Dossier), "before-approval", Ct));
        Assert.Equal("brief_approval_required", before.Code);
        await sandbox.OpenProduction().ReviewAsync(projectId, production.CurrentRevisionId, new("approved", true, null, null), "approve-brief", Ct);

        var outcomes = await Task.WhenAll(
            Task.Run(() => Attempt(Dossier, "a"), Ct),
            Task.Run(() => Attempt(Dossier with { Claims = [Claim with { Text = "Two bridges cross the river." }] }, "b"), Ct));
        Assert.Single(outcomes, outcome => outcome == "saved");
        Assert.Single(outcomes, outcome => outcome == "stale_research_revision");
        var current = await service.GetAsync(projectId, Ct);
        Assert.Single(current.Revisions);
        Assert.Single(current.Audit);

        async Task<string> Attempt(ResearchDossierDocument document, string key)
        {
            try
            {
                await sandbox.OpenResearch().ImportAsync(projectId, Input(production, document), key, Ct);
                return "saved";
            }
            catch (ProductionRequestException error) { return error.Code; }
        }
    }

    private static ImportResearchDossierRequest Input(ProductionDetail project, ResearchDossierDocument document, Guid? current = null) =>
        new(new("clipforge.research-import", 1, project.Id, project.CurrentRevisionId, current, document), Agent);

    private sealed class Sandbox : IDisposable
    {
        private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-research-");
        private readonly AppPaths paths;
        private readonly Factory dbFactory;

        public Sandbox()
        {
            paths = new AppPaths(Path.Combine(root.FullName, "data"));
            var builder = new SqliteConnectionStringBuilder
            {
                DataSource = Path.Combine(paths.Root, "database", "clipforge.db"), Pooling = false, ForeignKeys = true,
            };
            dbFactory = new Factory(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(builder.ToString()).Options);
        }

        public async Task MigrateAsync()
        {
            await using var db = dbFactory.CreateDbContext();
            await db.Database.MigrateAsync(Ct);
        }

        public ProductionProjectService OpenProduction() => new(dbFactory, new ProductionArtifactStore(paths), TimeProvider.System);
        public VideoPlanService OpenPlanning() => new(dbFactory, OpenProduction(), TimeProvider.System);
        public ResearchDossierService OpenResearch() => new(dbFactory, OpenPlanning(), TimeProvider.System);

        public async Task<ProductionDetail> CreateApprovedProductionAsync()
        {
            var service = OpenProduction();
            var production = await service.CreateAsync(new(Brief, null), "create-brief", Ct);
            var approval = await service.ReviewAsync(production.Detail.Id, production.Detail.CurrentRevisionId,
                new("approved", true, null, null), "approve-brief", Ct);
            return approval.Detail;
        }

        public void Dispose() => root.Delete(recursive: true);
    }

    private sealed class Factory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }
}
