namespace ClipForge.Api.Services.Base;

/// <summary>Tells a disk without space from every other failure of a file: it is the one that the person can solve.</summary>
internal static class FullDisk
{
    // ERROR_HANDLE_DISK_FULL and ERROR_DISK_FULL, as .NET gives them in HResult.
    private const int HandleDiskFull = unchecked((int)0x80070027), DiskFull = unchecked((int)0x80070070);

    internal static bool Stopped(IOException error) => error.HResult is HandleDiskFull or DiskFull;
}
