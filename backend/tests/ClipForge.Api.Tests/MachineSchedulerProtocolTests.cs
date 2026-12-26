using System.Diagnostics;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scheduling;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>The file protocol of the machine scheduler (scheduler.py module docstring) in temp folders.</summary>
public sealed class MachineSchedulerProtocolTests
{
    private static readonly TimeSpan Wait = TimeSpan.FromSeconds(20);

    [Fact]
    public async Task Ticket_sidecar_bridge_and_marker_exist_while_waiting_and_holding_and_are_gone_after_dispose()
    {
        using var sandbox = new SchedulerSandbox();
        var scheduler = sandbox.Create();
        var holder = await scheduler.AcquireAsync(new MachineRequest("unmeasured", "segura a máquina"), default);
        Assert.Equal(["cpu-0", "gpu"], holder.Slots);
        var stem = Path.GetFileNameWithoutExtension(Assert.Single(sandbox.Tickets()));
        Assert.Equal([stem + ".job.json"], sandbox.Sidecars());
        Assert.Equal([stem + ".ticket"], sandbox.BridgeTickets());
        Assert.Equal([stem + ".machine"], sandbox.Markers());
        var sidecar = Assert.Single(sandbox.ReadSidecars());
        Assert.Equal("clipforge.scheduler-ticket", sidecar.GetProperty("schema").GetString());
        Assert.Equal("running", sidecar.GetProperty("state").GetString());
        Assert.Equal("api", sidecar.GetProperty("source").GetString());
        Assert.Equal(Environment.ProcessId, sidecar.GetProperty("pid").GetInt32());
        Assert.Equal(["cpu-0", "gpu"], sidecar.GetProperty("slots").EnumerateArray().Select(slot => slot.GetString()).ToList());
        // Same fields as scheduler._info plus seniorityNs, so the Python side and --status read it.
        Assert.Equal(["schema", "version", "kind", "stage", "description", "need", "estimateS", "state", "slots", "pid", "source",
            "waitReason", "startedNs", "updatedNs", "seniorityNs"], sidecar.EnumerateObject().Select(member => member.Name).ToList());
        Assert.Equal(MachineScheduler.UnknownEstimateS, sidecar.GetProperty("estimateS").GetDouble());     // no history yet
        Assert.Equal(["cpuSlots", "gpu", "ramMiB", "vramMiB", "cpuPercent", "wholeMachine", "render"],
            sidecar.GetProperty("need").EnumerateObject().Select(member => member.Name).ToList());
        Assert.Equal("segura a máquina", TicketQueue.Description(TicketQueue.Parse(Path.Combine(sandbox.Queue, stem + ".ticket"))));

        var waiting = scheduler.AcquireAsync(new MachineRequest("one", "espera a vaga"), default);
        var reason = await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("one"), "o motivo da espera");
        Assert.Equal("vagas de CPU: precisa de 1, 0 livre(s) de 1", reason);
        Assert.False(waiting.IsCompleted);
        Assert.Equal(2, sandbox.Tickets().Length);
        Assert.Equal(2, sandbox.Sidecars().Length);
        Assert.Equal(2, sandbox.BridgeTickets().Length);
        Assert.Equal(2, sandbox.Markers().Length);

