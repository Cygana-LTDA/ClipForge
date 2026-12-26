using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClipForge.Api.Services.Scheduling;

/// <summary>What a job asks of the machine. API jobs are <c>long</c>.</summary>
/// <param name="Need">Calculated by the job from its own size, instead of the row of the table. What it measures corrects this
/// calculation (<see cref="JobMemory"/>).</param>
/// <param name="MemoryLabel">Tells apart jobs that share a row and take different memory.</param>
public sealed record MachineRequest(
    string Kind,
    string Description,
    string Priority = TicketQueue.Long,
    double? EstimateS = null,
    MachineNeed? Need = null,
    string? Stage = null,
    string? MemoryLabel = null);

/// <summary>Folders and collaborators of a <see cref="MachineScheduler"/>. Null collaborators are loaded like the
/// Python side does (machine.json of the folder, the versioned table, the reader chosen by the environment).</summary>
public sealed record MachineSchedulerOptions
{
    public const string SchedulerDirectoryEnvironment = "CLIPFORGE_SCHEDULER_DIR";
    public const string RenderLockDirectoryEnvironment = "CLIPFORGE_RENDER_LOCK_DIR";
    public const string MeasureLockEnvironment = "CLIPFORGE_HEAVY_MEASURE_LOCK";

    public required string SchedulerDirectory { get; init; }
    public required string RenderLockDirectory { get; init; }
    public required string MeasureLockPath { get; init; }
    public TimeSpan PollInterval { get; init; } = TimeSpan.FromSeconds(2);
    public MachineProfile? Profile { get; init; }
    public JobResourceTable? Table { get; init; }
    public IMachineUsageReader? Usage { get; init; }
    public int? LogicalProcessors { get; init; }

    /// <summary>The processes of the machine, for the memory each job takes. Null asks Windows, or nobody when
    /// <c>CLIPFORGE_SCHEDULER_USAGE</c> is <c>off</c>.</summary>
    public Func<IReadOnlyDictionary<int, ProcessMemory>>? Processes { get; init; }

    /// <summary>Shorter turns had nothing to do, or ended between two readings. Only the tests change it.</summary>
    internal double MinMeasuredSeconds { get; init; } = JobMemory.MinSeconds;

    /// <summary>The same folders as <c>scheduler.scheduler_dir</c>, <c>render_lock_dir</c> and
    /// <c>measure_lock_path</c>: the environment variable when set and not empty, else the per-user default.</summary>
    public static MachineSchedulerOptions FromEnvironment()
    {
        var home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        var local = Nonempty(Environment.GetEnvironmentVariable("LOCALAPPDATA")) ?? Path.Combine(home, ".cache");
        return new MachineSchedulerOptions
        {
            SchedulerDirectory = Nonempty(Environment.GetEnvironmentVariable(SchedulerDirectoryEnvironment))
                ?? Path.Combine(local, "ClipForge", "scheduler"),
            RenderLockDirectory = Nonempty(Environment.GetEnvironmentVariable(RenderLockDirectoryEnvironment))
                ?? Path.Combine(local, "ClipForge", "vertical-ad", "render-lock"),
            MeasureLockPath = Nonempty(Environment.GetEnvironmentVariable(MeasureLockEnvironment))
                ?? Path.Combine(home, ".cache", "clipforge", "animation-f0", "heavy-measure.lock"),
        };
    }

    private static string? Nonempty(string? value) => string.IsNullOrEmpty(value) ? null : value;
}

/// <summary>
/// C# client of the machine scheduler (docs/index.html#agendador-regras): the CPU and GPU slots of this computer
/// shared by every ClipForge script and by the API, through files in <c>%LOCALAPPDATA%\ClipForge\scheduler</c>.
/// </summary>
/// <remarks>
/// <para>The protocol is the module docstring of <c>scheduler/scheduler.py</c>; this class
/// implements the same files and must stay in step with it (the shared fixtures and the cross-process tests check
/// it). A job's turn, re-checked at every poll, in this order: the heavy-measure lock; older copies of render_lock
/// ahead in the render queue R (bridge); waiting tickets ahead in the machine queue (strict order); a SHARED lock on
/// <c>R/active.lock</c>; all-or-nothing slot locks; admission by declared and measured use. Exclusivity comes only
/// from the OS locks (rule 3); the OS drops them when the holder dies (rule 4); nobody holds a slot while waiting for
/// another one, so there is no impasse.</para>
/// <para>Deviations from the Python side, all on purpose: the machine profile is read once at construction (the API's
/// internal slot count is derived from it at startup, so a changed machine.json needs a restart); there is no
/// re-entry by $CLIPFORGE_SCHEDULER_HELD, only by ancestry (an API started by a script that holds a turn); the API process never
/// lowers its own priority (see <see cref="JobProcessPriority"/>); "an ancestor holds the measurement lock" is checked
/// on the process tree as Python does.</para>
/// </remarks>
public sealed class MachineScheduler
{
    public const string Source = "api";
    private static long _sequence = -1;
    private static readonly TimeSpan MeasureLockStale = TimeSpan.FromHours(3);
    private static readonly TimeSpan MeasurePidSlack = TimeSpan.FromSeconds(60);
    private const int HistoryKeep = 20;
    private const int HistoryTailBytes = 512 * 1024;
    private readonly ILogger? _logger;
    private readonly string _queue;
    private readonly string _renderQueue;
    private readonly JobMemoryStore _memory;
    private readonly Func<IReadOnlyDictionary<int, ProcessMemory>>? _processes;
    private readonly double _minMeasuredSeconds;

    public MachineScheduler(MachineSchedulerOptions options, ILogger<MachineScheduler>? logger = null)
    {
        _logger = logger;
        Directory = options.SchedulerDirectory;
        RenderLockDirectory = options.RenderLockDirectory;
        MeasureLockPath = options.MeasureLockPath;
        PollInterval = options.PollInterval > TimeSpan.Zero ? options.PollInterval : TimeSpan.FromSeconds(2);
        _queue = Path.Combine(Directory, "queue");
        _renderQueue = Path.Combine(RenderLockDirectory, "queue");
        Profile = options.Profile ?? MachineProfile.Load(Directory, options.LogicalProcessors);
        Table = options.Table ?? JobResourceTable.Load(JobResourceTable.DefaultPath());
        Usage = options.Usage ?? MachineUsageReaders.FromEnvironment(Profile);
        _memory = new JobMemoryStore(Path.Combine(Directory, JobMemory.FileName));
        _processes = options.Processes ?? (MachineUsageReaders.IsOff() ? null : ProcessMemoryTable.Read);
        _minMeasuredSeconds = options.MinMeasuredSeconds;
    }

