using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using static ClipForge.Api.Services.VisualAssets.VisualAssetValidation;

namespace ClipForge.Api.Services.VisualAssets;

public sealed class VisualAssetProviderOptions
{
    public string? PexelsApiKey { get; init; }
    public string? PixabayApiKey { get; init; }
}

public sealed class VisualAssetProviderService(IDbContextFactory<AppDbContext> dbFactory, IHttpClientFactory clients,
    IOptions<VisualAssetProviderOptions> options, TimeProvider clock)
{
    internal const string ClientName = "clipforge-visual-providers";
    private static readonly TimeSpan CacheDuration = TimeSpan.FromHours(24);
    private readonly SemaphoreSlim networkLane = new(1);

    /// <summary>When a provider said it accepts requests again. Read and written only inside <see cref="networkLane"/>.</summary>
    private readonly Dictionary<string, DateTimeOffset> quotaResets = new(StringComparer.Ordinal);

    public IReadOnlyList<VisualAssetProvider> ListProviders() =>
        [new(Pexels, HasKey(Pexels), PexelsSite), new(Pixabay, HasKey(Pixabay), PixabaySite)];

    public async Task<VisualAssetSearchResult> SearchAsync(VisualAssetSearchQuery input, CancellationToken ct)
    {
        var provider = ValidateProvider(input.Provider);
        var query = NormalizeQuery(input);
        var kind = input.Kind!;
        RequireKeyForProvider(provider);
        var id = Fingerprint(new { version = 1, provider, kind, query });
        await networkLane.WaitAsync(ct);
        try
        {
            await using var db = await dbFactory.CreateDbContextAsync(ct);
            var now = clock.GetUtcNow();
            var cached = await db.Set<VisualAssetSearchCache>().AsNoTracking().SingleOrDefaultAsync(row => row.Id == id, ct);
            if (cached is not null && now - cached.CachedAt < CacheDuration)
                return Result(input, provider, query, cached);

            // Asking again before the limit resets can only be refused, and Pexels ends the access of who insists.
            if (quotaResets.TryGetValue(provider, out var reset) && reset > now)
                throw QuotaError(reset - now);
            var candidates = await RequestCandidatesAsync(provider, kind, query, id, ct);
            var replacement = new VisualAssetSearchCache
            {
                Id = id, CachedAt = clock.GetUtcNow(), ResultsJson = JsonSerializer.Serialize(candidates, ProductionJson.Options),
            };
            // Network I/O takes place outside the writer transaction. Recheck the cache to respect
            // the original 24-hour entry even when a separate API process filled it concurrently.
            await db.Database.OpenConnectionAsync(ct);
            await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: false);
            await db.Database.UseTransactionAsync(transaction, ct);
            cached = await db.Set<VisualAssetSearchCache>().SingleOrDefaultAsync(row => row.Id == id, ct);
            if (cached is not null && now - cached.CachedAt < CacheDuration)
                return Result(input, provider, query, cached);
            if (cached is null)
                db.Set<VisualAssetSearchCache>().Add(replacement);
            else
            {
                cached.CachedAt = replacement.CachedAt;
                cached.ResultsJson = replacement.ResultsJson;
            }
            await db.SaveChangesAsync(ct);
            await transaction.CommitAsync(ct);
            return Result(input, provider, query, replacement);
        }
        finally { networkLane.Release(); }
    }

    internal async Task<RemoteAssetCandidate> FindCandidateAsync(string provider, string id, CancellationToken ct)
    {
        var cacheId = id.Split('.', 2)[0];
        if (cacheId.Length != 64 || !cacheId.All(character => char.IsAsciiHexDigitLower(character)) || id.Length > 100)
            throw Error(400, "invalid_asset_result", "Informe um ID de resultado retornado pela pesquisa.");
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var cached = await db.Set<VisualAssetSearchCache>().AsNoTracking().SingleOrDefaultAsync(row => row.Id == cacheId, ct);
        if (cached is null || clock.GetUtcNow() - cached.CachedAt >= CacheDuration)
            throw Error(409, "asset_result_expired", "Pesquise novamente para recuperar um resultado de download atualizado.");
        return ParseCache(cached).SingleOrDefault(result => result.Item.Id == id && result.Item.Provider == provider)
            ?? throw Error(404, "asset_result_not_found", "Resultado de pesquisa não encontrado.");
    }

    internal async Task<T> DownloadAsync<T>(RemoteAssetCandidate candidate, Func<Stream, CancellationToken, Task<T>> store,
        CancellationToken ct)
    {
        await networkLane.WaitAsync(ct);
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromMinutes(5));
        try
        {
            using var client = clients.CreateClient(ClientName);
            var url = candidate.DownloadUrl;
            for (var redirect = 0; redirect < 3; redirect++)
            {
                if (!ProviderMediaUri(candidate.Item.Provider, url, out var uri))
                    throw ProviderError();
                using var response = await client.GetAsync(uri, HttpCompletionOption.ResponseHeadersRead, deadline.Token);
                if (IsRedirect(response.StatusCode) && response.Headers.Location is { } location)
                {
                    url = new Uri(uri!, location).AbsoluteUri;
                    continue;
                }
                if (!response.IsSuccessStatusCode)
                    throw ProviderError();
                if (response.Content.Headers.ContentLength > VisualAssetStorage.MaximumBytes)
                    throw Error(413, "asset_too_large", "O asset excede 256 MiB.");
                await using var stream = await response.Content.ReadAsStreamAsync(deadline.Token);
                return await store(stream, deadline.Token);
            }
            throw ProviderError();
        }
        catch (HttpRequestException) { throw ProviderError(); }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested) { throw ProviderError(); }
        finally { networkLane.Release(); }
    }

    private async Task<RemoteAssetCandidate[]> RequestCandidatesAsync(string provider, string kind, string query, string cacheId,
        CancellationToken ct)
    {
        using var client = clients.CreateClient(ClientName);
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromSeconds(20));
        var key = RequireKeyForProvider(provider);
        try
        {
            using var request = provider == Pexels ? PexelsRequest(kind, query, key) : PixabayRequest(kind, query, key);
            using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token);
            if (response.StatusCode == HttpStatusCode.TooManyRequests)
            {
                var wait = QuotaWait(provider, response.Headers);
                if (wait is not null) quotaResets[provider] = clock.GetUtcNow() + wait.Value;
                throw QuotaError(wait);
            }
            if (!response.IsSuccessStatusCode)
                throw ProviderError();
            await using var stream = await response.Content.ReadAsStreamAsync(deadline.Token);
            const int limit = 2 * 1024 * 1024;
            var bytes = await Opportunities.OpportunityBody.ReadBoundedAsync(stream, limit, ProviderError, deadline.Token);
            using var json = JsonDocument.Parse(bytes);
            var property = provider == Pixabay ? "hits" : kind == "image" ? "photos" : "videos";
            if (!json.RootElement.TryGetProperty(property, out var content) || content.ValueKind != JsonValueKind.Array)
                throw ProviderError();
            return content.EnumerateArray().Take(30)
                .Select(item => ParseItem(item, provider, kind, cacheId, query)).OfType<RemoteAssetCandidate>()
                .DistinctBy(item => item.Item.Id).ToArray();
        }
        catch (Exception error) when (error is JsonException or HttpRequestException or IOException or InvalidOperationException
            || error is OperationCanceledException && !ct.IsCancellationRequested)
        {
            // Pixabay includes its key in the request URI. Keep provider exception strings out of
            // responses and logging so credentials do not leave the connector.
            throw ProviderError();
        }
    }

    /// <summary>
    /// Wait announced with a 429: the standard Retry-After or, on Pixabay, X-RateLimit-Reset, in seconds. Pexels documents its
    /// own reset header only for successful answers and as the turn of the monthly quota, so it is not read as a wait.
    /// </summary>
    private TimeSpan? QuotaWait(string provider, HttpResponseHeaders headers)
    {
        var wait = headers.RetryAfter?.Delta ?? (headers.RetryAfter?.Date is { } date ? date - clock.GetUtcNow() : null);
        if (wait is null && provider == Pixabay && headers.TryGetValues("X-RateLimit-Reset", out var values)
            && int.TryParse(values.First(), NumberStyles.None, CultureInfo.InvariantCulture, out var seconds))
            wait = TimeSpan.FromSeconds(seconds);
        return wait > TimeSpan.Zero && wait <= TimeSpan.FromDays(31) ? wait : null;
    }

    private static ProductionRequestException QuotaError(TimeSpan? wait)
    {
        var when = wait is not { } value ? "Aguarde antes de repetir."
            : value < TimeSpan.FromMinutes(2) ? $"Tente de novo em {Math.Ceiling(value.TotalSeconds)} s."
            : value < TimeSpan.FromHours(2) ? $"Tente de novo em {Math.Ceiling(value.TotalMinutes)} min."
            : $"Tente de novo em {Math.Ceiling(value.TotalHours)} h.";
        return new(429, "asset_provider_quota", "O provedor indicou limite de requisições. " + when) { RetryAfter = wait };
    }

    private static HttpRequestMessage PexelsRequest(string kind, string query, string key)
    {
        var route = kind == "image" ? "search" : "videos/search";
        var request = new HttpRequestMessage(HttpMethod.Get,
            $"https://api.pexels.com/v1/{route}?query={Uri.EscapeDataString(query)}&per_page=30");
        if (!request.Headers.TryAddWithoutValidation("Authorization", key))
        {
            request.Dispose();
            throw ProviderError();
        }
        return request;
    }

    private static HttpRequestMessage PixabayRequest(string kind, string query, string key)
    {
        var route = kind == "image" ? "api/?image_type=photo&" : "api/videos/?video_type=film&";
        return new HttpRequestMessage(HttpMethod.Get,
            $"https://pixabay.com/{route}key={Uri.EscapeDataString(key)}&q={Uri.EscapeDataString(query)}&safesearch=true&per_page=30");
    }

    private static RemoteAssetCandidate? ParseItem(JsonElement row, string provider, string kind, string cacheId, string query)
    {
        var isPhoto = kind == "image";
        var id = Number(row, "id");
        var width = Number(row, "width");
        var height = Number(row, "height");
        var duration = isPhoto ? (double?)null : Number(row, "duration");
        string? creator, preview, media, title, source;
        if (provider == Pexels)
        {
            title = Text(row, "alt");
            source = Text(row, "url");
            creator = isPhoto ? Text(row, "photographer") : Text(Child(row, "user"), "name");
            preview = isPhoto ? Text(Child(row, "src"), "medium") : Text(row, "image");
            media = isPhoto ? Text(Child(row, "src"), "original") : null;
            var files = Child(row, "video_files");
            if (!isPhoto && files.ValueKind == JsonValueKind.Array)
            {
                var variants = files.EnumerateArray().Where(file => Text(file, "file_type") == "video/mp4")
                    .Where(file => Number(file, "width") > 0 && Number(file, "height") > 0)
                    .OrderByDescending(file => (long)Number(file, "width") * Number(file, "height"));
                foreach (var variant in variants)
                {
                    media = Text(variant, "link");
                    if (!ProviderMediaUri(provider, media, out _))
                        continue;
                    width = Number(variant, "width");
                    height = Number(variant, "height");
                    break;
                }
            }
        }
        else
        {
            title = Text(row, "tags");
            source = Text(row, "pageURL");
            creator = Text(row, "user");
            if (isPhoto)
            {
                width = Number(row, "imageWidth");
                height = Number(row, "imageHeight");
                preview = Text(row, "webformatURL");
                media = Text(row, "imageURL") ?? Text(row, "fullHDURL") ?? Text(row, "largeImageURL");
                if (Text(row, "imageURL") is null && Math.Max(width, height) > 0)
                {
                    var limit = Text(row, "fullHDURL") is null ? 1280d : 1920d;
                    var scale = Math.Min(1d, limit / Math.Max(width, height));
                    width = (int)Math.Round(width * scale);
                    height = (int)Math.Round(height * scale);
                }
            }
            else
            {
                var videos = Child(row, "videos");
                var variant = new[] { "large", "medium", "small", "tiny" }.Select(size => Child(videos, size))
                    .FirstOrDefault(file => !string.IsNullOrWhiteSpace(Text(file, "url")) && Number(file, "width") > 0);
                media = Text(variant, "url");
                preview = Text(variant, "thumbnail");
                width = Number(variant, "width");
                height = Number(variant, "height");
            }
        }
        if (id <= 0 || width <= 0 || height <= 0 || duration is <= 0 || !ProviderPageUri(provider, source)
            || !ProviderMediaUri(provider, preview, out _) || !ProviderMediaUri(provider, media, out _)
            || string.IsNullOrWhiteSpace(creator) || creator.Length > 200)
            return null;
        var itemTitle = string.IsNullOrWhiteSpace(title) ? $"{query} #{id}" : title[..Math.Min(title.Length, 200)];
        var license = provider == Pexels ? "Pexels License" : "Pixabay Content License";
        var terms = provider == Pexels ? "https://www.pexels.com/license/" : "https://pixabay.com/service/license-summary/";
        return new RemoteAssetCandidate(new VisualAssetCandidate($"{cacheId}.{id}", kind, itemTitle, provider, creator,
            source!, preview!, license, terms, width, height, duration, Orientation(width, height)), media!);
    }

    private static bool ProviderPageUri(string provider, string? text) =>
        HttpUri(text, out var uri) && uri!.Scheme == "https" && uri.IsDefaultPort
        && (provider == Pexels ? uri.IdnHost is "pexels.com" or "www.pexels.com" : uri.IdnHost is "pixabay.com" or "www.pixabay.com");

    private static bool ProviderMediaUri(string provider, string? value, out Uri? uri)
    {
        if (!HttpUri(value, out uri) || uri!.Scheme != "https" || !uri.IsDefaultPort)
            return false;
        return provider == Pexels
            ? uri.IdnHost is "images.pexels.com" or "videos.pexels.com" or "static-videos.pexels.com" or "player.vimeo.com"
            : uri.IdnHost is "cdn.pixabay.com" or "images.pixabay.com" or "videos.pixabay.com" ||
                uri.IdnHost is "pixabay.com" && uri.AbsolutePath.StartsWith("/get/", StringComparison.Ordinal);
    }

    private static bool IsRedirect(HttpStatusCode status) =>
        (int)status is 301 or 302 or 303 or 307 or 308;

    private static VisualAssetSearchResult Result(VisualAssetSearchQuery input, string provider, string query, VisualAssetSearchCache cached) =>
        new(provider, query, cached.CachedAt, cached.CachedAt + CacheDuration, ParseCache(cached).Select(row => row.Item)
            .Where(item => (input.Orientation is null || input.Orientation == item.Orientation)
                && (input.MinWidth is null || item.Width >= input.MinWidth)
                && (input.MinHeight is null || item.Height >= input.MinHeight)
                && (input.MinDurationSeconds is null || item.DurationSeconds >= input.MinDurationSeconds)
                && (input.MaxDurationSeconds is null || item.DurationSeconds <= input.MaxDurationSeconds)).ToArray());

    private static RemoteAssetCandidate[] ParseCache(VisualAssetSearchCache cached) =>
        JsonSerializer.Deserialize<RemoteAssetCandidate[]>(cached.ResultsJson, ProductionJson.Options) ?? [];

    private static string NormalizeQuery(VisualAssetSearchQuery input)
    {
        if (input.Q is not { Length: >= 2 and <= 100 } query || query.Any(char.IsControl)
            || input.Kind is not ("image" or "video") || input.Orientation is not (null or "landscape" or "portrait" or "square")
            || input.MinWidth is < 1 or > 16384 || input.MinHeight is < 1 or > 16384
            || input.MinDurationSeconds.HasValue && (!double.IsFinite(input.MinDurationSeconds.Value) || input.MinDurationSeconds is < 0 or > 3600)
            || input.MaxDurationSeconds.HasValue && (!double.IsFinite(input.MaxDurationSeconds.Value) || input.MaxDurationSeconds is <= 0 or > 3600)
            || input.MinDurationSeconds > input.MaxDurationSeconds
            || input.Kind == "image" && (input.MinDurationSeconds.HasValue || input.MaxDurationSeconds.HasValue))
            throw Error(400, "invalid_asset_search", "Confira termo, tipo, orientação, dimensões e duração aplicáveis à pesquisa.");
        var normalized = string.Join(' ', query.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries)).ToLowerInvariant();
        return normalized.Length is >= 2 and <= 100 ? normalized
            : throw Error(400, "invalid_asset_search", "O termo de pesquisa precisa de 2 a 100 caracteres.");
    }

    internal static string ValidateProvider(string? value) => value is Pexels or Pixabay ? value
        : throw Error(400, "invalid_asset_provider", "Escolha pexels ou pixabay.");

    private bool HasKey(string provider) => !string.IsNullOrWhiteSpace(Key(provider));
    private string? Key(string provider) => provider == Pexels ? options.Value.PexelsApiKey : options.Value.PixabayApiKey;
    private string RequireKeyForProvider(string provider) => HasKey(provider) ? Key(provider)!
        : throw Error(409, "asset_provider_unconfigured", "O provedor está sem credencial. A importação local permanece disponível.");

    private static JsonElement Child(JsonElement element, string key) =>
        element.ValueKind == JsonValueKind.Object && element.TryGetProperty(key, out var value) ? value : default;
    private static string? Text(JsonElement element, string key) =>
        Child(element, key) is { ValueKind: JsonValueKind.String } value ? value.GetString() : null;
    private static int Number(JsonElement element, string key) =>
        Child(element, key) is { ValueKind: JsonValueKind.Number } value && value.TryGetInt32(out var number) ? number : 0;
    private static ProductionRequestException ProviderError() => Error(502, "asset_provider_unavailable", "O provedor não retornou um resultado utilizável.");
}
