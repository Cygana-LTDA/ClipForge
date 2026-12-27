using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Scheduling;
using ClipForge.Core.Animation;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

/// <summary>
/// The lint in the queue of the machine (docs/index.html#animacao-lint): asked on its own or as the first step of a delivery,
/// never inside the HTTP request. The renderer is simulated.
/// </summary>
public sealed class AnimationLintQueueTests : IClassFixture<AnimationLintQueueTests.Started>, IDisposable
{
    /// <summary>The first database, saved revision and job of the process, made once for the file: opening them costs more than a
    /// second and is not what the tests check. Each test still has its own sandbox.</summary>
    public sealed class Started
    {
        public Started()
        {
            using var sandbox = new AnimationSandbox();
            var (project, revision) = sandbox.SavedAsync(30).GetAwaiter().GetResult();
            sandbox.Processes.Renderer = Answer([]);
            var job = sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default).GetAwaiter().GetResult();
            // The queue too: starting it for the first time doubled the time of whichever test did it.
            var queue = AnimationRenderingTests.Queue(sandbox);
            queue.StartAsync(default).GetAwaiter().GetResult();
            try { Assert.Equal(JobStatus.Completed, AnimationRenderingTests.WaitForStatusAsync(sandbox, job.Id).GetAwaiter().GetResult()); }
            finally { queue.StopAsync(default).GetAwaiter().GetResult(); }
        }
    }

    private const string SafeAreaError = """
        [{"severity":"error","code":"lint.safe_area.minimum","path":"/scenes/0/props/title","message":"Texto fora da área mínima.","frame":10}]
        """;
    private static readonly TimeSpan Wait = TimeSpan.FromSeconds(15);

    private readonly AnimationSandbox sandbox = new();
    private readonly List<string> profiles = [];

    public void Dispose() => sandbox.Dispose();

    /// <summary>A renderer that writes down the profiles it ran and gives the lint these issues.</summary>
    private void Renderer(string issues = "[]", Func<string, CancellationToken, Task>? before = null) =>
        sandbox.Processes.Renderer = Answer(profiles, issues, before);

    private static FakeAnimationProcesses.RendererBehavior Answer(List<string> profiles, string issues = "[]",
        Func<string, CancellationToken, Task>? before = null) =>
        async (input, stdout, stderr, ct) =>
        {
            var profile = input["profile"]!.GetValue<string>();
            lock (profiles) profiles.Add(profile);
            if (before is not null) await before(profile, ct);
            if (profile != "lint") return await FakeAnimationProcesses.CompleteAsync(input, stdout, stderr, ct);
            await FakeAnimationProcesses.WriteLintAsync(input, stdout, issues, ct);
            stdout("{\"event\":\"result\",\"status\":\"completed\",\"profile\":\"lint\"}");
            return 0;
        };

    private async Task<Job> JobAsync(Guid id)
    {
        await using var db = sandbox.Factory.CreateDbContext();
        return await db.Jobs.AsNoTracking().SingleAsync(job => job.Id == id);
    }

    [Fact]
    public async Task A_delivery_lints_in_the_small_turn_and_renders_in_the_whole_one()
    {
        using var machine = new SchedulerSandbox();
        var scheduler = machine.Create(MachineProfile.SafeDefault with { CpuSlots = 2 }, SchedulerSandbox.RealTable());
        var (project, revision) = await sandbox.SavedAsync(30);
        var turns = new List<(string Profile, string Kind, int Slots, string? Stage)>();
        var job = Guid.Empty;
        Renderer(before: (profile, _) =>
        {
            var side = machine.ReadSidecars().Single(item => item.GetProperty("state").GetString() == "running");
            turns.Add((profile, side.GetProperty("kind").GetString()!, side.GetProperty("slots").GetArrayLength(), sandbox.Progress.Get(job)?.Stage));
            return Task.CompletedTask;
        });

        var created = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        job = created.Id;
        Assert.Equal((JobKinds.AnimationRender, JobStatus.Queued), (created.Kind, created.Status));
        Assert.Empty(profiles); // the request started no browser
        Assert.True((await sandbox.Renderer.GetStatusAsync(job, default))!.LintPending);

        var queue = AnimationRenderingTests.Queue(sandbox, scheduler);
        await queue.StartAsync(default); // finds the saved job, as after a restart
        try
        {
            Assert.Equal(JobStatus.Completed, await AnimationRenderingTests.WaitForStatusAsync(sandbox, job));
        }
        finally { await queue.StopAsync(default); }

        // One CPU slot and the GPU for the lint; every slot for the render.
        Assert.Equal([("lint", "animation-lint", 2, "lint"), ("delivery", "animation-render", 3, "preparing")], turns);
        var status = (await sandbox.Renderer.GetStatusAsync(job, default))!;
        Assert.NotNull(status.Output);
        Assert.Equal((false, 0, false), (status.Lint!.Blocking, status.Lint.Errors, status.LintPending));
        Assert.Equal(job, (await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default)).Id);
        Assert.Contains("\"lint\"", (await JobAsync(job)).StageTimingsJson);
    }

    [Fact]
    public async Task The_lint_of_a_delivery_waits_for_the_other_lint_and_not_in_the_way_of_the_renders()
    {
        var release = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        Renderer(before: (profile, ct) => profile == "lint" ? release.Task.WaitAsync(ct) : Task.CompletedTask);
        var (project, revision) = await sandbox.SavedAsync(30);
        var lint = (await sandbox.Renderer.RequestLintAsync(project.Id, revision.Id, default)).Job!;
        (project, revision) = await sandbox.SavedAsync(40);
        var delivery = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        // The last to arrive, in the lane of the renders: it only gets there first if the delivery is not in it.
        var after = Job.Create("depois");
        after.CreatedAt = delivery.CreatedAt.AddSeconds(1);
        await using (var db = sandbox.Factory.CreateDbContext()) { db.Add(after); await db.SaveChangesAsync(); }
        var queue = AnimationRenderingTests.Queue(sandbox, null, new JobDefinition(after.Kind, AnimationJobs.Render(sandbox.Renderer).Lane, (_, _, _) => Task.CompletedTask));
        var started = new System.Collections.Concurrent.ConcurrentQueue<Guid>();
        queue.StageHook = (stage, id) =>
        {
            if (stage == JobQueueStage.BeforeClaim) started.Enqueue(id);
            return Task.CompletedTask;
        };
        await queue.StartAsync(default);
        try
        {
            Assert.Equal(JobStatus.Completed, await AnimationRenderingTests.WaitForStatusAsync(sandbox, after.Id));
            Assert.DoesNotContain(delivery.Id, started);
            release.SetResult();
            Assert.Equal(JobStatus.Completed, await AnimationRenderingTests.WaitForStatusAsync(sandbox, delivery.Id));
        }
        finally { await queue.StopAsync(default); }
        Assert.Equal(["lint", "lint", "delivery"], profiles);
        Assert.Equal(JobStatus.Completed, (await JobAsync(lint.Id)).Status);
    }

    [Fact]
    public async Task A_delivery_with_lint_errors_fails_before_the_render_and_keeps_the_issues()
    {
        var (project, revision) = await sandbox.SavedAsync(30);
        Renderer(SafeAreaError);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        var queue = AnimationRenderingTests.Queue(sandbox);
        await queue.StartAsync(default);
        try { Assert.Equal(JobStatus.Failed, await AnimationRenderingTests.WaitForStatusAsync(sandbox, job.Id)); }
        finally { await queue.StopAsync(default); }

        Assert.Equal(["lint"], profiles);
        sandbox.Write("animation/src/lint/math.ts", "export const MIN_TEXT_PX = 30;"); // the issues stay with the job when the rules change
        var status = (await sandbox.Renderer.GetStatusAsync(job.Id, default))!;
        Assert.Equal("animation.lint_blocking", status.Failure!.Code);
        Assert.StartsWith("animation.lint_blocking: ", status.Job.ErrorMessage);
        Assert.Equal(("lint.safe_area.minimum", 10), (Assert.Single(status.Lint!.Issues).Code, status.Lint.Issues[0].Frame));

        // The API died between the result of the lint and the end of the job: it is refused again, not rendered.
        var error = await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.ProcessAsync(job.Id, default));
        Assert.Equal("animation.lint_blocking", error.Failure.Code);
        Assert.Equal(["lint"], profiles);
    }

    [Fact]
    public async Task A_lint_is_a_saved_job_shared_by_who_asks_and_the_result_is_read_from_the_cache()
    {
        var (project, revision) = await sandbox.SavedAsync(30);
        Renderer(SafeAreaError);
        var (none, job) = await sandbox.Renderer.RequestLintAsync(project.Id, revision.Id, default);
        Assert.Null(none);
        Assert.Equal((JobKinds.AnimationLint, JobStatus.Queued), (job!.Kind, (await JobAsync(job.Id)).Status));
        Assert.Equal(job.Id, (await sandbox.Renderer.RequestLintAsync(project.Id, revision.Id, default)).Job!.Id);
        Assert.Equal(job.Id, (await sandbox.Renderer.RevisionJobsAsync(project.Id, revision.Id, default))["lint"]);
        var delivery = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        Assert.Empty(profiles);

        var queue = AnimationRenderingTests.Queue(sandbox);
        await queue.StartAsync(default);
        try
        {
            Assert.Equal(JobStatus.Completed, await AnimationRenderingTests.WaitForStatusAsync(sandbox, job.Id));
            Assert.Equal(JobStatus.Failed, await AnimationRenderingTests.WaitForStatusAsync(sandbox, delivery.Id));
        }
        finally { await queue.StopAsync(default); }

        Assert.Equal(["lint"], profiles); // the delivery read the result of the other job
        var status = (await sandbox.Renderer.GetStatusAsync(job.Id, default))!;
        Assert.Equal(("lint", true), (status.Profile, status.Lint!.Blocking)); // errors are a result, not a failed lint
        Assert.Null(status.Output);
        var (report, again) = await sandbox.Renderer.RequestLintAsync(project.Id, revision.Id, default);
        Assert.Null(again);
        Assert.Equal((1, "lint.safe_area.minimum"), (report!.Errors, report.Issues[0].Code));
    }

    [Fact]
    public async Task Cancelling_a_delivery_in_the_lint_never_starts_the_render()
    {
        var (project, revision) = await sandbox.SavedAsync(30);
        var linting = new TaskCompletionSource();
        Renderer(before: async (_, ct) =>
        {
            linting.TrySetResult();
            await Task.Delay(Timeout.Infinite, ct);
        });
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        await CancelledAsync(job.Id, async queue =>
        {
            await linting.Task.WaitAsync(Wait);
            await queue.CancelAsync(job.Id, default);
        });
    }

    [Fact]
    public async Task Cancelling_a_delivery_right_after_the_lint_never_starts_the_render()
    {
        // The job is back in the queue and nobody holds it.
        var (project, revision) = await sandbox.SavedAsync(30);
        Renderer();
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        var cancelled = new TaskCompletionSource();
        await CancelledAsync(job.Id, _ => cancelled.Task.WaitAsync(Wait), queue => queue.StageHook = async (stage, id) =>
        {
            if (stage != JobQueueStage.Finished || cancelled.Task.IsCompleted) return;
            Assert.Equal(JobStatus.Queued, (await JobAsync(id)).Status);
            await queue.CancelAsync(id, default);
            cancelled.SetResult();
        });
    }

    private async Task CancelledAsync(Guid id, Func<JobQueue, Task> cancel, Action<JobQueue>? prepare = null)
    {
        var queue = AnimationRenderingTests.Queue(sandbox);
        prepare?.Invoke(queue);
        await queue.StartAsync(default);
        try
        {
            await cancel(queue);
            Assert.Equal(JobStatus.Cancelled, await AnimationRenderingTests.WaitForStatusAsync(sandbox, id));
        }
        finally { await queue.StopAsync(default); }

        Assert.Equal(["lint"], profiles);
        Assert.Null(sandbox.Progress.Get(id));
        Assert.Empty(Directory.Exists(sandbox.Store.ScratchRoot) ? Directory.GetDirectories(sandbox.Store.ScratchRoot) : []);
    }

    [Fact]
    public async Task A_cancel_during_the_step_that_already_finished_still_wins()
    {
        // The worker gets the signal while the row is still running, and the lint ends anyway.
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        var queue = AnimationRenderingTests.Queue(sandbox);
        Task? cancel = null;
        Renderer(before: async (_, _) =>
        {
            cancel ??= queue.CancelAsync(job.Id, default);
            await cancel;
        });
        await queue.StartAsync(default);
        try { Assert.Equal(JobStatus.Cancelled, await AnimationRenderingTests.WaitForStatusAsync(sandbox, job.Id)); }
        finally { await queue.StopAsync(default); }
        Assert.Equal(["lint"], profiles);
    }

    [Fact]
    public async Task A_restart_after_the_lint_goes_straight_to_the_render()
    {
        var (project, revision) = await sandbox.SavedAsync(30);
        Renderer();
        var linted = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        await sandbox.Renderer.ProcessLintAsync(linted.Id, default);
        await sandbox.SetStatusAsync(linted.Id, JobStatus.Running); // the API stopped here

        await RunToCompletionAsync(linted.Id);
        Assert.Equal(["lint", "delivery"], profiles);
    }

    [Fact]
    public async Task A_job_of_the_older_version_goes_straight_to_the_render()
    {
        var (project, revision) = await sandbox.SavedAsync(45);
        Renderer();
        var old = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        var request = Path.Combine(sandbox.Store.RenderPath(old.Id), "request.json");
        var node = System.Text.Json.Nodes.JsonNode.Parse(await File.ReadAllTextAsync(request))!.AsObject();
        Assert.True(node.Remove("lintFirst")); // its lint had passed before the job existed
        await File.WriteAllTextAsync(request, node.ToJsonString());

        await RunToCompletionAsync(old.Id);
        Assert.Equal(["delivery"], profiles);
    }

    private async Task RunToCompletionAsync(Guid id)
    {
        var queue = AnimationRenderingTests.Queue(sandbox);
        await queue.StartAsync(default);
        try { Assert.Equal(JobStatus.Completed, await AnimationRenderingTests.WaitForStatusAsync(sandbox, id)); }
        finally { await queue.StopAsync(default); }
    }

    [Fact]
    public async Task What_cannot_run_is_refused_when_asked_and_leaves_nothing()
    {
        var (project, revision) = await sandbox.SavedAsync(30);
        File.Delete(Path.Combine(sandbox.RepositoryRoot, "animation", "render", "cli.mjs"));
        await Assert.ThrowsAsync<AnimationEnvironmentException>(() => sandbox.Renderer.RequestLintAsync(project.Id, revision.Id, default));
        await using var db = sandbox.Factory.CreateDbContext();
        Assert.Equal(0, await db.Jobs.CountAsync());
        Assert.False(Directory.Exists(sandbox.Store.RendersRoot));
    }

    [Fact]
    public async Task The_estimate_of_a_lint_grows_with_the_document()
    {
        var (project, revision) = await sandbox.SavedAsync(Enumerable.Repeat(900, 6).ToArray());
        var composition = (await sandbox.Store.LoadValidatedAsync(project.Id, revision.Id, default)).Composition;
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        var turn = (await sandbox.Renderer.LintTurnAsync(job.Id, default))!;
        Assert.Equal((false, AnimationRendering.LintEstimate(composition)), (turn.Cached, turn.EstimateS));
        Assert.InRange(turn.EstimateS!.Value, 60, 1200);
    }
}