    /// <summary>The scheduler of this machine as the scripts see it (environment variables or the per-user folders).
    /// An invalid machine.json or table throws here, which stops the API at startup with a clear message.</summary>
    public static MachineScheduler FromEnvironment(ILogger<MachineScheduler>? logger = null) =>
        new(MachineSchedulerOptions.FromEnvironment(), logger);

    public string Directory { get; }
    public string RenderLockDirectory { get; }
    public string MeasureLockPath { get; }
    public TimeSpan PollInterval { get; }
    public MachineProfile Profile { get; }
    public JobResourceTable Table { get; }
    public IMachineUsageReader Usage { get; }

    public MachineNeed ResolveNeed(string kind, string? stage = null) => Table.ResolveNeed(kind, Profile, stage);

    /// <summary>
    /// Waits for the machine slots of <paramref name="request"/> and returns them as a lease (scheduler.machine_turn).
    /// The ticket, its sidecar, the bridge marker and the bridge ticket exist from the call until the lease is
    /// disposed; cancellation while waiting removes them and throws <see cref="OperationCanceledException"/>.
    /// </summary>
    public async Task<MachineLease> AcquireAsync(MachineRequest request, CancellationToken ct)
    {
        if (request.Priority is not (TicketQueue.Short or TicketQueue.Long))
            throw new ArgumentException($"prioridade de fila desconhecida '{request.Priority}'", nameof(request));
        ct.ThrowIfCancellationRequested();
        var need = request.Need ?? ResolveNeed(request.Kind, request.Stage);
        var (calculated, baseMiB) = (request.Need is not null, need.RamMiB);
        var memoryKey = JobMemory.Key(request.Kind, request.Stage, request.MemoryLabel);
        // One number from here on: the ticket, the wait reasons and the history all carry the corrected one.
        need = need with { RamMiB = JobMemory.Reservation(baseMiB, _memory.Measures(memoryKey, calculated), calculated) };
        System.IO.Directory.CreateDirectory(_queue);
        System.IO.Directory.CreateDirectory(_renderQueue);
        var description = SchedulerFormat.Truncate(request.Description, 300);
        var info = new TicketSidecar
        {
            Kind = request.Kind,
            Stage = request.Stage,
            Description = description,
            Need = need,
            EstimateS = request.EstimateS ?? HistoryEstimate(request.Kind, request.Stage) ?? UnknownEstimateS,
            UpdatedNs = SchedulerFormat.NowNs(),
        };
        var (name, ticket, bridge, seniority) = Enqueue(info, request.Priority);
        info = info with { SeniorityNs = seniority };
        var me = TicketQueue.Parse(Path.Combine(_queue, name));
        SlotSet? slots = null;
        FileStream? shared = null;
        var started = Stopwatch.GetTimestamp();
        try
        {
            string? lastReason = null;
            List<MachineJob> jobs;
            var covered = false;
            var secondsBy = new Dictionary<string, double>();
            var looked = started;
            void CountWait()                    // the time between two looks goes to the reason the first one found
            {
                var now = Stopwatch.GetTimestamp();
                if (lastReason is not null)
                    secondsBy[WaitKey(lastReason)] = secondsBy.GetValueOrDefault(WaitKey(lastReason)) + Stopwatch.GetElapsedTime(looked, now).TotalSeconds;
                looked = now;
            }
            while (true)
            {
                ct.ThrowIfCancellationRequested();
                CountWait();
                jobs = LiveJobs();
                if (InsideAncestorTurn(jobs))
                {
                    // Runs inside the turn of the script this process descends from: no queue, lock check nor
                    // slots (queueing behind it would wait for ever, the script waits for this process).
                    shared = FileLocks.OpenForLock(Path.Combine(RenderLockDirectory, "active.lock"));
                    if (FileLocks.TryLockShared(shared)) { slots = new SlotSet(); covered = true; break; }
                    shared.Dispose();
                    shared = null;
                }
                var mine = jobs.FirstOrDefault(job => job.Name == name) ?? new MachineJob(me, info.ToInfo());
                var fifo = !TicketQueue.ShortsFirst(_queue);
                string? reason;
                var (holder, measured) = ReadMeasureLock();
                if (measured is { } root)
                    jobs = InMeasuredTree(jobs, name, root);
                var old = holder is null ? OldCopyBlockers(name) : new List<QueueTicket>();
                if (holder is not null)
                    reason = $"medição pesada em curso ({holder.Owner}, desde {holder.Since}): nenhum trabalho novo começa";
                else if (old.Count > 0)
                    reason = $"cópia antiga do script na fila à frente: {TicketQueue.Description(old[0], 80)} (pid {old[0].Pid})";
                else if (AheadWaiting(mine, jobs, fifo) is { Count: > 0 } ahead)
                    reason = $"na fila atrás de {ahead.Count} trabalho(s)";
                else
                {
                    shared = FileLocks.OpenForLock(Path.Combine(RenderLockDirectory, "active.lock"));
                    if (!FileLocks.TryLockShared(shared))
                    {
                        shared.Dispose();
                        shared = null;
                        reason = "vaga de render ocupada por um processo sem registro (versão anterior do script)";
                    }
                    else
                    {
                        (slots, reason) = TrySlots(need);
                        if (slots is not null)
                        {
                            var running = jobs.Where(job => job.State == MachineJob.Running && job.Name != name)
                                .Select(job => job.Need(Profile)).ToList();
                            var (fits, reasons) = Admission(need, running, Usage.Read(), Profile);
                            if (fits) break;
                            reason = string.Join("; ", reasons);
                        }
                    }
                    slots?.Release();
                    slots = null;
                    if (shared is not null)
                    {
                        FileLocks.Unlock(shared);
                        shared.Dispose();
                        shared = null;
                    }
                }
                if (reason != lastReason)
                {
                    // Rule 9: whoever waits says why, in the sidecar (shown by scheduler.py --status) and in the log.
                    info = info with { WaitReason = reason, UpdatedNs = SchedulerFormat.NowNs() };
                    SchedulerFormat.WriteJsonAtomic(SidecarPath(name), info);
                    _logger?.LogInformation("{Description}: aguardando a vaga da máquina: {Reason}", description, reason);
                }
                lastReason = reason;
                await Task.Delay(PollInterval, ct);
            }

            CountWait();
            var waited = Stopwatch.GetElapsedTime(started, looked).TotalSeconds;
            var startedNs = SchedulerFormat.NowNs();
            info = info with { State = MachineJob.Running, Slots = slots.Names, WaitReason = null, StartedNs = startedNs, UpdatedNs = startedNs };
            SchedulerFormat.WriteJsonAtomic(SidecarPath(name), info);
            NoteAcquired(new MachineJob(me, info.ToInfo()), jobs);
            HistoryAppend(new Dictionary<string, object?>
            {
                ["event"] = "start", ["ticket"] = name, ["kind"] = request.Kind, ["stage"] = request.Stage,
                ["pid"] = Environment.ProcessId, ["source"] = Source, ["slots"] = slots.Names, ["t"] = SchedulerFormat.NowNs(),
                ["waitS"] = Math.Round(waited, 3), ["description"] = SchedulerFormat.Truncate(description, 120),
                // as scheduler.machine_turn: the last reason it waited for (null when it started at its first look),
                // read by the acceptance checks
                ["waitReason"] = lastReason,
                ["waitSecondsBy"] = secondsBy.ToDictionary(item => item.Key, item => Math.Round(item.Value, 3)),
                ["need"] = need,
            });
            _logger?.LogInformation("{Description}: vez da máquina obtida após {Seconds:0} s ({Slots})", description, waited,
                string.Join(", ", slots.Names));
            var lower = request.Priority == TicketQueue.Long && need.Render && Profile.LowersLongJobs;
            // Inside the turn of a script, that script measures the whole tree, this job included.
            var memory = covered || _processes is null ? null : new JobMemoryAccount(memoryKey, baseMiB, calculated, new JobMemoryMeter(_processes));
            var lease = new MachineLease(this, name, request.Kind, request.Stage, description, need, slots, shared!, ticket, bridge, waited, lower, memory);
            slots = null;
            shared = null;
            return lease;
        }
        catch
        {
            slots?.Release();
            if (shared is not null)
            {
                FileLocks.Unlock(shared);
                shared.Dispose();
            }
            Drop(name, ticket, bridge);
            throw;
        }
    }

