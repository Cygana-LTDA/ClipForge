using System.Collections.Concurrent;
using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Models;
using Microsoft.AspNetCore.WebUtilities;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Services;

public sealed class YoutubeDownloadService(IExternalProcessRunner runner, AppPaths paths, IConfiguration configuration,
    ILogger<YoutubeDownloadService>? logger = null, YtDlpHealthStore? health = null, TimeProvider? clock = null)
{
    private readonly TimeProvider clock = clock ?? TimeProvider.System;
    private readonly ILogger logger = logger ?? NullLogger<YoutubeDownloadService>.Instance;
    private static readonly Regex FfmpegDurationPattern = new(
        @"Duration:\s*(?<hours>\d+):(?<minutes>\d{2}):(?<seconds>\d{2}(?:\.\d+)?)",
        RegexOptions.Compiled | RegexOptions.CultureInvariant);
    private static readonly Regex FfmpegProgressPattern = new(
        @"size=\s*(?<size>\d+)KiB.*?time=(?<hours>\d+):(?<minutes>\d{2}):(?<seconds>\d{2}(?:\.\d+)?).*?speed=\s*(?<speed>\d+(?:\.\d+)?)x",
        RegexOptions.Compiled | RegexOptions.CultureInvariant);
    private static readonly HashSet<string> YoutubeHosts = new(StringComparer.OrdinalIgnoreCase)
    {
        "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"
    };
    private static readonly HashSet<string> TwitchHosts = new(StringComparer.OrdinalIgnoreCase)
    {
        "twitch.tv", "www.twitch.tv", "m.twitch.tv", "clips.twitch.tv"
    };
    private const string SupportedUrlMessage = "Informe um link de vídeo do YouTube, Twitch, TikTok, Instagram, Vimeo ou Dailymotion.";

    public static bool IsSupportedYoutubeUrl(string? value)
    {
        if (!Uri.TryCreate(value, UriKind.Absolute, out var uri) || uri.Scheme is not ("http" or "https") || !YoutubeHosts.Contains(uri.Host))
            return false;
        if (uri.Host.Equals("youtu.be", StringComparison.OrdinalIgnoreCase))
            return uri.AbsolutePath.Trim('/').Length > 0;
        if (uri.AbsolutePath.Equals("/watch", StringComparison.OrdinalIgnoreCase))
            return QueryHelpers.ParseQuery(uri.Query).TryGetValue("v", out var queryVideoId) && !string.IsNullOrWhiteSpace(queryVideoId);
        return uri.AbsolutePath.Split('/', StringSplitOptions.RemoveEmptyEntries) is ["shorts" or "live" or "embed", var pathVideoId, ..] && pathVideoId.Length > 0;
    }

    public static bool IsSupportedTwitchUrl(string? value)
    {
        if (!Uri.TryCreate(value, UriKind.Absolute, out var uri) || uri.Scheme is not ("http" or "https") || !TwitchHosts.Contains(uri.Host))
            return false;
        var parts = uri.AbsolutePath.Split('/', StringSplitOptions.RemoveEmptyEntries);
        if (uri.Host.Equals("clips.twitch.tv", StringComparison.OrdinalIgnoreCase)) return parts.Length == 1;
        return parts is ["videos", var videoId, ..] && videoId.All(char.IsDigit) ||
               parts is [_, "clip", var clipSlug, ..] && !string.IsNullOrWhiteSpace(clipSlug);
    }

    public static bool IsSupportedVideoUrl(string? value) => ProviderFor(value) is not null;

    public static string? ProviderFor(string? url)
    {
        if (!Uri.TryCreate(url, UriKind.Absolute, out var uri) || uri.Scheme is not ("http" or "https") ||
            !uri.IsDefaultPort || uri.UserInfo.Length != 0)
            return null;

        if (IsSupportedYoutubeUrl(url)) return MediaProviders.Youtube;
        if (IsSupportedTwitchUrl(url)) return MediaProviders.Twitch;
        var parts = uri.AbsolutePath.Split('/', StringSplitOptions.RemoveEmptyEntries);
        return uri.Host switch
        {
            "instagram.com" or "www.instagram.com" when IsInstagramVideoPath(parts) => MediaProviders.Instagram,
            "vm.tiktok.com" or "vt.tiktok.com" when parts is [var token] && IsMediaCode(token) => MediaProviders.TikTok,
            "tiktok.com" or "www.tiktok.com" when IsTikTokVideoPath(parts) => MediaProviders.TikTok,
            "vimeo.com" or "www.vimeo.com" when parts is [var video] && video.All(char.IsAsciiDigit) => MediaProviders.Vimeo,
            "player.vimeo.com" when parts is ["video", var video] && video.All(char.IsAsciiDigit) => MediaProviders.Vimeo,
            "dailymotion.com" or "www.dailymotion.com" when parts is ["video", var daily] && IsMediaCode(daily) => MediaProviders.Dailymotion,
            "dai.ly" when parts is [var daily] && IsMediaCode(daily) => MediaProviders.Dailymotion,
            _ => null
        };
    }

    private static bool IsInstagramVideoPath(string[] parts) => parts switch
    {
        ["p" or "reel" or "reels" or "tv", var code] => IsMediaCode(code) && code != "audio",
        [var user, "p" or "reel" or "reels" or "tv", var code] => user != "share" &&
            Regex.IsMatch(user, @"\A[A-Za-z0-9_.]+\z") && IsMediaCode(code) && code != "audio",
        _ => false
    };

    private static bool IsTikTokVideoPath(string[] parts) => parts switch
    {
        ["t", var token] => IsMediaCode(token),
        ["embed", var id] => id.All(char.IsAsciiDigit),
        [var account, "video", var id] => id.All(char.IsAsciiDigit) &&
            (account == "share" || Regex.IsMatch(account, @"\A@[A-Za-z0-9_.-]+\z")),
        _ => false
    };

    private static bool IsMediaCode(string value) => Regex.IsMatch(value, @"\A[A-Za-z0-9_-]+\z");

    private static string ExtractorUrl(string url, string provider) =>
        provider == MediaProviders.TikTok && new Uri(url).Host == "tiktok.com"
            ? new UriBuilder(url) { Host = "www.tiktok.com" }.Uri.AbsoluteUri : url;

    // A short TikTok link should resolve to its video extractor, even when the
    // platform redirects expired links to a homepage or other unsupported URL.
    private static string[] ExtractorArgs(string provider) => provider switch
    {
        MediaProviders.TikTok => ["--use-extractors", "TikTok,vm.tiktok"],
        MediaProviders.Instagram => ["--use-extractors", "Instagram"],
        MediaProviders.Vimeo => ["--use-extractors", "Vimeo"],
        MediaProviders.Dailymotion => ["--use-extractors", "Dailymotion"],
        _ => []
    };

    public async Task<IReadOnlyList<DependencyStatus>> CheckDependenciesAsync(CancellationToken ct)
    {
        var ytDlp = await TryVersionAsync(GetInvocation(), ["--version"], ct);
        var ffmpeg = await TryVersionAsync(new("ffmpeg", []), ["-version"], ct);
        var ffprobe = await TryVersionAsync(new("ffprobe", []), ["-version"], ct);
        var deno = await TryVersionAsync(new("deno", []), ["--version"], ct);
        var node = await TryVersionAsync(new("node", []), ["--version"], ct);
        return
        [
            DownloaderStatus(ytDlp.Found, ytDlp.Version),
            new("FFmpeg", true, ffmpeg.Found, ffmpeg.Version, AnotherVersion("FFmpeg", ffmpeg.Version)),
            new("ffprobe", true, ffprobe.Found, ffprobe.Version, AnotherVersion("ffprobe", ffprobe.Version)),
            new("Deno", false, deno.Found, deno.Version, "Runtime JavaScript recomendado"),
            new("Node.js", !deno.Found, node.Found, node.Version, deno.Found ? "Fallback compatível" : "Fallback JavaScript em uso")
        ];
    }

    /// <summary>Only a warning, never a refusal: another version usually works, and one that does not is hard to recognise by its error.
    /// The number of the tested one is written once, in <c>Ffmpeg:TestedVersion</c>. <c>scripts/ffmpeg-version.ps1</c> reads the same place, and
    /// <c>scripts/tests/ffmpeg-versions.json</c> holds both to the same sentences.</summary>
    private string? AnotherVersion(string program, string? installed)
    {
        var tested = configuration["Ffmpeg:TestedVersion"];
        // «ffmpeg version 9.0-full_build-www.gyan.dev Copyright…»: what comes after the hyphen says who built it.
        if (string.IsNullOrWhiteSpace(tested) || installed is null) return null;
        if (installed.Split(' ', StringSplitOptions.RemoveEmptyEntries) is not [_, "version", var version, ..])
            return $"Não consegui ler a versão do {program}. O ClipForge foi testado com o {tested}.";
        var number = version.Split('-')[0];
        return number == tested ? null : $"Este computador tem o {program} {(number is "N" or "" ? version : number)}, e o ClipForge foi testado com o {tested}. " +
            "Pode funcionar normalmente. Se um vídeo der erro ou sair diferente, comece por aqui.";
    }

    private DependencyStatus DownloaderStatus(bool found, string? version)
    {
        if (!found) return new("yt-dlp", true, false, null, null);
        if (health?.Read() is not { } known) return new("yt-dlp", true, true, version, health is null ? null : "O YouTube ainda não foi verificado.");
        // The answer of another version says nothing about this one.
        if (known.InstalledVersion is { } old && old != version)
            known = known with
            {
                Status = YtDlpHealthStatus.Unknown,
                Message = $"O yt-dlp mudou de {old} para {version} depois da última verificação.",
                StatusAt = null,
                InstalledVersion = version,
                VersionMessage = null
            };
        var seen = known.StatusAt is { } at ? $"Visto em {at.ToLocalTime().ToString("dd/MM/yyyy HH:mm", CultureInfo.InvariantCulture)}." : null;
        return new("yt-dlp", true, found, version, string.Join(' ', new[] { known.Message, known.VersionMessage, seen }.OfType<string>()), known);
    }

    public async Task<YoutubeVideoMetadata> GetMetadataAsync(string url, CancellationToken ct)
    {
        var provider = ProviderFor(url) ?? throw new ArgumentException(SupportedUrlMessage, nameof(url));
        var runtimeArgs = await GetJavascriptRuntimeArgsAsync(ct);
        var invocation = GetInvocation();
        var arguments = invocation.Prefix.Concat([
            // The warnings stay: the reason of a broken challenge solver is told only there (YtDlpFailures).
            "--no-config", "--no-playlist", "--skip-download", "--dump-single-json",
            .. runtimeArgs, .. ExtractorArgs(provider), ExtractorUrl(url, provider)
        ]);
        ProcessResult result;
        try { result = await runner.RunAsync(invocation.Executable, arguments, ct, paths.RepositoryRoot, TimeSpan.FromMinutes(3)); }
        catch (Exception error) when (YtDlpFailures.IsProgramFailure(error)) { throw await FailureAsync(error, provider, ct); }
        try
        {
            using var document = JsonDocument.Parse(result.StandardOutput);
            var metadata = ParseMetadata(document.RootElement, provider);
            return ProviderFor(metadata.WebpageUrl) == provider ? metadata : metadata with { WebpageUrl = url };
        }
        catch (JsonException ex)
        {
            throw new InvalidOperationException("O yt-dlp não retornou metadados JSON válidos.", ex);
        }
    }

    public async Task<string> DownloadAsync(string url, string quality, string outputDirectory, Action<DownloadProgress> onProgress, CancellationToken ct,
        bool liveFromStart = false)
    {
        var fullOutputDirectory = Path.GetFullPath(outputDirectory);
        var stagingKey = new DirectoryInfo(fullOutputDirectory).Name;
        return await DownloadToFileCoreAsync(url, quality, Path.Combine(fullOutputDirectory, "source.mp4"), stagingKey, onProgress, ct, liveFromStart);
    }

    public async Task<string> DownloadToFileAsync(string url, string quality, string destinationPath, Action<DownloadProgress> onProgress, CancellationToken ct,
        bool liveFromStart = false, string? stagingKey = null, DownloadSection? section = null)
    {
        var finalPath = Path.GetFullPath(destinationPath);
        return await DownloadToFileCoreAsync(url, quality, finalPath, stagingKey ?? Path.GetFileNameWithoutExtension(finalPath), onProgress, ct, liveFromStart, section: section);
    }

    public Task<string> DownloadAudioToFileAsync(string url, string destinationPath, Guid jobId, Action<DownloadProgress> onProgress,
        CancellationToken ct, bool liveFromStart = false) =>
        DownloadToFileCoreAsync(url, DownloadQualities.Best, Path.GetFullPath(destinationPath), $"audio-{jobId:N}", onProgress, ct, liveFromStart, audioOnly: true);

    private async Task<string> DownloadToFileCoreAsync(string url, string quality, string finalPath, string stagingKey,
        Action<DownloadProgress> onProgress, CancellationToken ct, bool liveFromStart, bool audioOnly = false, DownloadSection? section = null)
    {
        var provider = ProviderFor(url) ?? throw new ArgumentException(SupportedUrlMessage, nameof(url));
        if (!DownloadQualities.All.Contains(quality)) throw new ArgumentException("Qualidade de download inválida.", nameof(quality));
        var outputDirectory = Path.GetDirectoryName(finalPath) ?? throw new InvalidOperationException("Destino de download inválido.");
        Directory.CreateDirectory(outputDirectory);
        if (File.Exists(finalPath))
        {
            var existingLength = new FileInfo(finalPath).Length;
            onProgress(new("validating", 99, existingLength, existingLength, null, null));
            return finalPath;
        }
        var stagingDirectory = GetDownloadStagingDirectory(stagingKey);
        Directory.CreateDirectory(stagingDirectory);
        var target = Path.Combine(stagingDirectory, "source.%(ext)s");
        var stagedFinalPath = Path.Combine(stagingDirectory, audioOnly ? "source.mp3" : "source.mp4");
        var runtimeArgs = await GetJavascriptRuntimeArgsAsync(ct);
        var invocation = GetInvocation();
        var socketTimeoutSeconds = PositiveDouble("Youtube:DownloadSocketTimeoutSeconds", 15);
        var downloadInactivityTimeout = TimeSpan.FromSeconds(PositiveDouble("Youtube:DownloadInactivityTimeoutSeconds", 180));
        var postprocessInactivityTimeout = TimeSpan.FromSeconds(PositiveDouble("Youtube:PostprocessInactivityTimeoutSeconds", 1800));
        var isTwitch = provider == MediaProviders.Twitch;
        var startupInactivityTimeout = isTwitch
            ? TimeSpan.FromSeconds(PositiveDouble("Youtube:TwitchStartupInactivityTimeoutSeconds", 20))
            : downloadInactivityTimeout;
        var maximumAttempts = Math.Clamp(configuration.GetValue("Youtube:DownloadAttempts", 3), 1, 10);
        var concurrentFragments = Math.Clamp(configuration.GetValue("Youtube:ConcurrentFragments", 4), 1, 8);
        var effectiveConcurrentFragments = isTwitch ? 1 : concurrentFragments;
        var throttledRate = configuration["Youtube:ThrottledRate"]?.Trim();
        if (string.IsNullOrWhiteSpace(throttledRate)) throttledRate = "500K";
        // Twitch VODs are HLS streams. yt-dlp's throttling detector can keep
        // re-extracting their initial concurrent fragments before any bytes
        // are committed, leaving the import at 1% indefinitely. The detector
        // is useful for YouTube's CDN URLs, but it must not be enabled here.
        var throttlingArgs = isTwitch
            ? Array.Empty<string>()
            : new[] { "--throttled-rate", throttledRate };
        // This experimental yt-dlp mode is persisted with the job so retries
        // keep the same temporal boundary: the oldest DVR segment still
        // exposed by the platform, rather than the retry's current live edge.
        var liveArgs = liveFromStart ? new[] { "--live-from-start" } : Array.Empty<string>();
        // Without forced keyframes the platform's own bytes are kept, so the file may begin a few seconds before the request.
        string[] sectionArgs = section is null ? [] : ["--download-sections", section.Argument];
        string[] BuildArguments(bool preferResilientYoutubeHls)
        {
            var downloaderArgs = isTwitch || preferResilientYoutubeHls
                ? new[] { "--downloader", "m3u8:ffmpeg" }
                : Array.Empty<string>();
            // Prefer a separate audio stream to avoid transferring video when the source exposes one.
            string[] formatArgs = audioOnly
                ? ["--format", "bestaudio/best", "--extract-audio", "--audio-format", "mp3"]
                : ["--format", BuildFormatSelector(quality, preferResilientYoutubeHls), "--merge-output-format", "mp4", "--remux-video", "mp4", "--write-info-json"];
            return invocation.Prefix.Concat([
            "--no-config", "--no-playlist", "--newline", "--progress", "--progress-delta", "0.5",
            "--progress-template", "download:{\"phase\":\"download\",\"progress\":%(progress)j}",
            "--progress-template", "postprocess:{\"phase\":\"postprocess\",\"progress\":%(progress)j}",
            "--socket-timeout", socketTimeoutSeconds.ToString(CultureInfo.InvariantCulture),
            "--retries", "20", "--fragment-retries", "20", "--retry-sleep", "http:linear=1::5",
            .. throttlingArgs,
            "--concurrent-fragments", effectiveConcurrentFragments.ToString(CultureInfo.InvariantCulture),
            "--http-chunk-size", "10M",
            "--continue", "--no-overwrites", "--windows-filenames",
            .. liveArgs,
            .. sectionArgs,
            .. downloaderArgs,
            .. formatArgs,
            "--output", target, .. runtimeArgs, .. ExtractorArgs(provider), ExtractorUrl(url, provider)
            ]).ToArray();
        }

        try
        {
            DownloadProgress? lastProgress = null;
            // FFmpeg announces the length of the whole recording even when it only downloads an interval of it.
            var ffmpegDurationSeconds = section?.LengthSeconds;
            for (var attempt = 1; attempt <= maximumAttempts; attempt++)
            {
                // Long YouTube replays can expose a large progressive MP4 whose CDN
                // connection repeatedly stalls while an equivalent HLS AVC stream
                // remains healthy. Preserve the requested quality and codec, but use
                // the fragment-retryable HLS representation after the first stall.
                var arguments = BuildArguments(preferResilientYoutubeHls: provider == MediaProviders.Youtube && attempt > 1);
                var currentStage = "downloading";
                var currentInactivityTimeout = startupInactivityTimeout;
                using var inactivity = new CancellationTokenSource(currentInactivityTimeout, clock);
                using var stop = CancellationTokenSource.CreateLinkedTokenSource(ct, inactivity.Token);
                void HandleLine(string line)
                {
                    if (section is null && TryParseFfmpegDuration(line, out var duration)) ffmpegDurationSeconds = duration;
                    if (!TryParseProgress(line, out var progress) &&
                        !(ffmpegDurationSeconds is > 0 && TryParseFfmpegProgress(line, ffmpegDurationSeconds.Value, out progress)))
                        return;
                    lastProgress = progress;
                    currentStage = progress.Stage;
                    currentInactivityTimeout = progress.Stage == "postprocessing" ? postprocessInactivityTimeout : downloadInactivityTimeout;
                    inactivity.CancelAfter(currentInactivityTimeout);
                    onProgress(progress);
                }

                try
                {
                    var result = await runner.RunStreamingAsync(invocation.Executable, arguments, HandleLine, HandleLine,
                        stop.Token, paths.RepositoryRoot, TimeSpan.FromHours(12));
                    if (provider == MediaProviders.Youtube)
                    {
                        if (YtDlpFailures.HasBrokenSolver(result.StandardError))
                            await RecordHealthAsync(YtDlpHealthStatus.Outdated, "O último download do YouTube perdeu parte das qualidades: o yt-dlp está desatualizado.", ct);
                        else if (health?.Read() is { Status: not YtDlpHealthStatus.Working })
                            await RecordHealthAsync(YtDlpHealthStatus.Working, "O último download do YouTube funcionou.", ct);
                    }
                    break;
                }
                catch (Exception error) when (YtDlpFailures.IsProgramFailure(error)) { throw await FailureAsync(error, provider, ct); }
                catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
                catch (OperationCanceledException) when (inactivity.IsCancellationRequested && attempt < maximumAttempts)
                {
                    onProgress(new("retrying", lastProgress?.Percent ?? 1, lastProgress?.DownloadedBytes,
                        lastProgress?.TotalBytes, null, null));
                }
                catch (OperationCanceledException) when (inactivity.IsCancellationRequested)
                {
                    var operation = currentStage == "postprocessing" ? "O pós-processamento" : "O download";
                    throw new TimeoutException($"{operation} ficou {currentInactivityTimeout.TotalSeconds:0.#} segundos sem emitir progresso após {maximumAttempts} tentativas.");
                }
            }
            if (!File.Exists(stagedFinalPath))
                throw new InvalidOperationException(audioOnly ? "O yt-dlp terminou sem gerar o MP3 esperado." : "O yt-dlp terminou sem gerar o MP4 esperado.");
            File.Move(stagedFinalPath, finalPath, true);
            var stagedInfoPath = Path.Combine(stagingDirectory, "source.info.json");
            if (File.Exists(stagedInfoPath)) File.Move(stagedInfoPath, Path.ChangeExtension(finalPath, ".info.json"), true);
            onProgress(new("validating", 99, new FileInfo(finalPath).Length, new FileInfo(finalPath).Length, null, null));
            return finalPath;
        }
        finally
        {
            if (Directory.Exists(stagingDirectory))
            {
                try { Directory.Delete(stagingDirectory, true); }
                catch { }
            }
        }
    }

    /// <summary>The exception for the user. The raw error goes to the local log here, because not every caller logs it.</summary>
    private async Task<YtDlpException> FailureAsync(Exception error, string provider, CancellationToken ct)
    {
        var failure = YtDlpFailures.From(error, provider);
        logger.LogWarning("O yt-dlp falhou ({Kind}, {Provider}): {Output}", failure.Kind, provider,
            error is ProcessFailedException ended ? ended.Result.StandardError : error.Message);
        // Only this kind tells something about the program; a refusal is not a defect.
        if (failure.Kind == YtDlpFailureKind.Outdated)
            await RecordHealthAsync(YtDlpHealthStatus.Outdated, "Um download do YouTube falhou porque o yt-dlp está desatualizado.", ct);
        return failure;
    }

    /// <summary>What a real download showed counts at once, without waiting for the daily check.</summary>
    private async Task RecordHealthAsync(string status, string message, CancellationToken ct)
    {
        if (health is null) return;
        var installed = (await TryVersionAsync(GetInvocation(), ["--version"], ct)).Version;
        try
        {
            health.Update(known => (known ?? new(status, message)) with
            {
                Status = status,
                Message = message,
                StatusAt = DateTimeOffset.UtcNow,
                InstalledVersion = installed,
                VersionMessage = known?.InstalledVersion == installed ? known?.VersionMessage : null
            });
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            // The status is a warning light: it never changes the result of the download.
            logger.LogWarning(error, "Não foi possível gravar o estado do YouTube.");
        }
    }

    public static string BuildFormatSelector(string quality, bool preferResilientYoutubeHls = false)
    {
        var height = quality == DownloadQualities.Best ? "" : $"[height<={quality[..^1]}]";
        var standard = $"bestvideo{height}[vcodec^=avc1][ext=mp4]+bestaudio[acodec^=mp4a]/" +
               $"best{height}[vcodec^=avc1][ext=mp4]/" +
               $"bestvideo{height}[ext=mp4]+bestaudio[ext=m4a]/best{height}[ext=mp4]/" +
               $"bestvideo{height}+bestaudio/best{height}";
        if (!preferResilientYoutubeHls) return standard;
        return $"bestvideo{height}[protocol=m3u8_native][vcodec^=avc1][ext=mp4]+bestaudio[acodec^=mp4a]/" + standard;
    }

    public static bool TryParseProgress(string line, out DownloadProgress progress)
    {
        progress = default!;
        if (string.IsNullOrWhiteSpace(line)) return false;
        var jsonStart = line.IndexOf('{');
        if (jsonStart < 0) return false;
        try
        {
            using var document = JsonDocument.Parse(line[jsonStart..]);
            var envelope = document.RootElement;
            var phase = String(envelope, "phase");
            var root = envelope.TryGetProperty("progress", out var nested) && nested.ValueKind == JsonValueKind.Object ? nested : envelope;
            var status = String(root, "status") ?? "downloading";
            var downloaded = Long(root, "downloaded_bytes");
            var total = Long(root, "total_bytes") ?? Long(root, "total_bytes_estimate");
            var percent = Double(root, "_percent") ?? (downloaded is not null && total > 0 ? downloaded.Value * 100d / total.Value : 0);
            var stage = phase == "postprocess" ? "postprocessing" : phase == "download" ? "downloading" : status == "finished" ? "postprocessing" : status;
            if (phase == "postprocess") percent = 98;
            progress = new(stage, Math.Clamp(percent, 0, 100), downloaded, total,
                Double(root, "speed"), Int(root, "eta"));
            return true;
        }
        catch (JsonException) { return false; }
    }

    public static bool TryParseFfmpegDuration(string line, out double durationSeconds)
    {
        durationSeconds = 0;
        var match = FfmpegDurationPattern.Match(line);
        if (!match.Success) return false;
        return TryParseClock(match, out durationSeconds) && durationSeconds > 0;
    }

    public static bool TryParseFfmpegProgress(string line, double durationSeconds, out DownloadProgress progress)
    {
        progress = default!;
        if (!double.IsFinite(durationSeconds) || durationSeconds <= 0) return false;
        var match = FfmpegProgressPattern.Match(line);
        if (!match.Success || !TryParseClock(match, out var mediaSeconds) || mediaSeconds <= 0 ||
            !long.TryParse(match.Groups["size"].Value, NumberStyles.None, CultureInfo.InvariantCulture, out var sizeKiB) ||
            !double.TryParse(match.Groups["speed"].Value, NumberStyles.Float, CultureInfo.InvariantCulture, out var speedMultiplier) ||
            speedMultiplier <= 0)
            return false;
        var downloadedBytes = checked(sizeKiB * 1024L);
        var percent = Math.Clamp(mediaSeconds * 100d / durationSeconds, 0, 98);
        var totalBytes = percent > 0 ? (long?)Math.Round(downloadedBytes * 100d / percent) : null;
        var speedBytesPerSecond = downloadedBytes / mediaSeconds * speedMultiplier;
        var etaSeconds = (int?)Math.Max(0, Math.Round((durationSeconds - mediaSeconds) / speedMultiplier));
        progress = new("downloading", percent, downloadedBytes, totalBytes, speedBytesPerSecond, etaSeconds);
        return true;
    }

    private static bool TryParseClock(Match match, out double seconds)
    {
        seconds = 0;
        if (!int.TryParse(match.Groups["hours"].Value, NumberStyles.None, CultureInfo.InvariantCulture, out var hours) ||
            !int.TryParse(match.Groups["minutes"].Value, NumberStyles.None, CultureInfo.InvariantCulture, out var minutes) ||
            !double.TryParse(match.Groups["seconds"].Value, NumberStyles.Float, CultureInfo.InvariantCulture, out var clockSeconds))
            return false;
        seconds = hours * 3600d + minutes * 60d + clockSeconds;
        return double.IsFinite(seconds);
    }

    private double PositiveDouble(string key, double fallback)
    {
        var value = configuration.GetValue(key, fallback);
        return double.IsFinite(value) && value > 0 ? value : fallback;
    }

    private string GetDownloadStagingDirectory(string stagingKey)
    {
        var configuredRoot = configuration["Youtube:DownloadTempRoot"];
        var root = string.IsNullOrWhiteSpace(configuredRoot)
            ? Path.Combine(Path.GetTempPath(), "ClipForge", "downloads")
            : Path.IsPathRooted(configuredRoot)
                ? configuredRoot
                : Path.Combine(paths.RepositoryRoot, configuredRoot);
        root = Path.GetFullPath(root);
        if (string.IsNullOrWhiteSpace(stagingKey) || stagingKey is "." or ".." ||
            stagingKey.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 || stagingKey.Contains(Path.DirectorySeparatorChar) ||
            stagingKey.Contains(Path.AltDirectorySeparatorChar))
            throw new InvalidOperationException("Diretório de download inválido.");
        var staging = Path.GetFullPath(Path.Combine(root, stagingKey));
        var rootPrefix = root.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        if (!staging.StartsWith(rootPrefix, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Diretório temporário de download inválido.");
        return staging;
    }

    internal async Task<IReadOnlyList<string>> GetJavascriptRuntimeArgsAsync(CancellationToken ct)
    {
        var preferred = configuration["Youtube:JavascriptRuntime"]?.Trim().ToLowerInvariant();
        if (preferred is "deno" or "node")
        {
            var selected = await TryVersionAsync(new(preferred, []), ["--version"], ct);
            if (selected.Found) return ["--js-runtimes", preferred];
        }
        if ((await TryVersionAsync(new("deno", []), ["--version"], ct)).Found) return ["--js-runtimes", "deno"];
        if ((await TryVersionAsync(new("node", []), ["--version"], ct)).Found) return ["--js-runtimes", "node"];
        throw new InvalidOperationException("Nenhum runtime JavaScript compatível foi encontrado. Instale Deno 2+ (recomendado) ou Node.js.");
    }

    internal ToolInvocation GetInvocation()
    {
        var executable = configuration["Youtube:Executable"] ?? ".venv/Scripts/python.exe";
        if (!Path.IsPathRooted(executable) && (executable.Contains('/') || executable.Contains('\\')))
            executable = Path.GetFullPath(Path.Combine(paths.RepositoryRoot, executable));
        var usePythonModule = configuration.GetValue("Youtube:UsePythonModule", true);
        return new(executable, usePythonModule ? ["-m", "yt_dlp"] : []);
    }

    private async Task<(bool Found, string? Version)> TryVersionAsync(ToolInvocation invocation, IReadOnlyList<string> arguments, CancellationToken ct)
    {
        try
        {
            var result = await runner.RunAsync(invocation.Executable, invocation.Prefix.Concat(arguments), ct, paths.RepositoryRoot, TimeSpan.FromSeconds(10));
            var version = result.StandardOutput.Split('\n', StringSplitOptions.RemoveEmptyEntries).FirstOrDefault()?.Trim();
            return (true, version);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch { return (false, null); }
    }

    private static YoutubeVideoMetadata ParseMetadata(JsonElement root, string provider)
    {
        if (root.ValueKind != JsonValueKind.Object || root.TryGetProperty("entries", out _))
            throw new InvalidOperationException("O link precisa identificar um único vídeo.");
        var heights = root.TryGetProperty("formats", out var formats) && formats.ValueKind == JsonValueKind.Array
            ? formats.EnumerateArray()
                .Where(f => String(f, "vcodec") is { } codec && codec != "none")
                .Select(f => Int(f, "height")).Where(h => h is > 0).Select(h => h!.Value).Distinct().OrderDescending().ToArray()
            : [];
        return new(
            provider,
            String(root, "id") ?? throw new InvalidOperationException("Metadados sem identificador de vídeo."),
            String(root, "title") ?? "Vídeo importado", Double(root, "duration") ?? 0,
            String(root, "thumbnail"), String(root, "uploader") ?? String(root, "channel"),
            String(root, "uploader_id") ?? String(root, "channel_id"), String(root, "description"),
            String(root, "webpage_url") ?? String(root, "original_url") ?? "", String(root, "upload_date"),
            Long(root, "view_count"), String(root, "live_status"), heights,
            [DownloadQualities.Best, .. heights.Where(h => h is 2160 or 1440 or 1080 or 720 or 480 or 360).Select(h => $"{h}p")]);
    }

    private static string? String(JsonElement root, string name) => root.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String ? value.GetString() : null;
    private static long? Long(JsonElement root, string name) => root.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.Number && value.TryGetInt64(out var result) ? result : null;
    private static int? Int(JsonElement root, string name) => root.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out var result) ? result : null;
    private static double? Double(JsonElement root, string name) => root.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out var result) ? result : null;

    internal sealed record ToolInvocation(string Executable, IReadOnlyList<string> Prefix);
}

/// <summary>The part of a recording to download, in seconds of the recording.</summary>
public sealed record DownloadSection(double StartSeconds, double EndSeconds)
{
    public const double MinimumSeconds = 1;
    [System.Text.Json.Serialization.JsonIgnore] public double LengthSeconds => EndSeconds - StartSeconds;
    [System.Text.Json.Serialization.JsonIgnore] public string Argument => FormattableString.Invariant($"*{StartSeconds:0.###}-{EndSeconds:0.###}");
    /// <summary>Goes in the media id and in the file name: two intervals of one recording are two sources.</summary>
    [System.Text.Json.Serialization.JsonIgnore] public string Key => FormattableString.Invariant($"{StartSeconds:0.###}-{EndSeconds:0.###}s");

    /// <summary>Null when the request has no interval. <paramref name="duration"/> is zero when the platform does not say it.</summary>
    public static DownloadSection? From(double? start, double? end, double duration)
    {
        if (start is null && end is null) return null;
        if (start is not { } from || end is not { } to) throw new ArgumentException("Informe o início e o fim do intervalo, em segundos do vídeo.");
        if (!double.IsFinite(from) || !double.IsFinite(to) || from < 0 || to - from < MinimumSeconds)
            throw new ArgumentException("O intervalo precisa começar em zero ou depois e terminar pelo menos 1 segundo após o início.");
        if (duration > 0 && to > duration + .5) throw new ArgumentException(FormattableString.Invariant($"O intervalo termina depois do vídeo, que tem {duration:0.#} segundos."));
        return new(from, to);
    }
}

public static class DownloadQualities
{
    public const string Best = "best";
    public static readonly HashSet<string> All = new(StringComparer.OrdinalIgnoreCase) { Best, "2160p", "1440p", "1080p", "720p", "480p", "360p" };
}

public sealed record YoutubeVideoMetadata(string Provider, string Id, string Title, double DurationSeconds, string? ThumbnailUrl, string? Uploader,
    string? UploaderId, string? Description, string WebpageUrl, string? UploadDate, long? ViewCount, string? LiveStatus,
    IReadOnlyList<int> AvailableHeights, IReadOnlyList<string> AvailableQualities);

public sealed record DependencyStatus(string Name, bool Required, bool Installed, string? Version, string? Note, YtDlpHealth? Health = null);
public sealed record DownloadProgress(string Stage, double Percent, long? DownloadedBytes, long? TotalBytes, double? SpeedBytesPerSecond, int? EtaSeconds,
    DateTimeOffset? ActivityAt = null);

public sealed class DownloadProgressStore
{
    private readonly ConcurrentDictionary<Guid, DownloadProgress> _items = new();
    public DownloadProgress? Get(Guid jobId) => _items.GetValueOrDefault(jobId);
    public void Set(Guid jobId, DownloadProgress progress) =>
        _items[jobId] = progress with { ActivityAt = progress.ActivityAt ?? DateTimeOffset.UtcNow };
    public void Remove(Guid jobId) => _items.TryRemove(jobId, out _);
}

public sealed class DownloadCoordinator
{
    public SemaphoreSlim Gate { get; } = new(1, 1);
}
