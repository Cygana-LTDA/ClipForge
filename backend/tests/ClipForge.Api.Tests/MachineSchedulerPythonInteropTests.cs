using System.Diagnostics;
using System.Text;
using System.Text.Json;
using ClipForge.Api.Services.Scheduling;

namespace ClipForge.Api.Tests;

/// <summary>Skips when no .venv Python is found, in this checkout or the main one (the cross-process tests need the
/// real scripts).</summary>
public sealed class PythonSchedulerFactAttribute : FactAttribute
{
    public PythonSchedulerFactAttribute()
    {
        try
        {
            if (!File.Exists(SchedulerRepository.Python))
                Skip = $"Python do repositório ausente ({SchedulerRepository.Python}): crie o .venv (README) ou aponte CLIPFORGE_TEST_PYTHON para o teste entre processos";
        }
        catch (DirectoryNotFoundException error) { Skip = error.Message; }
    }
}

/// <summary>
/// The API and the Python scripts share one machine queue (docs/index.html#agendador-regras): a Python
/// <c>scheduler.machine_turn</c> and <see cref="MachineScheduler.AcquireAsync"/> see each other's tickets and slot
/// locks. This proves that Python's <c>msvcrt.locking</c> (LockFile) and the LockFileEx of the API conflict on the
/// same byte in both directions, and that each side reads the other's files.
/// </summary>
public sealed class MachineSchedulerPythonInteropTests
{
    private const string Holder = """
        import pathlib, sys, time
        sys.path.insert(0, sys.argv[1])
        import scheduler
        ready, gate = pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
        with scheduler.machine_turn(sys.argv[4], "python holder", poll=0.05):
            ready.write_text("ok", encoding="utf-8")
            while not gate.exists():
                time.sleep(0.05)
        """;

    private const string Waiter = """
        import pathlib, sys
        sys.path.insert(0, sys.argv[1])
        import scheduler
        started = pathlib.Path(sys.argv[2])
        with scheduler.machine_turn(sys.argv[3], "python waiter", poll=0.05):
            started.write_text("ok", encoding="utf-8")
        """;

    private const string Learner = """
        import pathlib, sys
        sys.path.insert(0, sys.argv[1])
        import job_memory
        store, ready = job_memory.Store(pathlib.Path(sys.argv[2])), pathlib.Path(sys.argv[3])
        assert store.note("both", 700, 1000) and store.note("k", 300, 1000, calculated=True)
        ready.write_text("ok", encoding="utf-8")
        for n in range(20):
            assert store.note(f"python-{n}", 100 + n, 1000)
        print(store.measures("both"))
        """;

    private static readonly TimeSpan Wait = TimeSpan.FromSeconds(60);

