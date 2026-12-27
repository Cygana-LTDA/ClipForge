using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>The daily check of YouTube and what a real download tells about it. Nothing here reaches the network.</summary>
public sealed class YtDlpHealthTests : IDisposable
{
    private const string Url = "https://youtu.be/YE7VzlLtp-4";
    private const string BrokenSolver = "WARNING: Only images are available for download. use --list-formats to see them\nERROR: [youtube] YE7VzlLtp-4: Requested format is not available";
    private readonly string _root = Path.Combine(Path.GetTempPath(), "clipforge-health-" + Guid.NewGuid());
    private readonly AppPaths _paths;
    private readonly YtDlpHealthStore _store;
    private readonly Runner _runner = new();
    private readonly Clock _clock = new();
    private readonly Dictionary<string, string?> _settings = new()
    {
        ["Youtube:Executable"] = "python",
        ["Youtube:HealthCheck:StartupDelaySeconds"] = "0"
    };

    public YtDlpHealthTests()
    {
        _paths = new(Path.Combine(_root, "data"));
        _store = new(_paths);
        _settings["Youtube:DownloadTempRoot"] = Path.Combine(_root, "partials");
        Directory.CreateDirectory(Path.Combine(_root, "worker", "youtube"));
        File.WriteAllText(Path.Combine(_root, "worker", "youtube", "health.py"), "");
    }

    public void Dispose() => Directory.Delete(_root, true);

    [Fact]
    public async Task It_asks_once_a_day_even_when_the_check_breaks()
    {
        var monitor = Monitor();
        Assert.True(await monitor.CheckIfDueAsync(default));
        Assert.Equal(YtDlpHealthStatus.Working, _store.Read()!.Status);
        _clock.Now += TimeSpan.FromHours(23);
        Assert.False(await monitor.CheckIfDueAsync(default));

        _clock.Now += TimeSpan.FromHours(1);
        _runner.Check = _ => throw new ProcessFailedException("python", new(2, "", "Traceback"));
        await Assert.ThrowsAsync<ProcessFailedException>(() => monitor.CheckIfDueAsync(default));
        // Another monitor is the API opened again.
        Assert.False(await Monitor().CheckIfDueAsync(default));
        Assert.Equal((YtDlpHealthStatus.Working, 2), (_store.Read()!.Status, _runner.Checks.Count));
    }

    [Fact]
    public async Task The_check_gets_the_program_the_api_uses_and_nothing_about_the_user()
    {
        await Monitor().CheckIfDueAsync(default);
        Assert.Equal([Path.Combine(_root, "worker", "youtube", "health.py"), "--exit-zero", "--state", _store.FilePath,
            "--python", "python", "--js-runtime", "deno"], Assert.Single(_runner.Checks));
    }

    [Fact]
    public async Task It_can_be_turned_off_and_opening_the_api_does_not_wait_for_it()
    {
        _settings["Youtube:HealthCheck:Enabled"] = "false";
        using (var off = Monitor())
        {
            await off.StartAsync(default);
            await off.ExecuteTask!;
        }
        Assert.Empty(_runner.Checks);

        _settings["Youtube:HealthCheck:Enabled"] = "true";
        _settings["Youtube:HealthCheck:StartupDelaySeconds"] = "120";
        using var waiting = Monitor();
        await waiting.StartAsync(default);
        await waiting.StopAsync(default);
        Assert.Empty(_runner.Checks);
    }

    [Fact]
    public async Task A_real_download_changes_the_status_at_once()
    {
        var youtube = Youtube();
        _store.Update(_ => new(YtDlpHealthStatus.Working, "ok", CheckedAt: _clock.Now, InstalledVersion: "2026.12.12"));
        _runner.Download = _ => throw new ProcessFailedException("python", new(1, "", BrokenSolver));
        await Assert.ThrowsAsync<YtDlpException>(() => Download(youtube));
        var broken = _store.Read()!;
        Assert.Equal((YtDlpHealthStatus.Outdated, "2026.12.12", _clock.Now), (broken.Status, broken.InstalledVersion, broken.CheckedAt));

        // A refusal is not a defect and does not hide one.
        _runner.Download = _ => throw new ProcessFailedException("python", new(1, "", "ERROR: [youtube] a: Sign in to confirm you're not a bot."));
        await Assert.ThrowsAsync<YtDlpException>(() => Download(youtube));
        Assert.Equal(broken, _store.Read());

        _runner.Download = output => { File.WriteAllText(output, "video"); return new(0, "", ""); };
        await Download(youtube);
        Assert.Equal(YtDlpHealthStatus.Working, _store.Read()!.Status);
        _runner.Download = output => { File.WriteAllText(output, "video"); return new(0, "", "WARNING: [youtube] a: n challenge solving failed: Some formats may be missing"); };
        await Download(youtube);
        Assert.Equal(YtDlpHealthStatus.Outdated, _store.Read()!.Status);
    }

