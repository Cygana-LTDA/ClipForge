using System.Security.Cryptography;

namespace ClipForge.Api.Services.Base;

/// <summary>A file of the user that cannot be used as it is. The message is shown to them.</summary>
public class SequenceMediaException(string message) : Exception(message);

/// <summary>A stored file whose size and hash are already on record.</summary>
internal static class VerifiedFile
{
    /// <summary>Opens it only if it is still the one on record. While the stream is held, what is read is what was checked.</summary>
    /// <param name="error">What the user is told when it is missing or changed.</param>
    internal static async Task<FileStream> OpenAsync(string path, long bytes, string sha256, string error,
        CancellationToken ct)
    {
        FileStream? stream = null;
        try
        {
            stream = File.OpenRead(path);
            if (stream.Length != bytes || stream.Length == 0 || Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct)) != sha256)
                throw new IOException();
            stream.Position = 0;
            return stream;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            if (stream is not null) await stream.DisposeAsync();
            throw new SequenceMediaException(error);
        }
        catch
        {
            if (stream is not null) await stream.DisposeAsync();
            throw;
        }
    }
}
