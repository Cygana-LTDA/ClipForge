using System.Diagnostics;
using System.Text;

namespace ClipForge.Api.Services.Base;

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

    /// <summary>Runs a program that takes or gives bytes, and not lines, by its standard input or output. It ends when the program and both sides end. A side that
    /// fails ends the program too, and its error is the one that comes out, unless the program had already failed by itself.</summary>
    /// <param name="write">Fills the standard input, which is closed after it. Null gives none.</param>
    /// <param name="read">Takes the whole standard output. Null keeps it as text in the result.</param>
    Task<ProcessResult> RunPipedAsync(string executable, IEnumerable<string> arguments, Func<Stream, CancellationToken, Task>? write, Func<Stream, CancellationToken, Task>? read,
        CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) => throw new NotSupportedException("Este executor não liga um programa a outro.");
}

public sealed class ProcessRunner(ILogger<ProcessRunner> logger) : IExternalProcessRunner
{
    public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        => await RunStreamingAsync(executable, arguments, null, null, ct, workingDirectory, timeout);

    public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
        Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
        RunAsync(executable, arguments, onStandardOutput, onStandardError, null, null, ct, workingDirectory, timeout);

    public Task<ProcessResult> RunPipedAsync(string executable, IEnumerable<string> arguments, Func<Stream, CancellationToken, Task>? write, Func<Stream, CancellationToken, Task>? read,
        CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) => RunAsync(executable, arguments, null, null, write, read, ct, workingDirectory, timeout);

    private async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError,
        Func<Stream, CancellationToken, Task>? write, Func<Stream, CancellationToken, Task>? read, CancellationToken ct, string? workingDirectory, TimeSpan? timeout)
    {
        var psi = new ProcessStartInfo { FileName = executable, RedirectStandardInput = write is not null, RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = workingDirectory ?? Environment.CurrentDirectory };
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
        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeoutCts.CancelAfter(timeout ?? TimeSpan.FromHours(6));
        var (broken, stopped) = ((Exception?)null, false);
        var stdoutTask = read is null ? ReadLinesAsync(process.StandardOutput, stdout, onStandardOutput) : SideAsync(() => read(process.StandardOutput.BaseStream, timeoutCts.Token));
        var stderrTask = ReadLinesAsync(process.StandardError, stderr, onStandardError);
        var stdinTask = write is null ? Task.CompletedTask : SideAsync(async () =>
        {
            await using var input = process.StandardInput.BaseStream;
            await write(input, timeoutCts.Token);
        });
        var outputTask = Task.WhenAll(stdinTask, stdoutTask, stderrTask);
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
        // A program that ends by itself breaks the pipe of who was writing to it: what it says is the reason, and not the pipe.
        if (broken is not null && (stopped || broken is not IOException)) System.Runtime.ExceptionServices.ExceptionDispatchInfo.Throw(broken);
        var result = new ProcessResult(process.ExitCode, stdout.ToString(), stderr.ToString());
        if (result.ExitCode != 0) throw new ProcessFailedException(executable, result);
        if (broken is not null) System.Runtime.ExceptionServices.ExceptionDispatchInfo.Throw(broken);
        return result;

        // A side that fails would leave the program waiting for it. It goes first, so that a program that was ending can say why.
        async Task SideAsync(Func<Task> side)
        {
            try { await side(); }
            catch (Exception error)
            {
                if (error is IOException)
                    try { await process.WaitForExitAsync(CancellationToken.None).WaitAsync(TimeSpan.FromSeconds(1)); }
                    catch (TimeoutException) { }
                broken ??= error;
                if (process.HasExited) return;
                stopped = true;
                ProcessTreeKiller.Kill(process);
            }
        }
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