    internal void Release(MachineLease lease, SlotSet slots, FileStream shared, FileStream ticket, FileStream bridge, double runSeconds)
    {
        try
        {
            var end = new Dictionary<string, object?>
            {
                ["event"] = "end", ["ticket"] = lease.Ticket, ["kind"] = lease.Kind, ["stage"] = lease.Stage,
                ["pid"] = Environment.ProcessId, ["source"] = Source, ["slots"] = lease.Slots, ["t"] = SchedulerFormat.NowNs(),
                ["durationS"] = Math.Round(runSeconds, 3),
            };
            if (SettleMemory(lease, runSeconds) is > 0 and var peak)
            {
                end["peakRamMiB"] = (long)Math.Round(peak);
                end["reservedRamMiB"] = (long)Math.Round(lease.Need.RamMiB);
            }
            HistoryAppend(end);
        }
        finally
        {
            slots.Release();
            FileLocks.Unlock(shared);
            shared.Dispose();
            Drop(lease.Ticket, ticket, bridge);
            _logger?.LogInformation("Vaga da máquina liberada após {Seconds:0} s ({Kind})", runSeconds, lease.Kind);
        }
    }

    /// <summary>Keeps what the job took, before its slots go to the next one, and says in the log when it was more than it had
    /// reserved. Returns the peak in MiB; 0 when nothing was measured.</summary>
    private double SettleMemory(MachineLease lease, double runSeconds)
    {
        if (lease.Memory is not { } memory) return 0;
        var peak = memory.Meter.Stop();
        if (peak <= 0 || memory.BaseMiB <= 0) return peak;
        _memory.Note(memory.Key, peak, memory.BaseMiB, memory.Calculated,
            lease.Completed && !memory.Meter.Reused && runSeconds >= _minMeasuredSeconds);
        if (JobMemory.Warning(peak, lease.Need.RamMiB, memory.BaseMiB, $"«{SchedulerFormat.Truncate(lease.Description, 80)}»") is { } warning)
            _logger?.LogWarning("Agendador da máquina: {Warning}", warning);
        return peak;
    }

    // ------------------------------------------------------------------ pure functions (shared fixtures)

