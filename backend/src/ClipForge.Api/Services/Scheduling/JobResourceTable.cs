using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

namespace ClipForge.Api.Services.Scheduling;

public sealed class JobResourceTableException(string message, Exception? inner = null) : Exception(message, inner);

/// <summary>
/// What a job declares, resolved against the machine profile (<c>scheduler.Need</c>). Serialized into the ticket
/// sidecar with the field names the Python scripts read.
/// </summary>
public sealed record MachineNeed(
    [property: JsonPropertyName("cpuSlots")] int CpuSlots,
    [property: JsonPropertyName("gpu")] bool Gpu,
    [property: JsonPropertyName("ramMiB")] double RamMiB,
    [property: JsonPropertyName("vramMiB")] double VramMiB,
    [property: JsonPropertyName("cpuPercent")] double CpuPercent,
    [property: JsonPropertyName("wholeMachine")] bool WholeMachine = false,
    [property: JsonPropertyName("render")] bool Render = false)
{
    /// <summary>Every CPU slot plus the GPU (rule 6): what a job without a measured peak takes.</summary>
    public static MachineNeed WholeMachineOf(MachineProfile profile, bool render = false) =>
        new(profile.CpuSlots, true, 0, 0, 100, true, render);

    /// <summary>A sidecar's need; anything unreadable counts as the whole machine (the safe reading, as
    /// <c>Need.from_json</c>).</summary>
    public static MachineNeed FromJson(JsonElement? data, MachineProfile profile)
    {
        try
        {
            if (data is not { ValueKind: JsonValueKind.Object } element) return WholeMachineOf(profile);
            var members = SchedulerFormat.Members(element);
            return new MachineNeed(
                (int)members["cpuSlots"].GetDouble(), members["gpu"].GetBoolean(), members["ramMiB"].GetDouble(),
                members["vramMiB"].GetDouble(), members["cpuPercent"].GetDouble(),
                members.TryGetValue("wholeMachine", out var whole) && whole.ValueKind == JsonValueKind.True,
                members.TryGetValue("render", out var render) && render.ValueKind == JsonValueKind.True);
        }
        catch (Exception error) when (error is KeyNotFoundException or InvalidOperationException or FormatException or OverflowException)
        {
            return WholeMachineOf(profile);
        }
    }
}

/// <summary>One row of the table (validated).</summary>
public sealed record JobResourceRow(
    string Kind,
    bool AllCpuSlots,
    int CpuSlots,
    bool Gpu,
    double? RamMiB,
    double? VramMiB,
    double? CpuPercent,
    int? Threads,
    bool Render);

/// <summary>
/// The declarations of every job kind, contract <c>clipforge.job-resources</c> v1
/// (<c>skills/clipforge-vertical-ad/scripts/job-resources.json</c>, versioned in Git and copied next to the API as
/// <c>scheduling/job-resources.json</c>). Mirrors <c>scheduler.parse_table</c> and <c>resolve_need</c>.
/// </summary>
public sealed partial class JobResourceTable
{
    public const string Schema = "clipforge.job-resources";
    public const int Version = 1;
    private static readonly HashSet<string> RowKeys =
        ["description", "cpuSlots", "gpu", "ramMiB", "vramMiB", "cpuPercent", "threads", "render", "estimate", "source", "todo"];
    private static readonly HashSet<string> EstimateKeys = ["seconds", "secondsPerFrame", "secondsPerMediaSecond"];

    private readonly Dictionary<string, JobResourceRow> _rows;

    private JobResourceTable(Dictionary<string, JobResourceRow> rows, string? source)
    {
        _rows = rows;
        Source = source;
    }

    public string? Source { get; }

    public IReadOnlyCollection<string> Kinds => _rows.Keys;

    public JobResourceRow? Row(string kind) => _rows.GetValueOrDefault(kind);

    [GeneratedRegex(@"^[a-z0-9][a-z0-9-]*\z", RegexOptions.CultureInvariant)]
    private static partial Regex KindPattern();

