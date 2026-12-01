using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace ClipForge.Api.Services.VerticalAds;

/// <summary>
/// Terminates a process and every descendant. <see cref="Process.Kill(bool)"/> is not enough on Windows when the root
/// is the venv <c>python.exe</c> launcher: it runs the real interpreter inside a job object that dies with the
/// launcher, and children that broke away from that job (FFmpeg started by music.py) can no longer be found through
/// their dead parent. The whole tree is therefore collected from a process snapshot before anything is killed,
/// leaves first, and the snapshot is repeated to catch processes started during the kill.
/// </summary>
internal static class ProcessTreeKiller
{
    public static void Kill(Process root)
    {
        if (!OperatingSystem.IsWindows())
        {
            try { root.Kill(entireProcessTree: true); } catch (InvalidOperationException) { }
            return;
        }
        var known = new Dictionary<int, DateTime>();
        if (TryStartTime(root.Id, out var rootStart)) known[root.Id] = rootStart;
        else
        {
            try { root.Kill(entireProcessTree: true); } catch (InvalidOperationException) { }
            return;
        }
        var killed = new HashSet<int>();
        for (var pass = 0; pass < 3; pass++)
        {
            var order = Collect(known);
            var pending = order.Where(pid => !killed.Contains(pid)).ToArray();
            if (pending.Length == 0 && pass > 0) break;
            // Deepest descendants first, so no child is orphaned while its parent is being terminated.
            foreach (var pid in pending.Reverse())
            {
                TryKill(pid, known[pid]);
                killed.Add(pid);
            }
        }
    }

    /// <summary>Breadth-first list of the root and all descendants; parents must be older than children (pid reuse).</summary>
    private static List<int> Collect(Dictionary<int, DateTime> known)
    {
        var entries = Snapshot();
        var order = new List<int>(known.Keys);
        for (var index = 0; index < order.Count; index++)
        {
            var parent = order[index];
            foreach (var (pid, parentPid) in entries)
            {
                if (parentPid != parent || pid == parent || order.Contains(pid)) continue;
                if (!TryStartTime(pid, out var start) || start < known[parent]) continue;
                known[pid] = start;
                order.Add(pid);
            }
        }
        return order;
    }

    private static void TryKill(int pid, DateTime expectedStart)
    {
        try
        {
            using var process = Process.GetProcessById(pid);
            if (process.StartTime.ToUniversalTime() != expectedStart) return; // pid reused by an unrelated process
            process.Kill();
        }
        catch (Exception error) when (error is ArgumentException or InvalidOperationException or Win32Exception or NotSupportedException) { }
    }

    private static bool TryStartTime(int pid, out DateTime start)
    {
        try
        {
            using var process = Process.GetProcessById(pid);
            start = process.StartTime.ToUniversalTime();
            return true;
        }
        catch (Exception error) when (error is ArgumentException or InvalidOperationException or Win32Exception or NotSupportedException)
        {
            start = default;
            return false;
        }
    }

    private static List<(int Pid, int ParentPid)> Snapshot()
    {
        var result = new List<(int, int)>();
        var snapshot = CreateToolhelp32Snapshot(SnapProcess, 0);
        if (snapshot == InvalidHandle) return result;
        try
        {
            var entry = new ProcessEntry32 { Size = (uint)Marshal.SizeOf<ProcessEntry32>() };
            if (!Process32FirstW(snapshot, ref entry)) return result;
            do result.Add(((int)entry.ProcessId, (int)entry.ParentProcessId));
            while (Process32NextW(snapshot, ref entry));
        }
        finally
        {
            CloseHandle(snapshot);
        }
        return result;
    }

    private const uint SnapProcess = 0x00000002;
    private static readonly IntPtr InvalidHandle = new(-1);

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
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)]
        public string ExeFile;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr CreateToolhelp32Snapshot(uint flags, uint processId);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool Process32FirstW(IntPtr snapshot, ref ProcessEntry32 entry);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool Process32NextW(IntPtr snapshot, ref ProcessEntry32 entry);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool CloseHandle(IntPtr handle);
}