        holder.Dispose();
        holder.Dispose();               // idempotent
        using (var next = await waiting.WaitAsync(Wait))
            Assert.Equal(["cpu-0"], next.Slots);
        Assert.Empty(sandbox.Tickets());
        Assert.Empty(sandbox.Sidecars());
        Assert.Empty(sandbox.BridgeTickets());
        Assert.Empty(sandbox.Markers());
        var history = File.ReadAllLines(Path.Combine(sandbox.SchedulerDirectory, "history.jsonl"))
            .Select(line => JsonDocument.Parse(line).RootElement).ToList();
        Assert.Equal(["start", "end", "start", "end"], history.Select(line => line.GetProperty("event").GetString()).ToList());
        Assert.All(history, line => Assert.Equal("api", line.GetProperty("source").GetString()));
    }

    [Fact]
    public async Task Cancelling_while_waiting_removes_every_file_of_the_waiter()
    {
        using var sandbox = new SchedulerSandbox();
        var scheduler = sandbox.Create();
        using var holder = await scheduler.AcquireAsync(new MachineRequest("one", "segura"), default);
        using var cancellation = new CancellationTokenSource();
        var waiting = scheduler.AcquireAsync(new MachineRequest("one", "desiste"), cancellation.Token);
        await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("one"), "o motivo da espera");
        Assert.Equal(2, sandbox.Tickets().Length);

        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => waiting.WaitAsync(Wait));
        Assert.Single(sandbox.Tickets());
        Assert.Single(sandbox.Sidecars());
        Assert.Single(sandbox.BridgeTickets());
        Assert.Single(sandbox.Markers());
        Assert.Equal("running", Assert.Single(sandbox.ReadSidecars()).GetProperty("state").GetString());
    }

    [Fact]
    public async Task A_job_behind_never_passes_a_job_waiting_ahead_even_when_it_would_fit()
    {
        using var sandbox = new SchedulerSandbox();
        var scheduler = sandbox.Create(MachineProfile.SafeDefault with { CpuSlots = 2 });
        var small = await scheduler.AcquireAsync(new MachineRequest("one", "pequeno rodando"), default);
        var big = scheduler.AcquireAsync(new MachineRequest("all", "grande esperando"), default);
        Assert.Equal("vagas de CPU: precisa de 2, 1 livre(s) de 2",
            await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("all"), "a espera do grande"));
        var later = scheduler.AcquireAsync(new MachineRequest("one", "pequeno depois"), default);
        // cpu-1 is free, but the big job waits ahead of it (strict order).
        Assert.Equal("na fila atrás de 1 trabalho(s)",
            await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("one", "depois"), "a espera do pequeno"));

        small.Dispose();
        using (var bigLease = await big.WaitAsync(Wait))
        {
            Assert.Equal(["cpu-0", "cpu-1", "gpu"], bigLease.Slots);
            Assert.True(bigLease.Need.WholeMachine);
            await Task.Delay(200);
            Assert.False(later.IsCompleted);
        }
        using var laterLease = await later.WaitAsync(Wait);
        Assert.Single(laterLease.Slots);
    }

    [Fact]
    public async Task A_kind_without_measured_peaks_takes_every_slot_and_lowers_its_processes()
    {
        using var sandbox = new SchedulerSandbox();
        var scheduler = sandbox.Create(MachineProfile.SafeDefault with { CpuSlots = 3 });
        using (var lease = await scheduler.AcquireAsync(new MachineRequest("unmeasured", "sem medição"), default))
        {
            Assert.Equal(["cpu-0", "cpu-1", "cpu-2", "gpu"], lease.Slots);
            Assert.True(lease.Need.WholeMachine);
            Assert.True(lease.LowerProcessPriority);       // render row, long job, belowNormal by default
        }
        using (var unknown = await scheduler.AcquireAsync(new MachineRequest("not-in-the-table", "desconhecido"), default))
        {
            Assert.Equal(["cpu-0", "cpu-1", "cpu-2", "gpu"], unknown.Slots);
            Assert.False(unknown.LowerProcessPriority);    // not a render row
        }
        var normal = sandbox.Create(MachineProfile.SafeDefault with { CpuSlots = 3, LongJobPriority = MachineProfile.Normal });
        using var kept = await normal.AcquireAsync(new MachineRequest("unmeasured", "prioridade normal"), default);
        Assert.False(kept.LowerProcessPriority);
    }

    /// <summary>A process of its own (not an ancestor of the tests) that lives until killed or disposed.</summary>
    private static Process LivingProcess() => Process.Start(new ProcessStartInfo(
        OperatingSystem.IsWindows() ? "cmd.exe" : "cat", OperatingSystem.IsWindows() ? "/q /k" : "")
    {
        RedirectStandardInput = true, RedirectStandardOutput = true, UseShellExecute = false, CreateNoWindow = true,
    })!;

    [Fact]
    public async Task The_heavy_measure_lock_holds_new_jobs_until_it_goes()
    {
        using var sandbox = new SchedulerSandbox();
        var scheduler = sandbox.Create();
        Assert.Null(scheduler.ReadMeasureLockHolder());
        Directory.CreateDirectory(Path.GetDirectoryName(sandbox.MeasureLockPath)!);
        using var other = LivingProcess();
        File.WriteAllText(sandbox.MeasureLockPath, JsonSerializer.Serialize(new
        {
            owner = "scene3d-f0", pid = other.Id, startedAt = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
        }));
        var waiting = scheduler.AcquireAsync(new MachineRequest("one", "espera a medição"), default);
        var reason = await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("one"), "a espera da medição");
        Assert.StartsWith("medição pesada em curso (scene3d-f0, desde ", reason);
        Assert.EndsWith("): nenhum trabalho novo começa", reason);
        await Task.Delay(200);
        Assert.False(waiting.IsCompleted);
        File.Delete(sandbox.MeasureLockPath);
        (await waiting.WaitAsync(Wait)).Dispose();

        // Stale (3 h) and our own lock do not block (never deleted here); an unreadable one does.
        File.WriteAllText(sandbox.MeasureLockPath, JsonSerializer.Serialize(new
        {
            owner = "x", pid = 999999, startedAt = DateTime.UtcNow.AddHours(-4).ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
        }));
        Assert.Null(scheduler.ReadMeasureLockHolder());
        Assert.True(File.Exists(sandbox.MeasureLockPath));
        File.WriteAllText(sandbox.MeasureLockPath, JsonSerializer.Serialize(new
        {
            owner = "me", pid = Environment.ProcessId, startedAt = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
        }));
        Assert.Null(scheduler.ReadMeasureLockHolder());
        File.WriteAllText(sandbox.MeasureLockPath, "{half");
        Assert.Equal("desconhecido", scheduler.ReadMeasureLockHolder()?.Owner);
        File.SetLastWriteTimeUtc(sandbox.MeasureLockPath, DateTime.UtcNow.AddHours(-4));   // left by a shutdown
        Assert.Null(scheduler.ReadMeasureLockHolder());

        // A holder that no longer exists does not block, nor does its pid reused by a later process.
        void Hold(int pid, DateTime startedAt) => File.WriteAllText(sandbox.MeasureLockPath, JsonSerializer.Serialize(
            new { owner = "gone", pid, startedAt = startedAt.ToString("yyyy-MM-ddTHH:mm:ss.fffZ") }));
        Hold(other.Id, DateTime.UtcNow);
        Assert.Equal("gone", scheduler.ReadMeasureLockHolder()?.Owner);
        Hold(other.Id, DateTime.UtcNow.AddMinutes(-10));
        Assert.Null(scheduler.ReadMeasureLockHolder());
        other.Kill();
        other.WaitForExit();
        Hold(other.Id, DateTime.UtcNow);
        Assert.Null(scheduler.ReadMeasureLockHolder());
        Assert.True(File.Exists(sandbox.MeasureLockPath));
    }

    [Fact]
    public async Task Declared_ram_that_does_not_fit_beside_a_running_job_waits_and_says_why()
    {
        using var sandbox = new SchedulerSandbox();
        var usage = new FixedUsageReader(new Usage(CpuPercent: 10, RamUsedMiB: 6000, RamTotalMiB: 16384));
        var scheduler = sandbox.Create(MachineProfile.SafeDefault with { CpuSlots = 2 }, usage: usage);
        var first = await scheduler.AcquireAsync(new MachineRequest("big-ram", "primeiro"), default);   // alone: fits
        var second = scheduler.AcquireAsync(new MachineRequest("big-ram", "segundo"), default);
        var reason = await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("big-ram"), "a espera por RAM");
        Assert.Equal("RAM: 7,8 GB de 16,0 GB reservados pelos trabalhos em curso (medidos: 5,9 GB), faltam 2,0 GB " +
            "(limite 85%, este trabalho declara 7,8 GB)", reason);
        await Task.Delay(200);
        Assert.False(second.IsCompleted);
        first.Dispose();
        (await second.WaitAsync(Wait)).Dispose();
    }

    [Theory]
    [InlineData("python", true)]   // run_tests around an end-to-end test that starts the API
    [InlineData("api", false)]     // the API's own turns cover no other job
    public async Task A_turn_of_an_ancestor_script_covers_the_job(string source, bool covered)
    {
        using var sandbox = new SchedulerSandbox();
        Directory.CreateDirectory(sandbox.Queue);
        var parent = ProcessAncestry.Verified(Environment.ProcessId)[0];         // a real, older parent of the test host
        var now = (DateTime.UtcNow.Ticks - DateTime.UnixEpoch.Ticks) * 100;
        var stem = $"{now:D20}-{parent}-long-{now:D20}-0";
        File.WriteAllText(Path.Combine(sandbox.Queue, stem + ".job.json"), JsonSerializer.Serialize(new
        {
            schema = "clipforge.scheduler-ticket", version = 1, kind = "big-ram", state = "running", source,
            need = new { cpuSlots = 1, gpu = false, ramMiB = 8000, vramMiB = 0, cpuPercent = 30, wholeMachine = false, render = false },
        }));
        using var ticket = FileLocks.OpenForLock(Path.Combine(sandbox.Queue, stem + ".ticket"));
        Assert.True(FileLocks.TryLockExclusive(ticket));                          // the holder is alive
        var usage = new FixedUsageReader(new Usage(CpuPercent: 10, RamUsedMiB: 6000, RamTotalMiB: 16384));
        var scheduler = sandbox.Create(MachineProfile.SafeDefault with { CpuSlots = 2 }, usage: usage);
        using var cancel = new CancellationTokenSource();
        var job = scheduler.AcquireAsync(new MachineRequest("big-ram", "filho"), cancel.Token);
        if (covered)
        {
            using var lease = await job.WaitAsync(Wait);
            Assert.Empty(lease.Slots);
        }
        else
        {
            await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("big-ram"), "a espera");
            Assert.False(job.IsCompleted);
            cancel.Cancel();
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() => job);
        }
    }

    [Fact]
    public async Task Stale_tickets_orphan_sidecars_and_orphan_markers_are_removed()
    {
        using var sandbox = new SchedulerSandbox();
        Directory.CreateDirectory(sandbox.Queue);
        Directory.CreateDirectory(sandbox.RenderQueue);
        var old = (DateTime.UtcNow.AddMinutes(-1).Ticks - DateTime.UnixEpoch.Ticks) * 100;
        var dead = $"{old:D20}-4242-long-{old:D20}-0";
        File.WriteAllText(Path.Combine(sandbox.Queue, dead + ".ticket"), "morto");
        File.WriteAllText(Path.Combine(sandbox.Queue, dead + ".job.json"), "{}");
        var orphan = $"{old:D20}-4243-long-{old:D20}-0";
        File.WriteAllText(Path.Combine(sandbox.Queue, orphan + ".job.json"), "{}");
        File.WriteAllText(Path.Combine(sandbox.RenderQueue, dead + ".ticket"), "ponte morta");
        File.WriteAllText(Path.Combine(sandbox.RenderQueue, dead + ".machine"), "x");
        File.WriteAllText(Path.Combine(sandbox.RenderQueue, orphan + ".machine"), "x");
        var scheduler = sandbox.Create();
        using var lease = await scheduler.AcquireAsync(new MachineRequest("one", "limpa"), default).WaitAsync(Wait);
        Assert.Single(sandbox.Tickets());
        Assert.Single(sandbox.Sidecars());
        Assert.Single(sandbox.BridgeTickets());
        Assert.Single(sandbox.Markers());
    }

    [Fact]
    public async Task A_live_ticket_of_an_older_copy_ahead_in_the_render_queue_blocks_until_it_goes()
    {
        using var sandbox = new SchedulerSandbox();
        Directory.CreateDirectory(sandbox.RenderQueue);
        // An older render_lock: legacy name, no .machine marker, locked by its owner (here a handle of this test).
        var now = (DateTime.UtcNow.Ticks - DateTime.UnixEpoch.Ticks) * 100;
        var legacy = Path.Combine(sandbox.RenderQueue, $"{now - 1_000_000_000:D20}-31337.ticket");
        var file = new FileStream(legacy, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.ReadWrite | FileShare.Delete);
        file.Write("build.py antigo"u8);
        file.Flush();
        Assert.True(FileLocks.TryLockExclusive(file));
        var scheduler = sandbox.Create();
        var waiting = scheduler.AcquireAsync(new MachineRequest("one", "depois da cópia antiga"), default);
        try
        {
            Assert.Equal("cópia antiga do script na fila à frente: build.py antigo (pid 31337)",
                await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("one"), "a espera da cópia antiga"));
        }
        finally
        {
            FileLocks.Unlock(file);
            file.Dispose();
            File.Delete(legacy);
        }
        (await waiting.WaitAsync(Wait)).Dispose();
    }
}

