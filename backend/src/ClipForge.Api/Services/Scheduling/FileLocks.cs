using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

namespace ClipForge.Api.Services.Scheduling;

/// <summary>
/// OS byte-range locks on the byte the Python scripts lock (<c>jobqueue.LOCK_OFFSET</c> = 1 &lt;&lt; 30, one byte).
/// </summary>
/// <remarks>
/// The machine scheduler shares its files with <c>skills/clipforge-vertical-ad/scripts/jobqueue.py</c> and
/// <c>scheduler.py</c>. Python takes the exclusive lock with <c>msvcrt.locking</c> (LockFile) and the shared lock of
/// <c>R/active.lock</c> with LockFileEx; both conflict with the LockFileEx locks taken here, in either direction and
/// also between two handles of the same process. The lock sits past the text of a ticket because Windows byte-range
/// locks are mandatory and would otherwise block reading the ticket body. The OS drops a lock when its holder dies,
/// which is what makes a crashed job's ticket stale (lockable) instead of blocking the queue forever.
/// Files are opened with <see cref="FileShare.Delete"/> so a Python process can still unlink a ticket while this
/// process has it open (Python itself opens without FILE_SHARE_DELETE, so deletes here retry briefly).
/// </remarks>
public static class FileLocks
{
    public const long LockOffset = 1L << 30;
    private const uint LockfileFailImmediately = 0x1;
    private const uint LockfileExclusiveLock = 0x2;

    /// <summary>Opens (creating when missing) a file for locking, like Python's <c>open(path, "a+b")</c>.</summary>
    public static FileStream OpenForLock(string path) =>
        new(path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.ReadWrite | FileShare.Delete);

    public static bool TryLockExclusive(FileStream file) => TryLock(file, exclusive: true);

    public static bool TryLockShared(FileStream file) => TryLock(file, exclusive: false);

    /// <summary>Releases a lock taken by <see cref="TryLockExclusive"/> or <see cref="TryLockShared"/>; never throws.</summary>
    public static void Unlock(FileStream file)
    {
        try
        {
            if (OperatingSystem.IsWindows())
            {
                var overlapped = Overlapped();
                UnlockFileEx(file.SafeFileHandle, 0, 1, 0, ref overlapped);
            }
            else if (OperatingSystem.IsLinux()) file.Unlock(LockOffset, 1);
        }
        catch (Exception error) when (error is IOException or ObjectDisposedException or PlatformNotSupportedException) { }
    }

    private static bool TryLock(FileStream file, bool exclusive)
    {
        if (OperatingSystem.IsWindows())
        {
            var overlapped = Overlapped();
            var flags = LockfileFailImmediately | (exclusive ? LockfileExclusiveLock : 0);
            return LockFileEx(file.SafeFileHandle, flags, 0, 1, 0, ref overlapped);
        }
        // Off Windows (not a target of the API) FileStream.Lock is exclusive only: a shared request degrades to an
        // exclusive one, which is safe (never two holders where one is expected) but serializes machine jobs.
        if (!OperatingSystem.IsLinux()) throw new PlatformNotSupportedException("agendador da máquina: travas só no Windows e no Linux");
        try
        {
            file.Lock(LockOffset, 1);
            return true;
        }
        catch (IOException) { return false; }
    }

    private static Win32Overlapped Overlapped() => new()
    {
        Offset = unchecked((uint)(LockOffset & 0xFFFFFFFF)),
        OffsetHigh = (uint)(LockOffset >> 32),
    };

    // OVERLAPPED: only the offset of the locked range matters for a synchronous handle.
    [StructLayout(LayoutKind.Sequential)]
    private struct Win32Overlapped
    {
        public IntPtr Internal;
        public IntPtr InternalHigh;
        public uint Offset;
        public uint OffsetHigh;
        public IntPtr Event;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool LockFileEx(SafeFileHandle file, uint flags, uint reserved, uint bytesLow, uint bytesHigh,
        ref Win32Overlapped overlapped);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool UnlockFileEx(SafeFileHandle file, uint reserved, uint bytesLow, uint bytesHigh,
        ref Win32Overlapped overlapped);
}
