using System.Diagnostics;
using System.Text;

namespace ClipForge.Api.Services.VerticalAds;

public sealed record VerticalAdMusicInvocation(string Executable, IReadOnlyList<string> Arguments, string WorkingDirectory, TimeSpan Timeout);

public sealed record VerticalAdMusicRunResult(int ExitCode, IReadOnlyList<string> StandardOutput, string StandardError);

/// <summary>
/// Runs <c>music.py apply</c>. Injectable so tests can replace the Python process. Implementations must stream stdout
/// lines to the callback, return the exit code instead of throwing on failure, and on cancellation stop the whole
/// process tree (Python and its FFmpeg child) before throwing <see cref="OperationCanceledException"/>.
/// </summary>
public interface IVerticalAdMusicRunner
{
    Task<VerticalAdMusicRunResult> RunAsync(VerticalAdMusicInvocation invocation, Action<string> onStandardOutput, CancellationToken ct);
}

public sealed class VerticalAdMusicProcessRunner(ILogger<VerticalAdMusicProcessRunner> logger) : IVerticalAdMusicRunner
{
    private const int MaximumCapturedLines = 2000;
    private const int MaximumCapturedErrorCharacters = 64 * 1024;

    public async Task<VerticalAdMusicRunResult> RunAsync(VerticalAdMusicInvocation invocation, Action<string> onStandardOutput,
        CancellationToken ct)
    {
        var utf8 = new UTF8Encoding(false);
        var start = new ProcessStartInfo
        {
            FileName = invocation.Executable,
            WorkingDirectory = invocation.WorkingDirectory,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true,
            // Output paths carry accents ("exceção"). Without these, Python on Windows writes pipes in the ANSI code page
            // and the JSON result could not be compared with the requested path.
            StandardOutputEncoding = utf8,
            StandardErrorEncoding = utf8,
        };
        start.Environment["PYTHONIOENCODING"] = "utf-8";
        start.Environment["PYTHONUTF8"] = "1";
        foreach (var argument in invocation.Arguments) start.ArgumentList.Add(argument);

        using var process = new Process { StartInfo = start };
        var lines = new List<string>();
        var errors = new StringBuilder();
        logger.LogInformation("Executando music.py ({ArgumentCount} argumentos)", start.ArgumentList.Count);
        if (!process.Start()) throw new InvalidOperationException("Não foi possível iniciar o Python do music.py.");
        Scheduling.JobProcessPriority.Apply(process);
        Scheduling.JobMemoryMeter.Watch(process);
        var stdout = Task.Run(async () =>
        {
            while (await process.StandardOutput.ReadLineAsync() is { } line)
            {
                // Keep the tail: the JSON result is the last line.
                lock (lines)
                {
                    if (lines.Count >= MaximumCapturedLines) lines.RemoveAt(0);
                    lines.Add(line);
                }
                onStandardOutput(line);
            }
        }, CancellationToken.None);
        var stderr = Task.Run(async () =>
        {
            while (await process.StandardError.ReadLineAsync() is { } line)
                lock (errors)
                {
                    errors.AppendLine(line);
                    if (errors.Length > MaximumCapturedErrorCharacters) errors.Remove(0, errors.Length - MaximumCapturedErrorCharacters);
                }
        }, CancellationToken.None);

        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeout.CancelAfter(invocation.Timeout);
        try
        {
            await process.WaitForExitAsync(timeout.Token);
            await Task.WhenAll(stdout, stderr);
        }
        catch (OperationCanceledException)
        {
            // TerminateProcess skips music.py's own cleanup, so the caller removes the partial file. Killing the tree
            // stops FFmpeg too (see ProcessTreeKiller for why Kill(true) alone misses it behind the venv launcher);
            // waiting for the exit releases the file handles before that cleanup runs.
            ProcessTreeKiller.Kill(process);
            try { await process.WaitForExitAsync(CancellationToken.None).WaitAsync(TimeSpan.FromSeconds(15)); } catch (TimeoutException) { }
            try { await Task.WhenAll(stdout, stderr).WaitAsync(TimeSpan.FromSeconds(5)); } catch (Exception) { }
            if (!ct.IsCancellationRequested)
                throw new TimeoutException($"music.py excedeu o limite de {invocation.Timeout.TotalMinutes:0} minutos.");
            throw;
        }
        string[] captured;
        lock (lines) captured = [.. lines];
        lock (errors) return new(process.ExitCode, captured, errors.ToString());
    }
}
