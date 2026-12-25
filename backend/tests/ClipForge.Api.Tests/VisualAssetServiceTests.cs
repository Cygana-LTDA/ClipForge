using System.Security.Cryptography;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.VisualAssets;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Routing;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace ClipForge.Api.Tests;

public sealed class VisualAssetServiceTests(MigratedDatabase migrated) : IClassFixture<MigratedDatabase>
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private static readonly ProductionActor Agent = new("asset-request", "asset-run", "clipforge-visual-asset-curator", "1.0.0");
    private static readonly byte[] Png = Convert.FromBase64String(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jIfsAAAAASUVORK5CYII=");
    private static readonly LocalVisualAssetInput LocalProvenance =
        new("Litoral", "Autor do sandbox", null, "Mídia própria sintética", null, new(2026, 11, 28),
            "Uso expressamente autorizado no sandbox.", true, Actor: Agent);

    [Fact]
    public async Task Local_import_preserves_media_and_provenance_without_providers()
    {
        using var lab = new AssetSandbox(migrated);
        var project = await lab.SeedProjectAsync();
        var assets = lab.OpenAssets();
        var before = await assets.GetAsync(project.Id, Ct);
        Assert.True(before.Capabilities.CanImport);
        Assert.False(before.Capabilities.CanCurate);

        using var deniedStream = OpenPng();
        var denied = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            assets.ImportLocalAsync(project.Id, LocalProvenance with { Authorized = false }, deniedStream, "denied", Ct));
        Assert.Equal("authorization_required", denied.Code);
        using var invalidStream = new MemoryStream(new byte[32]);
        var invalid = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            assets.ImportLocalAsync(project.Id, LocalProvenance, invalidStream, "invalid", Ct));
        Assert.Equal("invalid_visual_media", invalid.Code);
        Assert.Empty((await assets.GetAsync(project.Id, Ct)).Library);

        using var image = OpenPng();
        var saved = await assets.ImportLocalAsync(project.Id, LocalProvenance, image, "local", Ct);
        Assert.Equal("local", saved.Asset.Provider);
        Assert.Equal("image", saved.Asset.Kind);
        Assert.Equal(LocalProvenance.Authorization, saved.Asset.Authorization);
        Assert.Equal(Convert.ToHexStringLower(SHA256.HashData(Png)), saved.Asset.Sha256);
        using var duplicated = OpenPng();
        var replay = await lab.OpenAssets().ImportLocalAsync(project.Id, LocalProvenance, duplicated, "local", Ct);
        Assert.True(replay.Replayed);
        Assert.Equal(saved.Asset.Id, replay.Asset.Id);
        var current = await lab.OpenAssets().GetAsync(project.Id, Ct);
        Assert.Single(current.Library);
        Assert.Equal(Agent.RequestId, Assert.Single(current.Audit).RequestId);
        var content = await lab.OpenAssets().GetContentAsync(project.Id, saved.Asset.Id, Ct);
        Assert.Equal("image/png", content.ContentType);
        Assert.Equal(Png, await File.ReadAllBytesAsync(content.AbsolutePath, Ct));
    }

    [Fact]
    public async Task Selection_requires_current_human_decision_and_reports_only_current_credits()
    {
        using var lab = new AssetSandbox(migrated);
        var project = await lab.SeedProjectAsync();
        var script = await lab.ApproveScriptAsync(project);
        var assets = lab.OpenAssets();
        var state = await assets.GetAsync(project.Id, Ct);
        Assert.Equal(script.Id, state.ScriptRevisionId);
        Assert.Equal(4, state.Scenes.Count);
        var scene = state.Scenes[0];
        Assert.Contains("estuary", scene.Keywords);
        using var source = OpenPng();
        var a = (await assets.ImportLocalAsync(project.Id,
            LocalProvenance with { ReviewFlags = ["brand"], Restrictions = "Conferir marcas no fundo." }, source, "a", Ct)).Asset;
        using var second = OpenPng();
        var b = (await assets.ImportLocalAsync(project.Id, LocalProvenance with { Title = "Outro enquadramento" }, second, "b", Ct)).Asset;
        var selection = new SelectVisualAssetInput(script.Id, null, a.Id, true);
        var agentReview = await Assert.ThrowsAsync<ProductionRequestException>(() => assets.SelectAsync(project.Id, scene.Id,
            selection with { Actor = Agent }, "agent-selection", Ct));
        Assert.Equal("human_review_required", agentReview.Code);
        var noReason = await Assert.ThrowsAsync<ProductionRequestException>(() => assets.SelectAsync(project.Id, scene.Id,
            selection, "no-reason", Ct));
        Assert.Equal("asset_review_reason_required", noReason.Code);
        var approved = await assets.SelectAsync(project.Id, scene.Id, selection with { Reason = "Marca verificada para este uso." }, "a-selected", Ct);
        var chosen = Assert.Single((await assets.GetCreditsAsync(project.Id, Ct)).Credits);
        Assert.Equal(a.Id, chosen.AssetId);
        Assert.Equal(["brand"], chosen.ReviewFlags);
        Assert.Equal([scene.Id], chosen.SceneIds);
        var replaced = await lab.OpenAssets().SelectAsync(project.Id, scene.Id,
            selection with { AssetId = b.Id, ExpectedSelectionId = approved.Selection.Id }, "replace", Ct);
        var stale = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            assets.SelectAsync(project.Id, scene.Id, selection with { AssetId = b.Id }, "stale", Ct));
        Assert.Equal("stale_scene_selection", stale.Code);
        Assert.Equal(b.Id, Assert.Single((await assets.GetCreditsAsync(project.Id, Ct)).Credits).AssetId);
        var replay = await assets.SelectAsync(project.Id, scene.Id, selection with
        {
            AssetId = b.Id,
            ExpectedSelectionId = approved.Selection.Id,
        }, "replace", Ct);
        Assert.True(replay.Replayed);
        Assert.Equal(replaced.Selection, replay.Selection);

        var cleared = await assets.SelectAsync(project.Id, scene.Id,
            selection with { AssetId = null, ExpectedSelectionId = replaced.Selection.Id }, "clear", Ct);
        Assert.Null(cleared.Selection.AssetId);
        Assert.Empty((await assets.GetCreditsAsync(project.Id, Ct)).Credits);
        Assert.Equal(cleared.Selection, (await lab.OpenAssets().GetAsync(project.Id, Ct)).Scenes[0].Selection);
    }

    [Fact]
    public async Task Assets_saved_from_the_removed_providers_still_open_select_and_credit()
    {
        using var lab = new AssetSandbox(migrated);
        var project = await lab.SeedProjectAsync();
        var script = await lab.ApproveScriptAsync(project);
        var assets = lab.OpenAssets();
        foreach (var (provider, license) in new[] { ("pexels", "Pexels License"), ("pixabay", "Pixabay Content License") })
        {
            using var image = OpenPng();
            var id = (await assets.ImportLocalAsync(project.Id, LocalProvenance with { Title = provider }, image, provider, Ct)).Asset.Id;
            await lab.MarkAsDownloadedAsync(id, provider, license);
        }

        var state = await lab.OpenAssets().GetAsync(project.Id, Ct);
        Assert.Equal(["pexels", "pixabay"], state.Library.Select(asset => asset.Provider).Order());
        foreach (var (asset, scene) in state.Library.Zip(state.Scenes))
        {
            Assert.Equal(Png, await File.ReadAllBytesAsync((await assets.GetContentAsync(project.Id, asset.Id, Ct)).AbsolutePath, Ct));
            await assets.SelectAsync(project.Id, scene.Id, new(script.Id, null, asset.Id, true), $"use-{asset.Provider}", Ct);
        }
        Assert.Equal([("pexels", "Fotógrafo", "Pexels License"), ("pixabay", "Fotógrafo", "Pixabay Content License")],
            (await assets.GetCreditsAsync(project.Id, Ct)).Credits.Select(credit => (credit.Provider, credit.Creator, credit.License)));
    }

    [Fact]
    public async Task Only_the_local_library_has_routes()
    {
        var builder = WebApplication.CreateSlimBuilder();
        builder.Services.AddVisualAssets();
        await using var app = builder.Build();
        app.MapVisualAssetEndpoints();
        const string root = "/api/production-projects/{id:guid}/assets";
        Assert.Equal([root, $"{root}/credits", $"{root}/imports/local", $"{root}/scenes/{{sceneId:guid}}/selection", $"{root}/{{assetId:guid}}/content"],
            ((IEndpointRouteBuilder)app).DataSources.SelectMany(source => source.Endpoints).Cast<RouteEndpoint>()
                .Select(endpoint => endpoint.RoutePattern.RawText!.TrimEnd('/')).Order(StringComparer.Ordinal));
    }

    private static MemoryStream OpenPng() => new(Png, writable: false);

    private sealed class AssetSandbox : IDisposable
    {
        private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-assets-");
        private readonly AppPaths paths;
        private readonly TestDbFactory factory;

        public AssetSandbox(MigratedDatabase migrated)
        {
            paths = new AppPaths(Path.Combine(root.FullName, "data"));
            var connection = new SqliteConnectionStringBuilder
            {
                DataSource = Path.Combine(paths.Root, "database", "clipforge.db"), Pooling = false, ForeignKeys = true,
            };
            migrated.CopyTo(connection.DataSource);
            factory = new TestDbFactory(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(connection.ToString()).Options);
        }

        public TestClock Clock { get; } = new();

        public VisualAssetService OpenAssets() => new(factory, new VisualAssetStorage(paths, new PngProbe()), Clock);

        /// <summary>Leaves the rows as the removed download wrote them.</summary>
        public async Task MarkAsDownloadedAsync(Guid id, string provider, string license)
        {
            await using var db = factory.CreateDbContext();
            await db.Set<VisualAsset>().Where(row => row.Id == id).ExecuteUpdateAsync(set => set
                .SetProperty(row => row.Provider, provider).SetProperty(row => row.Creator, "Fotógrafo")
                .SetProperty(row => row.SourceUrl, $"https://{provider}.com/photo/1/").SetProperty(row => row.License, license), Ct);
            await db.Set<VisualAssetOperation>().Where(row => row.AssetId == id)
                .ExecuteUpdateAsync(set => set.SetProperty(row => row.Action, "download_asset"), Ct);
        }

        public async Task<ProductionDetail> SeedProjectAsync()
        {
            var production = OpenProduction();
            var project = (await production.CreateAsync(new(new("Estuary", "en", "Viewers", "16:9", 30), null), "project", Ct)).Detail;
            return (await production.ReviewAsync(project.Id, project.CurrentRevisionId, new("approved", true, null, null), "brief", Ct)).Detail;
        }

        public async Task<EnglishScriptRevisionDetail> ApproveScriptAsync(ProductionDetail project)
        {
            var plans = new VideoPlanService(factory, OpenProduction(), Clock);
            var sources = new ResearchDossierService(factory, plans, Clock);
            var source = new ResearchSource(Guid.NewGuid(), "Fixture", "https://example.test/estuary", new(2026, 11, 28));
            var research = await sources.ImportAsync(project.Id, new(new("clipforge.research-import", 1, project.Id,
                project.CurrentRevisionId, null, new([source], [], []))), "research", Ct);
            await sources.ReviewAsync(project.Id, research.CurrentRevisionId!.Value, new("approved", true), "review-research", Ct);
            var sections = new[] { "hook", "development", "payoff", "conclusion" }.Select(kind => new EnglishScriptSection(
                Guid.NewGuid(), kind, kind, [new(Guid.NewGuid(), "Picture the estuary at twilight.", "editorial", [], 100)])).ToArray();
            var script = new EnglishScriptService(factory, plans, Clock);
            var imported = await script.ImportAsync(project.Id, new("clipforge.script-import", 1, project.Id, project.CurrentRevisionId,
                research.CurrentRevisionId.Value, null, new("Estuary", "en", sections, [])), "script", Ct);
            return (await script.ReviewAsync(project.Id, imported.Revision.Id, new("approved", true), "review-script", Ct)).Revision;
        }

        private ProductionProjectService OpenProduction() => new(factory, new ProductionArtifactStore(paths), Clock);

        public void Dispose() => root.Delete(recursive: true);
    }

    private sealed class TestClock : TimeProvider
    {
        public DateTimeOffset Now { get; set; } = new(2026, 11, 28, 12, 0, 0, TimeSpan.Zero);
        public override DateTimeOffset GetUtcNow() => Now;
    }

    private sealed class TestDbFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }

    private sealed class PngProbe : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null)
        {
            Assert.Equal("ffprobe", executable);
            Assert.Contains("png_pipe", arguments);
            return Task.FromResult(new ProcessResult(0, """
                {"streams":[{"codec_name":"png","width":1,"height":1}],"format":{}}
                """, ""));
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments,
            Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => throw new NotSupportedException();
    }
}
