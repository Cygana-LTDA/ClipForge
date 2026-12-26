using ClipForge.Api.Models;
using ClipForge.Api.Services.Scheduling;

namespace ClipForge.Api.Services;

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
/// An animation render (<see cref="JobKinds.AnimationRender"/>) runs five headless-shell workers plus FFmpeg and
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
    /// Waits for the internal slot of <paramref name="kind"/> and, with a machine scheduler, for its machine slots.
    /// The returned lease is a <see cref="HeavyWorkLease"/> when the machine was asked.
    /// </summary>
    /// <param name="asked">What was asked of this job, beyond its kind: its time, whether it is a preview, which voice, its memory.</param>
    internal Task<IDisposable> AcquireAsync(string kind, CancellationToken ct, string? description = null, JobTurn? asked = null)
    {
        var internalLease = AcquireInternal(kind, ct);
        if (_machine is null || MachineKind(kind, asked?.CpuVoice ?? false) is not { } machineKind) return internalLease;
        return AcquireMachineAsync(internalLease, machineKind, asked?.MemoryLabel ?? MemoryLabel(kind), description ?? $"API ClipForge: job {kind}", asked ?? new(), ct);
    }

    /// <summary>
    /// The row of <c>job-resources.json</c> for an API job kind (before the internal normalization), or null for kinds
    /// that take no slot. A narration asks for the GPU unless its voice is known to run on the CPU (<see cref="JobTurn.CpuVoice"/>).
    /// </summary>
    internal static string? MachineKind(string kind, bool cpuVoice = false) => kind switch
    {
        JobKinds.Transcribe or JobKinds.NarrationTranscribe or JobKinds.NarrationTestTranscribe => "whisper-api",
        JobKinds.Narrate or JobKinds.NarrationTest => cpuVoice ? "narration-kokoro" : "narration-gpu",
        JobKinds.Render or JobKinds.NarrativeRender or JobKinds.VerticalAdMusic or JobKinds.MotionRender or JobKinds.SequenceReview
            or JobKinds.SourcePieces => "api-ffmpeg-render",
        JobKinds.AnimationRender => "animation-render",
        JobKinds.AnimationLint => "animation-lint",
        _ => null,
    };

    /// <summary>Jobs that share a row and take very different memory learn apart (docs/index.html#reserva-de-memoria): a remix of
    /// 100 MiB must not lower what a clip of 1.8 GB reserves. Part of the keys of <c>job-memory.json</c>: a new name starts again.</summary>
    internal static string? MemoryLabel(string kind) => kind switch
    {
        JobKinds.Render => "clip",
        JobKinds.MotionRender => "motion",
        JobKinds.NarrativeRender => "narrative",
        JobKinds.VerticalAdMusic => "ad-music",
        JobKinds.SourcePieces => "source-pieces",
        JobKinds.SequenceReview => "sequence",
        _ => null,
    };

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

    private Task<IDisposable> AcquireInternal(string kind, CancellationToken ct)
    {
        // Narration (Kokoro on the CPU or a GPU TTS process) and the Whisper pass over its WAV share the speech
        // reservation, so they never run beside each other or beside a media transcription.
        if (kind is JobKinds.Narrate or JobKinds.NarrationTranscribe or JobKinds.NarrationTest or JobKinds.NarrationTestTranscribe)
            kind = JobKinds.Transcribe;
        // A vertical-ad remix (two loudnorm passes + an AAC mux) is lighter than a render but still FFmpeg CPU work,
        // so it takes a render slot: it never runs beside two renders and still yields to a waiting transcription.
        // The animation lint is one browser on the GPU: one slot too, unlike the animation render.
        if (kind is JobKinds.NarrativeRender or JobKinds.VerticalAdMusic or JobKinds.MotionRender or JobKinds.SequenceReview
            or JobKinds.SourcePieces or JobKinds.AnimationLint)
            kind = JobKinds.Render;
        if (kind is not (JobKinds.Render or JobKinds.Transcribe or JobKinds.AnimationRender))
            return Task.FromResult<IDisposable>(NoopLease.Instance);

        lock (_sync)
        {
            if (CanGrantImmediately(kind))
            {
                Activate(kind);
                return Task.FromResult<IDisposable>(new Lease(this, kind));
            }

            var waiter = new Waiter(kind);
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

    /// <summary>Slots a lease of <paramref name="kind"/> occupies: all of them for an animation render, one otherwise.</summary>
    private int Weight(string kind) => kind == JobKinds.AnimationRender ? _slots : 1;

    private bool CanGrantImmediately(string kind)
    {
        if (_activeRenders + _activeTranscriptions + Weight(kind) > _slots) return false;
        if (kind == "transcribe") return _activeTranscriptions == 0;
        return !_waiters.Any(waiter => waiter.Kind is "transcribe" or JobKinds.AnimationRender);
    }

    private void Release(string kind)
    {
        List<Waiter> granted = [];
        lock (_sync)
        {
            if (kind == "transcribe") _activeTranscriptions--;
            else _activeRenders -= Weight(kind);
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
                var transcription = _waiters.FirstOrDefault(waiter => waiter.Kind == "transcribe");
                if (transcription is not null) node = transcription.Node;
            }
            if (node is null) break;
            var waiter = node.Value;
            if (waiter.Kind == "transcribe" && _activeTranscriptions > 0) break;
            // Strict order: a waiter that does not fit (an animation render needs every slot) keeps the ones behind it waiting.
            if (_activeRenders + _activeTranscriptions + Weight(waiter.Kind) > _slots) break;
            _waiters.Remove(node);
            waiter.Node = null;
            Activate(waiter.Kind);
            granted.Add(waiter);
        }
    }

    private void Activate(string kind)
    {
        if (kind == "transcribe") _activeTranscriptions++;
        else _activeRenders += Weight(kind);
    }

    private void Complete(IEnumerable<Waiter> waiters)
    {
        foreach (var waiter in waiters)
        {
            waiter.Cancellation.Dispose();
            waiter.Completion.TrySetResult(new Lease(this, waiter.Kind));
        }
    }

    private sealed class Waiter(string kind)
    {
        public string Kind { get; } = kind;
        public TaskCompletionSource<IDisposable> Completion { get; } =
            new(TaskCreationOptions.RunContinuationsAsynchronously);
        public LinkedListNode<Waiter>? Node { get; set; }
        public CancellationTokenRegistration Cancellation { get; set; }
    }

    private sealed class Lease(HeavyWorkGate owner, string kind) : IDisposable
    {
        private HeavyWorkGate? _owner = owner;
        public void Dispose() => Interlocked.Exchange(ref _owner, null)?.Release(kind);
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