    public static JobResourceTable Parse(JsonElement data, string? source = null)
    {
        if (data.ValueKind != JsonValueKind.Object)
            throw new JobResourceTableException($"tabela de recursos: esperado {Schema} v{Version}");
        var members = SchedulerFormat.Members(data);
        if (!members.TryGetValue("schema", out var schema) || schema.ValueKind != JsonValueKind.String || schema.GetString() != Schema
            || !members.TryGetValue("version", out var version) || version.ValueKind != JsonValueKind.Number
            || !version.TryGetDouble(out var number) || number != Version)
            throw new JobResourceTableException($"tabela de recursos: esperado {Schema} v{Version}");
        if (!members.TryGetValue("jobs", out var jobs) || jobs.ValueKind != JsonValueKind.Object || !jobs.EnumerateObject().Any())
            throw new JobResourceTableException("tabela de recursos: jobs deve ser um objeto não vazio");

        var rows = new Dictionary<string, JobResourceRow>(StringComparer.Ordinal);
        foreach (var (kind, row) in SchedulerFormat.Members(jobs))
        {
            var where = $"tabela de recursos: {kind}";
            if (!KindPattern().IsMatch(kind) || row.ValueKind != JsonValueKind.Object)
                throw new JobResourceTableException($"{where}: nome ou linha inválida");
            var fields = SchedulerFormat.Members(row);
            var unknown = fields.Keys.Where(key => !RowKeys.Contains(key)).OrderBy(key => key, StringComparer.Ordinal).FirstOrDefault();
            if (unknown is not null) throw new JobResourceTableException($"{where}: campo desconhecido '{unknown}'");

            fields.TryGetValue("cpuSlots", out var slotsElement);
            var all = slotsElement.ValueKind == JsonValueKind.String && slotsElement.GetString() == "all";
            long slots = 0;
            if (!all && (!SchedulerFormat.IsInteger(slotsElement, out slots) || slots < 1))
                throw new JobResourceTableException($"{where}: cpuSlots deve ser um inteiro >= 1 ou \"all\"");

            fields.TryGetValue("gpu", out var gpu);
            var renderPresent = fields.TryGetValue("render", out var renderElement);
            if (gpu.ValueKind is not (JsonValueKind.True or JsonValueKind.False)
                || (renderPresent && renderElement.ValueKind is not (JsonValueKind.True or JsonValueKind.False)))
                throw new JobResourceTableException($"{where}: gpu e render devem ser booleanos");

            double? ram = null, vram = null;
            foreach (var key in new[] { "ramMiB", "vramMiB" })
            {
                if (!fields.TryGetValue(key, out var element) || SchedulerFormat.IsNull(element)) continue;
                if (!SchedulerFormat.IsNumber(element, out var value) || value < 0)
                    throw new JobResourceTableException($"{where}: {key} deve ser um número >= 0 ou null");
                if (key == "ramMiB") ram = value;
                else vram = value;
            }

            double? cpu = null;
            if (fields.TryGetValue("cpuPercent", out var cpuElement) && !SchedulerFormat.IsNull(cpuElement))
            {
                if (!SchedulerFormat.IsNumber(cpuElement, out var value) || value < 0 || value > 100)
                    throw new JobResourceTableException($"{where}: cpuPercent deve ser de 0 a 100 ou null");
                cpu = value;
            }

            int? threads = null;
            if (fields.TryGetValue("threads", out var threadsElement) && !SchedulerFormat.IsNull(threadsElement))
            {
                if (!SchedulerFormat.IsInteger(threadsElement, out var value) || value < 1 || value > int.MaxValue)
                    throw new JobResourceTableException($"{where}: threads deve ser um inteiro >= 1 ou null");
                threads = (int)value;
            }

            if (fields.TryGetValue("estimate", out var estimate) && !SchedulerFormat.IsNull(estimate))
            {
                var valid = estimate.ValueKind == JsonValueKind.Object && estimate.EnumerateObject().Any()
                    && SchedulerFormat.Members(estimate).All(pair =>
                        EstimateKeys.Contains(pair.Key) && SchedulerFormat.IsNumber(pair.Value, out var seconds) && seconds >= 0);
                if (!valid) throw new JobResourceTableException($"{where}: estimate inválido");
            }

            rows[kind] = new JobResourceRow(kind, all, all ? 0 : (int)Math.Min(slots, int.MaxValue), gpu.ValueKind == JsonValueKind.True,
                ram, vram, cpu, threads, renderPresent && renderElement.ValueKind == JsonValueKind.True);
        }
        return new JobResourceTable(rows, source);
    }

    public static JobResourceTable Load(string path)
    {
        try
        {
            using var document = JsonDocument.Parse(File.ReadAllText(path, SchedulerFormat.Utf8));
            return Parse(document.RootElement, path);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException)
        {
            throw new JobResourceTableException($"tabela de recursos ilegível ({path}): {error.Message}", error);
        }
    }

    /// <summary>The copy published next to the API (<c>scheduling/job-resources.json</c>, see the csproj), else the
    /// versioned file of the repository (a run from a build folder that did not copy it).</summary>
    public static string DefaultPath()
    {
        var published = Path.Combine(AppContext.BaseDirectory, "scheduling", "job-resources.json");
        if (File.Exists(published)) return published;
        for (var directory = new DirectoryInfo(AppContext.BaseDirectory); directory is not null; directory = directory.Parent)
        {
            if (!File.Exists(Path.Combine(directory.FullName, "ClipForge.slnx"))) continue;
            var versioned = Path.Combine(directory.FullName, "skills", "clipforge-vertical-ad", "scripts", "job-resources.json");
            if (File.Exists(versioned)) return versioned;
        }
        return published;               // Load reports it as missing
    }

    /// <summary>
    /// <c>scheduler.resolve_need</c>, literally: a kind not in the table, or a row without its RAM or VRAM peak, takes
    /// the whole machine (every CPU slot plus the GPU, rule 6); <c>"all"</c> takes every CPU slot and is whole-machine
    /// only through that literal rule; the CPU percent defaults to the share of the slots.
    /// </summary>
    public MachineNeed ResolveNeed(string kind, MachineProfile profile)
    {
        var row = Row(kind);
        if (row is null) return MachineNeed.WholeMachineOf(profile);
        if (row.RamMiB is null || row.VramMiB is null) return MachineNeed.WholeMachineOf(profile, row.Render);
        var slots = row.AllCpuSlots ? profile.CpuSlots : Math.Min(row.CpuSlots, profile.CpuSlots);
        var cpu = row.CpuPercent ?? 100.0 * slots / profile.CpuSlots;
        return new MachineNeed(slots, row.Gpu, row.RamMiB.Value, row.VramMiB.Value, cpu,
            slots == profile.CpuSlots && row.AllCpuSlots, row.Render);
    }

    /// <summary>Fixed thread count of a kind (rule 7, <c>scheduler.job_threads</c>): the row's threads, else logical
    /// threads / cpuSlots. Depends only on the table and the profile, never on the load of the moment.</summary>
    public int JobThreads(string kind, MachineProfile profile, int? logical = null) =>
        Row(kind)?.Threads is { } threads ? threads : Math.Max(1, (logical ?? Environment.ProcessorCount) / profile.CpuSlots);
}
