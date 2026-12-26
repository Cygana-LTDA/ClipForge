using System.Diagnostics;
using System.Text;

namespace ClipForge.Api.Services;

public sealed record StorageOptions
{
    public string DataRoot { get; init; } = "../../../data";
    public long MaxUploadBytes { get; init; } = 10L * 1024 * 1024 * 1024;
    public long MinimumFreeSpaceBytes { get; init; } = 5L * 1024 * 1024 * 1024;
}

public sealed class AppPaths
{
    public string Root { get; }
    public string RepositoryRoot => Directory.GetParent(Root)?.FullName ?? throw new InvalidOperationException("Raiz do repositório não encontrada.");
    public string ClipsRoot => Path.Combine(RepositoryRoot, "Clips");
    public string WorkerScript => Path.Combine(RepositoryRoot, "worker", "transcription", "transcribe.py");
    public AppPaths(string root) { Root = Path.GetFullPath(root); Directory.CreateDirectory(Path.Combine(Root, "database")); Directory.CreateDirectory(Path.Combine(Root, "projects")); Directory.CreateDirectory(Path.Combine(Root, "exports")); Directory.CreateDirectory(ClipsRoot); }
    public string Project(Guid id) => SafeUnderRoot(Path.Combine(Root, "projects", id.ToString("N")));
    public string Clip(Guid id) => SafeUnderRoot(Path.Combine(Root, "exports", id.ToString("N")));
    public string AudioDownload(Guid id) => SafeUnderRoot(Path.Combine(Root, "audio-downloads", id.ToString("N")));
    public string ProjectClips(string projectName)
    {
        var candidate = ProjectClipsPath(projectName);
        Directory.CreateDirectory(candidate);
        return candidate;
    }
    public string ProjectClipsPath(string projectName)
    {
        var safeName = SanitizeDirectoryName(projectName);
        if (IsReservedProjectClipsName(safeName))
            throw new InvalidOperationException("'Originais' é reservado para vídeos-fonte; use outro nome de projeto para renderizar clips.");
        var candidate = Path.GetFullPath(Path.Combine(ClipsRoot, safeName));
        var root = Path.GetFullPath(ClipsRoot).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        if (!candidate.StartsWith(root, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Caminho de clips fora da área autorizada.");
        return candidate;
    }
    public static bool IsReservedProjectClipsName(string projectName) =>
        string.Equals(SanitizeDirectoryName(projectName), "Originais", StringComparison.OrdinalIgnoreCase);
    public string ClipOutput(string projectName, int sequenceNumber, string title)
    {
        var fileName = $"{Math.Max(1, sequenceNumber):000} - {SanitizeDirectoryName(title)}.mp4";
        return Path.Combine(ProjectClips(projectName), fileName);
    }
    public string SafeUnderRoot(string candidate)
    {
        var full = Path.GetFullPath(candidate); var root = Root.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        if (!full.StartsWith(root, StringComparison.OrdinalIgnoreCase)) throw new InvalidOperationException("Caminho fora da área autorizada.");
        return full;
    }

    internal static string SanitizeDirectoryName(string value)
    {
        var sanitized = string.Concat((string.IsNullOrWhiteSpace(value) ? "Projeto" : value.Trim())
            .Select(character => Path.GetInvalidFileNameChars().Contains(character) ? '_' : character)).Trim().TrimEnd('.');
        if (string.IsNullOrWhiteSpace(sanitized)) sanitized = "Projeto";
        return sanitized.Length <= 120 ? sanitized : sanitized[..120].TrimEnd();
    }
}

public interface IExternalProcessRunner
{
    Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null);
    Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null);
}

public sealed class ProcessRunner(ILogger<ProcessRunner> logger) : IExternalProcessRunner
{
    public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        => await RunStreamingAsync(executable, arguments, null, null, ct, workingDirectory, timeout);