    [PythonSchedulerFact]
    public async Task A_python_turn_holds_the_slot_against_the_api_until_it_ends()
    {
        using var sandbox = new SchedulerSandbox();
        var scheduler = sandbox.Create(table: SchedulerSandbox.RealTable());
        var ready = Path.Combine(sandbox.Root, "ready");
        var gate = Path.Combine(sandbox.Root, "gate");
        using var python = new PythonChild(sandbox, Holder, SchedulerRepository.Scripts, ready, gate, "narration-kokoro");
        Task<MachineLease>? api = null;
        try
        {
            await SchedulerSandbox.WaitUntilAsync(() => File.Exists(ready) || python.HasExited, "o turno do Python", 60);
            Assert.True(File.Exists(ready), python.Describe());

            api = scheduler.AcquireAsync(new MachineRequest("narration-kokoro", "API depois do Python"), default);
            var reason = await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("narration-kokoro", "API"), "a espera da API");
            Assert.Equal("vagas de CPU: precisa de 1, 0 livre(s) de 1", reason);
            await Task.Delay(500);
            Assert.False(api.IsCompleted);

            File.WriteAllText(gate, "ok");
            using var lease = await api.WaitAsync(Wait);
            Assert.Equal(["cpu-0"], lease.Slots);
            Assert.True(await python.WaitForExitAsync(Wait), python.Describe());
            Assert.Equal(0, python.ExitCode);
        }
        finally
        {
            File.WriteAllText(gate, "ok");
            if (api is not null) try { (await api.WaitAsync(Wait)).Dispose(); } catch (Exception) { }
        }
    }

    [PythonSchedulerFact]
    public async Task The_api_holds_the_slot_against_a_python_turn_and_status_shows_it()
    {
        using var sandbox = new SchedulerSandbox();
        var scheduler = sandbox.Create(table: SchedulerSandbox.RealTable());
        var lease = await scheduler.AcquireAsync(new MachineRequest("narration-kokoro", "API segurando a vaga"), default);
        try
        {
            using (var status = new PythonChild(sandbox, null, Path.Combine(SchedulerRepository.Scripts, "scheduler.py"), "--status"))
            {
                Assert.True(await status.WaitForExitAsync(Wait), status.Describe());
                var output = status.Output;
                Assert.True(status.ExitCode == 0, status.Describe());
                Assert.Contains($"(API, pid {Environment.ProcessId})", output);
                Assert.Contains("cpu-0 ocupada", output);
                Assert.Contains("rodando", output);
            }

            var started = Path.Combine(sandbox.Root, "started");
            using var python = new PythonChild(sandbox, Waiter, SchedulerRepository.Scripts, started, "narration-kokoro");
            await SchedulerSandbox.WaitUntilAsync(() => sandbox.Tickets().Length == 2 || python.HasExited, "o ticket do Python", 60);
            Assert.False(python.HasExited, python.Describe());
            await SchedulerSandbox.WaitForAsync(() => sandbox.WaitReason("narration-kokoro", "python"), "a espera do Python", 30);
            await Task.Delay(1000);
            Assert.False(File.Exists(started), "o Python começou com a vaga da API ocupada");

            lease.Dispose();
            Assert.True(await python.WaitForExitAsync(Wait), python.Describe());
            Assert.True(python.ExitCode == 0, python.Describe());
            Assert.True(File.Exists(started));
            Assert.Empty(sandbox.Tickets());
            Assert.Empty(sandbox.BridgeTickets());
        }
        finally
        {
            lease.Dispose();
        }
    }

    [PythonSchedulerFact]
    public async Task Python_and_the_api_write_the_same_memory_file_and_nobody_loses_a_field_or_a_measure()
    {
        using var sandbox = new SchedulerSandbox();
        var path = Path.Combine(sandbox.Root, JobMemory.FileName);
        File.WriteAllText(path, """
            {"schema": "clipforge.job-memory", "version": 1, "later": {"a": [1]}, "jobs": {"both": {"peaks": [900], "new": "ação", "updatedNs": 1}, "k": {"peaks": [5]}}}
            """);
        var store = new JobMemoryStore(path);
        var ready = Path.Combine(sandbox.Root, "ready");
        using var python = new PythonChild(sandbox, Learner, SchedulerRepository.Scripts, path, ready);
        await SchedulerSandbox.WaitUntilAsync(() => File.Exists(ready) || python.HasExited, "a primeira medida do Python", 60);
        for (var n = 0; n < 20; n++) Assert.True(store.Note($"api-{n}", 200 + n, 1000, calculated: false, whole: true));
        Assert.True(await python.WaitForExitAsync(Wait), python.Describe());
        Assert.True(python.ExitCode == 0, python.Describe());

        Assert.True(store.Note("both", 800, 1000, calculated: false, whole: true));
        Assert.Equal([900, 700, 800], store.Measures("both", calculated: false));
        Assert.Equal([0.3], store.Measures("k", calculated: true));
        using var document = JsonDocument.Parse(File.ReadAllText(path));
        Assert.Equal(1, document.RootElement.GetProperty("later").GetProperty("a")[0].GetInt32());
        var jobs = document.RootElement.GetProperty("jobs");
        Assert.Equal("ação", jobs.GetProperty("both").GetProperty("new").GetString());
        Assert.Equal(5, jobs.GetProperty("k").GetProperty("peaks")[0].GetInt32());
        foreach (var (who, first) in new[] { ("python", 100), ("api", 200) })
            for (var n = 0; n < 20; n++) Assert.Equal([first + n], store.Measures($"{who}-{n}", calculated: false));

        // And Python reads what the API wrote last.
        using var reader = new PythonChild(sandbox, "import pathlib, sys; sys.path.insert(0, sys.argv[1]); import job_memory; print(job_memory.Store(pathlib.Path(sys.argv[2])).measures('both'))",
            SchedulerRepository.Scripts, path);
        Assert.True(await reader.WaitForExitAsync(Wait), reader.Describe());
        Assert.Equal("[900, 700, 800]", reader.Output.Trim());
    }

    /// <summary>A Python child with the sandbox's scheduler folders and no measurement; always killed on dispose.</summary>
    private sealed class PythonChild : IDisposable
    {
        private readonly Process _process;
        private readonly StringBuilder _output = new();

        public PythonChild(SchedulerSandbox sandbox, string? code, params string[] arguments)
        {
            var start = new ProcessStartInfo(SchedulerRepository.Python)
            {
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8,
                WorkingDirectory = sandbox.Root,
            };
            if (code is not null)
            {
                var script = Path.Combine(sandbox.Root, "child-" + Guid.NewGuid().ToString("N") + ".py");
                File.WriteAllText(script, code);
                start.ArgumentList.Add(script);
            }
            foreach (var argument in arguments) start.ArgumentList.Add(argument);
            start.Environment[MachineSchedulerOptions.SchedulerDirectoryEnvironment] = sandbox.SchedulerDirectory;
            start.Environment[MachineSchedulerOptions.RenderLockDirectoryEnvironment] = sandbox.RenderLockDirectory;
            start.Environment[MachineSchedulerOptions.MeasureLockEnvironment] = sandbox.MeasureLockPath;
            start.Environment[MachineUsageReaders.Environment] = "off";
            start.Environment["PYTHONIOENCODING"] = "utf-8";
            start.Environment["PYTHONUTF8"] = "1";
            start.Environment.Remove("CLIPFORGE_QUEUE_LOG");
            start.Environment.Remove("CLIPFORGE_SCHEDULER_HELD");
            start.Environment.Remove("CLIPFORGE_QUEUE_MAX_SHORT_BYPASS");
            _process = new Process { StartInfo = start };
            _process.OutputDataReceived += (_, line) => { if (line.Data is not null) lock (_output) _output.AppendLine(line.Data); };
            _process.ErrorDataReceived += (_, line) => { if (line.Data is not null) lock (_output) _output.AppendLine(line.Data); };
            _process.Start();
            _process.BeginOutputReadLine();
            _process.BeginErrorReadLine();
        }

        public bool HasExited => _process.HasExited;

        public int ExitCode => _process.ExitCode;

        public string Output
        {
            get { lock (_output) return _output.ToString(); }
        }

        public string Describe() => $"saída do Python:\n{Output}";

        public async Task<bool> WaitForExitAsync(TimeSpan timeout)
        {
            try
            {
                await _process.WaitForExitAsync().WaitAsync(timeout);
                _process.WaitForExit();    // flushes the redirected output
                return true;
            }
            catch (TimeoutException) { return false; }
        }

        public void Dispose()
        {
            try
            {
                if (!_process.HasExited) _process.Kill(entireProcessTree: true);
            }
            catch (Exception error) when (error is InvalidOperationException or System.ComponentModel.Win32Exception) { }
            _process.Dispose();
        }
    }
}
