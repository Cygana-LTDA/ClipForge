using System.Collections.Concurrent;
using System.Diagnostics;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Scheduling;
using ClipForge.Api.Services.VerticalAds;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The memory the jobs of the API reserve follows what the last ones took (docs/index.html#reserva-de-memoria). The rule, the file
/// and the kinds of wait come from scheduler/tests/fixtures/scheduler/, shared with test_job_memory.py.
/// </summary>
public sealed class JobMemoryTests : IDisposable
{
    private static readonly TimeSpan Wait = TimeSpan.FromSeconds(20);
    private readonly SchedulerSandbox _sandbox = new();

    public void Dispose() => _sandbox.Dispose();

    private static JsonElement Fixture(string name) =>
        JsonDocument.Parse(File.ReadAllText(Path.Combine(SchedulerRepository.Fixtures, name))).RootElement;

    private string MemoryFile(string? text)
    {
        var path = Path.Combine(_sandbox.Root, Guid.NewGuid().ToString("N") + ".json");
        if (text is not null) File.WriteAllText(path, text);
        return path;
    }

    private static string Document(string name, JsonElement measures) =>
        "{\"schema\": \"clipforge.job-memory\", \"version\": 1, \"jobs\": {\"k\": {\"" + name + "\": " + measures.GetRawText() + "}}}";

    private static double[] Numbers(JsonElement list) => list.EnumerateArray().Select(value => value.GetDouble()).ToArray();

    // ------------------------------------------------------------------ the shared cases

    [Fact]
    public void The_numbers_and_the_keys_are_those_of_the_contract()
    {
        var cases = Fixture("job-memory.json");
        Assert.Equal((cases.GetProperty("keep").GetInt32(), cases.GetProperty("margin").GetDouble(), cases.GetProperty("limit").GetDouble(),
            cases.GetProperty("minSeconds").GetDouble()), (JobMemory.Keep, JobMemory.Margin, JobMemory.Limit, JobMemory.MinSeconds));
        foreach (var item in cases.GetProperty("keys").EnumerateArray())
            Assert.Equal(item.GetProperty("key").GetString(), JobMemory.Key(item.GetProperty("kind").GetString()!, item.GetProperty("stage").GetString(),
                item.GetProperty("label").GetString()));
    }

    [Fact]
    public void What_is_reserved_and_when_it_warns()
    {
        foreach (var item in Fixture("job-memory.json").GetProperty("rules").EnumerateArray())
        {
            var name = item.GetProperty("name").GetString();
            var calculated = item.GetProperty("calculated").GetBoolean();
            var (row, used) = (item.GetProperty("base").GetDouble(), item.GetProperty("used").GetDouble());
            var measures = new JobMemoryStore(MemoryFile(Document(calculated ? "factors" : "peaks", item.GetProperty("measures")))).Measures("k", calculated);
            var reserve = JobMemory.Reservation(row, measures, calculated);
            if (item.TryGetProperty("repeats", out var repeats) && repeats.GetBoolean())
            {
                // Only the test runner goes down with fewer measures: the same case here stays at the row.
                Assert.True(measures.Count < JobMemory.Keep && reserve == Math.Max(row, item.GetProperty("reserve").GetDouble()), name);
                continue;
            }
            Assert.True(item.GetProperty("reserve").GetDouble() == reserve, $"{name}: {reserve}");
            var warning = JobMemory.Warning(used, reserve, row, "«corte»");
            Assert.True(item.GetProperty("warns").GetBoolean() == warning is not null, name);
            Assert.True(item.GetProperty("review").GetBoolean() == JobMemory.NeedsReview(used, row), name);
            if (warning is null) continue;
            Assert.Contains($"«corte» usou {used} MiB de RAM e tinha reservado {reserve}", warning);
            Assert.True(item.GetProperty("review").GetBoolean() == warning.Contains("precisa de revisão"), name);
        }
    }

    [Fact]
    public void Which_measures_are_kept()
    {
        foreach (var item in Fixture("job-memory.json").GetProperty("notes").EnumerateArray())
        {
            var calculated = item.GetProperty("calculated").GetBoolean();
            var store = new JobMemoryStore(MemoryFile(Document(calculated ? "factors" : "peaks", item.GetProperty("before"))));
            var (before, after) = (Numbers(item.GetProperty("before")), Numbers(item.GetProperty("after")));
            var kept = store.Note("k", item.GetProperty("used").GetDouble(), item.GetProperty("base").GetDouble(), calculated, item.GetProperty("whole").GetBoolean());
            Assert.Equal(after, store.Measures("k", calculated));
            Assert.True(kept == !before.SequenceEqual(after), item.GetProperty("name").GetString());
        }
    }

    [Fact]
    public void A_file_broken_missing_or_of_another_version()
    {
        foreach (var item in Fixture("job-memory.json").GetProperty("files").EnumerateArray())
        {
            var (name, text) = (item.GetProperty("name").GetString(), item.GetProperty("text").GetString());
            var (path, peaks, factors) = (MemoryFile(text), Numbers(item.GetProperty("peaks")), Numbers(item.GetProperty("factors")));
            var store = new JobMemoryStore(path);
            Assert.Equal(peaks, store.Measures("k", false));
            Assert.Equal(factors, store.Measures("k", true));
            var writable = item.GetProperty("writable").GetBoolean();
            Assert.True(writable == store.Note("k", 30, 100, false, whole: true), name);
            if (!writable)
            {
                Assert.Equal(text, File.ReadAllText(path));
                continue;
            }
            Assert.Equal([.. peaks, 30], store.Measures("k", false));
            Assert.Equal(factors, store.Measures("k", true));
            if (text?.Contains("later") != true) continue;
            using var after = JsonDocument.Parse(File.ReadAllText(path));
            Assert.True(after.RootElement.GetProperty("later").GetBoolean());
            Assert.Equal(1, after.RootElement.GetProperty("jobs").GetProperty("k").GetProperty("new").GetInt32());
        }
    }

    [Fact]
    public void The_kind_of_a_wait_reason()
    {
        foreach (var item in Fixture("wait-reasons.json").GetProperty("cases").EnumerateArray())
            Assert.Equal(item.GetProperty("key").GetString(), MachineScheduler.WaitKey(item.GetProperty("reason").GetString()!));
    }

    // ------------------------------------------------------------------ the file, with others writing

    [Fact]
    public void Who_writes_at_the_same_time_loses_nothing()
    {
        var path = MemoryFile(null);
        Parallel.For(0, 4, who =>
        {
            for (var n = 0; n < 8; n++) Assert.True(new JobMemoryStore(path).Note($"{who}-{n}", 100 + n, 1000, false, true));
        });
        for (var who = 0; who < 4; who++)
            for (var n = 0; n < 8; n++) Assert.Equal([100 + n], new JobMemoryStore(path).Measures($"{who}-{n}", false));
    }

    [Fact]
    public void A_lock_nobody_releases_costs_one_measure_and_no_more()
    {
        var path = MemoryFile(null);
        var store = new JobMemoryStore(path, TimeSpan.FromMilliseconds(50));
        using (var other = FileLocks.OpenForLock(Path.ChangeExtension(path, ".lock")))
        {
            Assert.True(FileLocks.TryLockExclusive(other));
            Assert.False(store.Note("k", 100, 1000, false, true));
        }
        Assert.True(store.Note("k", 100, 1000, false, true));
        Assert.False(new JobMemoryStore(Path.Combine(path, "nunca.json")).Note("k", 100, 1000, false, true));      // a file where the folder should be
        // A key written twice cannot be read here: the file stays as it was, and the job goes on.
        const string twice = """{"schema": "clipforge.job-memory", "version": 1, "jobs": {"k": {"peaks": [1]}, "k": {"peaks": [2]}}}""";
        var doubled = MemoryFile(twice);
        Assert.False(new JobMemoryStore(doubled).Note("k", 100, 1000, false, true));
        Assert.Empty(new JobMemoryStore(doubled).Measures("k", false));
        Assert.Equal(twice, File.ReadAllText(doubled));
    }

    // ------------------------------------------------------------------ what is measured

    [Fact]
    public void The_tree_has_the_orphans_and_not_who_got_a_reused_id()
    {
        var table = new Dictionary<int, ProcessMemory>
        {
            [1] = new(0, 10, 5), [2] = new(1, 20, 7), [3] = new(2, 30, 11), [4] = new(1, 5, 100), [9] = new(0, 1, 100), [8] = new(7, 40, 13),
        };
        int[] Of(params (int Id, long Born)[] roots) => JobMemoryMeter.Tree(table, roots.ToDictionary(root => root.Id, root => root.Born)).Keys.Order().ToArray();
        Assert.Equal([1, 2, 3], Of((1, 10)));               // 4 is older than its parent: the id was somebody else's
        Assert.Equal([1, 2, 3, 8], Of((1, 10), (8, 40)));   // 8 was seen before its parent ended
        Assert.Equal([1, 2, 3], Of((1, 10), (9, 2)));       // the id 9 is of a new process now
    }

    /// <summary>The three places that start a process, each in a job of its own, at the same time and with a real process that takes
    /// 60 MiB: the launcher of the venv is the child, and the interpreter that takes the memory descends from it. They stay until the
    /// meter of each job has read its own: on a full machine a reading comes late, and one that is missed is allowed, not tested here.</summary>
    [PythonSchedulerFact]
    public async Task A_real_child_counts_in_its_own_job_and_the_api_in_none()
    {
        var ballast = new byte[200 << 20];                  // of the API: were it counted, the peaks would show it
        Array.Fill(ballast, (byte)1);
        var (script, go) = (Path.Combine(_sandbox.Root, "child.py"), Path.Combine(_sandbox.Root, "go"));
        File.WriteAllText(script, """
            import os, sys, time
            x = b'ab' * (30 << 20)
            open(sys.argv[1] + ".tmp", "w").write(str(os.getpid()))
            os.replace(sys.argv[1] + ".tmp", sys.argv[1])
            end = time.monotonic() + 60
            while not os.path.exists(sys.argv[2]) and time.monotonic() < end: time.sleep(0.02)
            """);
        string Ready(string label) => Path.Combine(_sandbox.Root, label + ".pid");
        string[] Arguments(string label) => ["-I", script, Ready(label), go];
        var patience = TimeSpan.FromSeconds(90);            // longer than the children wait: they end by themselves
        var python = SchedulerRepository.Python;
        var meters = new ConcurrentDictionary<JobMemoryMeter, string>();
        var read = new ConcurrentDictionary<string, bool>();
        IReadOnlyDictionary<int, ProcessMemory> Read()
        {
            var table = ProcessMemoryTable.Read();
            // Each meter reads in the flow of its own job, so Current says whose table this one is.
            if (JobMemoryMeter.Current is { } meter && meters.TryGetValue(meter, out var label) && File.Exists(Ready(label))
                && table.TryGetValue(int.Parse(File.ReadAllText(Ready(label))), out var child) && child.PrivateMiB >= 60 && read.TryAdd(label, true) && read.Count == 3)
                File.WriteAllText(go, "");
            return table;
        }
        // With three slots each job would declare a third of the processor, and the last one would wait for the others to end.
        var scheduler = _sandbox.Create(MachineProfile.SafeDefault with { CpuSlots = 4 }, processes: Read);
        async Task Job(string label, Func<Task> run)
        {
            using var lease = await scheduler.AcquireAsync(new MachineRequest("one", label, MemoryLabel: label), default);
            meters[lease.Meter!] = label;
            JobMemoryMeter.Current = lease.Meter;
            await run();
            lease.WorkCompleted();
        }
        await Task.WhenAll(
            Job("processes", () => new ProcessRunner(NullLogger<ProcessRunner>.Instance).RunAsync(python, Arguments("processes"), default)),
            Job("animation", () => new AnimationRendererProcess(NullLogger<AnimationRendererProcess>.Instance)
                .RunAsync(python, Arguments("animation"), _sandbox.Root, _ => { }, _ => { }, patience, default)),
            Job("music", () => new VerticalAdMusicProcessRunner(NullLogger<VerticalAdMusicProcessRunner>.Instance)
                .RunAsync(new(python, Arguments("music"), _sandbox.Root, patience), _ => { }, default)));
        GC.KeepAlive(ballast);
        var learnt = _sandbox.Learnt();
        Assert.Equal(["one//animation", "one//music", "one//processes"], learnt.Keys.Order(StringComparer.Ordinal));
        Assert.All(learnt.Values, peaks => Assert.InRange(Assert.Single(peaks), 60, 120));
        Assert.Equal(learnt.Values.Select(peaks => peaks[0]).Order(), _sandbox.History("end").Select(end => end.GetProperty("peakRamMiB").GetDouble()).Order());
    }

    // ------------------------------------------------------------------ the turns

    /// <summary>A machine where this process is the child of the job, and takes what the test says.</summary>
    private sealed class FakeMachine
    {
        private static readonly Process Me = Process.GetCurrentProcess();
        private static readonly long Born = Me.StartTime.ToFileTimeUtc();

        public double MiB { get; set; }

        public IReadOnlyDictionary<int, ProcessMemory> Read() => new Dictionary<int, ProcessMemory>
        {
            [Me.Id] = new(0, Born, MiB), [int.MaxValue] = new(0, Born, 50_000),         // the other is of nobody here
        };

        public static void Start(JobMemoryMeter? meter)
        {
            JobMemoryMeter.Current = meter;
            JobMemoryMeter.Watch(Me);
        }
    }

    /// <summary>Whether the work that follows, in the flow of this test, says that its heavy part was ready.</summary>
    internal static JobMemoryMeter Listen() => JobMemoryMeter.Current = new(() => new Dictionary<int, ProcessMemory>());

    private static async Task<double> RunAsync(MachineScheduler scheduler, MachineRequest request, bool completed = true, bool reused = false)
    {
        using var lease = await scheduler.AcquireAsync(request, default).WaitAsync(Wait);
        FakeMachine.Start(lease.Meter);
        if (reused) JobMemoryMeter.NoteReused();
        if (completed) lease.WorkCompleted();
        return lease.Need.RamMiB;
    }

    [Fact]
    public async Task The_next_job_reserves_what_the_last_ones_took_and_the_log_says_who_took_more()
    {
        var (machine, log) = (new FakeMachine { MiB = 80 }, new Lines());
        var scheduler = _sandbox.Create(processes: machine.Read, logger: log);
        var request = new MachineRequest("one", "corte");                                       // its row: 100 MiB
        Assert.Equal(100, await RunAsync(scheduler, request));
        var end = _sandbox.History("end").Single();
        Assert.Equal((80, 100), (end.GetProperty("peakRamMiB").GetInt32(), end.GetProperty("reservedRamMiB").GetInt32()));
        machine.MiB = 20;
        var reserved = new List<double>();
        for (var n = 0; n < 6; n++) reserved.Add(await RunAsync(scheduler, request));
        Assert.Equal([100, 100, 100, 100, 88, 22], reserved);
        Assert.Empty(log.Warnings);
        machine.MiB = 300;
        Assert.Equal(22, await RunAsync(scheduler, request));                                   // it was not stopped
        Assert.Contains("«corte» usou 300 MiB de RAM e tinha reservado 22", Assert.Single(log.Warnings));
        Assert.Contains("precisa de revisão", log.Warnings[0]);
        Assert.Equal(150, await RunAsync(scheduler, request));                                  // the limit
        Assert.Equal(150, _sandbox.History("start")[^1].GetProperty("need").GetProperty("ramMiB").GetDouble());
    }

    [Fact]
    public async Task A_job_that_did_not_end_only_teaches_that_more_is_needed()
    {
        var machine = new FakeMachine { MiB = 20 };
        var scheduler = _sandbox.Create(processes: machine.Read);
        await RunAsync(scheduler, new("one", "falhou"), completed: false);
        Assert.Empty(_sandbox.Learnt());
        machine.MiB = 120;
        await RunAsync(scheduler, new("one", "cancelado"), completed: false);
        Assert.Equal([120], _sandbox.Learnt()["one"]);
    }

    /// <summary>A narration all from the cache only joins the parts: five of them made the next one, which opens the model, reserve
    /// 130 MiB instead of 9,700.</summary>
    [Fact]
    public async Task A_job_that_found_the_heavy_part_ready_only_teaches_that_more_is_needed()
    {
        var machine = new FakeMachine { MiB = 80 };
        var scheduler = _sandbox.Create(processes: machine.Read);
        await RunAsync(scheduler, new("one", "narração"));
        machine.MiB = 2;
        for (var n = 0; n < 6; n++) await RunAsync(scheduler, new("one", "narração do cache"), reused: true);
        Assert.Equal([80], _sandbox.Learnt()["one"]);
        Assert.Equal(100, await RunAsync(scheduler, new("one", "narração"), reused: true));
        machine.MiB = 120;
        await RunAsync(scheduler, new("one", "narração do cache"), reused: true);
        Assert.Equal([80, 120], _sandbox.Learnt()["one"]);
        JobMemoryMeter.Current = null;
        JobMemoryMeter.NoteReused();                                                            // outside a job: nobody to tell
    }

    [Fact]
    public async Task What_cannot_be_measured_or_written_never_costs_the_job()
    {
        var broken = _sandbox.Create(processes: () => throw new InvalidOperationException("sem leitura"));
        Assert.Equal(100, await RunAsync(broken, new("one", "sem leitura")));
        Assert.False(_sandbox.History("end").Single().TryGetProperty("peakRamMiB", out _));
        Directory.CreateDirectory(Path.Combine(_sandbox.SchedulerDirectory, JobMemory.FileName));     // a folder where the file should be
        Assert.Equal(100, await RunAsync(_sandbox.Create(processes: new FakeMachine { MiB = 80 }.Read), new("one", "sem arquivo")));
        Assert.Equal(80, _sandbox.History("end")[^1].GetProperty("peakRamMiB").GetInt32());
        Assert.Empty(_sandbox.Tickets());
    }

    [Theory]
    [InlineData(JobKinds.Render, "api-ffmpeg-render//clip")]
    [InlineData(JobKinds.MotionRender, "api-ffmpeg-render//motion")]
    [InlineData(JobKinds.NarrativeRender, "api-ffmpeg-render//narrative")]
    [InlineData(JobKinds.VerticalAdMusic, "api-ffmpeg-render//ad-music")]
    [InlineData(JobKinds.SourcePieces, "api-ffmpeg-render//source-pieces")]
    [InlineData(JobKinds.Transcribe, "whisper-api")]
    public async Task Each_render_of_the_shared_row_learns_by_itself(string kind, string key)
    {
        var machine = new FakeMachine { MiB = 2000 };                                           // above both rows
        var gate = new HeavyWorkGate(1, _sandbox.Create(table: SchedulerSandbox.RealTable(), processes: machine.Read));
        async Task<double> Reserved(string asked)
        {
            using var lease = Assert.IsType<HeavyWorkLease>(await gate.AcquireAsync(asked, default).WaitAsync(Wait));
            FakeMachine.Start(asked == kind ? lease.Machine.Meter : null);
            return lease.Machine.Need.RamMiB;
        }
        var row = await Reserved(kind);
        Assert.Equal([2000], Assert.Single(_sandbox.Learnt(), entry => entry.Key == key).Value);
        Assert.Equal(Math.Min(2200, row * 1.5), await Reserved(kind));
        foreach (var other in new[] { JobKinds.Render, JobKinds.MotionRender, JobKinds.NarrativeRender, JobKinds.VerticalAdMusic }.Where(other => other != kind))
            Assert.Equal(1830, await Reserved(other));
    }

    [Fact]
    public async Task What_a_sequence_calculates_is_corrected_and_its_modes_do_not_mix()
    {
        var machine = new FakeMachine { MiB = 1200 };
        var gate = new HeavyWorkGate(1, _sandbox.Create(table: SchedulerSandbox.RealTable(), processes: machine.Read));
        async Task<double> Reserved(double? calculated, string mode)
        {
            using var lease = Assert.IsType<HeavyWorkLease>(await gate.AcquireAsync(JobKinds.SequenceReview, default, "revisão",
                new JobTurn(RamMiB: calculated, MemoryLabel: $"sequence-{mode}")).WaitAsync(Wait));
            FakeMachine.Start(lease.Machine.Meter);
            // The ticket, which the reasons and the history repeat, never says another number.
            Assert.Equal(lease.Machine.Need.RamMiB, Assert.Single(_sandbox.ReadSidecars()).GetProperty("need").GetProperty("ramMiB").GetDouble());
            lease.Machine.WorkCompleted();
            return lease.Machine.Need.RamMiB;
        }
        Assert.Equal(1000, await Reserved(1000, "export"));
        Assert.Equal([1.2], _sandbox.Learnt()["api-ffmpeg-render//sequence-export"]);
        Assert.Equal(5280, await Reserved(4000, "export"));                                     // the factor, whatever the size
        Assert.Equal(400, await Reserved(400, "frame"));
        Assert.Equal(1830, await Reserved(null, "audio"));                                      // nothing calculated: the row, and peaks
        Assert.Equal([1200], _sandbox.Learnt()["api-ffmpeg-render//sequence-audio"]);
    }

    [Fact]
    public async Task The_history_has_the_seconds_of_each_reason_and_they_add_up()
    {
        var scheduler = _sandbox.Create();
        var holder = await scheduler.AcquireAsync(new("one", "segura"), default);
        var waiting = scheduler.AcquireAsync(new("one", "espera"), default);
        await SchedulerSandbox.WaitForAsync(() => _sandbox.WaitReason("one"), "a espera");
        holder.Dispose();
        (await waiting.WaitAsync(Wait)).Dispose();
        var starts = _sandbox.History("start");
        Assert.Empty(starts[0].GetProperty("waitSecondsBy").EnumerateObject());
        var by = Assert.Single(starts[1].GetProperty("waitSecondsBy").EnumerateObject());
        Assert.Equal("cpu-slot", by.Name);
        Assert.InRange(starts[1].GetProperty("waitS").GetDouble() - by.Value.GetDouble(), 0, 0.05);     // the first look had no reason yet
        Assert.False(_sandbox.History("end")[0].TryGetProperty("peakRamMiB", out _));                   // nobody measured
    }

    private sealed class Lines : ILogger<MachineScheduler>
    {
        public List<string> Warnings { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel level) => true;
        public void Log<TState>(LogLevel level, EventId id, TState state, Exception? error, Func<TState, Exception?, string> format)
        {
            if (level == LogLevel.Warning) Warnings.Add(format(state, error));
        }
    }

    // ------------------------------------------------------------------ the queue of the API

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task The_queue_measures_the_job_and_says_whether_it_went_to_its_end(bool works)
    {
        using var animation = new AnimationSandbox();
        var machine = new FakeMachine { MiB = 2000 };                                           // under the row: only a whole job teaches it
        var (project, revision) = await animation.SavedAsync(30);
        animation.Processes.Renderer = (input, stdout, stderr, ct) =>
        {
            JobMemoryMeter.Watch(Process.GetCurrentProcess());                                   // the meter of the job reaches its processes
            return works ? FakeAnimationProcesses.CompleteAsync(input, stdout, stderr, ct) : throw new InvalidOperationException("quebrou");
        };
        var queue = MachineSchedulerJobQueueTests.Queue(animation, _sandbox.Create(table: SchedulerSandbox.RealTable(), processes: machine.Read));
        await queue.StartAsync(default);
        try
        {
            queue.Enqueue((await animation.Renderer.CreateAsync(project.Id, revision.Id, "draft", default)).Id);
            var history = Path.Combine(_sandbox.SchedulerDirectory, "history.jsonl");
            await SchedulerSandbox.WaitUntilAsync(() => File.Exists(history) && _sandbox.Tickets().Length == 0 && _sandbox.History("end").Count > 0, "o fim do render");
        }
        finally { await queue.StopAsync(default); }
        Assert.Equal(2000, _sandbox.History("end")[^1].GetProperty("peakRamMiB").GetInt32());
        Assert.Equal(works ? ["animation-render"] : [], _sandbox.Learnt().Keys);
    }
}
