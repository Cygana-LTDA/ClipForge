using System.ComponentModel;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Tests;

/// <summary>What the user reads when yt-dlp fails: a clear reason, never a local path nor the advice to use cookies.</summary>
public sealed class YtDlpFailureTests : IDisposable
{
    private const string Url = "https://youtu.be/YE7VzlLtp-4";
    private readonly string _root = Path.Combine(Path.GetTempPath(), "clipforge-ytdlp-" + Guid.NewGuid());
    private readonly RecordingLogger _log = new();

    public void Dispose()
    {
        if (Directory.Exists(_root)) Directory.Delete(_root, true);
    }

    private sealed record RealError(string Case, string Provider, string Kind, string Output);

    private static RealError[] RealErrors() => JsonSerializer.Deserialize<RealError[]>(
        File.ReadAllText(RepositoryRoot.PathOf("worker", "tests", "fixtures", "ytdlp-errors.json")), JsonSerializerOptions.Web)!;

    private static string Output(string name) => RealErrors().Single(error => error.Case == name).Output;

    [Fact]
    public void Real_errors_have_a_kind_and_a_message_without_paths_or_cookies()
    {
        Assert.All(RealErrors(), error =>
        {
            var failure = YtDlpFailures.From(Failed(error.Output), error.Provider);
            Assert.Equal((error.Case, error.Kind), (error.Case, failure.Kind.ToString().ToLowerInvariant()));
            Assert.Contains("Nada foi baixado", failure.Message);
            AssertSafe(failure.Message);
        });
    }

    [Fact]
    public void Another_failure_keeps_the_reason_the_site_gave()
    {
        Assert.EndsWith("“Private video. Sign in if you've been granted access to this video.”",
            YtDlpFailures.From(Failed(Output("private video")), MediaProviders.Youtube).Message);
        Assert.DoesNotContain("“", YtDlpFailures.From(Failed(Output("local path in the error")), MediaProviders.Youtube).Message);
    }

    [Theory]
    [InlineData("bot check, curly apostrophe", YtDlpFailures.RefusedMessage)]
    [InlineData("broken solver and only images", YtDlpFailures.OutdatedMessage)]
    public async Task A_failed_download_leaves_no_partial_and_logs_the_raw_error(string name, string message)
    {
        var attempts = 0;
        var youtube = Youtube(arguments =>
        {
            attempts++;
            var output = arguments[Array.IndexOf(arguments, "--output") + 1];
            File.WriteAllText(output.Replace("%(ext)s", "f137.mp4.part", StringComparison.Ordinal), "partial");
            throw Failed(Output(name));
        });
        var destination = Path.Combine(_root, "videos", "source.mp4");

        var failure = await Assert.ThrowsAsync<YtDlpException>(() => youtube.DownloadToFileAsync(Url, "720p", destination, _ => { }, default));

        Assert.Equal((message, 1), (failure.Message, attempts));
        Assert.Empty(Directory.EnumerateFiles(_root, "*", SearchOption.AllDirectories));
        Assert.Contains(Output(name), Assert.Single(_log.Lines));
    }

    [Fact]
    public async Task Metadata_says_why_and_asks_for_the_warnings_that_tell_it()
    {
        string[] sent = [];
        var youtube = Youtube(arguments => { sent = arguments; throw Failed(Output("only images")); });

        var failure = await Assert.ThrowsAsync<YtDlpException>(() => youtube.GetMetadataAsync(Url, default));

        Assert.Equal((YtDlpFailureKind.Outdated, YtDlpFailures.OutdatedMessage), (failure.Kind, failure.Message));
        Assert.DoesNotContain("--no-warnings", sent);
    }

    [Fact]
    public async Task A_missing_program_does_not_show_its_path()
    {
        var youtube = Youtube(_ => throw new Win32Exception(2, @"An error occurred trying to start process 'C:\Users\someone\.venv\Scripts\python.exe'"));
        Assert.Equal(YtDlpFailures.NotStartedMessage, (await Assert.ThrowsAsync<YtDlpException>(() => youtube.GetMetadataAsync(Url, default))).Message);
    }

    [Fact]
    public async Task A_refused_channel_shows_the_same_message()
    {
        var runner = new Runner(_ => throw Failed(Output("bot check, straight apostrophe")));
        var channels = new YoutubeChannelDiscoveryService(runner, Paths(), Settings(), null!, Youtube(runner), Options.Create(new DiscoveryOptions()));

        var failure = await Assert.ThrowsAsync<YtDlpException>(() => channels.PreviewAsync("https://www.youtube.com/@canal", false, 5, default));

        Assert.Equal(YtDlpFailures.RefusedMessage, failure.Message);
    }

    private static void AssertSafe(string message)
    {
        foreach (var word in new[] { "cookie", "python", "--", "\\", "://", ".venv", "Traceback" })
            Assert.DoesNotContain(word, message, StringComparison.OrdinalIgnoreCase);
    }

    private static ProcessFailedException Failed(string output) => new(@"C:\ClipForge\.venv\Scripts\python.exe", new(1, "", output));
    private AppPaths Paths() => new(Path.Combine(_root, "data"));
    private IConfiguration Settings() => new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
    {
        ["Youtube:Executable"] = "python",
        ["Youtube:DownloadTempRoot"] = Path.Combine(_root, "partials")
    }).Build();
    private YoutubeDownloadService Youtube(Func<string[], ProcessResult> ytDlp) => Youtube(new Runner(ytDlp));
    private YoutubeDownloadService Youtube(IExternalProcessRunner runner) => new(runner, Paths(), Settings(), _log);

    private sealed class Runner(Func<string[], ProcessResult> ytDlp) : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            executable == "python" ? Task.FromResult(ytDlp([.. arguments])) : Task.FromResult(new ProcessResult(0, "runtime", ""));

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            RunAsync(executable, arguments, ct, workingDirectory, timeout);
    }

    private sealed class RecordingLogger : ILogger<YoutubeDownloadService>
    {
        public List<string> Lines { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter) =>
            Lines.Add(formatter(state, exception));
    }
}
