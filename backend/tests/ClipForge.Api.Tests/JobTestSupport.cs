using System.Reflection;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using Microsoft.AspNetCore.Builder;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// A theory over the kinds of job whose giving up and asking again it proves with <see cref="JobTestSupport.AskAgainAsync"/>. It is in the class that has what the
/// kind needs, so a change in one area calls only its own, and JobDefinitionTests counts the kinds and fails when one is in none.
/// </summary>
[AttributeUsage(AttributeTargets.Method)]
internal sealed class AsksAgainAttribute(params string[] kinds) : Xunit.Sdk.DataAttribute
{
    internal IReadOnlyList<string> Kinds => kinds;

    /// <summary>One case with all the kinds, for who shares what is slow to make.</summary>
    public bool Together { get; init; }

    public override IEnumerable<object[]> GetData(MethodInfo test) => Together ? [[kinds]] : kinds.Select(kind => new object[] { kind });
}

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
    internal static Task FinishAsync(AnimationSandbox sandbox, Job job, Func<JobQueue, AppDbContext, CancellationToken, Task> work) =>
        FinishAsync(sandbox.Factory, sandbox.Progress, job.Kind, job.Id, work);

    private static async Task FinishAsync(IDbContextFactory<AppDbContext> factory, DownloadProgressStore progress, string kind, Guid jobId, Func<JobQueue, AppDbContext, CancellationToken, Task> work)
    {
        JobQueue? queue = null;
        var finished = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        // The turn reads the document of the job, which these have not, and what comes after the work is looked for in the database of the program.
        var definition = ByKind.Value[kind] with { TurnAsync = null, FollowUpsAsync = null, RunAsync = (db, _, ct) => work(queue!, db, ct) };
        queue = Queue(factory, progress, definition);
        queue.StageHook = (stage, id) =>
        {
            if (stage == JobQueueStage.Finished && id == jobId) finished.TrySetResult();
            return Task.CompletedTask;
        };
        await queue.StartAsync(default);
        try { await finished.Task.WaitAsync(TimeSpan.FromSeconds(15)); }
        finally { await queue.StopAsync(default); }
    }

    /// <summary>The user gives it up, before its turn or in the middle of the work.</summary>
    internal static async Task CancelAsync(AnimationSandbox sandbox, Job job, bool running)
    {
        if (!running) await Queue(sandbox.Factory, sandbox.Progress, ByKind.Value[job.Kind]).CancelAsync(job.Id, default);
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
        var queue = Queue(sandbox.Factory, sandbox.Progress, ByKind.Value[kind] with { TurnAsync = null, RunAsync = (_, _, ct) => Task.Delay(Timeout.Infinite, ct) });
        await queue.StartAsync(default);
        await queue.StopAsync(default);
    }

    /// <summary>
    /// The user asks for something, gives it up before its turn, asks again, gives up in the middle and asks once more while that one stops. Who asks again never gets the job
    /// that was given up, and the last one is done. Each kind has a test that calls this, marked with <see cref="AsksAgainAttribute"/>.
    /// </summary>
    /// <param name="ask">Asks as the program does and says which job answers. Each call is a new request.</param>
    /// <param name="stopping">For a kind that would write the same files as the one that stops: what it says to who asks meanwhile. Null when it makes another job at once.</param>
    /// <param name="waiting">What has to be true while the last one waits and the one before it is gone.</param>
    internal static async Task AskAgainAsync(string kind, IDbContextFactory<AppDbContext> factory, Func<Task<Guid>> ask, string? stopping = null, Func<Task>? waiting = null)
    {
        var progress = new DownloadProgressStore();
        var first = await ask();
        await Queue(factory, progress, ByKind.Value[kind]).CancelAsync(first, default);
        var second = await ask();
        var (third, said) = (Guid.Empty, (string?)null);
        await FinishAsync(factory, progress, kind, second, async (queue, _, ct) =>
        {
            await queue.CancelAsync(second, default);
            try { third = await ask(); }
            catch (Exception refused) { said = refused.Message; }
            ct.ThrowIfCancellationRequested();
        });
        if (stopping is null) Assert.Null(said);
        else Assert.Contains(stopping, said);
        if (third == Guid.Empty) third = await ask();
        Assert.Equal(3, new[] { first, second, third }.Distinct().Count());
        Assert.Equal([JobStatus.Cancelled, JobStatus.Cancelled, JobStatus.Queued], [await StatusAsync(first), await StatusAsync(second), await StatusAsync(third)]);
        if (waiting is not null) await waiting();
        await FinishAsync(factory, progress, kind, third, (_, _, _) => Task.CompletedTask);
        Assert.Equal(JobStatus.Completed, await StatusAsync(third));

        async Task<string> StatusAsync(Guid id)
        {
            await using var db = await factory.CreateDbContextAsync();
            var job = await db.Jobs.AsNoTracking().SingleAsync(job => job.Id == id);
            Assert.Equal(kind, job.Kind);
            return job.Status;
        }
    }

    private static JobQueue Queue(IDbContextFactory<AppDbContext> factory, DownloadProgressStore progress, JobDefinition definition) =>
        new(factory, [definition], progress, new ConfigurationBuilder().Build(), NullLogger<JobQueue>.Instance);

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
