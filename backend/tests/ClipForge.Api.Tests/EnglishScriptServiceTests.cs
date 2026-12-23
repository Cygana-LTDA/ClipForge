using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Scriptwriting;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class EnglishScriptServiceTests
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private static readonly Guid ClaimId = Guid.Parse("50000000-0000-4000-8000-000000000000");
    private static readonly Guid HypothesisId = Guid.Parse("50000000-0000-4000-8000-000000000001");
    private const string PlanningDraft = "Rascunho para o episódio sobre a maré.";

    [Fact]
    public async Task Package_uses_handoff_sources_and_revisions_are_immutable_replayable_and_human_reviewed()
    {
        using var store = new ScriptSandbox();
        var context = await store.SeedAsync(withPlanning: true);
        var service = store.OpenScripts();
        var package = await service.ExportPackageAsync(context.ProjectId, Ct);
        Assert.Equal("clipforge.script-package", package.Contract);
        Assert.Equal(1, package.Version);
        Assert.Equal(context.BriefId, package.BriefRevisionId);
        Assert.Equal(context.ResearchId, package.ResearchRevisionId);
        Assert.Equal(PlanningDraft, package.WorkingDraft?.Revision.Document.Script);
        Assert.Single(package.WorkingDraft?.Revision.Document.Materials ?? []);
        Assert.Equal(context.PlanRevisionId, package.WorkingDraft?.RevisionId);
        Assert.Contains(package.ApprovedResearch.Document.Claims, claim => claim.Id == ClaimId);

        var proposed = await ImportFixtureAsync(context);
        var preview = await service.PreviewAsync(context.ProjectId, proposed, Ct);
        Assert.Equal(1, preview.NextRevisionNumber);
        Assert.Equal(24, preview.Duration.WordCount);
        Assert.Equal(750, preview.Duration.PauseMilliseconds);
        Assert.Equal(9477, preview.Duration.EstimatedMilliseconds);
        Assert.Equal(165, preview.Duration.WordsPerMinute);
        Assert.Equal(10, preview.Duration.TolerancePercent);
        Assert.Null((await service.GetAsync(context.ProjectId, Ct)).CurrentRevisionId);

        var created = await service.ImportAsync(context.ProjectId, proposed, "script-create", Ct);
        var revisionId = created.Revision.Id;
        Assert.Equal(preview.DocumentSha256, created.Revision.DocumentSha256);
        Assert.Null(created.Revision.Review);
        var state = await store.OpenScripts().GetAsync(context.ProjectId, Ct);
        Assert.Equal(revisionId, state.PendingHumanGate?.RevisionId);
        Assert.Equal("script_review", state.PendingHumanGate?.Kind);
        Assert.Equal(proposed.Actor?.RequestId, Assert.Single(state.Audit).RequestId);
        Assert.Null(state.EffectiveApprovedRevisionId);

        var decision = new ReviewEnglishScriptRequest("approved", true);
        var agent = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(context.ProjectId, revisionId, decision with { Actor = proposed.Actor }, "agent-approval", Ct));
        Assert.Equal(403, agent.StatusCode);
        var unconfirmed = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(context.ProjectId, revisionId, decision with { Confirmed = false }, "confirmation", Ct));
        Assert.Equal("confirmation_required", unconfirmed.Code);
        await service.ReviewAsync(context.ProjectId, revisionId, decision, "approval", Ct);

        var replay = await store.OpenScripts().ImportAsync(context.ProjectId, proposed, "script-create", Ct);
        Assert.True(replay.Replayed);
        Assert.Equal(revisionId, replay.Revision.Id);
        state = await store.OpenScripts().GetAsync(context.ProjectId, Ct);
        Assert.Equal(revisionId, state.EffectiveApprovedRevisionId);
        Assert.Equal(revisionId, state.ApprovedRevisionId);
        Assert.Single(state.Revisions);
        Assert.Equal("approval", state.Audit[^1].RequestId);
        Assert.Null(state.PendingHumanGate);

        var changed = proposed with { ExpectedRevisionId = revisionId, Document = proposed.Document with { Title = "A different title" } };
        var next = await service.ImportAsync(context.ProjectId, changed, "script-next", Ct);
        var stale = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ImportAsync(context.ProjectId, changed, "script-stale", Ct));
        Assert.Equal("stale_script", stale.Code);
        var old = await store.OpenScripts().GetRevisionAsync(context.ProjectId, revisionId, Ct);
        Assert.Equal(proposed.Document.Title, old.Document.Title);
        Assert.Equal(preview.DocumentSha256, old.DocumentSha256);
        Assert.Equal("approved", old.Review?.Decision);
        state = await store.OpenScripts().GetAsync(context.ProjectId, Ct);
        Assert.Equal(next.Revision.Id, state.PendingHumanGate?.RevisionId);
        Assert.Equal(revisionId, state.ApprovedRevisionId);
        Assert.Null(state.EffectiveApprovedRevisionId);
    }

    [Fact]
    public async Task Invalid_contract_missing_claim_and_nonfactual_citation_produce_no_revision()
    {
        using var store = new ScriptSandbox();
        var context = await store.SeedAsync();
        var service = store.OpenScripts();
        var unknown = await ImportFixtureAsync(context, "script.invalid.json");
        var contractError = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.PreviewAsync(context.ProjectId, unknown, Ct));
        Assert.Equal("unsupported_contract", contractError.Code);

        var valid = await ImportFixtureAsync(context);
        var missing = EditDevelopment(valid, paragraph => paragraph with { ClaimIds = [] });
        var error = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ImportAsync(context.ProjectId, missing, "missing-claim", Ct));
        Assert.Equal("invalid_script_claims", error.Code);
        var wrongClaim = EditDevelopment(valid, paragraph => paragraph with { ClaimIds = [HypothesisId] });
        error = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ImportAsync(context.ProjectId, wrongClaim, "wrong-claim", Ct));
        Assert.Equal("invalid_script_claim", error.Code);

        var unrecognizedLanguage = valid with { Document = valid.Document with { Language = "pt" } };
        error = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ImportAsync(context.ProjectId, unrecognizedLanguage, "wrong-language", Ct));
        Assert.Equal("invalid_script_language", error.Code);
        var badPause = EditDevelopment(valid, paragraph => paragraph with { PauseAfterMilliseconds = -1 });
        error = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ImportAsync(context.ProjectId, badPause, "wrong-pause", Ct));
        Assert.Equal("invalid_script_pause", error.Code);
        var state = await store.OpenScripts().GetAsync(context.ProjectId, Ct);
        Assert.Empty(state.Revisions);
        Assert.Empty(state.Audit);
    }

    [Fact]
    public async Task New_research_blocks_review_and_operator_must_base_the_next_script_on_current_approval()
    {
        using var store = new ScriptSandbox();
        var context = await store.SeedAsync();
        var proposed = await ImportFixtureAsync(context);
        var service = store.OpenScripts();
        var started = await service.ImportAsync(context.ProjectId, proposed, "import-script", Ct);
        var id = started.Revision.Id;

        var research = store.OpenResearch();
        var oldResearch = await research.GetRevisionAsync(context.ProjectId, context.ResearchId, Ct);
        var updatedClaims = oldResearch.Document.Claims.Select(claim => claim with { Note = "Editorial check" }).ToArray();
        var newResearch = await research.ImportAsync(context.ProjectId,
            new(new("clipforge.research-import", 1, context.ProjectId, context.BriefId, context.ResearchId,
                oldResearch.Document with { Claims = updatedClaims })), "second-research", Ct);
        var newResearchId = Assert.IsType<Guid>(newResearch.CurrentRevisionId);
        var blocked = await store.OpenScripts().GetAsync(context.ProjectId, Ct);
        Assert.False(blocked.Capabilities.CanImport);
        Assert.False(blocked.Capabilities.CanReview);
        var decision = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(context.ProjectId, id, new("approved", true), "stale-review", Ct));
        Assert.Equal("approved_research_required", decision.Code);

        await research.ReviewAsync(context.ProjectId, newResearchId, new("approved", true), "second-research-review", Ct);
        var reviewAfterApproval = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(context.ProjectId, id, new("approved", true), "stale-after-approval", Ct));
        Assert.Equal("stale_script_sources", reviewAfterApproval.Code);
        var second = await service.ImportAsync(context.ProjectId, proposed with { ResearchRevisionId = newResearchId, ExpectedRevisionId = id },
            "next-script", Ct);
        var approved = await service.ReviewAsync(context.ProjectId, second.Revision.Id, new("approved", true), "fresh-review", Ct);
        Assert.Equal(approved.Revision.Id, (await store.OpenScripts().GetAsync(context.ProjectId, Ct)).EffectiveApprovedRevisionId);

        var production = store.OpenProduction();
        var original = (await production.GetAsync(context.ProjectId, Ct)).Brief;
        await production.CreateRevisionAsync(context.ProjectId, new(original with { Title = "New scope" }, context.BriefId, null),
            "next-brief", Ct);
        var postBrief = await store.OpenScripts().GetAsync(context.ProjectId, Ct);
        Assert.False(postBrief.Capabilities.CanImport);
        Assert.Equal(approved.Revision.Id, postBrief.ApprovedRevisionId);
        Assert.Null(postBrief.EffectiveApprovedRevisionId);
    }

    [Fact]
    public async Task Pt_br_briefs_export_package_v2_and_accept_only_v2_scripts_in_their_language()
    {
        using var store = new ScriptSandbox();
        var context = await store.SeedAsync(language: ProductionLanguages.BrazilianPortuguese);
        var service = store.OpenScripts();
        var package = await service.ExportPackageAsync(context.ProjectId, Ct);
        Assert.Equal((2, "pt-BR"), (package.Version, package.Brief.Language));
        Assert.Equal((180m, "voxcpm2-clone-user-pt-br-seed-1"), (package.DurationModel.WordsPerMinute, package.DurationModel.Baseline));

        var proposed = await ImportFixtureAsync(context, "script.valid.pt-BR.json");
        var preview = await service.PreviewAsync(context.ProjectId, proposed, Ct);
        // Accented words count once ("cálculo"), unlike the English tokenizer, and the pt-BR rate sets the estimate.
        Assert.Equal(31, preview.Duration.WordCount);
        Assert.Equal(11083, preview.Duration.EstimatedMilliseconds);
        Assert.Equal(180, preview.Duration.WordsPerMinute);

        async Task<string> Rejected(EnglishScriptImport input, string key) =>
            (await Assert.ThrowsAsync<ProductionRequestException>(() => service.ImportAsync(context.ProjectId, input, key, Ct))).Code;
        // v1 knows only English; an English script cannot answer a pt-BR brief; other languages are refused.
        Assert.Equal("invalid_script_language", await Rejected(proposed with { Version = 1 }, "v1-pt"));
        Assert.Equal("script_language_mismatch", await Rejected(proposed with { Document = proposed.Document with { Language = "en" } }, "en"));
        Assert.Equal("invalid_script_language", await Rejected(proposed with { Document = proposed.Document with { Language = "pt-br" } }, "case"));
        Assert.Empty((await service.GetAsync(context.ProjectId, Ct)).Revisions);

        var created = await service.ImportAsync(context.ProjectId, proposed, "pt-script", Ct);
        Assert.Equal("pt-BR", created.Revision.Document.Language);
        Assert.Equal(preview.DocumentSha256, created.Revision.DocumentSha256);
    }

    [Fact]
    public async Task English_briefs_keep_package_v1_and_accept_v1_or_v2_english_scripts()
    {
        using var store = new ScriptSandbox();
        var context = await store.SeedAsync();
        var service = store.OpenScripts();
        Assert.Equal(1, (await service.ExportPackageAsync(context.ProjectId, Ct)).Version);
        var english = await ImportFixtureAsync(context);
        var mismatch = await Assert.ThrowsAsync<ProductionRequestException>(() => service.ImportAsync(context.ProjectId,
            english with { Version = 2, Document = english.Document with { Language = "pt-BR" } }, "pt", Ct));
        Assert.Equal("script_language_mismatch", mismatch.Code);
        var v1 = await service.PreviewAsync(context.ProjectId, english, Ct);
        var v2 = await service.PreviewAsync(context.ProjectId, english with { Version = 2 }, Ct);
        // The version does not change what an English script is: same document hash and estimate.
        Assert.Equal((v1.DocumentSha256, v1.Duration), (v2.DocumentSha256, v2.Duration));
    }

    [Fact]
    public async Task Free_structure_accepts_any_blocks_and_old_documents_keep_their_order_and_bytes()
    {
        using var store = new ScriptSandbox();
        var context = await store.SeedAsync(language: ProductionLanguages.BrazilianPortuguese);
        var service = store.OpenScripts();
        var free = await ImportFixtureAsync(context, "script.valid.free.pt-BR.json");
        Assert.Equal(["section", "section"], free.Document.Sections.Select(section => section.Kind));
        var created = await service.ImportAsync(context.ProjectId, free, "free-script", Ct);
        Assert.Equal(EnglishScriptDocument.FreeStructure, created.Revision.Document.Structure);

        async Task<string> Rejected(EnglishScriptDocument document) => (await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.PreviewAsync(context.ProjectId, free with { ExpectedRevisionId = created.Revision.Id, Document = document }, Ct))).Code;
        Assert.Equal("invalid_script_sections", await Rejected(free.Document with { Structure = null }));
        Assert.Equal("invalid_script_structure", await Rejected(free.Document with { Structure = "three-acts" }));
        Assert.Equal("invalid_script_sections", await Rejected(free.Document with { Sections = [free.Document.Sections[0] with { Kind = "twist" }] }));

        var blocks = await ImportFixtureAsync(context, "script.valid.pt-BR.json");
        Assert.DoesNotContain("structure", JsonSerializer.Serialize(blocks.Document, ProductionJson.Options));
    }

    private static EnglishScriptImport EditDevelopment(EnglishScriptImport input,
        Func<EnglishScriptParagraph, EnglishScriptParagraph> edit)
    {
        var sections = input.Document.Sections.ToArray();
        sections[1] = sections[1] with { Paragraphs = [edit(sections[1].Paragraphs[0])] };
        return input with { Document = input.Document with { Sections = sections } };
    }

    private static async Task<EnglishScriptImport> ImportFixtureAsync(LabContext context, string name = "script.valid.json")
    {
        for (DirectoryInfo? path = new(AppContext.BaseDirectory); path is not null; path = path.Parent)
        {
            var file = Path.Combine(path.FullName, "skills", "clipforge-english-scriptwriter", "fixtures", name);
            if (!File.Exists(file))
                continue;
            await using var stream = File.OpenRead(file);
            var input = await JsonSerializer.DeserializeAsync<EnglishScriptImport>(stream,
                new JsonSerializerOptions(JsonSerializerDefaults.Web), Ct) ?? throw new InvalidOperationException("Fixture vazio.");
            return input with { ProductionProjectId = context.ProjectId, BriefRevisionId = context.BriefId, ResearchRevisionId = context.ResearchId };
        }
        throw new FileNotFoundException($"Fixture de roteiro não encontrado: {name}");
    }

    private sealed record LabContext(Guid ProjectId, Guid BriefId, Guid ResearchId, Guid? PlanRevisionId);

    private sealed class ScriptSandbox : IDisposable
    {
        private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-english-script-");
        private readonly AppPaths paths;
        private readonly Factory factory;

        public ScriptSandbox()
        {
            paths = new AppPaths(Path.Combine(root.FullName, "data"));
            var settings = new SqliteConnectionStringBuilder
            {
                DataSource = Path.Combine(paths.Root, "database", "clipforge.db"), Pooling = false, ForeignKeys = true,
            };
            factory = new Factory(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(settings.ToString()).Options);
        }

        public ProductionProjectService OpenProduction() => new(factory, new ProductionArtifactStore(paths), TimeProvider.System);
        public VideoPlanService OpenPlans() => new(factory, OpenProduction(), TimeProvider.System);
        public ResearchDossierService OpenResearch() => new(factory, OpenPlans(), TimeProvider.System);
        public EnglishScriptService OpenScripts() => new(factory, OpenPlans(), TimeProvider.System);

        public async Task<LabContext> SeedAsync(bool withPlanning = false, string language = "en")
        {
            await using (var db = factory.CreateDbContext())
                await db.Database.MigrateAsync(Ct);

            var production = OpenProduction();
            Guid projectId;
            Guid? planRevisionId = null;
            if (withPlanning)
            {
                var plans = OpenPlans();
                var plan = (await plans.CreateAsync(new(new("Tides", "Ocean movement", Audience: "Curious viewers",
                    TargetDurationSeconds: 30, Status: "ready_for_review", Script: PlanningDraft,
                    Materials: [new VideoPlanMaterial(Guid.NewGuid(), "Notes", "text", Description: "Compare tide and waves.")]))
                    , "plan", Ct)).Detail;
                planRevisionId = plan.CurrentRevisionId;
                await plans.ReviewThemeAsync(plan.Id, new(plan.CurrentRevisionId, "approved", true), "theme", Ct);
                var handed = await plans.HandoffAsync(plan.Id, new(plan.CurrentRevisionId, true), "handoff", Ct);
                projectId = Assert.IsType<Guid>(handed.Detail.ProductionProjectId);
            }
            else
            {
                projectId = (await production.CreateAsync(new(new("Tides", language, "Curious viewers", "16:9", 30), null),
                    "create-production", Ct)).Detail.Id;
            }

            var project = await production.GetAsync(projectId, Ct);
            await production.ReviewAsync(projectId, project.CurrentRevisionId, new("approved", true, null, null), "brief", Ct);
            var claimSource = new ResearchSource(Guid.NewGuid(), "Reference for fixture", "https://example.test/tides",
                new DateOnly(2025, 1, 1));
            var initial = new ResearchDossierDocument([claimSource],
                [new(ClaimId, "The Moon contributes to the tides.", "verified", [new(claimSource.Id, "The Moon contributes to the tides.")]),
                    new(HypothesisId, "A reader might picture a moving wall.", "hypothesis", [])], []);
            var research = OpenResearch();
            var dossier = await research.ImportAsync(projectId,
                new(new("clipforge.research-import", 1, projectId, project.CurrentRevisionId, null, initial)), "research", Ct);
            var researchId = Assert.IsType<Guid>(dossier.CurrentRevisionId);
            await research.ReviewAsync(projectId, researchId, new("approved", true), "research-review", Ct);
            return new LabContext(projectId, project.CurrentRevisionId, researchId, planRevisionId);
        }

        public void Dispose() => root.Delete(recursive: true);
    }

    private sealed class Factory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }
}
