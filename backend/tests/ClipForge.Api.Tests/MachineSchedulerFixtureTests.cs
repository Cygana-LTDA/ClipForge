using System.Text.Json;
using ClipForge.Api.Services.Jobs;
using ClipForge.Api.Services.Scheduling;

namespace ClipForge.Api.Tests;

/// <summary>
/// The fixtures shared with the Python scheduler (scheduler/tests/fixtures/scheduler/, consumed by
/// test_scheduler.py): machine.json validation, the resolution of declarations, admission (with the exact pt-BR
/// reasons) and the order of the machine queue. Both languages must give the same answers.
/// </summary>
public sealed class MachineSchedulerFixtureTests
{
    private static JsonDocument Load(string name) => JsonDocument.Parse(File.ReadAllText(Path.Combine(SchedulerRepository.Fixtures, name)));

    private static MachineNeed Need(JsonElement data) => new(
        data.GetProperty("cpuSlots").GetInt32(), data.GetProperty("gpu").GetBoolean(), data.GetProperty("ramMiB").GetDouble(),
        data.GetProperty("vramMiB").GetDouble(), data.GetProperty("cpuPercent").GetDouble(), data.GetProperty("wholeMachine").GetBoolean(),
        data.GetProperty("render").GetBoolean());

    [Fact]
    public void Machine_profiles_are_validated_like_the_python_side()
    {
        using var fixture = Load("profiles.json");
        var logical = fixture.RootElement.GetProperty("logical").GetInt32();
        foreach (var item in fixture.RootElement.GetProperty("profiles").EnumerateArray())
        {
            var name = item.GetProperty("name").GetString();
            var document = item.GetProperty("document");
            if (item.GetProperty("valid").GetBoolean())
            {
                var profile = MachineProfile.Parse(document, logical);
                var expect = item.GetProperty("expect");
                Assert.True(expect.GetProperty("cpuSlots").GetInt32() == profile.CpuSlots, name);
                Assert.True(expect.GetProperty("cpuPercent").GetDouble() == profile.CpuLimit, name);
                Assert.True(expect.GetProperty("ramPercent").GetDouble() == profile.RamLimit, name);
                Assert.True(expect.GetProperty("vramPercent").GetDouble() == profile.VramLimit, name);
                var hint = expect.GetProperty("gpuNameHint");
                Assert.True((hint.ValueKind == JsonValueKind.Null ? null : hint.GetString()) == profile.GpuNameHint, name);
                Assert.True(expect.GetProperty("longJobPriority").GetString() == profile.LongJobPriority, name);
            }
            else
            {
                var error = Assert.Throws<MachineProfileException>(() => MachineProfile.Parse(document, logical));
                var contains = item.GetProperty("errorContains").GetString()!;
                Assert.True(error.Message.Contains(contains, StringComparison.Ordinal), $"{name}: {error.Message}");
            }
        }
    }

    [Fact]
    public void Declarations_resolve_like_the_python_side()
    {
        using var fixture = Load("profiles.json");
        var table = JobResourceTable.Parse(fixture.RootElement.GetProperty("table"));
        foreach (var item in fixture.RootElement.GetProperty("needs").EnumerateArray())
        {
            var profile = MachineProfile.SafeDefault with { CpuSlots = item.GetProperty("cpuSlots").GetInt32() };
            var kind = item.GetProperty("kind").GetString()!;
            Assert.Equal(Need(item.GetProperty("expect")), table.ResolveNeed(kind, profile));
        }
    }

    [Fact]
    public void Staged_declarations_resolve_like_the_python_side()
    {
        using var fixture = Load("profiles.json");
        var table = JobResourceTable.Parse(fixture.RootElement.GetProperty("stagedTable"));
        foreach (var item in fixture.RootElement.GetProperty("stagedNeeds").EnumerateArray())
        {
            var profile = MachineProfile.SafeDefault with { CpuSlots = item.GetProperty("cpuSlots").GetInt32() };
            var stage = item.GetProperty("stage");
            var got = table.ResolveNeed(item.GetProperty("kind").GetString()!, profile,
                stage.ValueKind == JsonValueKind.Null ? null : stage.GetString());
            Assert.Equal(Need(item.GetProperty("expect")), got);
        }
    }

