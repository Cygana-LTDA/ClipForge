using System.Net;
using System.Security.Cryptography;
using System.Text;
using ClipForge.Api.Data;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Opportunities;
using ClipForge.Api.Services.Production;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Tests;

public sealed class OpportunityServiceTests
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private static readonly ProductionActor Agent = new("request-01", "run-01", "clipforge-opportunity-researcher", "1.0.0");

    [Fact]
    public async Task Manual_theme_is_resumable_without_external_sources_and_requires_a_human_decision()
    {
        using var store = new TestStore();
        await store.MigrateAsync();
        var service = store.OpenService();
        var created = await service.CreateManualAsync(new("Plâncton  costeiro", "br", "pt-BR", Agent), "manual-01", Ct);
        var id = created.Opportunity.Id;
        var observation = created.Opportunity.LatestObservation;
        Assert.Empty(observation.Rank.Signals);
        Assert.Null(observation.ObservedCredits);
        var audit = Assert.Single(created.Audit);
        Assert.Equal(Agent.RequestId, audit.RequestId);
        Assert.Equal(Agent.AgentRunId, audit.AgentRunId);

        service = store.OpenService();
        var replay = await service.CreateManualAsync(new("PLÂNCTON costeiro", "BR", "pt-br", Agent), "manual-01", Ct);
        Assert.Equal(id, replay.Opportunity.Id);
        Assert.Single(replay.Audit);
        var duplicate = await service.CreateManualAsync(new("plâncton costeiro", "BR", "pt-br", null), "manual-02", Ct);
        Assert.Equal(id, duplicate.Opportunity.Id);
        Assert.Single(duplicate.Observations);
        Assert.True(duplicate.Opportunity.CanReview);
        var keyConflict = await Assert.ThrowsAnyAsync<Exception>(() =>
            service.CreateManualAsync(new("Vento costeiro", "BR", null, null), "manual-01", Ct));
        Assert.Contains("outra operação", keyConflict.Message);
        var query = await service.ListAsync("plâncton", "pending_review", "manual", "BR", "pt-br", 10, 0, Ct);
        Assert.Equal(id, Assert.Single(query.Items).Id);

        var agent = await Assert.ThrowsAnyAsync<Exception>(() =>
            service.ReviewAsync(id, new(observation.Id, "approved", true, "Interesse editorial", Agent), "agent-review", Ct));
        Assert.Contains("pessoa", agent.Message);
        var unconfirmed = await Assert.ThrowsAnyAsync<Exception>(() =>
            service.ReviewAsync(id, new(observation.Id, "approved", false, "Interesse editorial", null), "no-confirmation", Ct));
        Assert.Contains("confirmed=true", unconfirmed.Message);
        await service.ReviewAsync(id, new(observation.Id, "approved", true, "Interesse editorial", null), "review", Ct);
        var resumed = await store.OpenService().GetAsync(id, Ct);
        Assert.Equal("approved", resumed.Opportunity.Status);
        Assert.False(resumed.Opportunity.CanReview);
        Assert.Equal(observation.Id, resumed.Decision?.ObservationId);
        Assert.Equal("Interesse editorial", resumed.Decision?.Reason);
        Assert.Single(resumed.Audit, item => item.Action == "review");
    }

    [Fact]
    public async Task VidIq_preview_and_invalid_packages_do_not_write_and_apply_preserves_observed_costs_and_bytes()
    {
        using var store = new TestStore();
        await store.MigrateAsync();
        var service = store.OpenService();
        var invalid = await FixtureAsync("vidiq.invalid.json");
        await Assert.ThrowsAnyAsync<Exception>(() => service.ImportAsync(invalid, "invalid-import", Ct));
        var fixture = await FixtureAsync("vidiq.valid.json");
        await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(() =>
            service.ImportAsync(Edit(fixture, "1,", "1, \"schemaVersion\": 1,"), "duplicate-property", Ct));
        var preview = await service.ImportAsync(fixture, null, Ct);
        Assert.True(preview.DryRun);
        Assert.Equal(1, preview.CreatedOpportunities);
        Assert.Equal(1, preview.CreatedObservations);
        Assert.Null(Assert.Single(preview.Items).OpportunityId);
        Assert.Equal(0, (await service.ListAsync(null, null, null, null, null, 10, 0, Ct)).Total);
        Assert.False(Directory.Exists(Path.Combine(store.Paths.Root, "production", "opportunity-payloads")));

        var accepted = await service.ImportAsync(fixture, "apply", Ct);
        var item = Assert.Single(accepted.Items);
        Assert.Equal("new_opportunity", item.Effect);
        Assert.Equal(0, item.ObservedCredits);
        Assert.Null(item.ObservedCost);
        Assert.Equal(80, item.Rank.Score);
        Assert.Equal(["vidiq_search_volume", "vidiq_inverse_competition"], item.Rank.Signals.Select(signal => signal.Name));
        var id = Assert.IsType<Guid>(item.OpportunityId);
        var confirmed = await store.OpenService().GetAsync(id, Ct);
        var observation = Assert.Single(confirmed.Observations);
        Assert.Equal(item.ObservationId, observation.Id);
        var payload = Assert.IsType<OpportunityPayload>(observation.Payload);
        Assert.Equal(Convert.ToHexStringLower(SHA256.HashData(fixture)), payload.Sha256);
        Assert.Equal(fixture, await File.ReadAllBytesAsync(Path.Combine(store.Paths.Root, payload.Path), Ct));
        var retry = await service.ImportAsync(fixture, "apply", Ct);
        Assert.Equal(item.ObservationId, Assert.Single(retry.Items).ObservationId);
        var duplicate = await service.ImportAsync(fixture, "apply-again", Ct);
        Assert.Equal(0, duplicate.CreatedObservations);
        Assert.Equal("duplicate", Assert.Single(duplicate.Items).Effect);

        var edited = Edit(fixture, "12:40:00Z", "14:40:00+01:00");
        var next = await service.ImportAsync(edited, "next-observation", Ct);
        Assert.Equal("new_observation", Assert.Single(next.Items).Effect);
        var stale = await Assert.ThrowsAnyAsync<Exception>(() =>
            service.ReviewAsync(id, new(observation.Id, "rejected", true, "Tema fora de escopo", null), "stale", Ct));
        Assert.Contains("mais recente", stale.Message);
        confirmed = await service.GetAsync(id, Ct);
        Assert.Equal(2, confirmed.Observations.Count);
        await service.ReviewAsync(id, new(confirmed.Opportunity.LatestObservation.Id, "rejected", true, "Tema fora de escopo", null),
            "current", Ct);
        Assert.Equal("rejected", (await store.OpenService().GetAsync(id, Ct)).Opportunity.Status);
    }

    [Fact]
    public async Task Trends_collection_serializes_retries_and_filters_only_source_reported_languages()
    {
        using var store = new TestStore();
        await store.MigrateAsync();
        var service = store.OpenService();
        var fixture = await FixtureAsync("google-trends.rss.xml");
        using var client = new HttpClient(new TrendsFixtureHandler(fixture));
        var discovery = new TrendsDiscoveryService(new TestClientFactory(client), Options.Create(new TrendsDiscoveryOptions()), service);
        Assert.False(discovery.Status.ScheduleEnabled);
        var results = await Task.WhenAll(discovery.CollectAsync("us", Ct), discovery.CollectAsync("US", Ct));
        Assert.Equal(2, results.Sum(result => result.CreatedOpportunities));
        Assert.Equal(2, results.Sum(result => result.SkippedObservations));
        var unfiltered = await store.OpenService().ListAsync(null, null, "google_trends", "US", null, 10, 0, Ct);
        Assert.Equal(2, unfiltered.Total);
        Assert.Equal("Ballenas en el Atlántico", unfiltered.Items.First().Term);
        Assert.Null(unfiltered.Items.Last().Language);
        Assert.Equal("es", unfiltered.Items.First().Language);
        Assert.Equal(2000, unfiltered.Items.First().LatestObservation.SearchVolume);
        Assert.Equal("google_traffic_bucket_floor", Assert.Single(unfiltered.Items.First().LatestObservation.Rank.Signals).Name);
        Assert.Equal(1, (await service.ListAsync(null, null, "google_trends", "US", "es", 10, 0, Ct)).Total);
        Assert.Equal(0, (await service.ListAsync(null, null, "google_trends", "US", "en-US", 10, 0, Ct)).Total);
        var updated = Edit(fixture, "Sandbox headline", "Updated news headline");
        using var refreshedClient = new HttpClient(new TrendsFixtureHandler(updated));
        var refreshed = new TrendsDiscoveryService(new TestClientFactory(refreshedClient), Options.Create(new TrendsDiscoveryOptions()), service);
        Assert.Equal(0, (await refreshed.CollectAsync("US", Ct)).CreatedObservations);
        Assert.Single(Directory.GetFiles(Path.Combine(store.Paths.Root, "production", "opportunity-payloads")));
    }

    private static byte[] Edit(byte[] bytes, string oldValue, string newValue) =>
        Encoding.UTF8.GetBytes(Encoding.UTF8.GetString(bytes).Replace(oldValue, newValue, StringComparison.Ordinal));

    private static async Task<byte[]> FixtureAsync(string name)
    {
        for (var path = new DirectoryInfo(AppContext.BaseDirectory); path is not null; path = path.Parent)
        {
            var file = Path.Combine(path.FullName, "skills", "clipforge-opportunity-researcher", "fixtures", name);
            if (File.Exists(file))
                return await File.ReadAllBytesAsync(file, Ct);
        }

        throw new FileNotFoundException($"Fixture de oportunidades não encontrado: {name}");
    }

    private sealed class TestStore : IDisposable
    {
        private readonly string root = Path.Combine(Path.GetTempPath(), $"clipforge-opportunities-{Guid.NewGuid():N}");

        public TestStore()
        {
            Paths = new AppPaths(Path.Combine(root, "data"));
            var connection = new SqliteConnectionStringBuilder
            {
                DataSource = Path.Combine(Paths.Root, "database", "opportunities.db"),
                Pooling = false,
            };
            Factory = new TestDbFactory(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(connection.ToString()).Options);
        }

        public AppPaths Paths { get; }
        private TestDbFactory Factory { get; }
        public OpportunityService OpenService() => new(Factory, Paths, TimeProvider.System);

        public async Task MigrateAsync()
        {
            await using var db = Factory.CreateDbContext();
            await db.Database.MigrateAsync(Ct);
        }

        public void Dispose() => Directory.Delete(root, recursive: true);
    }

    private sealed class TestDbFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }

    private sealed class TestClientFactory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }

    private sealed class TrendsFixtureHandler(byte[] feed) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Assert.Equal("https://trends.google.com/trending/rss?geo=US", request.RequestUri?.AbsoluteUri);
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new ByteArrayContent(feed) });
        }
    }
}