    /// <summary>
    /// Rule 5 (<c>scheduler.admission</c>). With other jobs of the scheduler running, for CPU, RAM and VRAM
    /// <c>max(measured, reserved) + declared &lt; limit</c>, where reserved is what the running jobs declared (a job that
    /// has just started counts by its peak). Alone, the job starts unless the machine is already over the limit from
    /// outside: waiting could not free anything of ours, and a job whose own peak is above the limit (VoxCPM2 on an
    /// 8 GB card) would otherwise never run. A resource with no data is not checked; VRAM only concerns jobs that touch
    /// the card. Returns the reasons in pt-BR, formatted exactly as Python does.
    /// </summary>
    public static (bool Fits, IReadOnlyList<string> Reasons) Admission(MachineNeed need, IReadOnlyList<MachineNeed> running,
        Usage usage, MachineProfile profile)
    {
        var alone = running.Count == 0;
        var reasons = new List<string>();
        var checks = new (string Name, double? Total, double? Measured, double Reserved, double Declared, double Percent, bool Applies)[]
        {
            ("CPU", 100.0, usage.CpuPercent, Sum(running, r => r.CpuPercent), need.CpuPercent, profile.CpuLimit, true),
            ("RAM", usage.RamTotalMiB, usage.RamUsedMiB, Sum(running, r => r.RamMiB), need.RamMiB, profile.RamLimit, true),
            ("VRAM", usage.VramTotalMiB, usage.VramUsedMiB, Sum(running, r => r.VramMiB), need.VramMiB, profile.VramLimit,
                need.Gpu || need.VramMiB > 0),
        };
        foreach (var (name, total, measured, reserved, declared, percent, applies) in checks)
        {
            if (!applies || total is not { } whole || whole <= 0) continue;
            var limit = percent / 100.0 * whole;
            var pct = SchedulerFormat.General(percent);
            if (alone)
            {
                if (measured is not { } used || used < limit) continue;
                reasons.Add(name == "CPU"
                    ? $"CPU: {SchedulerFormat.Fixed(used, 0)}% em uso por outros programas, acima do limite de {pct}%"
                    : $"{name}: {Gb(used)} de {Gb(whole)} em uso por outros programas, acima do limite de {pct}% ({Gb(limit)})");
                continue;
            }
            var baseline = Math.Max(measured ?? 0.0, reserved);
            if (baseline + declared < limit) continue;
            var missing = baseline + declared - limit;
            string Show(double value) => name == "CPU" ? $"{SchedulerFormat.Fixed(value, 0)}%" : Gb(value);
            var of = name == "CPU" ? "" : $" de {Gb(whole)}";
            // the larger of the two counts, and the reason says which: a declaration is not use
            var how = reserved > (measured ?? 0.0)
                ? "reservados pelos trabalhos em curso (" + (measured is { } seen ? $"medidos: {Show(seen)}" : "sem medição") + ")"
                : "em uso";
            var lack = name == "CPU" ? $"{SchedulerFormat.Fixed(missing, 0)} pontos" : Gb(missing);
            reasons.Add($"{name}: {Show(baseline)}{of} {how}, faltam {lack} (limite {pct}%, este trabalho declara {Show(declared)})");
        }
        return (reasons.Count == 0, reasons);
    }

    private static double Sum(IReadOnlyList<MachineNeed> running, Func<MachineNeed, double> pick)
    {
        var total = 0.0;                    // left to right, like Python's sum()
        foreach (var need in running) total += pick(need);
        return total;
    }

    // How each reason begins, here and in the scripts (scheduler.WAIT_KEYS): the texts carry numbers that change at every look.
    private static readonly (string Text, string Key)[] WaitKeys =
    [
        ("na fila atrás de", "queue"), ("medição pesada em curso", "measurement"), ("cópia antiga", "old-copy"),
        ("vaga de render ocupada", "old-copy"), ("vagas de CPU:", "cpu-slot"), ("GPU ocupada", "gpu-slot"),
        ("um trabalho com a máquina inteira", "whole-machine"), ("CPU:", "cpu"), ("RAM:", "ram"), ("VRAM:", "vram"),
    ];

    /// <summary>The kind of a wait reason (<c>scheduler.wait_key</c>), which the history counts seconds by. Who lacks two resources
    /// waits for both at once: <c>cpu+ram</c>, one kind of its own, so that the seconds of all the kinds add up to the wait.</summary>
    public static string WaitKey(string reason)
    {
        var found = reason.Split("; ").SelectMany(part => WaitKeys.Where(item => part.StartsWith(item.Text, StringComparison.Ordinal)))
            .Select(item => item.Key).Distinct().ToArray();
        return found.Length > 0 ? string.Join('+', found) : "other";
    }

    /// <summary>MiB as GB with one decimal and a comma (<c>scheduler._gb</c>).</summary>
    public static string Gb(double mib) => SchedulerFormat.Fixed(mib / 1024, 1).Replace('.', ',') + " GB";

    /// <summary><c>scheduler.machine_key</c>; with the starvation guard on (<paramref name="fifo"/>) everyone is ordered by
    /// seniority.</summary>
    public static MachineOrderKey MachineKey(MachineJob job, bool fifo) => fifo
        ? new MachineOrderKey(job.OnScreen ? 0 : 1, 0.0, job.Ticket.SeniorityNs, job.Name)
        : new MachineOrderKey(job.Preview ? 0 : 1, job.EstimateS ?? double.PositiveInfinity, job.Ticket.SeniorityNs, job.Name);

    /// <summary>Waiting (or seat) tickets ahead of <paramref name="me"/>, in key order. Running tickets are ignored: the
    /// slots handle them. A job behind never passes a job waiting ahead, even when it would fit.</summary>
    public static IReadOnlyList<MachineJob> AheadWaiting(MachineJob me, IEnumerable<MachineJob> jobs, bool fifo)
    {
        var mine = MachineKey(me, fifo);
        return jobs.Where(job => job.Name != me.Name && job.State != MachineJob.Running && MachineKey(job, fifo) < mine)
            .OrderBy(job => MachineKey(job, fifo)).ToList();
    }

    // ------------------------------------------------------------------ files of the queue

    private string SidecarPath(string name) => Path.Combine(_queue, TicketStem(name) + ".job.json");

    private static string TicketStem(string name) => name.EndsWith(".ticket", StringComparison.Ordinal) ? name[..^".ticket".Length] : name;

    private (string Name, long Seniority) NewName(string priority)
    {
        var now = SchedulerFormat.NowNs();
        var sequence = Interlocked.Increment(ref _sequence);
        return ($"{now:D20}-{Environment.ProcessId}-{priority}-{now:D20}-{sequence}.ticket", now);
    }