    [Fact]
    public async Task The_diagnosis_shows_the_last_result_and_forgets_it_when_the_version_changes()
    {
        async Task<DependencyStatus> Diagnosis() => (await Youtube().CheckDependenciesAsync(default)).Single(item => item.Name == "yt-dlp");
        Assert.Equal(("O YouTube ainda não foi verificado.", null), ((await Diagnosis()).Note, (await Diagnosis()).Health));

        _store.Update(_ => new(YtDlpHealthStatus.Outdated, "Desatualizado.", _clock.Now, _clock.Now, "2026.12.12", "2026.12.12", "2027.1.3", "Já existe outro."));
        var known = await Diagnosis();
        Assert.StartsWith("Desatualizado. Já existe outro. Visto em ", known.Note);
        Assert.Equal(YtDlpHealthStatus.Outdated, known.Health!.Status);

        _runner.Version = "2027.01.03";
        var updated = await Diagnosis();
        Assert.Equal((YtDlpHealthStatus.Unknown, "2027.01.03"), (updated.Health!.Status, updated.Health.InstalledVersion));

        File.WriteAllText(_store.FilePath, "{ damaged");
        Assert.Null((await Diagnosis()).Health);
    }

    /// <summary>The same examples as <c>scripts/tests/test_ffmpeg_version.py</c>: the setup and the application say the same.</summary>
    [Fact]
    public async Task Another_FFmpeg_is_a_warning_with_both_versions_and_never_a_missing_program()
    {
        var examples = JsonNode.Parse(File.ReadAllText(RepositoryRoot.PathOf("scripts", "tests", "ffmpeg-versions.json")))!;
        _settings["Ffmpeg:TestedVersion"] = (string)examples["tested"]!;
        foreach (var example in examples["cases"]!.AsArray())
        {
            _runner.Version = (string)example!["line"]!;
            var found = await Youtube().CheckDependenciesAsync(default);
            foreach (var program in new[] { "FFmpeg", "ffprobe" })
            {
                var status = found.Single(item => item.Name == program);
                Assert.Equal((true, _runner.Version, ((string?)example["says"])?.Replace("PROGRAMA", program)), (status.Installed, status.Version, status.Note));
            }
        }
    }

    [Fact]
    public void The_tested_FFmpeg_is_written_in_the_settings_of_the_application()
    {
        var settings = new ConfigurationBuilder().AddJsonFile(RepositoryRoot.PathOf("backend", "src", "ClipForge.Api", "appsettings.json")).Build();
        Assert.Matches(@"^\d+(\.\d+)+$", settings["Ffmpeg:TestedVersion"]);
    }

    private int _files;
    private Task<string> Download(YoutubeDownloadService youtube) =>
        youtube.DownloadToFileAsync(Url, "720p", Path.Combine(_root, "videos", $"{_files++}.mp4"), _ => { }, default);

    private IConfiguration Settings() => new ConfigurationBuilder().AddInMemoryCollection(_settings).Build();
    private YoutubeDownloadService Youtube() => new(_runner, _paths, Settings(), null, _store);
    private YtDlpHealthMonitor Monitor() => new(_store, Youtube(), _runner, _paths, Settings(), _clock, NullLogger<YtDlpHealthMonitor>.Instance);

    private sealed class Clock : TimeProvider
    {
        public DateTimeOffset Now { get; set; } = new(2026, 12, 25, 12, 0, 0, TimeSpan.Zero);
        public override DateTimeOffset GetUtcNow() => Now;
    }

    /// <summary>Answers as the runtime, as yt-dlp and as health.py, which writes its result in the file it is given.</summary>
    private sealed class Runner : IExternalProcessRunner
    {
        public List<string[]> Checks { get; } = [];
        public string Version { get; set; } = "2026.12.12";
        public Func<string, ProcessResult> Download { get; set; } = _ => new(0, "", "");
        public Action<string> Check { get; set; } = file => File.WriteAllText(file, JsonSerializer.Serialize(new
        {
            status = "working",
            message = "ok",
            checkedAt = "2026-12-25T12:00:00+00:00"
        }));

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            string[] sent = [.. arguments];
            if (!sent.Contains("--state")) return Task.FromResult(new ProcessResult(0, Version + "\n", ""));
            Checks.Add(sent);
            Check(sent[Array.IndexOf(sent, "--state") + 1]);
            return Task.FromResult(new ProcessResult(0, "", ""));
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            string[] sent = [.. arguments];
            return Task.FromResult(Download(sent[Array.IndexOf(sent, "--output") + 1].Replace("%(ext)s", "mp4", StringComparison.Ordinal)));
        }
    }
}
