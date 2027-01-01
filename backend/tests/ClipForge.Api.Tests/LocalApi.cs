using System.Collections.Concurrent;
using ClipForge.Api.Data;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.VerticalAds;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Http;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

/// <summary>
/// The whole API, as <c>Program.cs</c> puts it together, open once for every test class with <c>[Collection(LocalApi.Name)]</c>: all the areas, by real HTTP,
/// over a new database and an empty folder. It does no background work (a job that a request creates stays in the queue), starts no program and reaches
/// no network. The tests share the database, so each one makes its own rows and asks only about them.
/// </summary>
public sealed class LocalApi : IAsyncLifetime
{
    public const string Name = "A API inteira";

    /// <summary>Addresses that only exist here, for what no route of the API can be asked to do. They are out of <c>/api</c>, so they never pass for one of its routes.</summary>
    internal const string Fails = "/teste/falha", AnswersNothing = "/teste/nada", Refuses = "/teste/recusa";

    private readonly TempFolder folder = new("clipforge-api-");
    private WebApplication app = null!;

    /// <summary>By the address of this API. It sends no <c>Origin</c>, as an agent or a script.</summary>
    internal HttpClient Client { get; private set; } = null!;
    internal TestDatabase Database { get; private set; } = null!;
    internal IServiceProvider Services => app.Services;
    /// <summary>What ffprobe says of the file at this address, for a test that sends a video. Null, as it is left: no program answers.</summary>
    internal Func<string, Task<string>>? Ffprobe { get; set; }
    /// <summary>What the API wrote as an error in its log.</summary>
    internal ConcurrentQueue<string> Errors { get; } = new();

    public async Task InitializeAsync()
    {
        // Three folders down, as the real one is in the repository: what the API looks for beside it is looked for in this folder.
        var content = Directory.CreateDirectory(Path.Combine(folder.Path, "backend", "src", "ClipForge.Api")).FullName;
        var data = Path.Combine(folder.Path, "data");
        Database = TestDatabase.New(Path.Combine(data, "database", "clipforge.db"));
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = content, EnvironmentName = "Testing" });
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Logging.ClearProviders().AddProvider(new ErrorLog(Errors));
        builder.Configuration.AddInMemoryCollection(new Dictionary<string, string?> { ["Storage:DataRoot"] = data });
        var services = builder.Services;
        var own = services.Count;
        Program.Prepare(builder);
        foreach (var background in services.Skip(own).Where(added => added.ServiceType == typeof(IHostedService)).ToArray()) services.Remove(background);
        services.AddSingleton<IDbContextFactory<AppDbContext>>(Database);
        var nothing = new NothingRuns(this);
        services.AddSingleton<IExternalProcessRunner>(nothing).AddSingleton<IAnimationRendererProcess>(nothing).AddSingleton<IVerticalAdMusicRunner>(nothing);
        services.PostConfigureAll<HttpClientFactoryOptions>(options => options.HttpMessageHandlerBuilderActions.Add(client => client.PrimaryHandler = new NoNetwork()));

        app = builder.Build();
        Program.Assemble(app);
        app.MapGet(Fails, IResult () => throw new InvalidOperationException(@"segredo em C:\Users\alguem"));
        app.MapGet(AnswersNothing, () => Results.NotFound());
        app.MapGet(Refuses, () => ApiError.Result(StatusCodes.Status409Conflict, "test_refused", "Não.", issues: new[] { new { Path = "a" } }, more: new { ProjectId = 7, Expected = (string?)null }));
        await app.StartAsync();
        // By itself the client sends the body after one second without an answer. A test that asks for it to stay unsent would then depend on how busy
        // the machine is, so here it goes only when the server asks for it.
        Client = new HttpClient(new SocketsHttpHandler { Expect100ContinueTimeout = Timeout.InfiniteTimeSpan }) { BaseAddress = new Uri(app.Urls.Single()) };
        // Whoever asks first pays for what opens with the first request, the routes and the database: here, and not in the time of one of the tests.
        using var first = await Client.GetAsync("/api/projects");
        first.EnsureSuccessStatusCode();
    }

    public async Task DisposeAsync()
    {
        Client?.Dispose();
        if (app is not null) await app.DisposeAsync();
        folder.Dispose();
    }

    private sealed class NothingRuns(LocalApi api) : IExternalProcessRunner, IAnimationRendererProcess, IVerticalAdMusicRunner
    {
        private static ProcessFailedException Refused(string executable) => new(executable, new(1, "", "Nenhum programa abre na API dos testes."));

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            executable == "ffprobe" && api.Ffprobe is { } answer ? new(0, await answer(arguments.Last()), "") : throw Refused(executable);
        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) => throw Refused(executable);
        public Task<ProcessResult> RunPipedAsync(string executable, IEnumerable<string> arguments, Func<Stream, CancellationToken, Task>? write, Func<Stream, CancellationToken, Task>? read,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) => throw Refused(executable);
        public Task<int> RunAsync(string executable, IReadOnlyList<string> arguments, string workingDirectory, Action<string> stdout, Action<string> stderr, TimeSpan timeout, CancellationToken ct) => throw Refused(executable);
        public Task<VerticalAdMusicRunResult> RunAsync(VerticalAdMusicInvocation invocation, Action<string> onStandardOutput, CancellationToken ct) => throw Refused("music.py");
    }

    private sealed class NoNetwork : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct) => throw new HttpRequestException("A API dos testes não usa a rede.");
    }

    private sealed class ErrorLog(ConcurrentQueue<string> errors) : ILoggerProvider, ILogger
    {
        public ILogger CreateLogger(string category) => this;
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel level) => level >= LogLevel.Error;
        public void Log<TState>(LogLevel level, EventId id, TState state, Exception? error, Func<TState, Exception?, string> text)
        {
            if (IsEnabled(level)) errors.Enqueue($"{text(state, error)} {error}");
        }
        public void Dispose() { }
    }
}

[CollectionDefinition(LocalApi.Name)]
public sealed class LocalApiCollection : ICollectionFixture<LocalApi>;