/// <summary>The HeavyWorkGate with a machine scheduler (docs/index.html#agendador-regras). Without one, the gate is the
/// one of AnimationHeavyWorkGateTests and HeavyWorkGateTests, unchanged.</summary>
public sealed class MachineSchedulerHeavyWorkGateTests
{
    private static readonly TimeSpan Wait = TimeSpan.FromSeconds(20);

    [Fact]
    public async Task A_render_lease_creates_an_api_machine_ticket_and_dispose_removes_it()
    {
        using var sandbox = new SchedulerSandbox();
        var gate = new HeavyWorkGate(1, sandbox.Create(table: SchedulerSandbox.RealTable()));
        var lease = await gate.AcquireAsync(JobKinds.Render, default, "render de teste").WaitAsync(Wait);
        var heavy = Assert.IsType<HeavyWorkLease>(lease);
        Assert.True(heavy.LowerProcessPriority);
        Assert.Equal((1, 0, 0), gate.Snapshot());
        var sidecar = Assert.Single(sandbox.ReadSidecars());
        Assert.Equal("api-ffmpeg-render", sidecar.GetProperty("kind").GetString());
        Assert.Equal("api", sidecar.GetProperty("source").GetString());
        Assert.Equal("render de teste", sidecar.GetProperty("description").GetString());

        lease.Dispose();
        lease.Dispose();
        Assert.Empty(sandbox.Tickets());
        Assert.Empty(sandbox.BridgeTickets());
        Assert.Equal((0, 0, 0), gate.Snapshot());
    }