    /// <summary>What a person reads for each refusal of the fixture: another text there has to be understood by <see cref="JobWaitReasons"/> too.</summary>
    private static readonly Dictionary<string, string> Sentences = new()
    {
        ["alone, but other programs already use more RAM than the limit"] =
            "Esperando memória: 13,7 de 16,0 GB em uso, e o limite da fila é 13,6 GB.",
        ["beside a running job, declared RAM above what is left waits and says why"] =
            "Esperando memória: 7,8 de 16,0 GB reservados por outros trabalhos, este trabalho pede 7,8 GB, e o limite da fila é 13,6 GB.",
        ["reserved counts while a job that just started has not reached its peak"] =
            "Esperando processador: 50% reservados por outros trabalhos, este trabalho pede 50%, e o limite da fila é 85%.",
        ["VRAM: the example of rule 9"] =
            "Esperando memória de vídeo: 6,9 de 8,0 GB em uso, este trabalho pede 1,1 GB, e o limite da fila é 6,8 GB.",
        ["a stricter limit in machine.json"] =
            "Esperando processador: 40% reservados por outros trabalhos, este trabalho pede 25%, e o limite da fila é 60%."
    };

    [Fact]
    public void Admission_gives_the_same_answer_and_reasons_as_the_python_side()
    {
        using var fixture = Load("admission.json");
        var logical = fixture.RootElement.GetProperty("logical").GetInt32();
        foreach (var item in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var name = item.GetProperty("name").GetString();
            var document = item.GetProperty("profile");
            var profile = document.ValueKind == JsonValueKind.Null ? MachineProfile.SafeDefault : MachineProfile.Parse(document, logical);
            var running = item.GetProperty("running").EnumerateArray().Select(Need).ToList();
            var (fits, reasons) = MachineScheduler.Admission(Need(item.GetProperty("need")), running,
                Usage.FromJson(item.GetProperty("usage")), profile);
            var expect = item.GetProperty("expect");
            Assert.True(expect.GetProperty("fits").GetBoolean() == fits, $"{name}: {string.Join(" | ", reasons)}");
            var wanted = expect.GetProperty("reasonsContain").EnumerateArray().Select(reason => reason.GetString()!).ToList();
            Assert.True(wanted.Count == reasons.Count, $"{name}: {string.Join(" | ", reasons)}");
            for (var index = 0; index < wanted.Count; index++)
                Assert.True(reasons[index].Contains(wanted[index], StringComparison.Ordinal), $"{name}: {reasons[index]}");
            if (!fits) Assert.Equal(Sentences[name!], JobWaitReasons.Friendly(string.Join("; ", reasons)));
        }
    }

    [Fact]
    public void The_machine_queue_orders_like_the_python_side()
    {
        using var fixture = Load("order.json");
        foreach (var item in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var fifo = item.GetProperty("fifo").GetBoolean();
            var jobs = item.GetProperty("tickets").EnumerateArray().Select(ticket =>
            {
                var estimate = ticket.GetProperty("estimateS");
                var source = ticket.TryGetProperty("source", out var from) ? from.GetString() : null;
                return new MachineJob(TicketQueue.Parse(ticket.GetProperty("name").GetString()!),
                    new SidecarInfo(ticket.GetProperty("state").GetString(), estimate.ValueKind == JsonValueKind.Null ? null : estimate.GetDouble(),
                        null, null, [], source, null));
            }).ToList();
            var expectOrder = item.GetProperty("expectOrder").EnumerateArray().Select(name => name.GetString()!).ToList();
            Assert.Equal(expectOrder, jobs.Where(job => job.State != MachineJob.Running)
                .OrderBy(job => MachineScheduler.MachineKey(job, fifo)).Select(job => job.Name).ToList());
            var me = jobs.Single(job => job.Name == item.GetProperty("me").GetString());
            var expectAhead = item.GetProperty("expectAhead").EnumerateArray().Select(name => name.GetString()!).ToList();
            Assert.Equal(expectAhead, MachineScheduler.AheadWaiting(me, jobs, fifo).Select(job => job.Name).ToList());
        }
    }

    [Fact]
    public void Numbers_are_formatted_like_python()
    {
        // Python rounds an exact tie half to even: f"{1.25:.1f}" == "1.2", f"{2.5:.0f}" == "2"; 0.05 is a bit above 0.05.
        Assert.Equal("1,2 GB", MachineScheduler.Gb(1280));
        Assert.Equal("13,7 GB", MachineScheduler.Gb(14000));
        Assert.Equal("0,1 GB", MachineScheduler.Gb(0.05 * 1024));
        var (_, reasons) = MachineScheduler.Admission(new MachineNeed(1, false, 0, 0, 2.5), [], new Usage(CpuPercent: 92.5),
            MachineProfile.SafeDefault);
        Assert.Equal("CPU: 92% em uso por outros programas, acima do limite de 85%", Assert.Single(reasons));
    }

