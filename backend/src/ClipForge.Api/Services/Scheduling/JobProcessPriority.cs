using System.ComponentModel;
using System.Diagnostics;

namespace ClipForge.Api.Services.Scheduling;

/// <summary>
/// «Abaixo do normal» for the processes a long render job starts (docs/modulo-cenario-3d.md §7.11, choice 3 of 16/12/2026).
/// </summary>
/// <remarks>
/// The Python scripts lower their own process and let CreateProcess pass the class to the children. The API process
/// serves the UI and runs several jobs at once, so it never lowers itself: <c>JobQueue</c> sets this ambient flag for
/// the job that holds a lease of a <c>render</c> row (machine profile <c>longJobPriority: belowNormal</c>), and every
/// process runner calls <see cref="Apply"/> right after <c>Process.Start</c>. The flag is an <see cref="AsyncLocal{T}"/>,
/// so it follows the job's async flow only and never leaks into other jobs or requests. A child the process starts in
/// the instant before <see cref="Apply"/> keeps the normal class; render children are started later, so that gap is
/// accepted instead of creating every process suspended.
/// </remarks>
public static class JobProcessPriority
{
    private static readonly AsyncLocal<bool> Flag = new();

    /// <summary>True inside a job whose processes must run below normal priority.</summary>
    public static bool BelowNormal
    {
        get => Flag.Value;
        set => Flag.Value = value;
    }

    /// <summary>Lowers a just-started process when the ambient flag is on (Windows only). Failures are ignored: the
    /// process may already have exited, and the priority is a courtesy to the desktop, never a correctness rule.</summary>
    public static void Apply(Process process)
    {
        if (!BelowNormal || !OperatingSystem.IsWindows()) return;
        try
        {
            process.PriorityClass = ProcessPriorityClass.BelowNormal;
        }
        catch (Exception error) when (error is InvalidOperationException or Win32Exception or NotSupportedException) { }
    }
}
