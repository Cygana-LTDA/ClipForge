using System.Net;
using System.Security.Cryptography;
using ClipForge.Api.Data;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.VisualAssets;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Tests;

public sealed class VisualAssetServiceTests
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
        using var lab = new AssetSandbox();
        var project = await lab.SeedProjectAsync();
        var assets = lab.OpenAssets();
        var before = await assets.GetAsync(project.Id, Ct);
        Assert.True(before.Capabilities.CanImport);
        Assert.False(before.Capabilities.CanCurate);
        Assert.All(before.Providers, provider => Assert.False(provider.Configured));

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
        using var lab = new AssetSandbox();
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
    public async Task Provider_cache_survives_restart_and_authorized_download_survives_provider_expiry()
    {
        using var lab = new AssetSandbox();
        var project = await lab.SeedProjectAsync();
        using var transport = new FixtureTransport(await FixtureAsync("pexels-photo.json"), await FixtureAsync("pixabay-video.json"));
        var options = new VisualAssetProviderOptions { PexelsApiKey = "fake-pexels", PixabayApiKey = "fake-pixabay" };
        var initial = lab.OpenAssets(transport, options);
        var search = new VisualAssetSearchQuery("pexels", "image", "Estuary", "landscape", 1600, null, null, null);
        var searched = await initial.SearchAsync(project.Id, search, Ct);
        var result = Assert.Single(searched.Items);
        Assert.Equal(TimeSpan.FromHours(24), searched.ExpiresAt - searched.CachedAt);
        var reopened = lab.OpenAssets(transport, options);
        var filtered = await reopened.SearchAsync(project.Id, search with { Q = "Estuary  ", MinWidth = 2000 }, Ct);
        Assert.Empty(filtered.Items);
        Assert.Equal(1, transport.PexelsSearches);
        var video = await reopened.SearchAsync(project.Id, new("pixabay", "video", "Estuary", "landscape", 1280, 720, 10, 15), Ct);
        Assert.Equal(12, Assert.Single(video.Items).DurationSeconds);
        Assert.Equal(1, transport.PixabaySearches);

        var download = new DownloadVisualAssetInput("pexels", result.Id, false, "Conferido para laboratório", Actor: Agent);
        var unauthorized = await Assert.ThrowsAsync<ProductionRequestException>(() => reopened.DownloadAsync(project.Id, download, "denied", Ct));
        Assert.Equal("authorization_required", unauthorized.Code);
        Assert.Equal(0, transport.Downloads);
        var saved = await reopened.DownloadAsync(project.Id, download with { Authorized = true }, "provider-asset", Ct);
        Assert.Equal("Pexels License", saved.Asset.License);
        Assert.Equal("Synthetic fixture creator", saved.Asset.Creator);
        Assert.Equal(1, transport.Downloads);
        lab.Clock.Now = lab.Clock.Now.AddHours(25);
        var offline = lab.OpenAssets();
        var replay = await offline.DownloadAsync(project.Id, download with { Authorized = true }, "provider-asset", Ct);
        Assert.True(replay.Replayed);
        Assert.Equal(saved.Asset.Id, replay.Asset.Id);
        var expired = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            offline.DownloadAsync(project.Id, download with { Authorized = true }, "expired", Ct));
        Assert.Equal("asset_result_expired", expired.Code);
        var content = await offline.GetContentAsync(project.Id, saved.Asset.Id, Ct);
        Assert.Equal(Png, await File.ReadAllBytesAsync(content.AbsolutePath, Ct));
        Assert.Single((await offline.GetAsync(project.Id, Ct)).Library);
    }

    [Theory]
    [InlineData("pexels", "Retry-After", "90", 90, "90 s")]
    [InlineData("pixabay", "X-RateLimit-Reset", "42", 42, "42 s")]
    [InlineData("pixabay", "Retry-After", "7200", 7200, "2 h")]
    // On Pexels this header is the turn of the monthly quota, not a wait.
    [InlineData("pexels", "X-Ratelimit-Reset", "1790000000", null, "Aguarde")]
    [InlineData("pixabay", "X-RateLimit-Reset", "logo", null, "Aguarde")]
    public async Task Quota_reports_the_wait_and_holds_new_searches_until_it_ends(string provider, string header, string value,
        int? seconds, string message)
    {
        using var lab = new AssetSandbox();
        var project = await lab.SeedProjectAsync();
        using var transport = new QuotaTransport(header, value);
        var assets = lab.OpenAssets(transport, new() { PexelsApiKey = "fake-pexels", PixabayApiKey = "fake-pixabay" });
        var query = new VisualAssetSearchQuery(provider, "image", "Estuary", null, null, null, null, null);

        var refused = await SearchAsync();
        Assert.Equal((429, "asset_provider_quota"), (refused.StatusCode, refused.Code));
        Assert.Equal(seconds, refused.RetryAfter?.TotalSeconds);
        Assert.Contains(message, refused.Message);
        Assert.DoesNotContain("fake-", refused.ToString());

        await SearchAsync();
        Assert.Equal(seconds is null ? 2 : 1, transport.Requests);
        lab.Clock.Now = lab.Clock.Now.AddSeconds(seconds ?? 0);
        await SearchAsync();
        Assert.Equal(seconds is null ? 3 : 2, transport.Requests);

        Task<ProductionRequestException> SearchAsync() =>
            Assert.ThrowsAsync<ProductionRequestException>(() => assets.SearchAsync(project.Id, query, Ct));
    }

    [Fact]
    public async Task The_wait_reaches_the_client_as_header_and_field()
    {
        var context = new Microsoft.AspNetCore.Http.DefaultHttpContext
        {
            RequestServices = new ServiceCollection().AddLogging().BuildServiceProvider(),
        };
        using var body = new MemoryStream();
        context.Response.Body = body;
        var result = await ProductionEditorialHttp.ReadAsync<string>(() =>
            throw new ProductionRequestException(429, "asset_provider_quota", "espera") { RetryAfter = TimeSpan.FromSeconds(41.2) });
        await result.ExecuteAsync(context);
        Assert.Equal((429, "42"), (context.Response.StatusCode, context.Response.Headers.RetryAfter.ToString()));
        Assert.Contains("\"retryAfterSeconds\":42", System.Text.Encoding.UTF8.GetString(body.ToArray()));
    }

    [Fact]
    public async Task Api_keys_never_reach_the_database_or_the_answer()
    {
        using var lab = new AssetSandbox();
        var project = await lab.SeedProjectAsync();
        using var transport = new FixtureTransport(await FixtureAsync("pexels-photo.json"), await FixtureAsync("pixabay-video.json"));
        var assets = lab.OpenAssets(transport, new() { PexelsApiKey = "fake-pexels", PixabayApiKey = "fake-pixabay" });
        foreach (var query in new VisualAssetSearchQuery[]
            { new("pexels", "image", "Estuary", null, null, null, null, null), new("pixabay", "video", "Estuary", null, null, null, null, null) })
            Assert.DoesNotContain("fake-", System.Text.Json.JsonSerializer.Serialize(await assets.SearchAsync(project.Id, query, Ct)));
        Assert.All(Directory.GetFiles(lab.DatabaseFolder), file =>
        {
            using var stream = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
            using var reader = new StreamReader(stream, System.Text.Encoding.Latin1);
            Assert.DoesNotContain("fake-", reader.ReadToEnd());
        });
    }

    private static MemoryStream OpenPng() => new(Png, writable: false);

    private static async Task<string> FixtureAsync(string name)
    {
        for (DirectoryInfo? directory = new(AppContext.BaseDirectory); directory is not null; directory = directory.Parent)
        {
            var path = Path.Combine(directory.FullName, "skills", "clipforge-visual-asset-curator", "fixtures", name);
            if (File.Exists(path))
                return await File.ReadAllTextAsync(path, Ct);
        }
        throw new FileNotFoundException(name);
    }

    private sealed class AssetSandbox : IDisposable
    {
        private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-assets-");
        private readonly AppPaths paths;
        private readonly TestDbFactory factory;

        public AssetSandbox()
        {
            paths = new AppPaths(Path.Combine(root.FullName, "data"));
            var connection = new SqliteConnectionStringBuilder
            {
                DataSource = Path.Combine(paths.Root, "database", "clipforge.db"), Pooling = false, ForeignKeys = true,
            };
            factory = new TestDbFactory(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(connection.ToString()).Options);
        }

        public TestClock Clock { get; } = new();
        public string DatabaseFolder => Path.Combine(paths.Root, "database");

        public VisualAssetService OpenAssets(HttpMessageHandler? handler = null, VisualAssetProviderOptions? options = null) =>
            new(factory, new VisualAssetStorage(paths, new PngProbe()),
                new VisualAssetProviderService(factory, new TestClientFactory(handler), Options.Create(options ?? new()), Clock), Clock);

        public async Task<ProductionDetail> SeedProjectAsync()
        {
            await using (var db = factory.CreateDbContext())
                await db.Database.MigrateAsync(Ct);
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

    private sealed class TestClientFactory(HttpMessageHandler? handler) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) =>
            new(handler ?? throw new InvalidOperationException("O modo local não deve chamar o provedor."), disposeHandler: false);
    }

    private sealed class FixtureTransport(string pexels, string pixabay) : HttpMessageHandler
    {
        public int PexelsSearches { get; private set; }
        public int PixabaySearches { get; private set; }
        public int Downloads { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            var uri = Assert.IsType<Uri>(request.RequestUri);
            HttpContent content;
            switch (uri.Host)
            {
                case "api.pexels.com":
                    PexelsSearches++;
                    Assert.Equal("fake-pexels", Assert.Single(request.Headers.GetValues("Authorization")));
                    content = new StringContent(pexels);
                    break;
                case "pixabay.com":
                    PixabaySearches++;
                    Assert.Contains("key=fake-pixabay", uri.Query);
                    content = new StringContent(pixabay);
                    break;
                case "images.pexels.com":
                    Downloads++;
                    Assert.False(request.Headers.Contains("Authorization"));
                    content = new ByteArrayContent(Png);
                    break;
                default:
                    throw new InvalidOperationException($"Transporte não simulado: {uri.Host}");
            }
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = content });
        }
    }

    private sealed class QuotaTransport(string header, string value) : HttpMessageHandler
    {
        public int Requests { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Requests++;
            var response = new HttpResponseMessage(HttpStatusCode.TooManyRequests) { Content = new StringContent("API rate limit exceeded") };
            Assert.True(response.Headers.TryAddWithoutValidation(header, value));
            return Task.FromResult(response);
        }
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