    [Fact]
    public void Without_machine_json_the_safe_default_runs_one_job_at_a_time()
    {
        using var sandbox = new SchedulerSandbox();
        var profile = MachineProfile.Load(sandbox.SchedulerDirectory);
        Assert.Same(MachineProfile.SafeDefault, profile);
        Assert.Equal((1, 85.0, 85.0, 85.0, (string?)null), (profile.CpuSlots, profile.CpuLimit, profile.RamLimit, profile.VramLimit, profile.Source));
        Assert.Contains("padrão seguro", profile.Describe());
    }

    [Fact]
    public void An_invalid_machine_json_is_an_error_never_a_default_and_a_bom_is_accepted()
    {
        using var sandbox = new SchedulerSandbox();
        Directory.CreateDirectory(sandbox.SchedulerDirectory);
        var path = Path.Combine(sandbox.SchedulerDirectory, "machine.json");
        File.WriteAllText(path, "{not json");
        Assert.Contains("JSON inválido", Assert.Throws<MachineProfileException>(() => MachineProfile.Load(sandbox.SchedulerDirectory)).Message);
        File.WriteAllText(path, """{"schema": "clipforge.machine-profile", "version": 1, "cpuSlots": 99}""");
        Assert.Contains("cpuSlots", Assert.Throws<MachineProfileException>(() => MachineProfile.Load(sandbox.SchedulerDirectory, 12)).Message);
        File.WriteAllBytes(path, [0xEF, 0xBB, 0xBF, .. System.Text.Encoding.UTF8.GetBytes("""{"schema": "clipforge.machine-profile", "version": 1, "cpuSlots": 2}""")]);
        var profile = MachineProfile.Load(sandbox.SchedulerDirectory, 12);
        Assert.Equal(2, profile.CpuSlots);
        Assert.Equal(path, profile.Source);
    }

    [Fact]
    public void The_versioned_table_is_valid_and_only_the_listed_rows_are_unmeasured()
    {
        var table = SchedulerSandbox.RealTable();
        var two = MachineProfile.SafeDefault with { CpuSlots = 2 };
        // Without its RAM or VRAM peak a row is the whole machine (rule 6): every row is measured.
        using (var versioned = System.Text.Json.JsonDocument.Parse(File.ReadAllText(table.Source!)))
        {
            foreach (var row in versioned.RootElement.GetProperty("jobs").EnumerateObject())
            {
                Assert.False(row.Value.TryGetProperty("todo", out _), row.Name);
                Assert.NotEqual(System.Text.Json.JsonValueKind.Null, row.Value.GetProperty("ramMiB").ValueKind);
                Assert.NotEqual(System.Text.Json.JsonValueKind.Null, row.Value.GetProperty("vramMiB").ValueKind);
            }
        }
        // A test run takes one CPU slot and declares its suite's peaks (the first word of the stage).
        Assert.True(table.ResolveNeed("test-suite", two, "core focada") is { CpuSlots: 1, Gpu: false, RamMiB: 510, WholeMachine: false });
        Assert.True(table.ResolveNeed("test-suite", two, "--full") is { CpuSlots: 1, RamMiB: 3700, VramMiB: 418 });
        // Measured with scheduler.py --measure on the desktop, quiet machine, measurement lock held (18/12/2026): one
        // CPU slot each and no GPU slot (the build encodes with libx264; its Chrome's VRAM is declared instead).
        // whisper-script: faster-whisper medium int8 on the CPU (revision 08e178d4 of Systran/faster-whisper-medium).
        Assert.True(table.ResolveNeed("vertical-ad-render", two) is
            { CpuSlots: 1, Gpu: false, RamMiB: 1643, VramMiB: 614, CpuPercent: 86, WholeMachine: false, Render: true });
        // Each turn of the build declares its stage (v2 `stages`, measured 18 and 19/12/2026): frames does not fill the CPU.
        Assert.True(table.ResolveNeed("vertical-ad-render", two, "frames") is { CpuPercent: 15, RamMiB: 1643, VramMiB: 614 });
        Assert.True(table.ResolveNeed("vertical-ad-render", two, "base") is { CpuPercent: 86, RamMiB: 1439, VramMiB: 85 });
        Assert.True(table.ResolveNeed("vertical-ad-render", two, "compose") is { CpuPercent: 85, RamMiB: 1254, VramMiB: 78 });
        Assert.True(table.ResolveNeed("whisper-api", two) is
            { CpuSlots: 1, Gpu: false, RamMiB: 1050, VramMiB: 0, CpuPercent: 84, WholeMachine: false, Render: false });
        Assert.True(table.ResolveNeed("whisper-script", two) is
            { CpuSlots: 1, Gpu: false, RamMiB: 1586, VramMiB: 0, CpuPercent: 44, WholeMachine: false, Render: false });
        Assert.True(table.ResolveNeed("api-ffmpeg-render", two) is
            { CpuSlots: 1, Gpu: false, RamMiB: 1830, VramMiB: 200, CpuPercent: 32, WholeMachine: false, Render: true });
        // The Blender rows carry the F0 numbers (benchmarks.md) at the approved per-room budget.
        Assert.True(table.ResolveNeed("blender-preview", two) is { CpuSlots: 1, Gpu: true, VramMiB: 4915, WholeMachine: false, Render: true });
        Assert.True(table.ResolveNeed("blender-cycles", two) is { CpuSlots: 1, Gpu: true, VramMiB: 4400, WholeMachine: false, Render: true });
        var animation = table.ResolveNeed("animation-render", two);
        Assert.True(animation is { CpuSlots: 2, Gpu: true, VramMiB: 3482, WholeMachine: true, Render: true });
        var voice = table.ResolveNeed("narration-gpu", two);
        Assert.True(voice is { CpuSlots: 1, Gpu: true, VramMiB: 9452, WholeMachine: false, Render: false });
        Assert.Equal(5, table.JobThreads("animation-render", two, 12));
        Assert.Equal(6, table.JobThreads("narration-kokoro", two, 12));
        // The RVM cut on the CPU (18/12/2026).
        Assert.True(table.ResolveNeed("matte", two) is
            { CpuSlots: 1, Gpu: false, RamMiB: 2714, VramMiB: 151, CpuPercent: 89, WholeMachine: false, Render: true });
        // The copy published next to the API is the versioned file (csproj Content link).
        var published = JobResourceTable.DefaultPath();
        Assert.Equal(Path.Combine(AppContext.BaseDirectory, "scheduling", "job-resources.json"), published);
        Assert.Equal(File.ReadAllText(SchedulerSandbox.RealTable().Source!), File.ReadAllText(published));
    }