    [Fact]
    public async Task Cancelling_during_the_machine_wait_frees_the_internal_slot()
    {
        using var sandbox = new SchedulerSandbox();
        var scheduler = sandbox.Create(table: SchedulerSandbox.RealTable());
        using var script = await scheduler.AcquireAsync(new MachineRequest("whisper-script", "Whisper de um script"), default);
        var gate = new HeavyWorkGate(1, scheduler);
        using var cancellation = new CancellationTokenSource();
        var waiting = gate.AcquireAsync(JobKinds.Render, cancellation.Token);
        await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("api-ffmpeg-render"), "a espera da máquina");
        Assert.Equal((1, 0, 0), gate.Snapshot());         // internal slot held while the machine is awaited

        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => waiting.WaitAsync(Wait));
        Assert.Equal((0, 0, 0), gate.Snapshot());
        Assert.Single(sandbox.Tickets());
        // The freed internal slot goes to the next job, which then waits for the machine in turn.
        var next = gate.AcquireAsync(JobKinds.Transcribe, default);
        await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("whisper-api"), "a espera da transcrição");
        script.Dispose();
        using var speech = await next.WaitAsync(Wait);
        Assert.Equal((0, 1, 0), gate.Snapshot());
    }

    [Fact]
    public void Api_job_kinds_map_to_the_rows_of_the_table()
    {
        Assert.Equal("whisper-api", HeavyWorkGate.MachineKind(JobKinds.Transcribe));
        Assert.Equal("whisper-api", HeavyWorkGate.MachineKind(JobKinds.NarrationTranscribe));
        Assert.Equal("narration-gpu", HeavyWorkGate.MachineKind(JobKinds.Narrate));
        Assert.Equal("narration-gpu", HeavyWorkGate.MachineKind(JobKinds.NarrationTest));
        Assert.Equal("narration-kokoro", HeavyWorkGate.MachineKind(JobKinds.Narrate, cpuVoice: true));
        Assert.Equal("narration-kokoro", HeavyWorkGate.MachineKind(JobKinds.NarrationTest, cpuVoice: true));
        Assert.Equal("whisper-api", HeavyWorkGate.MachineKind(JobKinds.NarrationTestTranscribe));
        foreach (var kind in new[] { JobKinds.Render, JobKinds.NarrativeRender, JobKinds.VerticalAdMusic, JobKinds.MotionRender, JobKinds.SequenceReview })
            Assert.Equal("api-ffmpeg-render", HeavyWorkGate.MachineKind(kind));
        Assert.Equal("animation-render", HeavyWorkGate.MachineKind(JobKinds.AnimationRender));
        Assert.Equal("animation-lint", HeavyWorkGate.MachineKind(JobKinds.AnimationLint));
        Assert.Null(HeavyWorkGate.MachineKind(JobKinds.Download));
        var table = SchedulerSandbox.RealTable();
        foreach (var kind in new[] { "whisper-api", "narration-gpu", "narration-kokoro", "api-ffmpeg-render", "animation-render", "animation-lint" })
            Assert.NotNull(table.Row(kind));
    }

    [Fact]
    public async Task Kinds_without_a_machine_row_take_no_slot()
    {
        using var sandbox = new SchedulerSandbox();
        var gate = new HeavyWorkGate(1, sandbox.Create(table: SchedulerSandbox.RealTable()));
        using var lease = await gate.AcquireAsync(JobKinds.Download, default);
        Assert.IsNotType<HeavyWorkLease>(lease);
        Assert.Empty(sandbox.Tickets());
    }

    [Fact]
    public void The_internal_slot_count_is_capped_by_the_machine_profile()
    {
        var empty = new ConfigurationBuilder().AddInMemoryCollection().Build();
        Assert.Equal(1, JobQueueOptions.From(empty).HeavyWorkSlots);   // no machine.json: one heavy job at a time
        Assert.Equal(2, JobQueueOptions.From(empty, MachineProfile.SafeDefault with { CpuSlots = 2 }).HeavyWorkSlots);
        Assert.Equal(2, JobQueueOptions.From(empty, MachineProfile.SafeDefault with { CpuSlots = 6 }).HeavyWorkSlots);
        var one = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> { ["JobQueue:HeavyWorkSlots"] = "1" }).Build();
        Assert.Equal(1, JobQueueOptions.From(one, MachineProfile.SafeDefault with { CpuSlots = 2 }).HeavyWorkSlots);
    }

    [Fact]
    public async Task The_priority_flag_follows_the_async_flow_only()
    {
        Assert.False(JobProcessPriority.BelowNormal);
        var inside = await Task.Run(async () =>
        {
            JobProcessPriority.BelowNormal = true;
            await Task.Yield();
            return JobProcessPriority.BelowNormal;
        });
        Assert.True(inside);
        Assert.False(JobProcessPriority.BelowNormal);
    }
}

