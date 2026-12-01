using System.Diagnostics;
using ClipForge.Api.Services.VerticalAds;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// Exercises the real process runner with small Python scripts (the repository's .venv). Skipped when that
/// interpreter is absent, because the suite must not depend on a machine-specific install.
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

    [Fact]
    public async Task Cancellation_kills_the_whole_process_tree()
    {
        if (FindPython() is not { } python) return;
        using var folder = new TemporaryFolder();
        var pids = Path.Combine(folder.Path, "pids.txt");
        // Parent starts a child (standing in for FFmpeg), records both pids and waits forever.
        var script = folder.Write("tree.py", $$"""
            import os, subprocess, sys, time
            child = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(120)"])
            with open(r"{{pids}}", "w") as f:
                f.write(f"{os.getpid()} {child.pid}")
            print("PROGRESS 1", flush=True)
            time.sleep(120)
            """);
        using var cancellation = new CancellationTokenSource();
        var run = new VerticalAdMusicProcessRunner(NullLogger<VerticalAdMusicProcessRunner>.Instance)
            .RunAsync(new(python, ["-I", script], folder.Path, TimeSpan.FromMinutes(5)), _ => { }, cancellation.Token);
        var timer = Stopwatch.StartNew();
        while (!File.Exists(pids) || new FileInfo(pids).Length == 0)
        {
            Assert.True(timer.Elapsed < TimeSpan.FromSeconds(30), "O script de teste não iniciou.");
            await Task.Delay(50);
        }
        var ids = (await File.ReadAllTextAsync(pids)).Split(' ').Select(int.Parse).ToArray();

        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => run);
        foreach (var id in ids)
            Assert.True(HasExited(id), $"O processo {id} continuou vivo após o cancelamento.");
    }

    private static bool HasExited(int id)
    {
        var timer = Stopwatch.StartNew();
        while (timer.Elapsed < TimeSpan.FromSeconds(10))
        {
            try
            {
                using var process = Process.GetProcessById(id);
                if (process.HasExited) return true;
            }
            catch (ArgumentException) { return true; }
            Thread.Sleep(100);
        }
        return false;
    }

    private static string? FindPython()
    {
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
