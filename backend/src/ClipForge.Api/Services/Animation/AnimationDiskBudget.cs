using System.Globalization;
using ClipForge.Core;

namespace ClipForge.Api.Services.Animation;

/// <summary>
/// The disk a horizontal render needs while it runs (docs/index.html#animacao-retomada), measured against the free space
/// before it starts: 20 minutes take gigabytes, and a full disk in the middle costs hours. The vertical, at most 3
/// minutes, starts without this check, as it always did.
/// </summary>
/// <remarks>
/// Upper bounds, not forecasts: a chunk never passes the encoder's 16 Mbit/s (<c>lib/ffmpeg.mjs</c>), and the frames of a
/// video are counted before the ones that repeat are left out.
/// </remarks>
internal static class AnimationDiskBudget
{
    /// <summary>16 Mbit/s at 30 fps, plus the container.</summary>
    public const long EncodedFrameBytes = 70_000;
    /// <summary>A 1920 × 1080 JPEG full of detail and noise (604 KB measured) at the quality of <see cref="AnimationVideoFrameCache.Arguments"/>.</summary>
    public const long VideoFrameBytes = 600_000;
    /// <summary>Mix (stereo, 16 bits), ducking curve (mono, float) and Sonify (mono, 16 bits), all at 48 kHz.</summary>
    public const long AudioBytesPerSecond = 480_000;
    /// <summary>Left free for the rest of the machine.</summary>
    public const long Reserve = 1_000_000_000;

    /// <summary>
    /// The chunks, the video they are joined into and, with audio, the MP4 it is muxed into exist at the same time.
    /// <paramref name="readyChunks"/>: bytes of the chunks an interrupted render left, already on the disk.
    /// </summary>
    public static long Render(int frames, bool audio, int videoFrames, long readyChunks) =>
        Math.Max(0, frames * EncodedFrameBytes * (audio ? 3 : 2) - readyChunks) + videoFrames * VideoFrameBytes +
        (audio ? frames * AudioBytesPerSecond / 30 : 0);

    /// <summary>Refuses (503 <c>environment.disk_space</c>) work that does not fit in the disk of <paramref name="folder"/>.</summary>
    public static void Require(FrameFormat format, long bytes, string folder, Func<string, long> freeBytes)
    {
        if (format == FrameFormat.Default || bytes == 0) return;
        var free = freeBytes(folder);
        if (free >= bytes + Reserve) return;
        throw new AnimationEnvironmentException("environment.disk_space",
            $"Não há espaço em disco para este trabalho: ele pode usar até {Gigabytes(bytes + Reserve)} em {Path.GetPathRoot(folder)} e há {Gigabytes(free)} livres.",
            $"Libere pelo menos {Gigabytes(bytes + Reserve - free)} e peça de novo; o que já ficou pronto continua guardado.");
    }

    public static long FreeBytes(string folder) => new DriveInfo(Path.GetPathRoot(Path.GetFullPath(folder))!).AvailableFreeSpace;

    // Rounded up, so that the number asked for is always enough.
    private static string Gigabytes(long bytes) =>
        (Math.Ceiling(bytes / 1e8) / 10).ToString("0.0", CultureInfo.GetCultureInfo("pt-BR")) + " GB";
}
