using System.Security.Cryptography;

namespace ClipForge.Api.Services.Editing;

/// <summary>Files that can be made again, kept to save time. The name carries the hash of the content, so a file that was cut short or
/// changed is never taken for the right one. Above the limit, the ones not used for longest go away.</summary>
/// <param name="extension">With its dot. Nothing else in the folder is touched.</param>
internal sealed class DerivedFiles(string folder, string extension, long maxBytes)
{
    internal async Task<byte[]?> ReadAsync(string key, CancellationToken ct) => (await OpenAsync(key, ct))?.Bytes;

    /// <summary>Where the file is, already checked, for a program that reads it by itself.</summary>
    internal async Task<string?> FindAsync(string key, CancellationToken ct) => (await OpenAsync(key, ct))?.Path;

    private async Task<(string Path, byte[] Bytes)?> OpenAsync(string key, CancellationToken ct)
    {
        if (!Directory.Exists(folder)) return null;
        foreach (var path in Directory.EnumerateFiles(folder, $"{key}-*{extension}"))
        {
            try
            {
                var bytes = await File.ReadAllBytesAsync(path, ct);
                if (Path.GetFileName(path) == Name(key, bytes))
                {
                    File.SetLastWriteTimeUtc(path, DateTime.UtcNow);
                    return (path, bytes);
                }
                File.Delete(path);
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        }
        return null;
    }

    /// <param name="work">The folder of the job, in the same disk, which is emptied whatever happens: the file is written there and put in place at once.</param>
    internal async Task KeepAsync(string key, byte[] bytes, string work, CancellationToken ct)
    {
        Directory.CreateDirectory(folder);
        var target = Path.Combine(folder, Name(key, bytes));
        var partial = Path.Combine(work, $"{key}.parcial");
        await File.WriteAllBytesAsync(partial, bytes, ct);
        try { File.Move(partial, target, overwrite: true); }
        // Another job of the project made the same file and is reading it.
        catch (Exception error) when (error is IOException or UnauthorizedAccessException && File.Exists(target)) { File.Delete(partial); }
    }

    internal void ForgetOldest()
    {
        if (!Directory.Exists(folder)) return;
        var size = 0L;
        foreach (var file in new DirectoryInfo(folder).GetFiles("*" + extension).OrderByDescending(file => file.LastWriteTimeUtc))
        {
            if ((size += file.Length) <= maxBytes) continue;
            try { file.Delete(); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        }
    }

    private string Name(string key, byte[] bytes) => $"{key}-{Convert.ToHexStringLower(SHA256.HashData(bytes))[..32]}{extension}";
}
