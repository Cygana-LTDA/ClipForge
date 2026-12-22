using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Services.VisualAssets;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using Xunit.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// One real search per provider whose key is in the environment. It runs only with
/// <c>CLIPFORGE_VISUAL_PROVIDERS_LIVE=1</c>, spends two requests of each quota (photo and video) and downloads no media.
/// The first item of each answer is written to <c>CLIPFORGE_VISUAL_PROVIDERS_OUT</c>, to be reviewed by hand before it
/// becomes a fixture (docs/index.html#producao-narrativa).
/// </summary>
public sealed class VisualAssetLiveProviderTests(ITestOutputHelper output)
{
    [LiveProviderTheory]
    [InlineData("pexels", "VisualAssetProviders__PexelsApiKey")]
    [InlineData("pixabay", "VisualAssetProviders__PixabayApiKey")]
    public async Task Real_answers_still_match_the_parser(string provider, string variable)
    {
        var key = Environment.GetEnvironmentVariable(variable);
        if (string.IsNullOrWhiteSpace(key))
        {
            output.WriteLine($"Sem {variable}: este provedor não foi consultado.");
            return;
        }
        var root = Directory.CreateTempSubdirectory("clipforge-assets-live-");
        try
        {
            var factory = new Factory(Path.Combine(root.FullName, "clipforge.db"));
            await using (var db = factory.CreateDbContext()) await db.Database.MigrateAsync();
            using var transport = new RecordingTransport();
            var service = new VisualAssetProviderService(factory, new ClientFactory(transport), Options.Create(new VisualAssetProviderOptions
            {
                PexelsApiKey = provider == "pexels" ? key : null, PixabayApiKey = provider == "pixabay" ? key : null,
            }), TimeProvider.System);
            foreach (var kind in new[] { "image", "video" })
            {
                var result = await service.SearchAsync(new(provider, kind, "estuary", null, null, null, null, null), default);
                output.WriteLine($"{provider} {kind}: {result.Items.Count} resultados; {transport.Limits}");
                Assert.NotEmpty(result.Items);
                Assert.All(result.Items, item => Assert.False(string.IsNullOrWhiteSpace(item.Creator)));
                // The answer must come from the 24-hour cache the second time.
                var before = transport.Requests;
                await service.SearchAsync(new(provider, kind, "estuary", null, null, null, null, null), default);
                Assert.Equal(before, transport.Requests);
                await SaveAsync(provider, kind, transport.Body, key);
            }
        }
        finally { root.Delete(recursive: true); }
    }

    private static async Task SaveAsync(string provider, string kind, string body, string key)
    {
        if (Environment.GetEnvironmentVariable("CLIPFORGE_VISUAL_PROVIDERS_OUT") is not { Length: > 0 } folder) return;
        var property = provider == "pixabay" ? "hits" : kind == "image" ? "photos" : "videos";
        var first = JsonNode.Parse(body)![property]![0]!.DeepClone();
        var text = new JsonObject { [property] = new JsonArray(first) }.ToJsonString(new JsonSerializerOptions { WriteIndented = true });
        Assert.DoesNotContain(key, text);
        Directory.CreateDirectory(folder);
        await File.WriteAllTextAsync(Path.Combine(folder, $"{provider}-{kind}.json"), text);
    }

    private sealed class RecordingTransport() : DelegatingHandler(new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false })
    {
        public int Requests { get; private set; }
        public string Body { get; private set; } = "";
        public string Limits { get; private set; } = "";

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Requests++;
            var response = await base.SendAsync(request, ct);
            await response.Content.LoadIntoBufferAsync(ct);
            Body = await response.Content.ReadAsStringAsync(ct);
            Limits = string.Join(", ", response.Headers.Where(header => header.Key.StartsWith("X-RateLimit", StringComparison.OrdinalIgnoreCase)
                || header.Key.Equals("Retry-After", StringComparison.OrdinalIgnoreCase)).Select(header => $"{header.Key}={string.Join('/', header.Value)}"));
            return response;
        }
    }

    private sealed class ClientFactory(HttpMessageHandler handler) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => new(handler, disposeHandler: false);
    }

    private sealed class Factory(string path) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString()).Options);
    }
}

[AttributeUsage(AttributeTargets.Method)]
internal sealed class LiveProviderTheoryAttribute : TheoryAttribute
{
    public LiveProviderTheoryAttribute()
    {
        if (Environment.GetEnvironmentVariable("CLIPFORGE_VISUAL_PROVIDERS_LIVE") != "1")
            Skip = "Opt-in: defina CLIPFORGE_VISUAL_PROVIDERS_LIVE=1 e a chave do provedor (consulta a internet).";
    }
}