    /// <summary>Sidecar, machine ticket, bridge marker and bridge ticket, in this order (<c>scheduler._enqueue</c>): a
    /// live ticket without a readable sidecar would count as a whole-machine job, and a live bridge ticket without its
    /// marker would look like an older copy of the scripts.</summary>
    private (string Name, FileStream Ticket, FileStream Bridge, long Seniority) Enqueue(TicketSidecar info, string priority)
    {
        while (true)
        {
            var (name, seniority) = NewName(priority);
            var ticketPath = Path.Combine(_queue, name);
            var bridgePath = Path.Combine(_renderQueue, name);
            if (File.Exists(ticketPath) || File.Exists(bridgePath)) continue;
            SchedulerFormat.WriteJsonAtomic(SidecarPath(name), info with { SeniorityNs = seniority });
            FileStream ticket;
            try
            {
                ticket = CreateLocked(ticketPath, info.Description);
            }
            catch (IOException) when (File.Exists(ticketPath))
            {
                continue;
            }
            try
            {
                File.WriteAllText(Path.Combine(_renderQueue, TicketStem(name) + ".machine"), Directory, SchedulerFormat.Utf8);
                var bridge = CreateLocked(bridgePath, info.Description);
                return (name, ticket, bridge, seniority);
            }
            catch
            {
                Drop(name, ticket, null);
                throw;
            }
        }
    }

    private static FileStream CreateLocked(string path, string body)
    {
        var file = new FileStream(path, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.ReadWrite | FileShare.Delete);
        try
        {
            var bytes = SchedulerFormat.Utf8.GetBytes(body);
            file.Write(bytes);
            file.Flush();
            if (FileLocks.TryLockExclusive(file)) return file;
        }
        catch
        {
            file.Dispose();
            SchedulerFormat.TryDelete(path);
            throw;
        }
        file.Dispose();
        SchedulerFormat.TryDelete(path);
        throw new IOException($"agendador: não consegui travar o próprio ticket {Path.GetFileName(path)}");
    }

    /// <summary>Removes a job's files (<c>scheduler._drop</c>): bridge ticket before its marker (a marker-less live bridge
    /// would look like an older copy for a moment), machine ticket before its sidecar. Python opens tickets without
    /// FILE_SHARE_DELETE while it checks them, so deletes retry briefly; whatever is left is an unlocked ticket that the
    /// stale rule removes later.</summary>
    private void Drop(string name, FileStream? ticket, FileStream? bridge)
    {
        foreach (var (file, path) in new[] { (bridge, Path.Combine(_renderQueue, name)), (ticket, Path.Combine(_queue, name)) })
        {
            if (file is not null)
            {
                FileLocks.Unlock(file);
                file.Dispose();
            }
            SchedulerFormat.TryDelete(path, attempts: 50);
            if (Path.GetDirectoryName(path) == _renderQueue)
                SchedulerFormat.TryDelete(Path.Combine(_renderQueue, TicketStem(name) + ".machine"), attempts: 50);
        }
        SchedulerFormat.TryDelete(SidecarPath(name), attempts: 50);
    }

    /// <summary>Live tickets of the machine queue with their sidecars; stale tickets and orphan sidecars (older than the
    /// creation grace) go (<c>scheduler.live_jobs</c>).</summary>
    internal List<MachineJob> LiveJobs()
    {
        if (!System.IO.Directory.Exists(_queue)) return [];
        var jobs = TicketQueue.LiveTickets(_queue, Say).Select(ticket => new MachineJob(ticket, SidecarInfo.Read(SidecarPath(ticket.Name)))).ToList();
        var names = jobs.Select(job => job.Ticket.Stem).ToHashSet(StringComparer.Ordinal);
        var now = SchedulerFormat.NowNs();
        foreach (var side in Files(_queue, ".job.json"))
        {
            var stem = Path.GetFileName(side)[..^".job.json".Length];
            if (!names.Contains(stem) && !File.Exists(Path.Combine(_queue, stem + ".ticket"))
                && (now - TicketQueue.TicketNs(stem)) / 1e9 > TicketQueue.StaleGrace.TotalSeconds)
                SchedulerFormat.TryDelete(side);
        }
        return jobs;
    }

    /// <summary>Live tickets of older copies of render_lock that are ahead of this job's bridge ticket in their own order
    /// (step 2 of the protocol). A live ticket of R without a <c>.machine</c> marker belongs to an older copy; orphan
    /// markers are removed on the way.</summary>
    internal List<QueueTicket> OldCopyBlockers(string myName)
    {
        if (!System.IO.Directory.Exists(_renderQueue)) return [];
        var live = TicketQueue.LiveTickets(_renderQueue, Say);
        var names = live.Select(ticket => ticket.Stem).ToHashSet(StringComparer.Ordinal);
        var now = SchedulerFormat.NowNs();
        var markers = new HashSet<string>(StringComparer.Ordinal);
        foreach (var marker in Files(_renderQueue, ".machine"))
        {
            var stem = Path.GetFileName(marker)[..^".machine".Length];
            if (names.Contains(stem)) markers.Add(stem);
            else if ((now - TicketQueue.TicketNs(stem)) / 1e9 > TicketQueue.StaleGrace.TotalSeconds) SchedulerFormat.TryDelete(marker);
        }
        var me = TicketQueue.Parse(Path.Combine(_renderQueue, myName));
        var first = TicketQueue.ShortsFirst(_renderQueue);
        return live.Where(ticket => ticket.Name != myName && !markers.Contains(ticket.Stem)
                && (ticket.Legacy
                    ? string.CompareOrdinal(ticket.Name, myName) < 0
                    : TicketQueue.OrderKey(ticket, first) < TicketQueue.OrderKey(me, first)))
            .ToList();
    }

    private static IEnumerable<string> Files(string folder, string suffix)
    {
        try
        {
            return System.IO.Directory.EnumerateFiles(folder, "*" + suffix).Where(path => path.EndsWith(suffix, StringComparison.Ordinal)).ToList();
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return []; }
    }

    private void Say(string message) => _logger?.LogInformation("Agendador da máquina: {Message}", message);

    /// <summary>The heavy-measure.lock holder that blocks new jobs, or null: absent, stale (3 h by <c>startedAt</c> or
    /// <c>timestamp</c>, the measure_lock.py rule; never deleted here), its process gone, or held by this process or an
    /// ancestor (the measurement itself runs jobs). An unreadable lock still blocks.</summary>
    public MeasureLockHolder? ReadMeasureLockHolder() => ReadMeasureLock().Holder;

