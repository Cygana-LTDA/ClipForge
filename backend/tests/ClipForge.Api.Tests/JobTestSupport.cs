using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>What the program itself says of each kind of job, so that no test writes a lane or a weight of its own.</summary>
internal static class JobTestSupport
{
    private static readonly Lazy<IServiceProvider> Program = new(() =>
    {
        // Under the folder of the process, that is deleted when it ends: nothing here opens the database or starts background work.
        var root = Directory.CreateDirectory(Path.Combine(SchedulerTestEnvironment.Root, "jobs")).FullName;
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = root, EnvironmentName = "Testing" });
        builder.Logging.ClearProviders();
        builder.Services.AddClipForgeServices(builder.Configuration, root);
        return builder.Build().Services;
    });

    private static readonly Lazy<Dictionary<string, JobDefinition>> ByKind = new(() => Program.Value.GetServices<JobDefinition>().ToDictionary(job => job.Kind));

    internal static IReadOnlyCollection<JobDefinition> All => ByKind.Value.Values;

    /// <summary>Its folders are under the folder of the process too, so a cleaning of the program may really delete.</summary>
    internal static T Service<T>() where T : notnull => Program.Value.GetRequiredService<T>();

    /// <summary>What the program says of the kind, with a work that the test chooses. Returns when the queue has let the job go.</summary>
    internal static async Task FinishAsync(AnimationSandbox sandbox, Job job, Func<JobQueue, AppDbContext, CancellationToken, Task> work)
    {
        JobQueue? queue = null;
        var finished = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        // The turn reads the document of the job, which these have not.
        var definition = ByKind.Value[job.Kind] with { TurnAsync = null, RunAsync = (db, _, ct) => work(queue!, db, ct) };
        queue = Queue(sandbox, definition);
        queue.StageHook = (stage, id) =>
        {
            if (stage == JobQueueStage.Finished && id == job.Id) finished.TrySetResult();
            return Task.CompletedTask;
        };
        await queue.StartAsync(default);
        try { await finished.Task.WaitAsync(TimeSpan.FromSeconds(15)); }
        finally { await queue.StopAsync(default); }
    }

    /// <summary>The user gives it up, before its turn or in the middle of the work.</summary>
    internal static async Task CancelAsync(AnimationSandbox sandbox, Job job, bool running)
    {
        if (!running) await Queue(sandbox, ByKind.Value[job.Kind]).CancelAsync(job.Id, default);
        else await FinishAsync(sandbox, job, async (queue, _, ct) =>
        {
            await queue.CancelAsync(job.Id, default);
            ct.ThrowIfCancellationRequested();
        });
    }

    /// <summary>The user gives it up in the middle of a work that already holds its rows, with something else saved meanwhile.</summary>
    internal static Task CancelAsync(AnimationSandbox sandbox, Job job, Func<AppDbContext, Task> begun) => FinishAsync(sandbox, job, async (queue, db, ct) =>
    {
        await begun(db);
        await queue.CancelAsync(job.Id, default);
        ct.ThrowIfCancellationRequested();
    });

    /// <summary>The program opens and closes, with a work of the kind that does nothing.</summary>
    internal static async Task StartAsync(AnimationSandbox sandbox, string kind)
    {
        var queue = Queue(sandbox, ByKind.Value[kind] with { TurnAsync = null, RunAsync = (_, _, ct) => Task.Delay(Timeout.Infinite, ct) });
        await queue.StartAsync(default);
        await queue.StopAsync(default);
    }

    private static JobQueue Queue(AnimationSandbox sandbox, JobDefinition definition) =>
        new(sandbox.Factory, [definition], sandbox.Progress, new ConfigurationBuilder().Build(), NullLogger<JobQueue>.Instance);

    internal static Task<IDisposable> AcquireAsync(this HeavyWorkGate gate, string kind, CancellationToken ct, string? description = null, JobTurn? asked = null) =>
        gate.AcquireAsync(ByKind.Value[kind].Demand, ct, description, asked);

    /// <param name="configuration">For the kinds whose turn depends on it.</param>
    internal static Task<JobTurn> TurnAsync(AppDbContext db, Job job, IConfiguration? configuration = null)
    {
        var narration = Program.Value.GetRequiredService<NarrationService>();
        var definition = configuration is null ? ByKind.Value[job.Kind] : job.Kind switch
        {
            JobKinds.Transcribe => ActivatorUtilities.CreateInstance<TranscriptionJobRunner>(Program.Value, configuration).Definition,
            JobKinds.NarrationTranscribe => NarrationJobs.Transcribe(narration, configuration),
            JobKinds.NarrationTestTranscribe => NarrationJobs.TestTranscribe(narration, configuration),
            _ => throw new ArgumentException($"A vez de {job.Kind} não depende da configuração.")
        };
        return definition.TurnAsync!(db, job, default);
    }
}
