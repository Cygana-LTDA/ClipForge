using System.Text.Json;

namespace ClipForge.Api.Services;

public static class YtDlpHealthStatus
{
    public const string Working = "working";
    public const string Outdated = "outdated";
    public const string Refused = "refused";
    public const string Offline = "offline";
    public const string Unknown = "unknown";
}

/// <summary>What is known of the downloads from YouTube on this machine (docs/index.html#fonte-saude).</summary>
/// <param name="StatusAt">When this status was seen, in a check or in a real download.</param>
/// <param name="CheckedAt">The last daily check: the next one counts from here, even when this one said nothing.</param>
public sealed record YtDlpHealth(string Status, string Message, DateTimeOffset? StatusAt = null, DateTimeOffset? CheckedAt = null,
    string? InstalledVersion = null, string? PinnedVersion = null, string? LatestVersion = null, string? VersionMessage = null);

/// <summary>
/// The last result, in <c>data/youtube-health.json</c>. worker/youtube/health.py writes the checks; the API writes only
/// what a real download showed. A missing or damaged file means "not verified": it is a cache, never repaired.
/// </summary>
public sealed class YtDlpHealthStore(AppPaths paths)
{
    private readonly Lock gate = new();
    public string FilePath { get; } = Path.Combine(paths.Root, "youtube-health.json");

    public YtDlpHealth? Read()
    {
        lock (gate) return ReadFile();
    }

    public void Update(Func<YtDlpHealth?, YtDlpHealth> change)
    {
        lock (gate)
        {
            var pending = $"{FilePath}.{Environment.ProcessId}.tmp";
            try
            {
                File.WriteAllBytes(pending, JsonSerializer.SerializeToUtf8Bytes(change(ReadFile()), JsonSerializerOptions.Web));
                File.Move(pending, FilePath, overwrite: true);
            }
            finally { File.Delete(pending); }
        }
    }

    private YtDlpHealth? ReadFile()
    {
        try
        {
            using var stream = new FileStream(FilePath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            return JsonSerializer.Deserialize<YtDlpHealth>(stream, JsonSerializerOptions.Web) is { Status: not null, Message: not null } health ? health : null;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException) { return null; }
    }
}

/// <summary>
/// Asks once a day, while the API is open, if YouTube still works: a broken yt-dlp must be known before someone needs a
/// video. It only runs worker/youtube/health.py; it never updates yt-dlp nor repeats a check that failed.
/// </summary>
public sealed class YtDlpHealthMonitor(YtDlpHealthStore store, YoutubeDownloadService youtube, IExternalProcessRunner runner,
    AppPaths paths, IConfiguration configuration, TimeProvider time, ILogger<YtDlpHealthMonitor> logger) : BackgroundService
{
    private string Script => Path.Combine(paths.RepositoryRoot, "worker", "youtube", "health.py");

    // More than one check a day would only make YouTube refuse this address sooner.
    private TimeSpan Interval => TimeSpan.FromHours(Math.Clamp(configuration.GetValue("Youtube:HealthCheck:IntervalHours", 24d), 24, 24 * 30));

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!configuration.GetValue("Youtube:HealthCheck:Enabled", true) || !File.Exists(Script)) return;
        try
        {
            // The opening of the app comes first.
            await Task.Delay(TimeSpan.FromSeconds(Math.Clamp(configuration.GetValue("Youtube:HealthCheck:StartupDelaySeconds", 120d), 0, 86_400)), time, stoppingToken);
            while (true)
            {
                try { await CheckIfDueAsync(stoppingToken); }
                catch (Exception error) when (error is not OperationCanceledException || !stoppingToken.IsCancellationRequested)
                {
                    logger.LogWarning(error, "A verificação diária do YouTube não terminou.");
                }
                await Task.Delay(TimeSpan.FromHours(1), time, stoppingToken);
            }
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { }
    }

    /// <summary>True when it asked YouTube.</summary>
    internal async Task<bool> CheckIfDueAsync(CancellationToken ct)
    {
        var now = time.GetUtcNow();
        // A date in the future is a clock that was wrong, not a reason to wait for it.
        if (store.Read()?.CheckedAt is { } last && last <= now && now - last < Interval) return false;
        // Written before asking: an API that closes or a check that breaks must not ask again on the same day.
        store.Update(health => (health ?? new(YtDlpHealthStatus.Unknown, "O YouTube ainda não foi verificado.")) with { CheckedAt = now });

        var ytDlp = youtube.GetInvocation();
        var module = ytDlp.Prefix.Count > 0;
        var python = module ? ytDlp.Executable : Rooted(configuration["Worker:PythonExecutable"] ?? ".venv/Scripts/python.exe");
        List<string> arguments = [Script, "--exit-zero", "--state", store.FilePath, module ? "--python" : "--yt-dlp", ytDlp.Executable,
            "--js-runtime", (await youtube.GetJavascriptRuntimeArgsAsync(ct))[1]];
        if (configuration["Youtube:HealthCheck:VideoUrl"] is { Length: > 0 } video) arguments.AddRange(["--video", video]);
        var result = await runner.RunAsync(python, arguments, ct, paths.RepositoryRoot, TimeSpan.FromMinutes(5));
        var health = store.Read();
        logger.Log(health?.Status == YtDlpHealthStatus.Working ? LogLevel.Information : LogLevel.Warning,
            "Verificação diária do YouTube: {Status}. {Message} {Output}", health?.Status, health?.Message, result.StandardError);
        return true;
    }

    private string Rooted(string executable) =>
        Path.IsPathRooted(executable) || !(executable.Contains('/') || executable.Contains('\\')) ? executable
            : Path.GetFullPath(Path.Combine(paths.RepositoryRoot, executable));
}