    /// <summary>A running turn of a script this process descends from (<c>scheduler._held_from_ancestor</c>): run_tests
    /// around an end-to-end test that starts the API. A turn of an API process never counts.</summary>
    private static bool InsideAncestorTurn(List<MachineJob> jobs)
    {
        IReadOnlyList<int>? up = null;
        foreach (var job in jobs)
        {
            if (job.State != MachineJob.Running || job.Info?.Source != "python" || !int.TryParse(job.Ticket.Pid, out var pid))
                continue;
            up ??= ProcessAncestry.Verified(Environment.ProcessId);
            if (up.Contains(pid)) return true;
        }
        return false;
    }

    /// <summary>A measured job only queues behind the running ones and those of its own measurement: whoever waits
    /// outside it starts when the measurement ends, so letting it go first would leave both waiting for ever
    /// (<c>scheduler.measuring_tree</c>).</summary>
    private static List<MachineJob> InMeasuredTree(List<MachineJob> jobs, string mine, int root) =>
        jobs.Where(job => job.Name == mine || job.State == MachineJob.Running
            || (int.TryParse(job.Ticket.Pid, out var pid) && (pid == root || ProcessAncestry.Of(pid).Contains(root))))
            .ToList();

    /// <summary>Who blocks new jobs, and the pid of the measurement this process runs inside, when it does.</summary>
    private (MeasureLockHolder? Holder, int? MeasuredRoot) ReadMeasureLock()
    {
        byte[] bytes;
        try
        {
            bytes = File.ReadAllBytes(MeasureLockPath);
        }
        catch (Exception error) when (error is FileNotFoundException or DirectoryNotFoundException) { return (null, null); }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return (UnknownHolder(), null); }
        Dictionary<string, JsonElement> holder;
        try
        {
            // Python reads it with read_text("utf-8") and json.loads: a BOM or invalid UTF-8 is unreadable there too.
            var text = new UTF8Encoding(false, true).GetString(bytes);
            using var document = JsonDocument.Parse(text);
            if (document.RootElement.ValueKind != JsonValueKind.Object) return (UnknownHolder(), null);
            holder = SchedulerFormat.Members(document.RootElement.Clone());
        }
        catch (Exception error) when (error is JsonException or DecoderFallbackException or ArgumentException)
        {
            return (UnknownHolder(), null);
        }
        string? Text(string key) => holder.TryGetValue(key, out var value) && !SchedulerFormat.IsNull(value)
            ? value.ValueKind == JsonValueKind.String ? value.GetString() : value.GetRawText()
            : null;
        var stamp = Nonempty(Text("startedAt")) ?? Nonempty(Text("timestamp"));
        DateTimeOffset? written = stamp is not null
            && DateTimeOffset.TryParse(stamp, CultureInfo.InvariantCulture, DateTimeStyles.AssumeLocal, out var since) ? since : null;
        if (DateTimeOffset.UtcNow - written > MeasureLockStale)
            return (null, null);
        if (holder.TryGetValue("pid", out var pidElement) && SchedulerFormat.IsInteger(pidElement, out var pid)
            && pid is > 0 and <= int.MaxValue)
        {
            var owner = (int)pid;
            if (OwnerGone(owner, written))
                return (null, null);
            if (owner == Environment.ProcessId || ProcessAncestry.Of(Environment.ProcessId).Contains(owner))
                return (null, owner);
        }
        return (new MeasureLockHolder(Text("owner") ?? "?", stamp ?? "?"), null);
    }

    /// <summary>An unreadable lock blocks until the file is stale: one left half written by a shutdown does not
    /// hold the queue for ever.</summary>
    private MeasureLockHolder? UnknownHolder()
    {
        var written = File.GetLastWriteTimeUtc(MeasureLockPath);
        return written.Year > 1601 && DateTime.UtcNow - written > MeasureLockStale ? null : Scheduling.MeasureLockHolder.Unknown;
    }

    /// <summary>The process that wrote the lock is not there any more: no process has its pid, or the one that has it
    /// was created after the lock was written (a reused pid). In doubt, false: a living owner is never released
    /// (<c>scheduler._holder_gone</c>).</summary>
    private static bool OwnerGone(int pid, DateTimeOffset? written)
    {
        try
        {
            using var process = Process.GetProcessById(pid);
            if (process.HasExited) return true;
            return written is { } stamp && process.StartTime.ToUniversalTime() > stamp.UtcDateTime + MeasurePidSlack;
        }
        catch (ArgumentException) { return true; }               // no process has this pid
        catch (Exception error) when (error is InvalidOperationException or System.ComponentModel.Win32Exception
            or NotSupportedException) { return false; }
    }

    private static string? Nonempty(string? value) => string.IsNullOrEmpty(value) ? null : value;

    /// <summary>All or nothing (rule 4): any free <c>cpu-&lt;i&gt;</c> for the declared CPU slots plus <c>gpu.lock</c>,
    /// without waiting; when one is missing the ones taken are released.</summary>
    internal (SlotSet? Slots, string Reason) TrySlots(MachineNeed need)
    {
        var got = new SlotSet();
        for (var index = 0; index < Profile.CpuSlots; index++)
        {
            if (got.Count == need.CpuSlots) break;
            var file = FileLocks.OpenForLock(Path.Combine(Directory, $"cpu-{index}.lock"));
            if (FileLocks.TryLockExclusive(file)) got.Add($"cpu-{index}", file);
            else file.Dispose();
        }
        if (got.Count < need.CpuSlots)
        {
            var free = got.Count;
            got.Release();
            return (null, $"vagas de CPU: precisa de {need.CpuSlots}, {free} livre(s) de {Profile.CpuSlots}");
        }
        if (need.Gpu)
        {
            var file = FileLocks.OpenForLock(Path.Combine(Directory, "gpu.lock"));
            if (!FileLocks.TryLockExclusive(file))
            {
                file.Dispose();
                got.Release();
                return (null, "GPU ocupada por outro trabalho (uma vaga de GPU por máquina)");
            }
            got.Add("gpu", file);
        }
        return (got, "");
    }

    /// <summary>Starvation guard («proteção de 3», <c>scheduler._note_acquired</c>). Only a job that just took its slots
    /// writes, right after taking them; a lost mark only shortens the guard by one, so failures are ignored.</summary>
    private void NoteAcquired(MachineJob me, IReadOnlyList<MachineJob> jobs)
    {
        try
        {
            var folder = Path.Combine(Directory, "bypass");
            // A preview from the screen leaves no mark: after three of them the user's own export would wait for the agents.
            var passed = !me.OnScreen && jobs.Any(job => job.Name != me.Name && job.State != MachineJob.Running
                && job.Ticket.SeniorityNs < me.Ticket.SeniorityNs);
            if (passed)
            {
                System.IO.Directory.CreateDirectory(folder);
                using var mark = new FileStream(Path.Combine(folder, me.Ticket.Stem + ".mark"), FileMode.OpenOrCreate,
                    FileAccess.Write, FileShare.ReadWrite | FileShare.Delete);
            }
            else if (!me.OnScreen && System.IO.Directory.Exists(folder))
            {
                foreach (var mark in Files(folder, ".mark")) SchedulerFormat.TryDelete(mark);
            }
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
    }

    /// <summary>One JSON line in <c>history.jsonl</c> under an exclusive lock of <c>history.lock</c> (several processes
    /// append). History is for estimates and display only: after 1 s without the lock, or on any I/O error, the line
    /// is dropped and the job keeps its turn.</summary>
    private void HistoryAppend(Dictionary<string, object?> record)
    {
        try
        {
            using var lockFile = FileLocks.OpenForLock(Path.Combine(Directory, "history.lock"));
            var deadline = Stopwatch.GetTimestamp() + Stopwatch.Frequency;
            while (!FileLocks.TryLockExclusive(lockFile))
            {
                if (Stopwatch.GetTimestamp() > deadline) return;
                Thread.Sleep(10);
            }
            try
            {
                File.AppendAllText(Path.Combine(Directory, "history.jsonl"),
                    JsonSerializer.Serialize(record, SchedulerFormat.Json) + "\n", SchedulerFormat.Utf8);
            }
            finally { FileLocks.Unlock(lockFile); }
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
    }

    /// <summary>What the sidecar says when nobody knows how long the job takes. The scripts write a class above the seconds in
    /// this same field (<c>scheduler.order_seconds</c>): without a number, a job asked for on the screen would wait behind all
    /// of them; with this one it is the last among the API's jobs and ahead of every class (<c>scheduler.API_UNKNOWN_S</c>).</summary>
    internal const double UnknownEstimateS = 40_000;

    /// <summary>Median run time of the last 20 runs of this kind (and stage, when given), from the tail of the history
    /// (<c>scheduler.history_estimate</c>); null without history.</summary>
    internal double? HistoryEstimate(string kind, string? stage)
    {
        string text;
        long size;
        try
        {
            using var file = new FileStream(Path.Combine(Directory, "history.jsonl"), FileMode.Open, FileAccess.Read,
                FileShare.ReadWrite | FileShare.Delete);
            size = file.Length;
            file.Seek(Math.Max(0, size - HistoryTailBytes), SeekOrigin.Begin);
            using var reader = new StreamReader(file, new UTF8Encoding(false, false));
            text = reader.ReadToEnd();
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return null; }
        var runs = new List<double>();
        foreach (var line in text.Split('\n').Skip(size > HistoryTailBytes ? 1 : 0))
        {
            try
            {
                using var document = JsonDocument.Parse(line.TrimEnd('\r'));
                if (document.RootElement.ValueKind != JsonValueKind.Object) continue;
                var record = SchedulerFormat.Members(document.RootElement);
                string? Text(string key) => record.TryGetValue(key, out var value) && value.ValueKind == JsonValueKind.String ? value.GetString() : null;
                if (Text("event") == "end" && Text("kind") == kind && (stage is null || Text("stage") == stage)
                    && record.TryGetValue("durationS", out var duration) && SchedulerFormat.IsNumber(duration, out var seconds))
                    runs.Add(seconds);
            }
            catch (JsonException) { }
        }
        if (runs.Count == 0) return null;
        var recent = runs.TakeLast(HistoryKeep).Order().ToList();
        var middle = recent.Count / 2;
        return recent.Count % 2 == 1 ? recent[middle] : (recent[middle - 1] + recent[middle]) / 2;
    }
}

/// <summary>Who holds the heavy-measure lock, for the waiting reason.</summary>
public sealed record MeasureLockHolder(string Owner, string Since)
{
    public static MeasureLockHolder Unknown { get; } = new("desconhecido", "?");
}

/// <summary>Slot lock handles held by one job, released together.</summary>
internal sealed class SlotSet
{
    private readonly List<(string Name, FileStream File)> _handles = [];

    public int Count => _handles.Count;

    public IReadOnlyList<string> Names => _handles.Select(handle => handle.Name).ToList();

    public void Add(string name, FileStream file) => _handles.Add((name, file));

    public void Release()
    {
        foreach (var (_, file) in _handles)
        {
            FileLocks.Unlock(file);
            file.Dispose();
        }
        _handles.Clear();
    }
}

/// <summary>
/// The machine slots of one job. Dispose (idempotent) writes the history <c>end</c> line, releases the slots and the
/// shared lock of <c>R/active.lock</c>, then removes the ticket files in the Python order.
/// </summary>
public sealed class MachineLease : IDisposable
{
    private readonly MachineScheduler _owner;
    private readonly SlotSet _slots;
    private readonly FileStream _shared;
    private readonly FileStream _ticket;
    private readonly FileStream _bridge;
    private readonly long _started = Stopwatch.GetTimestamp();
    private int _disposed;

    internal MachineLease(MachineScheduler owner, string ticket, string kind, string? stage, string description, MachineNeed need, SlotSet slots,
        FileStream shared, FileStream ticketFile, FileStream bridgeFile, double waitSeconds, bool lowerProcessPriority, JobMemoryAccount? memory)
    {
        _owner = owner;
        Ticket = ticket;
        Kind = kind;
        Stage = stage;
        Description = description;
        Need = need;
        Memory = memory;
        _slots = slots;
        Slots = slots.Names;
        _shared = shared;
        _ticket = ticketFile;
        _bridge = bridgeFile;
        WaitSeconds = waitSeconds;
        LowerProcessPriority = lowerProcessPriority;
    }

    public string Ticket { get; }
    public string Kind { get; }
    public string? Stage { get; }
    public string Description { get; }
    public MachineNeed Need { get; }
    internal JobMemoryAccount? Memory { get; }
    internal bool Completed { get; private set; }
    public IReadOnlyList<string> Slots { get; }
    public double WaitSeconds { get; }

    /// <summary>A long job of a <c>render</c> row on a profile with <c>longJobPriority: belowNormal</c>: the processes it
    /// starts run «abaixo do normal».</summary>
    public bool LowerProcessPriority { get; }

    /// <summary>Counts what the job starts, or null when nobody measures (<see cref="JobMemoryMeter.Current"/>).</summary>
    public JobMemoryMeter? Meter => Memory?.Meter;

    /// <summary>The work went to its end. Without this call a job counts as one that failed or was cancelled, and what it took can
    /// only raise the next reservation: a run that stopped early must not teach that little memory is enough. Nor must one that
    /// found the heavy part ready, which says so with <see cref="JobMemoryMeter.NoteReused"/>.</summary>
    public void WorkCompleted() => Completed = true;

    public void Dispose()
    {
        if (Interlocked.Exchange(ref _disposed, 1) == 1) return;
        _owner.Release(this, _slots, _shared, _ticket, _bridge, Stopwatch.GetElapsedTime(_started).TotalSeconds);
    }
}

/// <summary>The sidecar this process writes (<c>scheduler._info</c> plus <c>seniorityNs</c>), field names and order as
/// in Python.</summary>
internal sealed record TicketSidecar
{
    [JsonPropertyName("schema")] public string Schema { get; init; } = SidecarInfo.Schema;
    [JsonPropertyName("version")] public int Version { get; init; } = SidecarInfo.Version;
    [JsonPropertyName("kind")] public required string Kind { get; init; }
    [JsonPropertyName("stage")] public string? Stage { get; init; }
    [JsonPropertyName("description")] public required string Description { get; init; }
    [JsonPropertyName("need")] public required MachineNeed Need { get; init; }
    [JsonPropertyName("estimateS")] public double? EstimateS { get; init; }
    [JsonPropertyName("state")] public string State { get; init; } = MachineJob.Waiting;
    [JsonPropertyName("slots")] public IReadOnlyList<string> Slots { get; init; } = [];
    [JsonPropertyName("pid")] public int Pid { get; init; } = Environment.ProcessId;
    [JsonPropertyName("source")] public string Source { get; init; } = MachineScheduler.Source;
    [JsonPropertyName("waitReason")] public string? WaitReason { get; init; }
    [JsonPropertyName("startedNs")] public long? StartedNs { get; init; }
    [JsonPropertyName("updatedNs")] public long UpdatedNs { get; init; }
    [JsonPropertyName("seniorityNs")] public long SeniorityNs { get; init; }

    public SidecarInfo ToInfo()
    {
        using var document = JsonDocument.Parse(JsonSerializer.Serialize(this, SchedulerFormat.Json));
        return SidecarInfo.FromJson(document.RootElement)!;
    }
}

/// <summary>Parent chain of a process (Toolhelp snapshot), for "the measurement lock is held by an ancestor": a venv
/// python.exe on Windows is a launcher with the real interpreter as its child, so the holder may be several levels up.
/// Display-grade data: any failure returns an empty chain (the lock then blocks, the safe side).</summary>
internal static class ProcessAncestry
{
    public static IReadOnlyList<int> Of(int pid, int limit = 64)
    {
        var parents = ParentPids();
        var chain = new List<int>();
        var seen = new HashSet<int> { pid };
        while (chain.Count < limit && parents.TryGetValue(pid, out var parent) && parent > 0 && seen.Add(parent))
        {
            chain.Add(parent);
            pid = parent;
        }
        return chain;
    }

    /// <summary><see cref="Of"/> cut where a parent was created after its child: the system gave the pid of a gone
    /// parent to a newer process. What cannot be asked ends the chain too.</summary>
    public static IReadOnlyList<int> Verified(int pid)
    {
        var chain = new List<int>();
        if (Born(pid) is not { } born) return chain;
        foreach (var parent in Of(pid))
        {
            if (Born(parent) is not { } before || before > born) break;
            chain.Add(parent);
            born = before;
        }
        return chain;
    }

    private static DateTime? Born(int pid)
    {
        try
        {
            using var process = Process.GetProcessById(pid);
            return process.StartTime.ToUniversalTime();
        }
        catch (Exception error) when (error is ArgumentException or InvalidOperationException
            or System.ComponentModel.Win32Exception or NotSupportedException) { return null; }
    }

    private static Dictionary<int, int> ParentPids()
    {
        var parents = new Dictionary<int, int>();
        if (!OperatingSystem.IsWindows()) return parents;
        var snapshot = CreateToolhelp32Snapshot(0x2, 0);           // TH32CS_SNAPPROCESS
        if (snapshot == IntPtr.Zero || snapshot == new IntPtr(-1)) return parents;
        try
        {
            var entry = new ProcessEntry32 { Size = (uint)Marshal.SizeOf<ProcessEntry32>() };
            for (var ok = Process32FirstW(snapshot, ref entry); ok; ok = Process32NextW(snapshot, ref entry))
                parents[(int)entry.ProcessId] = (int)entry.ParentProcessId;
        }
        finally { CloseHandle(snapshot); }
        return parents;
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct ProcessEntry32
    {
        public uint Size;
        public uint Usage;
        public uint ProcessId;
        public IntPtr DefaultHeapId;
        public uint ModuleId;
        public uint Threads;
        public uint ParentProcessId;
        public int PriorityClassBase;
        public uint Flags;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)] public string ExeFile;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr CreateToolhelp32Snapshot(uint flags, uint processId);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool Process32FirstW(IntPtr snapshot, ref ProcessEntry32 entry);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool Process32NextW(IntPtr snapshot, ref ProcessEntry32 entry);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseHandle(IntPtr handle);
}
