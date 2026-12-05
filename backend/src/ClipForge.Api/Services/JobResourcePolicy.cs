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
        if (kind == JobKinds.Narrate)
            kind = JobKinds.Transcribe;
        // A vertical-ad remix (two loudnorm passes + an AAC mux) is lighter than a render but still FFmpeg CPU work,
        // so it takes a render slot: it never runs beside two renders and still yields to a waiting transcription.
        if (kind is JobKinds.NarrativeRender or JobKinds.VerticalAdMusic or JobKinds.MotionRender or JobKinds.SequenceReview)
            kind = JobKinds.Render;
        if (kind is not (JobKinds.Render or JobKinds.Transcribe))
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

    public (int Renders, int Transcriptions, int Waiting) Snapshot()
    {
        lock (_sync) return (_activeRenders, _activeTranscriptions, _waiters.Count);
    }

    private bool CanGrantImmediately(string kind)
    {
        if (_activeRenders + _activeTranscriptions >= _slots) return false;
        if (kind == "transcribe") return _activeTranscriptions == 0;
        return !_waiters.Any(waiter => waiter.Kind == "transcribe");
    }

    private void Release(string kind)
    {
        List<Waiter> granted = [];
        lock (_sync)
        {
            if (kind == "transcribe") _activeTranscriptions--;
            else _activeRenders--;
            GrantWaiters(granted);
        }
        Complete(granted);
    }

    private void Cancel(Waiter waiter, CancellationToken token)
    {
        lock (_sync)
        {
            if (waiter.Node?.List is null) return;
            _waiters.Remove(waiter.Node);
            waiter.Node = null;
        }
        waiter.Completion.TrySetCanceled(token);
        waiter.Cancellation.Dispose();
    }

    private void GrantWaiters(List<Waiter> granted)
    {
        while (_activeRenders + _activeTranscriptions < _slots && _waiters.Count > 0)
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
            _waiters.Remove(node);
            waiter.Node = null;
            Activate(waiter.Kind);
            granted.Add(waiter);
        }
    }

    private void Activate(string kind)
    {
        if (kind == "transcribe") _activeTranscriptions++;
        else _activeRenders++;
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