    [Theory]
    [InlineData("""{"cpuSlots": 0, "gpu": false, "ramMiB": 1, "vramMiB": 0}""")]
    [InlineData("""{"cpuSlots": 1.0, "gpu": false, "ramMiB": 1, "vramMiB": 0}""")]
    [InlineData("""{"cpuSlots": 1, "gpu": "no", "ramMiB": 1, "vramMiB": 0}""")]
    [InlineData("""{"cpuSlots": 1, "gpu": false, "ramMiB": -1, "vramMiB": 0}""")]
    [InlineData("""{"cpuSlots": 1, "gpu": false, "ramMiB": 1, "vramMiB": 0, "extra": 1}""")]
    [InlineData("""{"cpuSlots": 1, "gpu": false, "ramMiB": 1, "vramMiB": 0, "estimate": {"minutes": 2}}""")]
    public void Table_rows_are_validated(string row)
    {
        Assert.Throws<JobResourceTableException>(() =>
            SchedulerSandbox.ParseTable($$$"""{"schema": "clipforge.job-resources", "version": 1, "jobs": {"x": {{{row}}}}}"""));
    }

    [Theory]
    [InlineData("""{}""")]
    [InlineData("""[]""")]
    [InlineData("""{"Frames": {"cpuPercent": 5}}""")]
    [InlineData("""{"frames": {}}""")]
    [InlineData("""{"frames": {"source": "só texto"}}""")]
    [InlineData("""{"frames": {"cpuPercent": 101}}""")]
    [InlineData("""{"frames": {"ramMiB": -1}}""")]
    [InlineData("""{"frames": {"vramMiB": null}}""")]
    [InlineData("""{"frames": {"cpuPercent": 5, "gpu": true}}""")]
    [InlineData("""{"frames": {"cpuPercent": 5, "source": 3}}""")]
    [InlineData("""{"frames": 5}""")]
    public void Stage_entries_are_validated(string stages)
    {
        Assert.Throws<JobResourceTableException>(() => SchedulerSandbox.ParseTable(
            """{"schema": "clipforge.job-resources", "version": 2, "jobs": {"x": {"cpuSlots": 1, "gpu": false, "ramMiB": 1, "vramMiB": 0, "stages": """
            + stages + "}}}"));
    }

