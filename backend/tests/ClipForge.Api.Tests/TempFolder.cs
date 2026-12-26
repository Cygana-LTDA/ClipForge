namespace ClipForge.Api.Tests;

/// <summary>A folder of one test in %TEMP%, deleted with it. Nothing else cleans that place: 4,000 of them piled up in a few months.</summary>
internal sealed class TempFolder(string prefix) : IDisposable
{
    public string Path { get; } = Directory.CreateTempSubdirectory(prefix).FullName;

    public void Dispose() => Delete(Path);

    /// <summary>With a junction inside, the first attempt takes the junction out and fails; a program that is just ending, or the antivirus, may also hold
    /// a file for an instant. A folder that stays is no reason to fail the test.</summary>
    public static void Delete(string path)
    {
        for (var attempt = 1; Directory.Exists(path); attempt++)
            try { Directory.Delete(path, recursive: true); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                if (attempt == 5) return;
                Thread.Sleep(20 * attempt);
            }
    }
}