/// <summary>
/// A job of the API that the user cancels while it waits for its machine slots (JobQueue._waiting): its ticket leaves
/// the machine queue at once, not when the slot would have come. Before that fix the waiting ticket kept the scripts
/// behind it waiting (strict order of the machine queue, docs/index.html#agendador-regras) until the holder finished.
/// </summary>
public sealed class MachineSchedulerJobQueueTests
{
    [Fact]
    public async Task Cancelling_a_job_that_waits_for_the_machine_removes_its_ticket_at_once()
    {
        using var animation = new AnimationSandbox();
        using var machine = new SchedulerSandbox();
        // Another process (a script's Blender preview) holds the GPU; the API's animation render needs the whole machine.
        using var script = await machine.Create(table: SchedulerSandbox.RealTable())
            .AcquireAsync(new MachineRequest("blender-preview", "prévia de um script"), default);
        var holder = Path.GetFileName(Assert.Single(machine.Tickets()));
        var (project, revision) = await animation.SavedAsync(30);
        var queue = Queue(animation, machine.Create(table: SchedulerSandbox.RealTable()));
        await queue.StartAsync(default);
        try
        {
            var job = await animation.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
            Assert.True(queue.Enqueue(job.Id));
            var reason = await SchedulerSandbox.WaitForAsync(() => machine.WaitReason("animation-render"), "a espera da máquina");
            Assert.False(string.IsNullOrWhiteSpace(reason));
            Assert.Equal(2, machine.Tickets().Length);
            Assert.Equal(2, machine.BridgeTickets().Length);

            var cancelled = System.Diagnostics.Stopwatch.StartNew();
            Assert.Equal(JobStatus.Cancelled, (await queue.CancelAsync(job.Id, default))!.Status);
            // «Na hora»: the wait ends on the cancel token, within a few poll intervals (50 ms in the sandbox), while
            // the holder still holds the machine; nothing waits for the slot.
            await SchedulerSandbox.WaitUntilAsync(() => machine.Tickets().Length == 1, "o ticket do job cancelado sair", 5);
            Assert.True(cancelled.Elapsed < TimeSpan.FromSeconds(5), $"o ticket saiu em {cancelled.Elapsed}");
            Assert.Equal([holder], machine.Tickets().Select(Path.GetFileName).ToArray());
            Assert.Single(machine.Sidecars());
            Assert.Single(machine.BridgeTickets());
            Assert.Single(machine.Markers());
            Assert.Equal("running", Assert.Single(machine.ReadSidecars()).GetProperty("state").GetString());
            Assert.Equal(0, animation.Processes.RendererCalls);
            await using var db = animation.Factory.CreateDbContext();
            var row = await db.Jobs.AsNoTracking().SingleAsync(j => j.Id == job.Id);
            Assert.Equal(JobStatus.Cancelled, row.Status);
            Assert.Null(row.StartedAt);
        }
        finally { await queue.StopAsync(default); }
    }

