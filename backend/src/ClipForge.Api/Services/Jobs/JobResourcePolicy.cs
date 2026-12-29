using ClipForge.Api.Services.Scheduling;

namespace ClipForge.Api.Services.Jobs;

public sealed record JobQueueOptions
{
    public int DownloadWorkers { get; init; } = 1;
    public int TranscriptionWorkers { get; init; } = 1;
    public int RenderWorkers { get; init; } = 2;
    public int HeavyWorkSlots { get; init; } = 2;

    /// <summary>
    /// Reads the <c>JobQueue:*</c> keys. <see cref="HeavyWorkSlots"/> is capped by the machine profile's CPU slots
    /// (docs/index.html#agendador-regras): the total of the machine comes from <c>machine.json</c>, the keys still split it
    /// between the API's internal consumers. Without a profile (or without the machine scheduler) the cap is the safe
    /// default of rule 1, one slot, decided by the user on 16/12/2026: the API no longer runs two renders at once on a
    /// machine nobody configured for it.
    /// </summary>
    public static JobQueueOptions From(IConfiguration configuration, MachineProfile? machine = null) => new()
    {
        DownloadWorkers = Math.Clamp(configuration.GetValue("JobQueue:DownloadWorkers", 1), 1, 1),
        TranscriptionWorkers = Math.Clamp(configuration.GetValue("JobQueue:TranscriptionWorkers", 1), 1, 1),
        RenderWorkers = Math.Clamp(configuration.GetValue("JobQueue:RenderWorkers", 2), 1, 2),
        HeavyWorkSlots = Math.Clamp(configuration.GetValue("JobQueue:HeavyWorkSlots", 2), 1, (machine ?? MachineProfile.SafeDefault).CpuSlots)
    };
}

/// <summary>
/// Shares the CPU-heavy budget between Whisper, Kokoro and FFmpeg. A waiting
/// speech job reserves one slot, so continuous renders cannot starve it.
/// Whisper and Kokoro share one reservation because both load large models.
/// </summary>
/// <remarks>
/// An animation render (<see cref="JobWeight.Whole"/>) runs five headless-shell workers plus FFmpeg and
/// saturates the CPU, so it takes every slot (docs/index.html#animacao-backend): it never runs beside another render or a
/// transcription. The speech reservation still wins: a waiting transcription blocks a new animation render and gets
/// the first slot an animation releases. A waiting animation render is not overtaken by single-slot renders (they
/// would otherwise keep one slot busy forever and starve it); the slot freed meanwhile stays empty until the other
/// render finishes. Every other kind keeps its previous weight of one slot.
/// <para>With a <see cref="MachineScheduler"/> (docs/index.html#fila-recursos) the internal grant is followed by
/// the machine slots of the job, shared with the ClipForge scripts through the scheduler files, so a script's Whisper,
/// build or Blender render and an API job never overload the machine together. Without one the gate behaves exactly as
/// before (the tests of the internal rules construct it that way).</para>
/// </remarks>
public sealed class HeavyWorkGate
{
    private readonly object _sync = new();
    private readonly int _slots;
    private readonly MachineScheduler? _machine;
    private readonly LinkedList<Waiter> _waiters = [];
    private int _activeRenders;
    private int _activeTranscriptions;

    /// <param name="slots">Internal slots. The old 1–2 clamp now comes from the machine profile through
    /// <see cref="JobQueueOptions.From"/>; here it is only kept at least 1.</param>
    /// <param name="machine">The machine scheduler, or null for the in-memory gate alone.</param>
    public HeavyWorkGate(int slots, MachineScheduler? machine = null)
    {
        _slots = Math.Max(1, slots);
        _machine = machine;
    }

    /// <summary>
    /// Waits for the internal slot of <paramref name="demand"/> and, with a machine scheduler, for its machine slots.
    /// The returned lease is a <see cref="HeavyWorkLease"/> when the machine was asked.
    /// </summary>
    /// <param name="demand">Null for a job that takes no slot: it starts at once.</param>
    /// <param name="asked">What was asked of this job, beyond its kind: its time, whether it is a preview, which voice, its memory.</param>
    internal Task<IDisposable> AcquireAsync(JobDemand? demand, CancellationToken ct, string? description = null, JobTurn? asked = null)
    {
        if (demand is null) return Task.FromResult<IDisposable>(NoopLease.Instance);
        var internalLease = AcquireInternal(demand.Weight, ct);
        if (_machine is null) return internalLease;
        var machineRow = asked?.MachineRow ?? demand.MachineRow;
        return AcquireMachineAsync(internalLease, machineRow, asked?.MemoryLabel ?? demand.MemoryLabel, description ?? $"API ClipForge: {machineRow}", asked ?? new(), ct);
    }

    private async Task<IDisposable> AcquireMachineAsync(Task<IDisposable> internalLease, string machineKind, string? memoryLabel, string description,
        JobTurn asked, CancellationToken ct)
    {
        // Internal slot first, machine slots second, never the reverse: a job holding a machine ticket while it waits
        // for an internal slot could be ahead of the very job that holds that internal slot (strict order of the
        // machine queue) and deadlock against it, the speech reservation included. Waiting for the machine while
        // holding an internal slot is safe: nobody in the machine queue waits for the API's internal gate.
        var inner = await internalLease;
        try
        {
            var priority = asked.Preview ? TicketQueue.Short : TicketQueue.Long;
            // A row without a measure asks for the whole machine, and stays that way.
            var need = asked.RamMiB is { } ram && _machine!.ResolveNeed(machineKind) is { WholeMachine: false } row ? row with { RamMiB = ram, CpuPercent = asked.CpuPercent ?? row.CpuPercent } : null;
            var machine = await _machine!.AcquireAsync(new MachineRequest(machineKind, description, priority, asked.EstimateS, need, MemoryLabel: memoryLabel), ct);
            return new HeavyWorkLease(inner, machine);
        }
        catch
        {
            inner.Dispose();    // a cancelled or failed machine wait must not keep the internal slot
            throw;
        }
    }