    public async Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
        Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
    {
        var psi = new ProcessStartInfo { FileName = executable, RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = workingDirectory ?? Environment.CurrentDirectory };
        // ffprobe emits JSON strings as UTF-8 even under a different Windows console code page.
        if (Path.GetFileNameWithoutExtension(executable).Equals("ffprobe", StringComparison.OrdinalIgnoreCase))
            psi.StandardOutputEncoding = Encoding.UTF8;
        foreach (var argument in arguments) psi.ArgumentList.Add(argument);
        using var process = new Process { StartInfo = psi };
        var stdout = new StringBuilder(); var stderr = new StringBuilder();
        logger.LogInformation("Executando {Executable} ({ArgumentCount} argumentos)", executable, psi.ArgumentList.Count);
        if (!process.Start()) throw new InvalidOperationException($"Não foi possível iniciar {executable}.");
        Scheduling.JobProcessPriority.Apply(process);
        Scheduling.JobMemoryMeter.Watch(process);
        var stdoutTask = ReadLinesAsync(process.StandardOutput, stdout, onStandardOutput);
        var stderrTask = ReadLinesAsync(process.StandardError, stderr, onStandardError);
        var outputTask = Task.WhenAll(stdoutTask, stderrTask);
        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeoutCts.CancelAfter(timeout ?? TimeSpan.FromHours(6));
        try
        {
            await process.WaitForExitAsync(timeoutCts.Token);
            await outputTask.WaitAsync(timeoutCts.Token);
        }
        catch (OperationCanceledException)
        {
            try
            {
                ProcessTreeKiller.Kill(process);
                // Leave time for the process to release files without hanging on inherited output pipes.
                await Task.WhenAll(process.WaitForExitAsync(CancellationToken.None), outputTask).WaitAsync(TimeSpan.FromSeconds(5));
            }
            catch (Exception error)
            {
                logger.LogDebug(error, "Não foi possível aguardar o encerramento de {Executable}.", executable);
            }
            throw;
        }
        var result = new ProcessResult(process.ExitCode, stdout.ToString(), stderr.ToString());
        if (result.ExitCode != 0) throw new ProcessFailedException(executable, result);
        return result;
    }

    private static async Task ReadLinesAsync(StreamReader reader, StringBuilder capture, Action<string>? callback)
    {
        while (await reader.ReadLineAsync() is { } line)
        {
            capture.AppendLine(line);
            callback?.Invoke(line);
        }
    }
}
public sealed record ProcessResult(int ExitCode, string StandardOutput, string StandardError);
public sealed class ProcessFailedException(string executable, ProcessResult result) : Exception($"{executable} falhou (código {ExitCodeText(result.ExitCode)}): {LastLines(result.StandardError)}")
{
    public ProcessResult Result { get; } = result;
    // A process that crashes or is killed writes no error line: the code is then the only clue. Windows reports a crash as
    // an NTSTATUS (0xC0000005 is an access violation), readable only in hexadecimal.
    private static string ExitCodeText(int code) => code < -1 ? $"0x{code:X8}" : code.ToString(System.Globalization.CultureInfo.InvariantCulture);
    private static string LastLines(string text) => string.Join(Environment.NewLine, text.Split('\n', StringSplitOptions.RemoveEmptyEntries).TakeLast(8));
}

public static class ProjectValidation
{
    public static readonly HashSet<string> AllowedExtensions = new(StringComparer.OrdinalIgnoreCase) { ".mp4", ".mov", ".mkv" };
    public static string? ValidateInterval(double start, double end, double duration)
    {
        if (double.IsNaN(start) || double.IsInfinity(start) || start < 0) return "O início deve ser zero ou maior.";
        if (double.IsNaN(end) || double.IsInfinity(end) || end <= start) return "O fim deve ser maior que o início.";
        if (end > duration + 0.05) return "O intervalo ultrapassa a duração do vídeo.";
        if (end - start > 180) return "O corte pode ter no máximo 3 minutos.";
        return null;
    }
}