    [Theory]
    [InlineData("export", 3600, 0, "long")]
    [InlineData("frame", 1, 1, "short")]                // an image the user waits for: ahead of every test of an agent
    public async Task A_sequence_review_declares_the_time_of_what_was_asked_and_whether_it_is_a_preview(string mode, long end, int images,
        string priority)
    {
        using var animation = new AnimationSandbox();
        using var machine = new SchedulerSandbox();
        using var script = await machine.Create(table: SchedulerSandbox.RealTable())
            .AcquireAsync(new MachineRequest("animation-render", "a máquina inteira"), default);
        var asked = new SequenceReviewSpec(mode, 0, end, new long[images], null, null, null);
        var (project, _) = await animation.SavedAsync(30);
        var job = Job.Create(JobKinds.SequenceReview, project.Id);
        await using (var db = animation.Factory.CreateDbContext())
        {
            await db.Database.OpenConnectionAsync();
            await db.Database.ExecuteSqlRawAsync("PRAGMA foreign_keys = OFF");      // the revision does not matter here
            db.SequenceReviewWorks.Add(new() { Job = job, JobId = job.Id, RevisionId = Guid.NewGuid(), RequestId = Guid.NewGuid(), SpecJson = SequenceReviewJson.Write(asked) });
            await db.SaveChangesAsync();
        }
        var queue = Queue(animation, machine.Create(table: SchedulerSandbox.RealTable()));
        await queue.StartAsync(default);
        try
        {
            queue.Enqueue(job.Id);
            await SchedulerSandbox.WaitUntilAsync(() => machine.Tickets().Length == 2, "o ticket da revisão", 5);
            await SchedulerSandbox.WaitForAsync(() => machine.WaitReason("api-ffmpeg-render"), "a espera da máquina");
            var waiting = machine.ReadSidecars().Single(s => s.GetProperty("kind").GetString() == "api-ffmpeg-render");
            Assert.Equal(SequenceReviewEstimate.Seconds(asked), waiting.GetProperty("estimateS").GetDouble());
            Assert.Contains($"-{priority}-", machine.Tickets().Max(StringComparer.Ordinal));     // the newest: the name starts with the time
        }
        finally { await queue.StopAsync(default); }
    }

