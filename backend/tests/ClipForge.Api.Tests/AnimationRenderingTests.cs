using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Core.Animation;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>Animation render jobs and frame previews with a simulated renderer and ffprobe (no Node, Chromium or FFmpeg).</summary>
public sealed class AnimationRenderingTests
{
    [Fact]
    public async Task Request_render_input_and_pointer_exist_before_the_job_row_is_saved()
    {
        var seen = new List<bool>();
        AnimationSandbox? current = null;
        using var sandbox = new AnimationSandbox(options => options.AddInterceptors(new JobSaveProbe(job =>
            seen.Add(File.Exists(current!.Renderer.InputFile(job)) &&
                File.Exists(Path.Combine(current.Paths.Root, "animation", "renders", job.ToString("N"), "request.json"))))));
        current = sandbox;
        var (project, revision) = await sandbox.SavedAsync(45);

        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, AnimationRenderProfiles.Draft, default);

        Assert.Equal([true], seen);
        Assert.Equal((JobKinds.AnimationRender, JobStatus.Queued), (job.Kind, job.Status));
        var input = JsonNode.Parse(await File.ReadAllTextAsync(sandbox.Renderer.InputFile(job.Id)))!.AsObject();
        Assert.Equal(("clipforge.animation-render-input", job.Id.ToString("D"), "draft"),
            (input["contract"]!.GetValue<string>(), input["jobId"]!.GetValue<string>(), input["profile"]!.GetValue<string>()));
        Assert.Equal((720, 1280), (input["capture"]!["outputWidth"]!.GetValue<int>(), input["capture"]!["outputHeight"]!.GetValue<int>()));
        Assert.Equal(revision.Id.ToString("D"), input["composition"]!["revisionId"]!.GetValue<string>());
        Assert.Equal(revision.DocumentSha256, input["composition"]!["documentSha256"]!.GetValue<string>());
        Assert.Equal(sandbox.Tools.RequireRuntime().BundleSha256, input["runtime"]!["bundleSha256"]!.GetValue<string>());
        Assert.Equal("software", input["browser"]!["gpu"]!["mode"]!.GetValue<string>());
        Assert.Null(input["browser"]!["gpu"]!["adapterLuid"]);
        var work = input["workDir"]!.GetValue<string>();
        Assert.Equal(sandbox.Renderer.WorkDirectory(job.Id), work);
        Assert.All(input["allowedRoots"]!.AsArray().Select(node => node!.GetValue<string>()), root =>
        {
            Assert.False(work.StartsWith(root, StringComparison.OrdinalIgnoreCase));
            Assert.False(root.StartsWith(work, StringComparison.OrdinalIgnoreCase));
        });
        Assert.StartsWith(work, input["output"]!["partialPath"]!.GetValue<string>());
        Assert.Equal(sandbox.Renderer.Output(job.Id), input["output"]!["finalPath"]!.GetValue<string>());
        Assert.Equal(1, input["plan"]!["workers"]!.GetValue<int>());
    }

    /// <summary>The manifest of the revision decides the cuts, in the video and in the overlay range; without a declaration nothing changes.</summary>
    [Fact]
    public async Task Scenes_in_perspective_get_their_own_page_in_the_plan()
    {
        using var sandbox = new AnimationSandbox();
        var (project, saved) = await sandbox.SavedAsync(60);
        var plain = await sandbox.Store.LoadValidatedAsync(project.Id, saved.Id, default);
        var scene = plain.Composition.Scenes[0];
        plain = plain with
        {
            Composition = plain.Composition with
            {
                DurationFrames = 180,
                Scenes = [scene, scene with { StartFrame = 60, EndFrame = 120 }, scene with { StartFrame = 120, EndFrame = 180 }],
            },
        };
        AnimationCatalogEntry Declare(AnimationCatalogEntry entry) => entry with { Constraints = entry.Constraints with { Perspective = true } };
        var snapshot = plain.Context.Manifest;
        var declared = plain with
        {
            Context = plain.Context with
            {
                Manifest = snapshot with
                {
                    Manifest = snapshot.Manifest with { Templates = snapshot.Manifest.Templates.Select(Declare).ToArray(), Elements = snapshot.Manifest.Elements.Select(Declare).ToArray() },
                },
            },
        };
        var environment = await sandbox.Tools.ResolveAsync(default);
        AnimationRenderPlan Plan(AnimationValidatedRevision revision, string profile, AnimationRenderOverlay? overlay = null) =>
            sandbox.Renderer.BuildInput(null, revision, profile, environment, Path.Combine(sandbox.Folder, "w"), null, null, null, overlay).Plan;

        Assert.Null(Plan(plain, AnimationRenderProfiles.Draft).Cuts);
        Assert.Single(Plan(plain, AnimationRenderProfiles.Draft).Chunks);
        Assert.Equal([(0, 60), (60, 120), (120, 180)], Plan(declared, AnimationRenderProfiles.Delivery).Chunks.Select(chunk => (chunk.StartFrame, chunk.EndFrame)));
        var range = Plan(declared, AnimationRenderProfiles.Overlay, new(70, 150));
        Assert.Equal([120], range.Cuts!);
        Assert.Equal([(70, 120), (120, 150)], range.Chunks.Select(chunk => (chunk.StartFrame, chunk.EndFrame)));
    }

    [Fact]
    public async Task The_same_revision_and_profile_reuse_the_job_until_it_fails_or_loses_its_output()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var renderer = sandbox.Renderer;
        var first = await renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        Assert.Equal(first.Id, (await renderer.CreateAsync(project.Id, revision.Id, "draft", default)).Id);
        Assert.NotEqual(first.Id, (await renderer.CreateAsync(project.Id, revision.Id, "delivery", default)).Id);
        await sandbox.SetStatusAsync(first.Id, JobStatus.Running);
        Assert.Equal(first.Id, (await renderer.CreateAsync(project.Id, revision.Id, "draft", default)).Id);

        await sandbox.SetStatusAsync(first.Id, JobStatus.Completed); // completed, but the MP4 is missing
        var second = await renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        Assert.NotEqual(first.Id, second.Id);
        await renderer.ProcessAsync(second.Id, default);
        await sandbox.SetStatusAsync(second.Id, JobStatus.Completed);
        Assert.Equal(second.Id, (await renderer.CreateAsync(project.Id, revision.Id, "draft", default)).Id);

        await sandbox.SetStatusAsync(second.Id, JobStatus.Failed);
        Assert.NotEqual(second.Id, (await renderer.CreateAsync(project.Id, revision.Id, "draft", default)).Id);
        await Assert.ThrowsAsync<ArgumentException>(() => renderer.CreateAsync(project.Id, revision.Id, "frame", default));
    }

    [Fact]
    public async Task A_valid_output_is_probed_by_the_api_then_promoted()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30, 45);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        sandbox.Processes.Renderer = async (input, stdout, stderr, ct) =>
        {
            // Untrusted output: noise, a decreasing count, unknown events and a too-large count are all tolerated.
            stdout("hello from a dependency");
            stdout("{not json");
            stdout("{\"event\":\"bogus\"}");
            stdout("-5");
            stdout("12a");
            stdout("{\"event\":\"warning\",\"code\":\"render.encoder_fallback\",\"message\":\"AMF indisponível\"}");
            return await FakeAnimationProcesses.CompleteAsync(input, stdout, stderr, ct);
        };

        await sandbox.Renderer.ProcessAsync(job.Id, default);

        // Two renderer runs: the lint that opens a new delivery job (AnimationRendering.Lint.cs), then the render.
        Assert.Equal((2, 1), (sandbox.Processes.RendererCalls, sandbox.Processes.ProbeCalls));
        Assert.True(File.Exists(sandbox.Renderer.Output(job.Id)));
        Assert.False(Directory.Exists(sandbox.Renderer.WorkDirectory(job.Id)));
        await sandbox.SetStatusAsync(job.Id, JobStatus.Completed);
        var status = (await sandbox.Renderer.GetStatusAsync(job.Id, default))!;
        Assert.Equal(("delivery", 75, 1080, 1920), (status.Profile, status.Output!.DurationFrames, status.Output.Probe.Width, status.Output.Probe.Height));
        Assert.Equal(("libx264", "beginFrame", 42L), (status.Output.Encoder, status.Output.CaptureMethod, status.Output.ElapsedMs));
        Assert.Equal("render.encoder_fallback", Assert.Single(status.Output.Warnings).Code);
        Assert.Equal(AnimationSandbox.Sha("mp4"u8.ToArray()), status.Output.Sha256);
        Assert.NotNull(await sandbox.Renderer.GetFrameHashesAsync(job.Id, default));
        Assert.Equal(sandbox.Renderer.Output(job.Id), await sandbox.Renderer.GetOutputAsync(job.Id, default));
    }

    [Fact]
    public async Task A_probe_mismatch_blocks_promotion_and_cleans_the_partial()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        sandbox.Processes.Probe = input => FakeAnimationProcesses.ProbeJson(input, fps: "25/1", colorSpace: "smpte170m");

        var error = await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.ProcessAsync(job.Id, default));

        Assert.Equal("render.probe_mismatch", error.Failure.Code);
        Assert.Contains("30/1", error.Failure.Message);
        Assert.Contains("bt709", error.Failure.Message);
        Assert.False(File.Exists(sandbox.Renderer.Output(job.Id)));
        Assert.False(Directory.Exists(sandbox.Renderer.WorkDirectory(job.Id)));
        await sandbox.SetStatusAsync(job.Id, JobStatus.Failed);
        Assert.Equal("render.probe_mismatch", (await sandbox.Renderer.GetStatusAsync(job.Id, default))!.Failure!.Code);
    }

    [Fact]
    public async Task The_renderer_error_event_becomes_the_failure_and_partials_are_removed()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        sandbox.Processes.Renderer = async (input, stdout, stderr, ct) =>
        {
            var work = input["workDir"]!.GetValue<string>();
            Directory.CreateDirectory(Path.Combine(work, "chunks"));
            await File.WriteAllTextAsync(Path.Combine(work, "chunks", "chunk-0.mp4"), "partial", ct);
            stdout("10");
            stderr("ffmpeg: Error while opening encoder");
            stdout("{\"event\":\"error\",\"code\":\"render.encoder_failed\",\"message\":\"FFmpeg falhou no chunk 0.\",\"chunk\":0,\"detail\":{\"stderr\":\"x\"}}");
            return 1;
        };

        var error = await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.ProcessAsync(job.Id, default));

        Assert.Equal(("render.encoder_failed", 1), (error.Failure.Code, error.Failure.ExitCode));
        Assert.StartsWith("render.encoder_failed: ", error.Message);
        Assert.Contains("ffmpeg: Error while opening encoder", error.Failure.StderrTail);
        Assert.Equal("x", error.Failure.Detail!["stderr"]!.GetValue<string>());
        Assert.False(Directory.Exists(sandbox.Renderer.WorkDirectory(job.Id)));
        Assert.Equal(0, sandbox.Processes.ProbeCalls);
    }

    [Fact]
    public async Task Exit_zero_without_a_final_result_is_a_protocol_violation()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        sandbox.Processes.Renderer = async (input, stdout, stderr, ct) =>
        {
            await FakeAnimationProcesses.CompleteAsync(input, stdout, stderr, ct);
            stdout("{\"event\":\"warning\",\"code\":\"late\",\"message\":\"depois do result\"}");
            return 0;
        };
        var error = await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.ProcessAsync(job.Id, default));
        Assert.Equal("render.protocol_violation", error.Failure.Code);
        Assert.False(File.Exists(sandbox.Renderer.Output(job.Id)));
    }

    [Fact]
    public async Task Cancelling_stops_the_renderer_and_removes_the_work_folder()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        var started = new TaskCompletionSource();
        sandbox.Processes.Renderer = async (input, stdout, stderr, ct) =>
        {
            await File.WriteAllTextAsync(input["output"]!["partialPath"]!.GetValue<string>(), "partial", CancellationToken.None);
            stdout("5");
            started.SetResult();
            await Task.Delay(Timeout.Infinite, ct);
            return 0;
        };
        using var cancellation = new CancellationTokenSource();
        var running = sandbox.Renderer.ProcessAsync(job.Id, cancellation.Token);
        await started.Task.WaitAsync(TimeSpan.FromSeconds(10));
        cancellation.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => running);
        Assert.False(Directory.Exists(sandbox.Renderer.WorkDirectory(job.Id)));
        Assert.False(File.Exists(sandbox.Renderer.Output(job.Id)));
        Assert.False(File.Exists(Path.Combine(sandbox.Paths.Root, "animation", "renders", job.Id.ToString("N"), "failure.json")));
        Assert.Null(sandbox.Progress.Get(job.Id));
    }

    [Fact]
    public async Task A_restart_resumes_with_an_empty_work_folder_and_never_renders_a_promoted_job_again()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        // Leftovers of a run killed with the API: the renderer refuses a work folder that is not empty.
        var leftovers = Path.Combine(sandbox.Renderer.WorkDirectory(job.Id), ".renderer");
        Directory.CreateDirectory(leftovers);
        await File.WriteAllTextAsync(Path.Combine(leftovers, "worker-0.jpg"), "stale");
        sandbox.Processes.Renderer = async (input, stdout, stderr, ct) =>
        {
            Assert.Empty(Directory.EnumerateFileSystemEntries(input["workDir"]!.GetValue<string>()));
            return await FakeAnimationProcesses.CompleteAsync(input, stdout, stderr, ct);
        };

        await sandbox.Renderer.ProcessAsync(job.Id, default);
        await sandbox.Renderer.ProcessAsync(job.Id, default); // the queue re-runs an interrupted job after a restart

        Assert.Equal(1, sandbox.Processes.RendererCalls);
        Assert.True(File.Exists(sandbox.Renderer.Output(job.Id)));
    }

    [Fact]
    public async Task The_queue_runs_recovers_and_cancels_animation_jobs()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var interrupted = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        await sandbox.SetStatusAsync(interrupted.Id, JobStatus.Running); // the API stopped while it was rendering
        var queue = Queue(sandbox);
        await queue.StartAsync(default);
        try
        {
            Assert.Equal(JobStatus.Completed, await WaitForStatusAsync(sandbox, interrupted.Id));
            Assert.True(File.Exists(sandbox.Renderer.Output(interrupted.Id)));

            var started = new TaskCompletionSource();
            // A delivery lints first; lint now, with the default renderer, so the job goes straight to the render.
            await sandbox.Renderer.LintAsync(project.Id, revision.Id, default);
            sandbox.Processes.Renderer = async (input, stdout, stderr, ct) =>
            {
                started.TrySetResult();
                await Task.Delay(Timeout.Infinite, ct);
                return 0;
            };
            var delivery = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
            Assert.True(queue.Enqueue(delivery.Id));
            await started.Task.WaitAsync(TimeSpan.FromSeconds(10));
            await queue.CancelAsync(delivery.Id, default);
            Assert.Equal(JobStatus.Cancelled, await WaitForStatusAsync(sandbox, delivery.Id));
            Assert.False(Directory.Exists(sandbox.Renderer.WorkDirectory(delivery.Id)));
        }
        finally { await queue.StopAsync(default); }
    }

    [Fact]
    public async Task A_revision_that_no_longer_validates_creates_no_job()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        sandbox.WriteManifest(maxFrames: 20);
        await Assert.ThrowsAsync<AnimationValidationFailedException>(() => sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default));
        await using var db = sandbox.Factory.CreateDbContext();
        Assert.Equal(0, await db.Jobs.CountAsync());
    }

    [Fact]
    public async Task Frame_pngs_are_rendered_once_per_revision_and_environment()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30, 45);
        var files = await sandbox.Renderer.RenderFramesAsync(project.Id, revision.Id, [44, 0, 44], default);
        Assert.Equal([0, 44], files.Select(file => file.Frame));
        Assert.All(files, file => Assert.True(File.Exists(file.Path)));
        var input = sandbox.Processes.LastInput!;
        Assert.Equal(("frame", 1), (input["profile"]!.GetValue<string>(), input["plan"]!["workers"]!.GetValue<int>()));
        Assert.Null(input["jobId"]);
        Assert.Null(input["encoder"]);

        await sandbox.Renderer.RenderFramesAsync(project.Id, revision.Id, [0], default);
        Assert.Equal(1, sandbox.Processes.RendererCalls);
        sandbox.WriteRuntime("console.log('rebuilt runtime');"); // another bundle draws other pixels
        await sandbox.Renderer.RenderFramesAsync(project.Id, revision.Id, [0], default);
        Assert.Equal(2, sandbox.Processes.RendererCalls);
        await Assert.ThrowsAsync<ArgumentException>(() => sandbox.Renderer.RenderFramesAsync(project.Id, revision.Id, [75], default));

        sandbox.Processes.Renderer = async (frameInput, stdout, stderr, ct) =>
        {
            await FakeAnimationProcesses.CompleteAsync(frameInput, stdout, stderr, ct);
            foreach (var png in Directory.EnumerateFiles(frameInput["output"]!["framesDir"]!.GetValue<string>()))
                await File.WriteAllBytesAsync(png, AnimationSandbox.Png(720, 1280), ct);
            return 0;
        };
        var wrong = await Assert.ThrowsAsync<AnimationRenderFailedException>(() =>
            sandbox.Renderer.RenderFramesAsync(project.Id, revision.Id, [10], default));
        Assert.Equal("render.output_missing", wrong.Failure.Code);
    }

    [Fact]
    public void The_contact_sheet_takes_each_scene_middle_and_evenly_spaced_samples()
    {
        var composition = Composition(30, 45, 15);
        var tiles = AnimationRendering.SelectContactSheet(composition, 4);
        Assert.Equal([0, 14, 30, 52, 59, 82, 89], tiles.Select(tile => tile.Frame));
        Assert.Equal(["Cena 1", "Cena 1", "Cena 2", "Cena 2", "Cena 2", "Cena 3", "Cena 3"], tiles.Select(tile => tile.SceneName));
        Assert.Equal([false, true, false, true, false, true, false], tiles.Select(tile => tile.SceneMiddle));
        Assert.Equal([14, 52, 82], AnimationRendering.SelectContactSheet(composition, 0).Select(tile => tile.Frame));
        var many = AnimationRendering.SelectContactSheet(Composition(Enumerable.Repeat(15, 60).ToArray()), 24);
        Assert.Equal(AnimationRendering.MaxContactSheetTiles, many.Count);
    }

    [Fact]
    public void The_stdout_protocol_reads_progress_and_only_trusts_the_last_json_event()
    {
        var reported = new List<int>();
        var protocol = new AnimationRendererProtocol(100, (frames, _) => reported.Add(frames));
        foreach (var line in new[] { "10", "5", "", "007", "1234567890", "+3", "{\"event\":\"phase\",\"phase\":\"concat\"}", "500",
                     "{\"event\":\"result\",\"status\":\"completed\"}" })
            protocol.Feed(line);
        Assert.Equal([10, 10, 100], reported); // decreasing, signed or oversized values are ignored; progress is clamped
        Assert.Equal("concat", protocol.Phase);
        Assert.True(protocol.Completed);
        Assert.Equal(3, protocol.GarbageLines);
        protocol.Feed("{\"event\":\"warning\",\"code\":\"x\",\"message\":\"\\u0007bell\"}");
        Assert.False(protocol.Completed);
        Assert.Equal(" bell", protocol.Warnings.Single().Message);
        protocol.Feed("{\"event\":\"error\",\"code\":\"render.stalled\",\"message\":\"parado\"}");
        Assert.Equal(("render.stalled", "parado"), protocol.Error!.Value);
    }

    private static AnimationComposition Composition(params int[] scenes)
    {
        var start = 0;
        var list = scenes.Select((frames, index) =>
        {
            var scene = new AnimationCompositionScene(Guid.NewGuid().ToString(), $"Cena {index + 1}", "template", start, start + frames, frames,
                new(frames, null, null), new("cut"), new("basic.title-card", 1), new JsonObject(), null);
            start += frames;
            return scene;
        }).ToArray();
        return new("clipforge.animation-document", 1, null, new string('a', 64), new string('b', 64), 1080, 1920, 30, start, "pixel",
            null, null, [], list);
    }

    internal static JobQueue Queue(AnimationSandbox sandbox, Services.Scheduling.MachineScheduler? machine = null)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        var media = new MediaService(sandbox.Processes);
        return new JobQueue(sandbox.Factory, sandbox.Paths, media, new TranscriptService(sandbox.Processes, sandbox.Paths, configuration),
            new TranscriptRevisionService(sandbox.Factory, configuration, NullLogger<TranscriptRevisionService>.Instance),
            new YoutubeDownloadService(sandbox.Processes, sandbox.Paths, configuration), new DownloadedVideoStorage(sandbox.Paths, configuration),
            new TranscriptionAudioCache(media, sandbox.Paths, NullLogger<TranscriptionAudioCache>.Instance),
            new RenderValidationService(media), sandbox.Progress, configuration, NullLogger<JobQueue>.Instance, animation: sandbox.Renderer,
            machineScheduler: machine);
    }

    internal static async Task<string> WaitForStatusAsync(AnimationSandbox sandbox, Guid id)
    {
        var deadline = DateTime.UtcNow.AddSeconds(15);
        while (true)
        {
            await using var db = sandbox.Factory.CreateDbContext();
            var status = (await db.Jobs.AsNoTracking().SingleAsync(job => job.Id == id)).Status;
            if (status is JobStatus.Completed or JobStatus.Failed or JobStatus.Cancelled || DateTime.UtcNow > deadline) return status;
            await Task.Delay(50);
        }
    }

    /// <summary>Calls back with the id of every Job row about to be inserted.</summary>
    private sealed class JobSaveProbe(Action<Guid> onJob) : SaveChangesInterceptor
    {
        public override ValueTask<InterceptionResult<int>> SavingChangesAsync(DbContextEventData eventData, InterceptionResult<int> result,
            CancellationToken cancellationToken = default)
        {
            foreach (var entry in eventData.Context!.ChangeTracker.Entries<Job>().Where(entry => entry.State == EntityState.Added))
                onJob(entry.Entity.Id);
            return base.SavingChangesAsync(eventData, result, cancellationToken);
        }
    }
}
