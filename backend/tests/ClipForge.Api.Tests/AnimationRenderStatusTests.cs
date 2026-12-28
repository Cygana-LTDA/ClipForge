using System.Data.Common;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Scheduling;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

/// <summary>What an agent that follows a render reads from the routes: why it waits and, at the end, what was done to the audio.</summary>
public sealed class AnimationRenderStatusTests(AnimationRenderStatusTests.Served served) : IClassFixture<AnimationRenderStatusTests.Served>
{
    /// <summary>One API for the file: opening it is most of the time of a test, and each one asks about its own job.</summary>
    public sealed class Served : IAsyncLifetime
    {
        internal ReadSignal Reads { get; } = new();
        internal AnimationSandbox Sandbox { get; }
        internal SchedulerSandbox Machine { get; } = new();
        internal MachineScheduler Scheduler { get; }
        internal WebApplication App { get; private set; } = null!;

        public Served() => (Scheduler, Sandbox) = (Machine.Create(), new(options => options.AddInterceptors(Reads)));

        public async Task InitializeAsync()
        {
            App = await StartAsync(Sandbox, Scheduler);
            using var client = new HttpClient { BaseAddress = new Uri(App.Urls.Single()) };
            using var warm = await client.GetAsync($"/api/animation/renders/{Guid.NewGuid()}");
        }

        public async Task DisposeAsync()
        {
            await App.DisposeAsync();
            Machine.Dispose();
            Sandbox.Dispose();
        }
    }

    /// <summary>Tells when the next query of the database was read to its end: a test then changes what the API has already seen,
    /// without guessing how long the first read takes.</summary>
    internal sealed class ReadSignal : DbCommandInterceptor
    {
        private volatile TaskCompletionSource? next;

        internal Task NextAsync() => (next = new(TaskCreationOptions.RunContinuationsAsynchronously)).Task;

        public override InterceptionResult DataReaderDisposing(DbCommand command, DataReaderDisposingEventData eventData, InterceptionResult result)
        {
            next?.TrySetResult();
            return result;
        }
    }

    private AnimationSandbox sandbox => served.Sandbox;

    [Fact]
    public async Task A_queued_render_says_why_it_waits()
    {
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        using var holder = await served.Scheduler.AcquireAsync(new MachineRequest("one", "outro trabalho"), default);
        using var giveUp = new CancellationTokenSource();
        var waiting = served.Machine.Create().AcquireAsync(new MachineRequest("one", JobWaitReasons.Describe(job.Kind, job.Id)), giveUp.Token);
        await SchedulerSandbox.WaitUntilAsync(() => JobWaitReasons.Read(served.Scheduler).GetValueOrDefault(job.Id)?.Contains("terminar", StringComparison.Ordinal) == true,
            "o motivo no bilhete", 10);
        const string expected = "Esperando outro trabalho terminar no computador.";
        string? Reason(JsonElement status) => status.GetProperty("job").GetProperty("waitReason").GetString();

        Assert.Equal(expected, Reason(await ReadAsync($"/api/animation/renders/{job.Id}")));
        await sandbox.SetStatusAsync(job.Id, JobStatus.Running);
        Assert.Null(Reason(await ReadAsync($"/api/animation/renders/{job.Id}")));

        await giveUp.CancelAsync();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => waiting);
    }

    [Fact]
    public async Task The_long_poll_answers_when_the_status_changes_and_says_why_it_waits()
    {
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        await sandbox.SetStatusAsync(job.Id, JobStatus.Running);
        var (other, otherRevision) = await sandbox.SavedAsync(30);
        await sandbox.SetStatusAsync((await sandbox.Renderer.CreateAsync(other.Id, otherRevision.Id, "draft", default)).Id, JobStatus.Running);
        var seen = served.Reads.NextAsync();
        var poll = ReadAsync($"/api/animation/renders/{job.Id}/wait?timeoutSeconds=20");
        await seen;

        await sandbox.SetStatusAsync(job.Id, JobStatus.Queued);

        var answer = (await poll).GetProperty("job");
        Assert.Equal("queued", answer.GetProperty("status").GetString());
        Assert.Equal("Esperando outro trabalho do ClipForge terminar.", answer.GetProperty("waitReason").GetString());
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task A_finished_render_answers_the_audio_report(bool withAudio)
    {
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        await sandbox.SetStatusAsync(job.Id, JobStatus.Running);
        await sandbox.Renderer.ProcessAsync(job.Id, default);
        await sandbox.SetStatusAsync(job.Id, JobStatus.Completed);
        if (withAudio)
        {
            var file = Path.Combine(sandbox.Store.RenderPath(job.Id), "result.json");
            var saved = JsonSerializer.Deserialize<AnimationRenderOutcome>(await File.ReadAllBytesAsync(file), JsonSerializerOptions.Web)!;
            await File.WriteAllBytesAsync(file, JsonSerializer.SerializeToUtf8Bytes(
                saved with { Audio = new AnimationMixReport(["narration", "music-ducked"], "linear", -21.5, -3.2, -14.1, -1.3) }, JsonSerializerOptions.Web));
        }

        var audio = (await ReadAsync($"/api/animation/renders/{job.Id}")).GetProperty("output").GetProperty("audio");

        if (!withAudio)
        {
            Assert.Equal(JsonValueKind.Null, audio.ValueKind);
            return;
        }
        Assert.Equal(["narration", "music-ducked"], audio.GetProperty("sources").EnumerateArray().Select(source => source.GetString()));
        Assert.Equal("linear", audio.GetProperty("normalization").GetString());
        Assert.Equal(-14.1, audio.GetProperty("outputIntegratedLufs").GetDouble());
    }

    private static async Task<WebApplication> StartAsync(AnimationSandbox sandbox, MachineScheduler scheduler)
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = sandbox.Folder, EnvironmentName = "Testing" });
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Logging.ClearProviders();
        var services = builder.Services;
        var own = services.Count;
        services.AddClipForgeServices(builder.Configuration, sandbox.Folder);
        foreach (var background in services.Skip(own).Where(added => added.ServiceType == typeof(IHostedService)).ToArray())
            services.Remove(background);
        services.RemoveAll<MachineScheduler>();
        services.AddSingleton(scheduler);
        services.AddSingleton<IDbContextFactory<AppDbContext>>(sandbox.Factory);
        services.AddSingleton(sandbox.Store);
        services.AddSingleton(sandbox.Renderer);
        services.AddSingleton(sandbox.Progress);
        var app = builder.Build();
        app.MapAnimation();
        await app.StartAsync();
        return app;
    }

    private async Task<JsonElement> ReadAsync(string route)
    {
        using var client = new HttpClient { BaseAddress = new Uri(served.App.Urls.Single()) };
        using var body = JsonDocument.Parse(await client.GetStringAsync(route));
        return body.RootElement.Clone();
    }
}