    [Fact]
    public void The_estimate_of_a_sequence_review_follows_its_length_and_what_it_draws()
    {
        double Seconds(string mode, long end, params long[] frames) => SequenceReviewEstimate.Seconds(new(mode, 0, end, frames, null, null, null));
        Assert.InRange(Seconds("export", 1079), 60, 95);                        // measured: 73 to 79 s
        Assert.InRange(Seconds("frame", 1, 0), 0.5, 3);
        Assert.True(Seconds("board", 3600, 0, 1800, 3599) < 10);                // three images, not two minutes
        Assert.True(Seconds("audio", 900) < Seconds("segment", 900));
    }

    [Theory]
    [InlineData("frame", 1, 1, true)]
    [InlineData("comparison", 1, 1, true)]
    [InlineData("board", 3600, 6, true)]                // six images, however long the window
    [InlineData("segment", 900, 0, true)]
    [InlineData("audio", 900, 0, true)]
    [InlineData("pause-cut", 3600, 0, false)]           // the only listening mode without a limit
    [InlineData("export", 300, 0, false)]
    [InlineData("qc", 300, 0, false)]
    public void What_the_user_looks_at_while_editing_is_a_preview(string mode, long end, int images, bool preview) =>
        Assert.Equal(preview, SequenceReviewEstimate.IsPreview(new(mode, 0, end, new long[images], null, null, null)));

    [Fact]
    public async Task A_preview_from_the_screen_leaves_no_mark_of_passing_an_older_job()
    {
        using var sandbox = new SchedulerSandbox();
        var holder = await sandbox.Create().AcquireAsync(new MachineRequest("one", "segura a vaga"), default);
        var older = sandbox.Create().AcquireAsync(new MachineRequest("one", "mais antigo"), default);
        await SchedulerSandbox.WaitUntilAsync(() => sandbox.Tickets().Length == 2, "o ticket mais antigo", 5);
        var preview = sandbox.Create().AcquireAsync(new MachineRequest("one", "quadro", TicketQueue.Short), default);
        await SchedulerSandbox.WaitUntilAsync(() => sandbox.Tickets().Length == 3, "o ticket da prévia", 5);
        holder.Dispose();
        using (await preview)
        {
            Assert.False(older.IsCompleted);
            Assert.False(Directory.Exists(Path.Combine(sandbox.SchedulerDirectory, "bypass")));
        }
        (await older).Dispose();
    }

    [Theory]
    [InlineData(NarrationEngines.KokoroModelId, true)]
    [InlineData(NarrationEngines.VoxCpmCloneModelId, false)]
    public async Task A_narration_by_a_voice_of_the_cpu_does_not_ask_for_the_card(string model, bool cpu)
    {
        using var animation = new AnimationSandbox();
        var profile = new NarrationVoiceProfileDocument(model, "1", "", "", "voz", 1m, "en-us");
        var row = new NarrationProfile { Id = Guid.NewGuid(), ProductionProjectId = Guid.NewGuid(), Number = 1,
            DocumentJson = JsonSerializer.Serialize(profile, ProductionJson.Options), CreatedAt = DateTimeOffset.UtcNow };
        var test = new NarrationTestDocument("clipforge.narration-test", 1, "test", profile, ["Um."], 0, false);
        var (narrate, listen) = (Job.Create(JobKinds.Narrate), Job.Create(JobKinds.NarrationTest));
        await using var db = animation.Factory.CreateDbContext();
        await db.Database.OpenConnectionAsync();
        await db.Database.ExecuteSqlRawAsync("PRAGMA foreign_keys = OFF");          // the script does not matter here
        db.AddRange(row, new NarrationWork { Job = narrate, JobId = narrate.Id, ProductionProjectId = row.ProductionProjectId,
            ScriptRevisionId = Guid.NewGuid(), ProfileId = row.Id, RegenerateParagraphIdsJson = "[]" },
            new NarrationTest { Id = Guid.NewGuid(), Number = 1, Kind = "test", Job = listen, JobId = listen.Id, IdempotencyKey = "a", Fingerprint = "b",
                RequestId = "c", DocumentJson = JsonSerializer.Serialize(test, ProductionJson.Options), CreatedAt = DateTimeOffset.UtcNow });
        await db.SaveChangesAsync();
        foreach (var job in new[] { narrate, listen })
            Assert.Equal(new JobTurn(CpuVoice: cpu, MemoryLabel: cpu ? null : model), await JobTurn.ReadAsync(db, job, null, null, default));
        Assert.Equal(new JobTurn(), await JobTurn.ReadAsync(db, Job.Create(JobKinds.Narrate), null, null, default));      // nothing saved: the careful row
    }

