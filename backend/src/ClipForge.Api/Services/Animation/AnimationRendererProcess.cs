using System.Diagnostics;
using System.Text;

namespace ClipForge.Api.Services.Animation;

/// <summary>Runs the renderer process and streams its output lines; the seam tests replace with a fake renderer.</summary>
public interface IAnimationRendererProcess
{
    /// <summary>
    /// Returns the exit code. Throws <see cref="OperationCanceledException"/> after a cancellation (the process is gone
    /// by then) and <see cref="TimeoutException"/> when <paramref name="timeout"/> ends first.
    /// </summary>
    Task<int> RunAsync(string executable, IReadOnlyList<string> arguments, string workingDirectory, Action<string> stdout,
        Action<string> stderr, TimeSpan timeout, CancellationToken ct);
}

/// <summary>
/// Starts <c>node animation/render/cli.mjs --input … --watch-stdin</c> with a redirected stdin that stays open while the
/// render runs. Cancellation first closes stdin: with <c>--watch-stdin</c> the renderer closes its browsers, stops
/// FFmpeg, removes its partials and exits with <c>render.cancelled</c>. If it is still alive after
/// <see cref="GracePeriod"/>, the whole tree is killed (<see cref="ProcessTreeKiller"/>), and the API deletes the work
/// folder either way, including the <c>chunks/</c> and <c>.renderer/</c> folders a hard kill leaves behind.
/// </summary>
/// <remarks>
/// <see cref="ProcessRunner"/> is not used because it does not redirect stdin: the child would inherit the API's
/// stdin, which is closed when the API runs as a service, and <c>--watch-stdin</c> would cancel every render at once.
/// </remarks>
public sealed class AnimationRendererProcess(ILogger<AnimationRendererProcess> logger) : IAnimationRendererProcess
{
    /// <summary>NOTES_LOG_PREFIX of animation/render/lib/gpu-notes.mjs: the stderr line that says what was cleared before
    /// the render. It goes to the log because the stderr of a render that worked is kept nowhere.</summary>
    private const string GpuNotesPrefix = "[lista da placa] ";

    internal static readonly TimeSpan GracePeriod = TimeSpan.FromSeconds(10);

    public async Task<int> RunAsync(string executable, IReadOnlyList<string> arguments, string workingDirectory, Action<string> stdout,
        Action<string> stderr, TimeSpan timeout, CancellationToken ct)
    {
        var start = new ProcessStartInfo
        {
            FileName = executable,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true,
            WorkingDirectory = workingDirectory,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
        };
        foreach (var argument in arguments) start.ArgumentList.Add(argument);
        using var process = new Process { StartInfo = start };
        logger.LogInformation("Executando o renderer de animação ({ArgumentCount} argumentos)", arguments.Count);
        if (!process.Start()) throw new InvalidOperationException($"Não foi possível iniciar {executable}.");
        Scheduling.JobProcessPriority.Apply(process);
        Scheduling.JobMemoryMeter.Watch(process);
        var output = Task.WhenAll(PumpAsync(process.StandardOutput, stdout), PumpAsync(process.StandardError, line =>
        {
            if (line.StartsWith(GpuNotesPrefix, StringComparison.Ordinal)) logger.LogInformation("{Line}", AnimationRendererProtocol.Bounded(line, 300));
            stderr(line);
        }));
        using var deadline = new CancellationTokenSource(timeout);
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct, deadline.Token);
        try
        {
            await process.WaitForExitAsync(linked.Token);
            await output.WaitAsync(linked.Token);
            return process.ExitCode;
        }
        catch (OperationCanceledException)
        {
            await StopAsync(process, output);
            if (ct.IsCancellationRequested) throw new OperationCanceledException(ct);
            throw new TimeoutException($"O renderer passou de {timeout.TotalMinutes:0} minutos.");
        }
    }

    private async Task StopAsync(Process process, Task output)
    {
        try { process.StandardInput.Close(); }
        catch (Exception error) when (error is IOException or InvalidOperationException) { }
        try { await process.WaitForExitAsync(CancellationToken.None).WaitAsync(GracePeriod); }
        catch (TimeoutException)
        {
            logger.LogWarning("O renderer não encerrou em {Seconds} s após fechar o stdin; encerrando a árvore de processos.", GracePeriod.TotalSeconds);
            ProcessTreeKiller.Kill(process);
            try { await process.WaitForExitAsync(CancellationToken.None).WaitAsync(TimeSpan.FromSeconds(5)); }
            catch (TimeoutException) { }
        }
        try { await output.WaitAsync(TimeSpan.FromSeconds(5)); }
        catch (Exception error) when (error is TimeoutException or IOException) { } // a grandchild may still hold the pipes
    }

    private static async Task PumpAsync(StreamReader reader, Action<string> callback)
    {
        while (await reader.ReadLineAsync() is { } line) callback(line);
    }
}
