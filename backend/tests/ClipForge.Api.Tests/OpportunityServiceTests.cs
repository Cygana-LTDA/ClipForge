using System.Net;
using System.Text;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Opportunities;
using ClipForge.Api.Services.Production;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Routing;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Tests;

public sealed class OpportunityServiceTests(MigratedDatabase migrated) : IClassFixture<MigratedDatabase>
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private static readonly ProductionActor Agent = new("request-01", "run-01", "clipforge-opportunity-researcher", "1.0.0");

    [Fact]
    public async Task Manual_theme_is_resumable_without_external_sources_and_requires_a_human_decision()
    {
        using var store = new TestStore(migrated);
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
    public async Task Manual_theme_keeps_the_source_link_and_date_of_each_visit()
    {
        using var store = new TestStore(migrated);
        var service = store.OpenService();
        const string page = "https://trends.google.com/trends/explore?q=plankton";
        var input = new ManualOpportunityInput("Plankton", "US", "en", Agent, page, "2026-11-20T12:00:00-03:00");
        var created = await service.CreateManualAsync(input, "first", Ct);
        Assert.Equal(page, created.Opportunity.LatestObservation.SourceReference);
        Assert.Equal(new DateTimeOffset(2026, 11, 20, 15, 0, 0, TimeSpan.Zero), created.Opportunity.LatestObservation.ObservedAt);
        Assert.Empty(created.Opportunity.LatestObservation.Rank.Signals);

        Assert.Single((await service.CreateManualAsync(input, "same-visit", Ct)).Observations);
        var visited = await service.CreateManualAsync(input with { SourceUrl = "https://www.youtube.com/results?search_query=plankton", ObservedAt = null },
            "second", Ct);
        Assert.Equal(created.Opportunity.Id, visited.Opportunity.Id);
        Assert.Equal(2, visited.Observations.Count);
        Assert.StartsWith("https://www.youtube.com/", visited.Opportunity.LatestObservation.SourceReference);

        foreach (var (wrong, code) in new[]
        {
            (input with { SourceUrl = null }, "missing_source_url"), (input with { SourceUrl = "javascript:alert(1)" }, "invalid_source_url"),
            (input with { ObservedAt = "2026-11-20" }, "invalid_observation"), (input with { ObservedAt = "2999-01-01T00:00:00Z" }, "invalid_observation"),
        })
            Assert.Equal(code, (await Assert.ThrowsAsync<OpportunityRequestException>(() => service.CreateManualAsync(wrong, "wrong", Ct))).Code);
    }

    [Fact]
    public async Task VidIq_observations_already_saved_still_list_open_and_take_a_decision()
    {
        using var store = new TestStore(migrated);
        var hash = new string('a', 64);
        var saved = await store.SaveVidIqAsync(hash);
        var service = store.OpenService();
        Assert.Equal(saved, Assert.Single((await service.ListAsync(null, null, "vidiq", "US", "en", 10, 0, Ct)).Items).Id);
        var detail = await service.GetAsync(saved, Ct);
        var observation = Assert.Single(detail.Observations);
        Assert.Equal((99999L, 25m, 62m), (observation.SearchVolume, observation.CompetitionScore, observation.ProviderOverallScore));
        Assert.Equal((3, 1.5m, "USD"), (observation.ObservedCredits, observation.ObservedCost, observation.Currency));
        Assert.Equal(new OpportunityPayload(hash, $"production/opportunity-payloads/{hash}.json"), observation.Payload);
        Assert.Equal(80, observation.Rank.Score);
        Assert.Equal(["vidiq_search_volume", "vidiq_inverse_competition"], observation.Rank.Signals.Select(signal => signal.Name));
        var decided = await service.ReviewAsync(saved, new(observation.Id, "approved", true, "Interesse editorial", null), "review", Ct);
        Assert.Equal("approved", decided.Opportunity.Status);
    }

    [Theory]
    [InlineData("preview")]
    [InlineData("apply")]
    public async Task Package_import_is_refused_with_what_replaced_it(string step)
    {
        var builder = WebApplication.CreateSlimBuilder();
        builder.Services.AddOpportunities(builder.Configuration);
        await using var app = builder.Build();
        app.MapOpportunityEndpoints();
        var endpoint = ((IEndpointRouteBuilder)app).DataSources.SelectMany(source => source.Endpoints).Cast<RouteEndpoint>()
            .Single(route => route.RoutePattern.RawText == $"/api/opportunities/imports/{step}");
        using var body = new MemoryStream();
        var context = new DefaultHttpContext { RequestServices = app.Services };
        context.Request.Method = "POST";
        context.Response.Body = body;
        await endpoint.RequestDelegate!(context);
        Assert.Equal(410, context.Response.StatusCode);
        Assert.Equal("opportunity_import_removed", System.Text.Json.JsonDocument.Parse(body.ToArray()).RootElement.GetProperty("code").GetString());
    }

    [Fact]
    public async Task Trends_collection_serializes_retries_and_filters_only_source_reported_languages()
    {
        using var store = new TestStore(migrated);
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

    private static Task<byte[]> FixtureAsync(string name) =>
        File.ReadAllBytesAsync(RepositoryRoot.PathOf("skills", "clipforge-opportunity-researcher", "fixtures", name), Ct);

    private sealed class TestStore : IDisposable
    {
        private readonly string root = Path.Combine(Path.GetTempPath(), $"clipforge-opportunities-{Guid.NewGuid():N}");

        public TestStore(MigratedDatabase migrated)
        {
            Paths = new AppPaths(Path.Combine(root, "data"));
            var connection = new SqliteConnectionStringBuilder
            {
                DataSource = Path.Combine(Paths.Root, "database", "opportunities.db"),
                Pooling = false,
            };
            migrated.CopyTo(connection.DataSource);
            Factory = new TestDbFactory(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(connection.ToString()).Options);
        }

        public AppPaths Paths { get; }
        private TestDbFactory Factory { get; }
        public OpportunityService OpenService() => new(Factory, Paths, TimeProvider.System);

        /// <summary>The rows that the removed vidIQ import left in a database.</summary>
        public async Task<Guid> SaveVidIqAsync(string payloadHash)
        {
            await using var db = Factory.CreateDbContext();
            var row = new Opportunity
            {
                Id = Guid.NewGuid(), Fingerprint = "vidiq-theme", Source = "vidiq", Term = "Microbial fuel cells",
                NormalizedTerm = "MICROBIAL FUEL CELLS", Region = "US", Language = "en", Status = "pending_review", CreatedAtMs = 1,
            };
            row.Observations.Add(new OpportunityObservation
            {
                Id = Guid.NewGuid(), OpportunityId = row.Id, Fingerprint = "vidiq-observation", ObservedAtMs = 1, RecordedAtMs = 1,
                SearchVolume = 99999, CompetitionScore = 25, ProviderOverallScore = 62, ObservedCredits = 3, ObservedCost = 1.5m,
                Currency = "USD", SourceReference = "vidIQ keyword result", PayloadSha256 = payloadHash, RankScore = 80,
            });
            db.Add(row);
            await db.SaveChangesAsync(Ct);
            return row.Id;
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