    [Fact]
    public async Task Each_whisper_model_of_the_api_learns_its_memory_by_itself()
    {
        using var animation = new AnimationSandbox();
        var settings = new Dictionary<string, string?> { ["Worker:WhisperModel"] = "small.en", ["Narration:Transcription:PortugueseModel"] = "medium" };
        var (media, spoken, heard) = (Job.Create(JobKinds.Transcribe), Job.Create(JobKinds.NarrationTranscribe), Job.Create(JobKinds.NarrationTestTranscribe));
        NarrationVoiceProfileDocument Voice(string language) => new(NarrationEngines.KokoroModelId, "1", "", "", "voz", 1m, language);
        var profile = new NarrationProfile { Id = Guid.NewGuid(), ProductionProjectId = Guid.NewGuid(), Number = 1,
            DocumentJson = JsonSerializer.Serialize(Voice("pt-br"), ProductionJson.Options), CreatedAt = DateTimeOffset.UtcNow };
        var revision = new NarrationRevision { Id = Guid.NewGuid(), ProductionProjectId = profile.ProductionProjectId, ProfileId = profile.Id, Number = 1,
            ScriptRevisionId = Guid.NewGuid(), AudioSha256 = new('a', 64), CreatedAt = DateTimeOffset.UtcNow };
        var test = new NarrationTestDocument("clipforge.narration-test", 1, "test", Voice("en-us"), ["One."], 0, true);
        await using var db = animation.Factory.CreateDbContext();
        await db.Database.OpenConnectionAsync();
        await db.Database.ExecuteSqlRawAsync("PRAGMA foreign_keys = OFF");
        db.AddRange(profile, revision, new NarrationTranscriptionWork { Job = spoken, JobId = spoken.Id, ProductionProjectId = profile.ProductionProjectId,
            NarrationRevisionId = revision.Id }, heard, new NarrationTest { Id = Guid.NewGuid(), Number = 1, Kind = "test", Job = Job.Create(JobKinds.NarrationTest),
                TranscriptionJobId = heard.Id, IdempotencyKey = "a", Fingerprint = "b", RequestId = "c",
                DocumentJson = JsonSerializer.Serialize(test, ProductionJson.Options), CreatedAt = DateTimeOffset.UtcNow });
        await db.SaveChangesAsync();
        async Task<string[]> Labels()
        {
            var labels = new List<string>();
            foreach (var job in new[] { media, spoken, heard })
                labels.Add((await JobTurn.ReadAsync(db, job, null, new ConfigurationBuilder().AddInMemoryCollection(settings).Build(), default)).MemoryLabel ?? "");
            return [.. labels];
        }
        Assert.Equal(["small.en", "medium", "small.en"], await Labels());
        settings["Narration:Transcription:PortugueseModel"] = "small.en";                       // it cannot hear Portuguese: the job says so
        Assert.Equal(["small.en", "", "small.en"], await Labels());
    }

    internal static JobQueue Queue(AnimationSandbox sandbox, MachineScheduler scheduler)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        var media = new MediaService(sandbox.Processes);
        return new JobQueue(sandbox.Factory, sandbox.Paths, media, new TranscriptService(sandbox.Processes, sandbox.Paths, configuration),
            new TranscriptRevisionService(sandbox.Factory, configuration, NullLogger<TranscriptRevisionService>.Instance),
            new YoutubeDownloadService(sandbox.Processes, sandbox.Paths, configuration), new DownloadedVideoStorage(sandbox.Paths, configuration),
            new TranscriptionAudioCache(media, sandbox.Paths, NullLogger<TranscriptionAudioCache>.Instance),
            new RenderValidationService(media), sandbox.Progress, configuration, NullLogger<JobQueue>.Instance, animation: sandbox.Renderer,
            machineScheduler: scheduler);
    }
}
