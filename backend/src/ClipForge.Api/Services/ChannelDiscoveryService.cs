using System.Collections.Concurrent;
using System.Globalization;
using System.Text.Json;
using System.Xml.Linq;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Services;

public sealed record DiscoveryOptions
{
    public int DefaultPollIntervalMinutes { get; init; } = 45;
    public int MinimumPollIntervalMinutes { get; init; } = 30;
    public int MaximumPollIntervalMinutes { get; init; } = 60;
    public int ReconciliationHours { get; init; } = 6;
    public int InitialItemLimit { get; init; } = 30;
    public int TimeoutSeconds { get; init; } = 120;
}

public interface IChannelDiscoverySource
{
    Task<ChannelPreviewDto> PreviewAsync(string url, bool includeShorts, int limit, CancellationToken ct);
    Task<IReadOnlyList<DiscoveredMediaPreviewDto>> ReadFeedAsync(string externalChannelId, CancellationToken ct);
    Task<DiscoveredMediaPreviewDto> EnrichAsync(DiscoveredMediaPreviewDto item, CancellationToken ct) => Task.FromResult(item);
}

public sealed class YoutubeChannelDiscoveryService(
    IExternalProcessRunner runner,
    AppPaths paths,
    IConfiguration configuration,
    IHttpClientFactory httpClientFactory,
    YoutubeDownloadService youtube,
    IOptions<DiscoveryOptions> options,
    ILogger<YoutubeChannelDiscoveryService>? logger = null) : IChannelDiscoverySource
{
    private static readonly HashSet<string> YoutubeHosts = new(StringComparer.OrdinalIgnoreCase)
    {
        "youtube.com", "www.youtube.com", "m.youtube.com"
    };

    public static bool IsSupportedChannelUrl(string? value)
    {
        if (!string.IsNullOrWhiteSpace(value) && value.StartsWith('@') && value.Length > 1 && !value.Any(char.IsWhiteSpace)) return true;
        if (!Uri.TryCreate(value, UriKind.Absolute, out var uri) || uri.Scheme is not ("http" or "https") || !YoutubeHosts.Contains(uri.Host)) return false;
        var parts = uri.AbsolutePath.Split('/', StringSplitOptions.RemoveEmptyEntries);
        return parts.Length >= 1 && (parts[0].StartsWith('@') || parts is ["channel" or "c" or "user", _, ..]);
    }

    public async Task<ChannelPreviewDto> PreviewAsync(string url, bool includeShorts, int limit, CancellationToken ct)
    {
        if (!IsSupportedChannelUrl(url)) throw new ArgumentException("Informe uma URL ou handle de canal válido do YouTube.", nameof(url));
        limit = Math.Clamp(limit, 1, Math.Max(1, options.Value.InitialItemLimit));
        var baseUrl = NormalizeChannelUrl(url);
        var tabs = includeShorts ? new[] { "videos", "streams", "shorts" } : new[] { "videos", "streams" };
        var warnings = new List<string>();
        var items = new Dictionary<string, DiscoveredMediaPreviewDto>(StringComparer.Ordinal);
        string? channelId = null;
        string? channelName = null;
        string? canonicalUrl = null;

        foreach (var tab in tabs)
        {
            try
            {
                var result = await RunFlatPlaylistAsync($"{baseUrl}/{tab}", limit, ct);
                foreach (var line in result.StandardOutput.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
                {
                    if (!TryParseFlatItem(line, tab, out var item, out var parsedChannelId, out var parsedChannelName, out var parsedCanonical)) continue;
                    channelId ??= parsedChannelId;
                    channelName ??= parsedChannelName;
                    canonicalUrl ??= parsedCanonical;
                    items[item.ExternalMediaId] = item;
                }
            }
            catch (OperationCanceledException) { throw; }
            catch (Exception ex) { warnings.Add($"A aba {tab} não pôde ser consultada: {ex.Message}"); }
        }

        if (string.IsNullOrWhiteSpace(channelId))
        {
            var resolved = await ResolveChannelAsync(baseUrl, ct);
            channelId = resolved.Id;
            channelName ??= resolved.Name;
            canonicalUrl ??= resolved.CanonicalUrl;
        }

        return new(MediaProviders.Youtube, channelId, canonicalUrl ?? $"https://www.youtube.com/channel/{channelId}", channelName ?? channelId,
            items.Values.OrderByDescending(i => i.PublishedAt).Take(limit * tabs.Length).ToArray(), warnings);
    }

    public async Task<IReadOnlyList<DiscoveredMediaPreviewDto>> ReadFeedAsync(string externalChannelId, CancellationToken ct)
    {
        var client = httpClientFactory.CreateClient("youtube-feed");
        using var response = await client.GetAsync($"https://www.youtube.com/feeds/videos.xml?channel_id={Uri.EscapeDataString(externalChannelId)}", ct);
        response.EnsureSuccessStatusCode();
        await using var stream = await response.Content.ReadAsStreamAsync(ct);
        var document = await XDocument.LoadAsync(stream, LoadOptions.None, ct);
        XNamespace atom = "http://www.w3.org/2005/Atom";
        XNamespace yt = "http://www.youtube.com/xml/schemas/2015";
        XNamespace media = "http://search.yahoo.com/mrss/";
        return document.Root?.Elements(atom + "entry").Select(entry =>
        {
            var id = entry.Element(yt + "videoId")?.Value ?? "";
            var group = entry.Element(media + "group");
            var thumbnail = group?.Element(media + "thumbnail")?.Attribute("url")?.Value;
            var published = DateTimeOffset.TryParse(entry.Element(atom + "published")?.Value, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out var date) ? date : null as DateTimeOffset?;
            return new DiscoveredMediaPreviewDto(id, $"https://www.youtube.com/watch?v={id}", entry.Element(atom + "title")?.Value ?? "Vídeo do YouTube",
                thumbnail, null, published, DiscoveredMediaTypes.Unknown, "unknown");
        }).Where(item => !string.IsNullOrWhiteSpace(item.ExternalMediaId)).ToArray() ?? [];
    }

    public async Task<DiscoveredMediaPreviewDto> EnrichAsync(DiscoveredMediaPreviewDto item, CancellationToken ct)
    {
        var metadata = await youtube.GetMetadataAsync(item.Url, ct);
        var liveStatus = metadata.LiveStatus ?? item.LiveStatus;
        var type = liveStatus switch
        {
            "is_live" or "is_upcoming" => DiscoveredMediaTypes.Live,
            "was_live" or "post_live" => DiscoveredMediaTypes.Replay,
            _ => item.MediaType
        };
        return item with { Title = metadata.Title, ThumbnailUrl = metadata.ThumbnailUrl ?? item.ThumbnailUrl, DurationSeconds = metadata.DurationSeconds > 0 ? metadata.DurationSeconds : item.DurationSeconds, MediaType = type, LiveStatus = liveStatus };
    }

    public static bool TryParseFlatItem(string json, string tab, out DiscoveredMediaPreviewDto item, out string? channelId, out string? channelName, out string? canonicalUrl)
    {
        item = default!; channelId = null; channelName = null; canonicalUrl = null;
        try
        {
            using var document = JsonDocument.Parse(json);
            var root = document.RootElement;
            var id = String(root, "id");
            if (string.IsNullOrWhiteSpace(id)) return false;
            channelId = String(root, "channel_id") ?? String(root, "uploader_id");
            channelName = String(root, "channel") ?? String(root, "uploader");
            canonicalUrl = channelId is null ? null : $"https://www.youtube.com/channel/{channelId}";
            var url = String(root, "url") ?? String(root, "webpage_url") ?? $"https://www.youtube.com/watch?v={id}";
            if (!Uri.TryCreate(url, UriKind.Absolute, out _)) url = $"https://www.youtube.com/watch?v={id}";
            var duration = Double(root, "duration");
            var liveStatus = String(root, "live_status") ?? "unknown";
            var mediaType = Classify(tab, liveStatus);
            item = new(id, url, String(root, "title") ?? "Vídeo indisponível", String(root, "thumbnail"), duration,
                ParseUploadDate(String(root, "upload_date") ?? String(root, "release_timestamp")), mediaType, liveStatus);
            return true;
        }
        catch (JsonException) { return false; }
    }

    private async Task<(string Id, string Name, string CanonicalUrl)> ResolveChannelAsync(string url, CancellationToken ct)
    {
        var result = await RunFlatPlaylistAsync(url, 1, ct, singleJson: true);
        using var document = JsonDocument.Parse(result.StandardOutput);
        var root = document.RootElement;
        var id = String(root, "channel_id") ?? String(root, "uploader_id") ?? String(root, "id")
            ?? throw new InvalidOperationException("O yt-dlp não retornou o ID estável do canal.");
        return (id, String(root, "channel") ?? String(root, "uploader") ?? String(root, "title") ?? id,
            String(root, "channel_url") ?? String(root, "uploader_url") ?? $"https://www.youtube.com/channel/{id}");
    }

    private async Task<ProcessResult> RunFlatPlaylistAsync(string url, int limit, CancellationToken ct, bool singleJson = false)
    {
        var executable = configuration["Youtube:Executable"] ?? ".venv/Scripts/python.exe";
        if (!Path.IsPathRooted(executable) && (executable.Contains('/') || executable.Contains('\\'))) executable = Path.GetFullPath(Path.Combine(paths.RepositoryRoot, executable));
        var prefix = configuration.GetValue("Youtube:UsePythonModule", true) ? new[] { "-m", "yt_dlp" } : [];
        var dump = singleJson ? "--dump-single-json" : "--dump-json";
        var arguments = prefix.Concat(["--no-config", "--flat-playlist", "--skip-download", dump, "--no-warnings", "--playlist-end", limit.ToString(CultureInfo.InvariantCulture), url]);
        try { return await runner.RunAsync(executable, arguments, ct, paths.RepositoryRoot, TimeSpan.FromSeconds(options.Value.TimeoutSeconds)); }
        catch (Exception error) when (YtDlpFailures.IsProgramFailure(error))
        {
            // The preview turns the message of a tab into a warning for the user: the raw error stays in the log.
            var failure = YtDlpFailures.From(error, MediaProviders.Youtube);
            logger?.LogWarning(error, "O yt-dlp falhou ao ler o canal ({Kind}): {Output}", failure.Kind,
                (error as ProcessFailedException)?.Result.StandardError);
            throw failure;
        }
    }

    private static string NormalizeChannelUrl(string value)
    {
        if (value.StartsWith('@')) return $"https://www.youtube.com/{value}";
        var uri = new Uri(value);
        var segments = uri.AbsolutePath.Split('/', StringSplitOptions.RemoveEmptyEntries).ToList();
        if (segments.Count > 1 && segments[^1] is "videos" or "streams" or "shorts" or "featured") segments.RemoveAt(segments.Count - 1);
        return $"https://www.youtube.com/{string.Join('/', segments)}";
    }

    private static string Classify(string tab, string liveStatus) => liveStatus switch
    {
        "is_live" or "is_upcoming" => DiscoveredMediaTypes.Live,
        "was_live" or "post_live" => DiscoveredMediaTypes.Replay,
        _ when tab == "shorts" => DiscoveredMediaTypes.Short,
        _ when tab == "videos" => DiscoveredMediaTypes.Video,
        _ => DiscoveredMediaTypes.Unknown
    };
    private static DateTimeOffset? ParseUploadDate(string? value)
    {
        if (DateTimeOffset.TryParseExact(value, "yyyyMMdd", CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out var date)) return date;
        if (long.TryParse(value, out var timestamp)) return DateTimeOffset.FromUnixTimeSeconds(timestamp);
        return null;
    }
    private static string? String(JsonElement root, string name) => root.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String ? value.GetString() : null;
    private static double? Double(JsonElement root, string name) => root.TryGetProperty(name, out var value) && value.TryGetDouble(out var result) ? result : null;
}

public sealed class ChannelDiscoveryManager(
    IDbContextFactory<AppDbContext> factory,
    IChannelDiscoverySource source,
    IOptions<DiscoveryOptions> options,
    TimeProvider timeProvider,
    ILogger<ChannelDiscoveryManager> logger)
{
    private readonly ConcurrentDictionary<Guid, SemaphoreSlim> _locks = new();

    public async Task<DiscoveryPoll> PollAsync(Guid channelId, bool forceReconciliation, CancellationToken ct)
    {
        var gate = _locks.GetOrAdd(channelId, _ => new SemaphoreSlim(1, 1));
        if (!await gate.WaitAsync(0, ct)) throw new InvalidOperationException("Este canal já está sendo consultado.");
        try { return await PollCoreAsync(channelId, forceReconciliation, ct); }
        finally { gate.Release(); }
    }

    private async Task<DiscoveryPoll> PollCoreAsync(Guid channelId, bool forceReconciliation, CancellationToken ct)
    {
        var now = timeProvider.GetUtcNow();
        await using var db = await factory.CreateDbContextAsync(ct);
        var channel = await db.MonitoredChannels.Include(c => c.Creator).FirstOrDefaultAsync(c => c.Id == channelId, ct)
            ?? throw new InvalidOperationException("Canal monitorado não encontrado.");
        var reconcile = forceReconciliation || channel.LastReconciledAt is null || channel.LastReconciledAt <= now.AddHours(-options.Value.ReconciliationHours);
        var poll = new DiscoveryPoll { Id = Guid.NewGuid(), MonitoredChannelId = channel.Id, Source = reconcile ? "yt-dlp" : "atom", StartedAt = now };
        db.DiscoveryPolls.Add(poll);
        channel.LastAttemptAt = now;
        await db.SaveChangesAsync(ct);
        try
        {
            IReadOnlyList<DiscoveredMediaPreviewDto> items;
            if (reconcile)
            {
                var preview = await source.PreviewAsync(channel.CanonicalUrl, channel.IncludeShorts, options.Value.InitialItemLimit, ct);
                items = preview.Items;
                channel.Name = preview.Name;
                channel.CanonicalUrl = preview.CanonicalUrl;
                channel.LastReconciledAt = now;
            }
            else items = await source.ReadFeedAsync(channel.ExternalChannelId, ct);

            poll.ItemsFound = items.Count;
            foreach (var rawCandidate in items)
            {
                var candidate = rawCandidate;
                if (!channel.IncludeShorts && candidate.MediaType == DiscoveredMediaTypes.Short) continue;
                var stored = await db.DiscoveredMedia.FirstOrDefaultAsync(m => m.Provider == MediaProviders.Youtube && m.ExternalMediaId == candidate.ExternalMediaId, ct);
                if (stored is null)
                {
                    if (candidate.DurationSeconds is null)
                    {
                        try { candidate = await source.EnrichAsync(candidate, ct); }
                        catch (OperationCanceledException) { throw; }
                        catch (Exception ex) { logger.LogInformation(ex, "Metadados completos de {MediaId} não estavam disponíveis; a descoberta será mantida como desconhecida.", candidate.ExternalMediaId); }
                    }
                    stored = new DiscoveredMedia { Id = Guid.NewGuid(), MonitoredChannelId = channel.Id, Provider = MediaProviders.Youtube, ExternalMediaId = candidate.ExternalMediaId, FirstDiscoveredAt = now };
                    db.DiscoveredMedia.Add(stored); poll.ItemsAdded++;
                }
                else poll.ItemsUpdated++;
                ApplyCandidate(stored, candidate, channel, now);
            }
            poll.Status = "completed"; poll.CompletedAt = timeProvider.GetUtcNow();
            channel.LastSuccessAt = poll.CompletedAt; channel.LastError = null; channel.ConsecutiveFailures = 0;
            channel.NextPollAt = NextPoll(channel, now, successful: true);
            await db.SaveChangesAsync(ct);
            return poll;
        }
        catch (OperationCanceledException)
        {
            poll.Status = "cancelled";
            poll.CompletedAt = timeProvider.GetUtcNow();
            poll.ErrorMessage = "Consulta cancelada.";
            channel.NextPollAt = now.AddMinutes(Math.Clamp(channel.PollIntervalMinutes, options.Value.MinimumPollIntervalMinutes, options.Value.MaximumPollIntervalMinutes));
            await db.SaveChangesAsync(CancellationToken.None);
            throw;
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "Falha ao consultar o canal {ChannelId}", channelId);
            poll.Status = "failed"; poll.CompletedAt = timeProvider.GetUtcNow(); poll.ErrorMessage = Truncate(ex.Message, 1000);
            channel.LastError = poll.ErrorMessage; channel.ConsecutiveFailures++;
            channel.NextPollAt = NextPoll(channel, now, successful: false);
            await db.SaveChangesAsync(CancellationToken.None);
            throw;
        }
    }

    public static void ApplyCandidate(DiscoveredMedia media, DiscoveredMediaPreviewDto candidate, MonitoredChannel channel, DateTimeOffset now)
    {
        media.Url = candidate.Url; media.Title = candidate.Title; media.ThumbnailUrl = candidate.ThumbnailUrl ?? media.ThumbnailUrl;
        media.DurationSeconds = candidate.DurationSeconds ?? media.DurationSeconds; media.PublishedAt = candidate.PublishedAt ?? media.PublishedAt;
        media.MediaType = candidate.MediaType == DiscoveredMediaTypes.Unknown ? media.MediaType : candidate.MediaType;
        media.LiveStatus = candidate.LiveStatus; media.LastSeenAt = now;
        var longEnough = media.DurationSeconds is null || media.DurationSeconds >= channel.MinimumDurationSeconds;
        media.Priority = longEnough && media.MediaType is DiscoveredMediaTypes.Video or DiscoveredMediaTypes.Replay && media.DurationSeconds >= 600 ? 100 : longEnough ? 50 : 0;
        media.PriorityReason = !longEnough ? $"Abaixo do mínimo de {channel.MinimumDurationSeconds}s" : media.Priority == 100 ? "Vídeo longo priorizado" : "Descoberta recente";
    }

    private DateTimeOffset NextPoll(MonitoredChannel channel, DateTimeOffset now, bool successful)
    {
        var interval = Math.Clamp(channel.PollIntervalMinutes, options.Value.MinimumPollIntervalMinutes, options.Value.MaximumPollIntervalMinutes);
        if (!successful) interval = Math.Min(360, interval * (int)Math.Pow(2, Math.Min(channel.ConsecutiveFailures, 3)));
        var jitter = Random.Shared.Next(-Math.Max(1, interval / 10), Math.Max(2, interval / 10 + 1));
        return now.AddMinutes(Math.Max(5, interval + jitter));
    }
    private static string Truncate(string value, int max) => value.Length <= max ? value : value[..max];
}

public sealed class ChannelMonitorService(
    IServiceScopeFactory scopeFactory,
    IDbContextFactory<AppDbContext> factory,
    ILogger<ChannelMonitorService> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var initialCycle = true;
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await using var db = await factory.CreateDbContextAsync(stoppingToken);
                var activeChannels = await db.MonitoredChannels.AsNoTracking().Where(c => c.IsActive).ToListAsync(stoppingToken);
                var due = activeChannels.Where(c => c.NextPollAt <= DateTimeOffset.UtcNow || initialCycle).Select(c => c.Id).ToList();
                foreach (var channelId in due)
                {
                    try
                    {
                        using var scope = scopeFactory.CreateScope();
                        await scope.ServiceProvider.GetRequiredService<ChannelDiscoveryManager>().PollAsync(channelId, false, stoppingToken);
                    }
                    catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { return; }
                    catch (Exception ex) { logger.LogWarning(ex, "Monitoramento do canal {ChannelId} falhou; os demais canais continuarão.", channelId); }
                }
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { return; }
            catch (Exception ex) { logger.LogError(ex, "Falha no ciclo de monitoramento de canais."); }
            initialCycle = false;
            await Task.Delay(TimeSpan.FromMinutes(1), stoppingToken);
        }
    }
}
