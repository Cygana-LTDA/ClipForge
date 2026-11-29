using System.Globalization;
using System.Text.RegularExpressions;
using System.Xml;
using System.Xml.Linq;
using Microsoft.Extensions.Options;
using static ClipForge.Api.Services.Opportunities.OpportunityRules;

namespace ClipForge.Api.Services.Opportunities;

public sealed class TrendsDiscoveryOptions
{
    public bool ScheduleEnabled { get; init; }
    public string[]? Regions { get; init; }
    public int IntervalMinutes { get; init; } = 60;
    internal string[] ConfiguredRegions => Regions ?? ["BR", "GB", "US"];
}

public sealed partial class TrendsDiscoveryService(
    IHttpClientFactory clients, IOptions<TrendsDiscoveryOptions> options, OpportunityService opportunities)
{
    internal const string ClientName = "clipforge-trends-rss";
    private const int MaximumFeedBytes = 1024 * 1024;
    private static readonly XNamespace TrendsNamespace = "https://trends.google.com/trending/rss";
    private readonly SemaphoreSlim collector = new(1);

    public TrendsCollectionStatus Status => new(options.Value.ScheduleEnabled,
        options.Value.ConfiguredRegions.Select(NormalizeCountry).Distinct().ToArray(), options.Value.IntervalMinutes);

    public async Task<OpportunityIngestResult> CollectAsync(string? region, CancellationToken ct)
    {
        var country = NormalizeCountry(region);
        var url = $"https://trends.google.com/trending/rss?geo={country}";

        // A manual pull and the scheduler share one provider lane. A failed pull never blocks future runs.
        await collector.WaitAsync(ct);
        try
        {
            byte[] payload;
            IReadOnlyList<ObservationCandidate> entries;
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
            deadline.CancelAfter(TimeSpan.FromSeconds(30));
            try
            {
                using var response = await clients.CreateClient(ClientName).GetAsync(url, HttpCompletionOption.ResponseHeadersRead,
                    deadline.Token);
                response.EnsureSuccessStatusCode();
                if (response.Content.Headers.ContentLength > MaximumFeedBytes)
                    throw InvalidFeed();
                await using var stream = await response.Content.ReadAsStreamAsync(deadline.Token);
                payload = await OpportunityBody.ReadBoundedAsync(stream, MaximumFeedBytes, InvalidFeed, deadline.Token);
                entries = Parse(payload, country, url);
            }
            catch (Exception ex) when (ex is HttpRequestException or XmlException or IOException
                or OpportunityRequestException || ex is OperationCanceledException && !ct.IsCancellationRequested)
            {
                throw InvalidFeed();
            }

            return await opportunities.IngestAsync(Trends, entries, payload, dryRun: false, key: null, ct);
        }
        finally
        {
            collector.Release();
        }
    }

    internal static string NormalizeCountry(string? region) =>
        NormalizeRegion(region) is { Length: 2 } country
            ? country
            : throw Invalid("invalid_region", "Informe um país para o Google Trends, como BR, GB ou US.");

    private static IReadOnlyList<ObservationCandidate> Parse(byte[] payload, string country, string url)
    {
        using var reader = XmlReader.Create(new MemoryStream(payload), new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = MaximumFeedBytes,
        });
        var document = XDocument.Load(reader);
        if (document.Root?.Name != "rss" || document.Root.Element("channel") is not { } channel)
            throw InvalidFeed();
        var items = channel.Elements("item").Take(101).ToArray();
        if (items.Length > 100)
            throw InvalidFeed();
        return items.Select(item => ParseItem(item, country, url)).ToArray();
    }

    private static ObservationCandidate ParseItem(XElement item, string country, string url)
    {
        var publicationTime = (string?)item.Element("pubDate");
        if (!RssTimezone().IsMatch(publicationTime ?? "")
            || !DateTimeOffset.TryParse(publicationTime, CultureInfo.InvariantCulture, DateTimeStyles.None, out var observedAt))
            throw InvalidFeed();

        // A feed's channel locale describes its rendering. Only item-level language describes the search term.
        var language = (string?)item.Attribute(XNamespace.Xml + "lang") ?? (string?)item.Element("language");
        return Candidate(Trends, (string?)item.Element("title"), country, language, observedAt.ToUnixTimeMilliseconds()) with
        {
            SearchVolume = ParseTraffic((string?)item.Element(TrendsNamespace + "approx_traffic")),
            SourceReference = url,
        };
    }

    private static long? ParseTraffic(string? value)
    {
        if (string.IsNullOrWhiteSpace(value))
            return null;
        var normalized = value.Trim().TrimEnd('+');
        var multiplier = 1L;
        if (normalized.EndsWith('K') || normalized.EndsWith('M'))
        {
            multiplier = normalized.EndsWith('K') ? 1000 : 1_000_000;
            normalized = normalized[..^1];
        }
        if (!long.TryParse(normalized, NumberStyles.AllowThousands, CultureInfo.InvariantCulture, out var number)
            || number > long.MaxValue / multiplier)
            throw InvalidFeed();
        return number * multiplier;
    }

    private static OpportunityRequestException InvalidFeed() =>
        new(502, "trends_unavailable", "O Google Trends RSS está indisponível ou retornou um feed inválido.");

    [GeneratedRegex(@"(?:[+\-][0-9]{4}|GMT|UTC)$", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex RssTimezone();
}

internal sealed class TrendsDiscoveryScheduler(
    TrendsDiscoveryService discovery, ILogger<TrendsDiscoveryScheduler> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var configuration = discovery.Status;
        if (!configuration.ScheduleEnabled)
            return;
        using var timer = new PeriodicTimer(TimeSpan.FromMinutes(configuration.IntervalMinutes));
        do
        {
            foreach (var region in configuration.Regions)
            {
                try
                {
                    var result = await discovery.CollectAsync(region, stoppingToken);
                    logger.LogInformation("Google Trends RSS {Region}: {New} observações novas, {Duplicates} já registradas.",
                        region, result.CreatedObservations, result.SkippedObservations);
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    return;
                }
                catch (Exception error)
                {
                    logger.LogWarning(error, "Falha na coleta Google Trends RSS para {Region}.", region);
                }
            }
        } while (await timer.WaitForNextTickAsync(stoppingToken));
    }
}
