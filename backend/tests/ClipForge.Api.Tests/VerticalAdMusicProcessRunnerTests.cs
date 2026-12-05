using System.Diagnostics;
using ClipForge.Api.Services;
using ClipForge.Api.Services.VerticalAds;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// Exercises the process runners with small scripts using the repository's .venv or CLIPFORGE_TEST_PYTHON.
/// </summary>
public sealed class VerticalAdMusicProcessRunnerTests
{
    [Fact]
    public async Task Reads_utf8_output_and_returns_failing_exit_codes()
    {
        if (FindPython() is not { } python) return;
        using var folder = new TemporaryFolder();
        var script = folder.Write("ok.py", """
            import json, sys
            print("PROGRESS 5", flush=True)
            print("ruído no stderr", file=sys.stderr, flush=True)
            print(json.dumps({"output": "C:/x/001 - Antes de automatizar, desenhe a exceção.mp4"}, ensure_ascii=False), flush=True)
            sys.exit(2)
            """);
        var seen = new List<string>();
        var result = await new VerticalAdMusicProcessRunner(NullLogger<VerticalAdMusicProcessRunner>.Instance)
            // No -I here: isolated mode ignores PYTHONIOENCODING/PYTHONUTF8, which is exactly what the runner sets.
            .RunAsync(new(python, [script], folder.Path, TimeSpan.FromMinutes(1)), line => { lock (seen) seen.Add(line); }, CancellationToken.None);

        Assert.Equal(2, result.ExitCode);
        Assert.Contains("PROGRESS 5", seen);
        Assert.Contains("exceção", result.StandardOutput[^1]);
        Assert.Contains("ruído", result.StandardError);
    }

    [PythonTheory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Cancellation_kills_the_whole_process_tree(bool useMusicRunner)
    {
        var python = FindPython() ?? throw new InvalidOperationException("Python de teste ausente.");
        using var folder = new TemporaryFolder();
        // A native child of the venv interpreter, like FFmpeg, can outlive the launcher on Windows.
        var script = folder.Write("tree.py", """
            import os, subprocess, sys, time
            child = subprocess.Popen([sys._base_executable, "-I", "-c", "import time; time.sleep(120)"])
            print(f"{os.getpid()} {child.pid}", flush=True)
            time.sleep(120)
            """);
        using var cancellation = new CancellationTokenSource();
        var ready = new TaskCompletionSource<int[]>(TaskCreationOptions.RunContinuationsAsynchronously);
        void CapturePids(string line) => ready.TrySetResult(line.Split(' ').Select(int.Parse).ToArray());
        Task run = useMusicRunner
            ? new VerticalAdMusicProcessRunner(NullLogger<VerticalAdMusicProcessRunner>.Instance)
                .RunAsync(new(python, ["-I", script], folder.Path, TimeSpan.FromMinutes(5)), CapturePids, cancellation.Token)
            : new ProcessRunner(NullLogger<ProcessRunner>.Instance)
                .RunStreamingAsync(python, ["-I", script], CapturePids, null, cancellation.Token, folder.Path, TimeSpan.FromMinutes(5));

        try
        {
            var ids = await ready.Task.WaitAsync(TimeSpan.FromSeconds(30));
            using var interpreter = Process.GetProcessById(ids[0]);
            using var child = Process.GetProcessById(ids[1]);
            try
            {
                cancellation.Cancel();
                await Assert.ThrowsAnyAsync<OperationCanceledException>(() => run.WaitAsync(TimeSpan.FromSeconds(20)));
                await interpreter.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(10));
                await child.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(10));
            }
            finally
            {
                if (!child.HasExited) child.Kill();
                if (!interpreter.HasExited) interpreter.Kill();
            }
        }
        finally
        {
            cancellation.Cancel();
        }
    }

    public sealed class PythonTheoryAttribute : TheoryAttribute
    {
        public PythonTheoryAttribute()
        {
            if (FindPython() is null) Skip = "Requer a venv do ClipForge ou CLIPFORGE_TEST_PYTHON.";
        }
    }

    private static string? FindPython()
    {
        var configured = Environment.GetEnvironmentVariable("CLIPFORGE_TEST_PYTHON");
        if (File.Exists(configured)) return configured;
        for (var directory = new DirectoryInfo(AppContext.BaseDirectory); directory is not null; directory = directory.Parent)
        {
            if (!File.Exists(Path.Combine(directory.FullName, "ClipForge.slnx"))) continue;
            var python = OperatingSystem.IsWindows()
                ? Path.Combine(directory.FullName, ".venv", "Scripts", "python.exe")
                : Path.Combine(directory.FullName, ".venv", "bin", "python");
            return File.Exists(python) ? python : null;
        }
        return null;
    }

    private sealed class TemporaryFolder : IDisposable
    {
        private readonly DirectoryInfo folder = Directory.CreateTempSubdirectory("clipforge-music-runner-");
        public string Path => folder.FullName;

        public string Write(string name, string content)
        {
            var path = System.IO.Path.Combine(folder.FullName, name);
            File.WriteAllText(path, content);
            return path;
        }

        public void Dispose()
        {
            try { folder.Delete(recursive: true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
    }
}
