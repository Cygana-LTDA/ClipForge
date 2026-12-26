using System.Runtime.CompilerServices;
using System.Text.Json;
using ClipForge.Api.Services.Scheduling;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

/// <summary>
/// Points every machine-scheduler path of this test process at a fresh temp folder before any test runs, so no test
/// (a scheduler built from the environment included) touches the user's real %LOCALAPPDATA%\ClipForge\scheduler or
/// waits for a real heavy-measure.lock of a GPU measurement in progress. The heavy-measure path never exists.
/// </summary>
internal static class SchedulerTestEnvironment
{
    public static string Root { get; private set; } = "";

#pragma warning disable CA2255 // a module initializer is the only hook that runs before every test class of the assembly
    [ModuleInitializer]
#pragma warning restore CA2255
    internal static void Isolate()
    {
        Root = Path.Combine(Path.GetTempPath(), "clipforge-scheduler-tests-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(Root);
        Environment.SetEnvironmentVariable(MachineSchedulerOptions.SchedulerDirectoryEnvironment, Path.Combine(Root, "scheduler"));
        Environment.SetEnvironmentVariable(MachineSchedulerOptions.RenderLockDirectoryEnvironment, Path.Combine(Root, "render-lock"));
        Environment.SetEnvironmentVariable(MachineSchedulerOptions.MeasureLockEnvironment, Path.Combine(Root, "no-measure", "heavy-measure.lock"));
        Environment.SetEnvironmentVariable(MachineUsageReaders.Environment, "off");
        AppDomain.CurrentDomain.ProcessExit += (_, _) =>
        {
            try { Directory.Delete(Root, true); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        };
    }
}

/// <summary>A scheduler folder, a render-lock folder and a measure-lock path of its own, set explicitly (never from the
/// environment), with a short poll.</summary>
internal sealed class SchedulerSandbox : IDisposable
{
    public const string TestTable = """
        {"schema": "clipforge.job-resources", "version": 1, "jobs": {
          "one": {"cpuSlots": 1, "gpu": false, "ramMiB": 100, "vramMiB": 0},
          "all": {"cpuSlots": "all", "gpu": true, "ramMiB": 100, "vramMiB": 100, "render": true},
          "big-ram": {"cpuSlots": 1, "gpu": false, "ramMiB": 8000, "vramMiB": 0, "cpuPercent": 30},
          "unmeasured": {"cpuSlots": 1, "gpu": false, "ramMiB": null, "vramMiB": 0, "render": true}
        }}
        """;

    private readonly List<MachineScheduler> _created = [];

    public SchedulerSandbox()
    {
        Root = Directory.CreateTempSubdirectory("clipforge-scheduler-").FullName;
        SchedulerDirectory = Path.Combine(Root, "scheduler");
        RenderLockDirectory = Path.Combine(Root, "render-lock");
        MeasureLockPath = Path.Combine(Root, "measure", "heavy-measure.lock");
    }

    public string Root { get; }
    public string SchedulerDirectory { get; }
    public string RenderLockDirectory { get; }
    public string MeasureLockPath { get; }
    public string Queue => Path.Combine(SchedulerDirectory, "queue");
    public string RenderQueue => Path.Combine(RenderLockDirectory, "queue");

    public static JobResourceTable ParseTable(string json)
    {
        using var document = JsonDocument.Parse(json);
        return JobResourceTable.Parse(document.RootElement);
    }

    public static JobResourceTable RealTable() =>
        JobResourceTable.Load(Path.Combine(SchedulerRepository.Root(), "scheduler", "job-resources.json"));

    public MachineScheduler Create(MachineProfile? profile = null, JobResourceTable? table = null, IMachineUsageReader? usage = null,
        Func<IReadOnlyDictionary<int, ProcessMemory>>? processes = null, ILogger<MachineScheduler>? logger = null)
    {
        var scheduler = new MachineScheduler(new MachineSchedulerOptions
        {
            SchedulerDirectory = SchedulerDirectory,
            RenderLockDirectory = RenderLockDirectory,
            MeasureLockPath = MeasureLockPath,
            PollInterval = TimeSpan.FromMilliseconds(50),
            Profile = profile ?? MachineProfile.SafeDefault,
            Table = table ?? ParseTable(TestTable),
            Usage = usage ?? new FixedUsageReader(Usage.None),
            Processes = processes,
            MinMeasuredSeconds = 0,
        }, logger);
        _created.Add(scheduler);
        return scheduler;
    }

    public string[] Tickets() => Files(Queue, "*.ticket");
    public string[] Sidecars() => Files(Queue, "*.job.json");
    public string[] BridgeTickets() => Files(RenderQueue, "*.ticket");
    public string[] Markers() => Files(RenderQueue, "*.machine");

    private static string[] Files(string folder, string pattern) =>
        Directory.Exists(folder) ? Directory.GetFiles(folder, pattern).Select(path => Path.GetFileName(path)).Order(StringComparer.Ordinal).ToArray() : [];

    /// <summary>The lines of the history with this event, oldest first.</summary>
    public List<JsonElement> History(string named) => File.ReadAllLines(Path.Combine(SchedulerDirectory, "history.jsonl"))
        .Select(line => JsonDocument.Parse(line).RootElement).Where(line => line.GetProperty("event").GetString() == named).ToList();

    /// <summary>What <c>job-memory.json</c> keeps: the peaks of each key, or its factors when it has no peak.</summary>
    public Dictionary<string, double[]> Learnt()
    {
        var path = Path.Combine(SchedulerDirectory, JobMemory.FileName);
        if (!File.Exists(path)) return [];
        using var document = JsonDocument.Parse(File.ReadAllText(path));
        return document.RootElement.GetProperty("jobs").EnumerateObject().ToDictionary(job => job.Name, job =>
            (job.Value.TryGetProperty("peaks", out var peaks) ? peaks : job.Value.GetProperty("factors")).EnumerateArray().Select(value => value.GetDouble()).ToArray());
    }

    /// <summary>The sidecars of the queue, parsed.</summary>
    public List<JsonElement> ReadSidecars()
    {
        var list = new List<JsonElement>();
        foreach (var name in Sidecars())
        {
            try
            {
                using var document = JsonDocument.Parse(File.ReadAllText(Path.Combine(Queue, name)));
                list.Add(document.RootElement.Clone());
            }
            catch (Exception error) when (error is IOException or JsonException) { }
        }
        return list;
    }

    /// <summary>The waiting reason a sidecar of <paramref name="kind"/> published, or null.</summary>
    public string? WaitReason(string kind, string? descriptionContains = null) => ReadSidecars()
        .Where(side => side.GetProperty("kind").GetString() == kind && side.GetProperty("state").GetString() == "waiting"
            && (descriptionContains is null || side.GetProperty("description").GetString()!.Contains(descriptionContains)))
        .Select(side => side.GetProperty("waitReason").ValueKind == JsonValueKind.String ? side.GetProperty("waitReason").GetString() : null)
        .FirstOrDefault(reason => reason is not null);

    public static async Task<T> WaitForAsync<T>(Func<T?> probe, string what, double seconds = 20) where T : class
    {
        var deadline = DateTime.UtcNow.AddSeconds(seconds);
        while (true)
        {
            if (probe() is { } value) return value;
            if (DateTime.UtcNow > deadline) throw new TimeoutException($"esperando {what}");
            await Task.Delay(25);
        }
    }

    public static async Task WaitUntilAsync(Func<bool> condition, string what, double seconds = 20)
    {
        await WaitForAsync(() => condition() ? "ok" : null, what, seconds);
    }

    public void Dispose()
    {
        try { Directory.Delete(Root, true); }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
    }
}

internal static class SchedulerRepository
{
    public static string Root() => RepositoryRoot.Require();

    public static string Fixtures => Path.Combine(Root(), "scheduler", "tests", "fixtures", "scheduler");

    public static string Scripts => Path.Combine(Root(), "scheduler");

    /// <summary>The Python of the real scripts: $CLIPFORGE_TEST_PYTHON, else the checkout's .venv, else (a git
    /// worktree has none) the main checkout's, the same order as scripts/run_tests.py.</summary>
    public static string Python
    {
        get
        {
            var configured = Environment.GetEnvironmentVariable("CLIPFORGE_TEST_PYTHON");
            if (!string.IsNullOrWhiteSpace(configured)) return configured;
            var own = VenvPython(Root());
            if (File.Exists(own) || MainCheckout(Root()) is not { } main) return own;
            return VenvPython(main);
        }
    }

    private static string VenvPython(string checkout) => Path.Combine(checkout, ".venv", "Scripts", "python.exe");

    /// <summary>The main checkout of a git worktree, read from its <c>.git</c> file and the <c>commondir</c> it
    /// points to (no git process); null in a main checkout, whose <c>.git</c> is a folder.</summary>
    public static string? MainCheckout(string root)
    {
        const string prefix = "gitdir:";
        var pointer = Path.Combine(root, ".git");
        if (!File.Exists(pointer)) return null;
        var line = File.ReadAllText(pointer).Trim();
        if (!line.StartsWith(prefix, StringComparison.Ordinal)) return null;
        var gitDirectory = Path.GetFullPath(line[prefix.Length..].Trim(), root);
        var commonPointer = Path.Combine(gitDirectory, "commondir");
        if (!File.Exists(commonPointer)) return null;
        var common = Path.GetFullPath(File.ReadAllText(commonPointer).Trim(), gitDirectory);
        return Path.GetDirectoryName(Path.TrimEndingDirectorySeparator(common));
    }
}
