using System.Buffers;
using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace ClipForge.Api.Services.Scheduling;

/// <param name="Born">When it was created, as a Windows file time: with the id it names one process, because ids are reused.</param>
/// <param name="PrivateMiB">The part of its working set it shares with nobody: what the scripts measure too.</param>
public readonly record struct ProcessMemory(int Parent, long Born, double PrivateMiB);

/// <summary>
/// The memory the processes of one job take from the machine, read twice a second while they run
/// (docs/index.html#reserva-de-memoria). Only what the job started counts, with all that descends from it, even after a parent
/// in the middle has ended; never the API itself, which serves the screen and runs other jobs.
/// </summary>
/// <remarks>
/// Like <see cref="JobProcessPriority"/>, <c>JobQueue</c> sets the meter of the job in this ambient value, and every process
/// runner calls <see cref="Watch"/> right after <c>Process.Start</c>. Unlike the scripts, no child is left out for having a turn
/// of its own: no program the API starts asks the machine for one.
/// </remarks>
public sealed class JobMemoryMeter(Func<IReadOnlyDictionary<int, ProcessMemory>> processes, TimeSpan? every = null)
{
    private static readonly AsyncLocal<JobMemoryMeter?> Ambient = new();
    private static readonly TimeSpan Every = TimeSpan.FromMilliseconds(500);
    private readonly object _sync = new();
    private Dictionary<int, long> _seen = [];
    private Timer? _timer;
    private double _peak;
    private bool _stopped;

    /// <summary>The meter of the job this async flow belongs to, or null.</summary>
    public static JobMemoryMeter? Current
    {
        get => Ambient.Value;
        set => Ambient.Value = value;
    }

    /// <summary>Counts a just-started process in the job of this flow. Never throws: without it, there is a measure less.</summary>
    public static void Watch(Process process) => Current?.Add(process);

    /// <summary>The work of this flow found ready what is heavy in it (a cache, a sealed output). What it took says nothing of the
    /// next one, which may have to make it: it can only raise the next reservation (<c>scheduler.note_reused</c>).</summary>
    public static void NoteReused()
    {
        if (Current is { } meter) meter.Reused = true;
    }

    internal bool Reused { get; private set; }

    private void Add(Process process)
    {
        try
        {
            var (id, born) = (process.Id, process.StartTime.ToFileTimeUtc());
            lock (_sync)
            {
                if (_stopped) return;
                _seen[id] = born;
                _timer ??= new Timer(_ => Sample(), null, every ?? Every, every ?? Every);
            }
        }
        catch (Exception error) when (error is InvalidOperationException or Win32Exception or NotSupportedException) { }
    }

    internal void Sample()
    {
        lock (_sync)
        {
            if (_seen.Count == 0) return;           // nothing of this job is running: the machine is not asked
            try
            {
                var table = processes();
                if (table.Count == 0) return;
                _seen = Tree(table, _seen);
                _peak = Math.Max(_peak, _seen.Keys.Sum(id => table[id].PrivateMiB));
            }
            catch (Exception) { }                   // on a timer thread it would end the API; a measure less, never a job less
        }
    }

    /// <summary>Ends the readings and returns the peak in MiB; 0 when nothing could be read.</summary>
    public double Stop()
    {
        lock (_sync)
        {
            if (!_stopped) Sample();
            _stopped = true;
            _timer?.Dispose();
            _seen.Clear();
            return _peak;
        }
    }

    /// <summary>The <paramref name="roots"/> still alive and all who descend from them, with when each was created. A parent id
    /// the system gave to a newer process does not count: nobody is older than its parent.</summary>
    internal static Dictionary<int, long> Tree(IReadOnlyDictionary<int, ProcessMemory> table, IReadOnlyDictionary<int, long> roots)
    {
        var found = roots.Where(root => table.TryGetValue(root.Key, out var alive) && alive.Born == root.Value).ToDictionary();
        var children = table.ToLookup(row => row.Value.Parent, row => (Id: row.Key, row.Value.Born));
        var line = new Queue<int>(found.Keys);
        while (line.TryDequeue(out var parent))
            foreach (var (id, born) in children[parent])
                if (born >= found[parent] && found.TryAdd(id, born)) line.Enqueue(id);
        return found;
    }
}

/// <summary>What one lease of the machine reserved by and measures.</summary>
/// <param name="BaseMiB">The row of the table or, when <paramref name="Calculated"/>, what the job calculated; 0 when nobody knows.</param>
internal sealed record JobMemoryAccount(string Key, double BaseMiB, bool Calculated, JobMemoryMeter Meter);

/// <summary>Every process of this Windows machine in one call that opens none of them (<c>machine_usage.processes</c>), cheap
/// enough to repeat while a job runs. Empty where it cannot be asked.</summary>
public static class ProcessMemoryTable
{
    // SYSTEM_PROCESS_INFORMATION on a 64-bit Windows: next entry at 0, private working set at 8, creation time at 32, id at 80,
    // parent at 88. The first fields are not in Microsoft's page of the call, and have been there since Windows Vista.
    private const int SystemProcessInformation = 5, EntryBytes = 96;
    private const uint LengthMismatch = 0xC0000004;
    private static int _bytes = 1 << 18;

    public static IReadOnlyDictionary<int, ProcessMemory> Read()
    {
        var table = new Dictionary<int, ProcessMemory>();
        if (!OperatingSystem.IsWindows() || !Environment.Is64BitProcess) return table;
        for (var attempt = 0; attempt < 5; attempt++)
        {
            var buffer = ArrayPool<byte>.Shared.Rent(_bytes);
            try
            {
                var status = NtQuerySystemInformation(SystemProcessInformation, buffer, buffer.Length, out var needed);
                if (status == LengthMismatch)           // it grew meanwhile
                {
                    _bytes = needed + (1 << 16);
                    continue;
                }
                if (status != 0) return table;
                for (var at = 0; at + EntryBytes <= buffer.Length;)
                {
                    table[(int)BitConverter.ToInt64(buffer, at + 80)] = new((int)BitConverter.ToInt64(buffer, at + 88),
                        BitConverter.ToInt64(buffer, at + 32), BitConverter.ToInt64(buffer, at + 8) / (1024.0 * 1024));
                    var step = BitConverter.ToInt32(buffer, at);
                    if (step <= 0) break;
                    at += step;
                }
                return table;
            }
            finally { ArrayPool<byte>.Shared.Return(buffer); }
        }
        return table;
    }

    [DllImport("ntdll.dll")]
    private static extern uint NtQuerySystemInformation(int kind, byte[] buffer, int length, out int needed);
}
