using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

public sealed record JobQueueOptions
{
    public int DownloadWorkers { get; init; } = 1;
    public int TranscriptionWorkers { get; init; } = 1;
    public int RenderWorkers { get; init; } = 2;
    public int HeavyWorkSlots { get; init; } = 2;

    public static JobQueueOptions From(IConfiguration configuration) => new()
    {
        DownloadWorkers = Math.Clamp(configuration.GetValue("JobQueue:DownloadWorkers", 1), 1, 1),
        TranscriptionWorkers = Math.Clamp(configuration.GetValue("JobQueue:TranscriptionWorkers", 1), 1, 1),
        RenderWorkers = Math.Clamp(configuration.GetValue("JobQueue:RenderWorkers", 2), 1, 2),
        HeavyWorkSlots = Math.Clamp(configuration.GetValue("JobQueue:HeavyWorkSlots", 2), 1, 2)
    };
}

/// <summary>
/// Shares the CPU-heavy budget between Whisper, Kokoro and FFmpeg. A waiting
/// speech job reserves one slot, so continuous renders cannot starve it.
/// Whisper and Kokoro share one reservation because both load large models.
/// </summary>
/// <remarks>
/// An animation render (<see cref="JobKinds.AnimationRender"/>) runs five headless-shell workers plus FFmpeg and
/// saturates the CPU, so it takes every slot (docs/motor-animacao.md §6.7): it never runs beside another render or a
/// transcription. The speech reservation still wins: a waiting transcription blocks a new animation render and gets
/// the first slot an animation releases. A waiting animation render is not overtaken by single-slot renders (they
/// would otherwise keep one slot busy forever and starve it); the slot freed meanwhile stays empty until the other
/// render finishes. Every other kind keeps its previous weight of one slot.
/// </remarks>
public sealed class HeavyWorkGate
{
    private readonly object _sync = new();
    private readonly int _slots;
    private readonly LinkedList<Waiter> _waiters = [];
    private int _activeRenders;
    private int _activeTranscriptions;

    public HeavyWorkGate(int slots) => _slots = Math.Clamp(slots, 1, 2);

    public Task<IDisposable> AcquireAsync(string kind, CancellationToken ct)
    {
        // Narration (Kokoro on the CPU or a GPU TTS process) and the Whisper pass over its WAV share the speech
        // reservation, so they never run beside each other or beside a media transcription.
        if (kind is JobKinds.Narrate or JobKinds.NarrationTranscribe)
            kind = JobKinds.Transcribe;
        // A vertical-ad remix (two loudnorm passes + an AAC mux) is lighter than a render but still FFmpeg CPU work,
        // so it takes a render slot: it never runs beside two renders and still yields to a waiting transcription.
        if (kind is JobKinds.NarrativeRender or JobKinds.VerticalAdMusic or JobKinds.MotionRender or JobKinds.SequenceReview)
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