    private Task<IDisposable> AcquireInternal(JobWeight weight, CancellationToken ct)
    {
        lock (_sync)
        {
            if (CanGrantImmediately(weight))
            {
                Activate(weight);
                return Task.FromResult<IDisposable>(new Lease(this, weight));
            }

            var waiter = new Waiter(weight);
            waiter.Node = _waiters.AddLast(waiter);
            if (ct.CanBeCanceled)
                waiter.Cancellation = ct.Register(() => Cancel(waiter, ct));
            return waiter.Completion.Task;
        }
    }

    /// <summary>Occupied render slots (an animation render counts every slot), running transcriptions and waiters.</summary>
    public (int Renders, int Transcriptions, int Waiting) Snapshot()
    {
        lock (_sync) return (_activeRenders, _activeTranscriptions, _waiters.Count);
    }

    /// <summary>Slots a lease of <paramref name="weight"/> occupies.</summary>
    private int Slots(JobWeight weight) => weight == JobWeight.Whole ? _slots : 1;

    private bool CanGrantImmediately(JobWeight weight)
    {
        if (_activeRenders + _activeTranscriptions + Slots(weight) > _slots) return false;
        if (weight == JobWeight.Speech) return _activeTranscriptions == 0;
        return !_waiters.Any(waiter => waiter.Weight is JobWeight.Speech or JobWeight.Whole);
    }

    private void Release(JobWeight weight)
    {
        List<Waiter> granted = [];
        lock (_sync)
        {
            if (weight == JobWeight.Speech) _activeTranscriptions--;
            else _activeRenders -= Slots(weight);
            GrantWaiters(granted);
        }
        Complete(granted);
    }

    private void Cancel(Waiter waiter, CancellationToken token)
    {
        List<Waiter> granted = [];
        lock (_sync)
        {
            if (waiter.Node?.List is null) return;
            _waiters.Remove(waiter.Node);
            waiter.Node = null;
            // A cancelled animation render may have been holding back renders behind it while a slot was free.
            GrantWaiters(granted);
        }
        waiter.Completion.TrySetCanceled(token);
        waiter.Cancellation.Dispose();
        Complete(granted);
    }

    private void GrantWaiters(List<Waiter> granted)
    {
        while (_waiters.Count > 0)
        {
            var node = _waiters.First;
            if (_activeTranscriptions == 0)
            {
                var transcription = _waiters.FirstOrDefault(waiter => waiter.Weight == JobWeight.Speech);
                if (transcription is not null) node = transcription.Node;
            }
            if (node is null) break;
            var waiter = node.Value;
            if (waiter.Weight == JobWeight.Speech && _activeTranscriptions > 0) break;
            // Strict order: a waiter that does not fit (an animation render needs every slot) keeps the ones behind it waiting.
            if (_activeRenders + _activeTranscriptions + Slots(waiter.Weight) > _slots) break;
            _waiters.Remove(node);
            waiter.Node = null;
            Activate(waiter.Weight);
            granted.Add(waiter);
        }
    }

    private void Activate(JobWeight weight)
    {
        if (weight == JobWeight.Speech) _activeTranscriptions++;
        else _activeRenders += Slots(weight);
    }

    private void Complete(IEnumerable<Waiter> waiters)
    {
        foreach (var waiter in waiters)
        {
            waiter.Cancellation.Dispose();
            waiter.Completion.TrySetResult(new Lease(this, waiter.Weight));
        }
    }

    private sealed class Waiter(JobWeight weight)
    {
        public JobWeight Weight { get; } = weight;
        public TaskCompletionSource<IDisposable> Completion { get; } =
            new(TaskCreationOptions.RunContinuationsAsynchronously);
        public LinkedListNode<Waiter>? Node { get; set; }
        public CancellationTokenRegistration Cancellation { get; set; }
    }

    private sealed class Lease(HeavyWorkGate owner, JobWeight weight) : IDisposable
    {
        private HeavyWorkGate? _owner = owner;
        public void Dispose() => Interlocked.Exchange(ref _owner, null)?.Release(weight);
    }

    private sealed class NoopLease : IDisposable
    {
        public static readonly NoopLease Instance = new();
        public void Dispose() { }
    }
}

/// <summary>
/// An internal <see cref="HeavyWorkGate"/> slot plus the machine slots of the same job. Dispose (idempotent) releases the
/// machine first, then the internal slot: the reverse of acquisition, so an internal waiter woken by the release never
/// finds the machine still held by the job that just ended.
/// </summary>
public sealed class HeavyWorkLease : IDisposable
{
    private IDisposable? _internal;
    private MachineLease? _machine;

    internal HeavyWorkLease(IDisposable internalLease, MachineLease machine)
    {
        _internal = internalLease;
        _machine = machine;
        Machine = machine;
    }

    public MachineLease Machine { get; }

    /// <summary>The job's processes should run «abaixo do normal» (see <see cref="MachineLease.LowerProcessPriority"/>).</summary>
    public bool LowerProcessPriority => Machine.LowerProcessPriority;

    public void Dispose()
    {
        try { Interlocked.Exchange(ref _machine, null)?.Dispose(); }
        finally { Interlocked.Exchange(ref _internal, null)?.Dispose(); }
    }
}
