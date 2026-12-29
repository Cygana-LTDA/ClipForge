using System.Text.Json;

namespace ClipForge.Api.Services.Base;

/// <summary>A JSON document in a file of its own: whoever reads finds the old one or the new one, never a part of it.</summary>
internal static class JsonFile
{
    private const int Attempts = 50;

    /// <summary>The document, or null when there is no file.</summary>
    internal static async Task<T?> ReadAsync<T>(string file, JsonSerializerOptions options, CancellationToken ct) where T : class
    {
        try
        {
            await using var stream = File.OpenRead(file);
            return await JsonSerializer.DeserializeAsync<T>(stream, options, ct);
        }
        catch (FileNotFoundException) { return null; }
        catch (DirectoryNotFoundException) { return null; }
    }

    internal static async Task WriteAsync<T>(string file, T value, JsonSerializerOptions options, CancellationToken ct)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        var temporary = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            await using (var stream = File.Create(temporary))
                await JsonSerializer.SerializeAsync(stream, value, options, ct);
            for (var attempt = 1; ; attempt++)
            {
                ct.ThrowIfCancellationRequested();
                try
                {
                    File.Move(temporary, file, true);
                    return;
                }
                // Windows refuses to replace a file that somebody is reading, and a reader is done in an instant.
                catch (Exception error) when (error is IOException or UnauthorizedAccessException && attempt < Attempts)
                {
                    await Task.Delay(10, ct);
                }
            }
        }
        finally { File.Delete(temporary); }
    }
}