    [Fact]
    public void A_v1_table_is_still_read_and_refuses_stages()
    {
        const string row = """{"cpuSlots": 1, "gpu": false, "ramMiB": 1, "vramMiB": 0, "stages": {"frames": {"cpuPercent": 5}}}""";
        static string Table(string version) =>
            """{"schema": "clipforge.job-resources", "version": """ + version + """, "jobs": {"x": """ + row + "}}";
        var error = Assert.Throws<JobResourceTableException>(() => SchedulerSandbox.ParseTable(Table("1")));
        Assert.Contains("stages", error.Message);
        Assert.NotNull(SchedulerSandbox.ParseTable(Table("2")).Row("x"));
        foreach (var version in new[] { "3", "0", "true", "\"2\"" })
            Assert.Throws<JobResourceTableException>(() => SchedulerSandbox.ParseTable(Table(version)));
    }

    [Fact]
    public void A_ticket_without_a_readable_sidecar_counts_as_a_waiting_whole_machine_job()
    {
        var job = new MachineJob(TicketQueue.Parse($"{1:D20}-1-long-{1:D20}-0.ticket"), null);
        var profile = MachineProfile.SafeDefault with { CpuSlots = 3 };
        Assert.Equal(MachineJob.Waiting, job.State);
        Assert.Null(job.EstimateS);
        Assert.True(job.Need(profile) is { WholeMachine: true, CpuSlots: 3, Gpu: true });
    }

    [Fact]
    public void Legacy_and_unknown_ticket_names_are_long_with_seniority_at_most_the_enqueue_time()
    {
        var legacy = TicketQueue.Parse("00000000000000000042-77.ticket");
        Assert.True(legacy is { Legacy: true, Priority: "long", EnqueuedNs: 42, SeniorityNs: 42, Pid: "77" });
        var future = TicketQueue.Parse("00000000000000000010-1-short-00000000000000000099-0.ticket");
        Assert.True(future is { Legacy: false, Priority: "short", SeniorityNs: 10 });
        var unknown = TicketQueue.Parse("00000000000000000005-x.ticket");
        Assert.True(unknown is { Legacy: true, Pid: "?", SeniorityNs: 5 });
    }

    [Fact]
    public void Usage_injection_reads_a_file_or_nothing()
    {
        using var sandbox = new SchedulerSandbox();
        var path = Path.Combine(sandbox.Root, "usage.json");
        File.WriteAllText(path, """{"cpuPercent": 12, "ramUsedMiB": 100, "ramTotalMiB": 1000, "gpuName": "RX"}""");
        var usage = MachineUsageReaders.FromEnvironment(MachineProfile.SafeDefault, "file:" + path).Read();
        Assert.Equal(new Usage(12, 100, 1000, null, null, "RX"), usage);
        Assert.Equal(Usage.None, MachineUsageReaders.FromEnvironment(MachineProfile.SafeDefault, "off").Read());
        Assert.Equal(Usage.None, MachineUsageReaders.FromEnvironment(MachineProfile.SafeDefault, "file:" + path + ".missing").Read());
    }

    [Fact]
    public void Cpu_busy_and_the_adapter_choice_follow_machine_usage()
    {
        Assert.Equal(75.0, WindowsUsageReader.CpuBusy((100, 1000, 500), (150, 1100, 600))!.Value, 6);   // (200 - 50) / 200
        Assert.Null(WindowsUsageReader.CpuBusy((0, 0, 0), (0, 0, 0)));
        var rx = new DxgiAdapter("AMD Radeon RX 9060 XT", 0x1002, 8048, 0, 0xC20B1F, 0);
        var igpu = new DxgiAdapter("AMD Radeon(TM) Graphics", 0x1002, 486, 0, 0xB7B2F4, 0);
        var soft = new DxgiAdapter("Microsoft Basic Render Driver", 0x1414, 0, 0, 0x16B52, 2);
        Assert.Same(rx, DxgiAdapter.Pick([igpu, rx, soft], null));
        Assert.Same(igpu, DxgiAdapter.Pick([igpu, rx, soft], "radeon(tm)"));
        Assert.Null(DxgiAdapter.Pick([soft], null));
        Assert.Equal("luid_0x00000000_0x00c20b1f", rx.LuidToken);
    }

    [Fact]
    public void The_environment_of_the_tests_never_points_at_the_real_scheduler()
    {
        var options = MachineSchedulerOptions.FromEnvironment();
        Assert.StartsWith(SchedulerTestEnvironment.Root, options.SchedulerDirectory, StringComparison.OrdinalIgnoreCase);
        Assert.StartsWith(SchedulerTestEnvironment.Root, options.RenderLockDirectory, StringComparison.OrdinalIgnoreCase);
        Assert.StartsWith(SchedulerTestEnvironment.Root, options.MeasureLockPath, StringComparison.OrdinalIgnoreCase);
        Assert.False(File.Exists(options.MeasureLockPath));
    }
}
