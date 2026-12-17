using System.Text.Json;

namespace ClipForge.Api.Services.Scheduling;

/// <summary><c>machine.json</c> exists but breaks the contract: the scheduler refuses to guess.</summary>
public sealed class MachineProfileException(string message, Exception? inner = null) : Exception(message, inner);

/// <summary>
/// The machine profile, contract <c>clipforge.machine-profile</c> v1 (<c>machine.json</c> in the scheduler folder).
/// Mirrors <c>scheduler.parse_profile</c> / <c>load_profile</c> of the Python scripts: same validation, same field
/// names in the messages (the shared fixture <c>profiles.json</c> checks them).
/// </summary>
/// <remarks>
/// A missing file is the safe default of rule 1 (one CPU slot, one GPU slot, limits of 85 %), decided by the user on
/// 16/12/2026: without a profile the machine runs one heavy job at a time. An unreadable or invalid file is an error,
/// never a silent default, because a typo would otherwise run jobs the user did not allow side by side.
/// </remarks>
public sealed record MachineProfile
{
    public const string Schema = "clipforge.machine-profile";
    public const int Version = 1;
    public const double DefaultLimit = 85;
    public const string BelowNormal = "belowNormal";
    public const string Normal = "normal";
    private static readonly string[] PriorityClasses = [BelowNormal, Normal];
    private static readonly HashSet<string> Fields = ["schema", "version", "cpuSlots", "limits", "gpuNameHint", "longJobPriority"];
    private static readonly string[] LimitFields = ["cpuPercent", "ramPercent", "vramPercent"];

    public int CpuSlots { get; init; } = 1;
    public double CpuLimit { get; init; } = DefaultLimit;
    public double RamLimit { get; init; } = DefaultLimit;
    public double VramLimit { get; init; } = DefaultLimit;
    public string? GpuNameHint { get; init; }
    public string LongJobPriority { get; init; } = BelowNormal;
    /// <summary>The machine.json read, or null for the safe default.</summary>
    public string? Source { get; init; }

    public static MachineProfile SafeDefault { get; } = new();

    public bool LowersLongJobs => LongJobPriority == BelowNormal;

    /// <summary>Highest cpuSlots accepted: half of the logical threads (6 on the Ryzen 5 7600X), at least 1.</summary>
    public static int CpuSlotCeiling(int? logical = null) => Math.Max(1, (logical ?? Environment.ProcessorCount) / 2);

    public string Describe()
    {
        var origin = Source is not null ? $"machine.json ({Source})" : "padrão seguro (sem machine.json)";
        var gpu = GpuNameHint is not null ? $", GPU \"{GpuNameHint}\"" : "";
        return $"{origin}: {CpuSlots} vaga(s) de CPU, 1 de GPU; limites CPU {SchedulerFormat.General(CpuLimit)}%, " +
            $"RAM {SchedulerFormat.General(RamLimit)}%, VRAM {SchedulerFormat.General(VramLimit)}%{gpu}; renders longos " +
            (LowersLongJobs ? "abaixo do normal" : "na prioridade normal");
    }

    /// <summary>Validates a <c>clipforge.machine-profile</c> v1 document. Unknown fields are errors.</summary>
    public static MachineProfile Parse(JsonElement data, int? logical = null, string? source = null)
    {
        if (data.ValueKind != JsonValueKind.Object)
            throw new MachineProfileException("machine.json: o documento deve ser um objeto JSON");
        var members = SchedulerFormat.Members(data);
        if (!members.TryGetValue("schema", out var schema) || schema.ValueKind != JsonValueKind.String || schema.GetString() != Schema)
            throw new MachineProfileException($"machine.json: schema deve ser '{Schema}'");
        members.TryGetValue("version", out var version);
        if (version.ValueKind != JsonValueKind.Number || !version.TryGetDouble(out var number) || number != Version)
            throw new MachineProfileException(
                $"machine.json: versão {SchedulerFormat.Repr(members.ContainsKey("version") ? version : null)} não suportada (esperado {Version})");
        var unknown = members.Keys.Where(key => !Fields.Contains(key)).OrderBy(key => key, StringComparer.Ordinal).FirstOrDefault();
        if (unknown is not null) throw new MachineProfileException($"machine.json: campo desconhecido '{unknown}'");

        var ceiling = CpuSlotCeiling(logical);
        if (!members.TryGetValue("cpuSlots", out var slotsElement) || !SchedulerFormat.IsInteger(slotsElement, out var slots)
            || slots < 1 || slots > ceiling)
            throw new MachineProfileException($"machine.json: cpuSlots deve ser um inteiro de 1 a {ceiling} (metade das threads lógicas)");

        var limits = new Dictionary<string, double>();
        Dictionary<string, JsonElement> limitMembers = [];
        if (members.TryGetValue("limits", out var limitsElement))
        {
            if (limitsElement.ValueKind != JsonValueKind.Object)
                throw new MachineProfileException("machine.json: limits deve ser um objeto");
            limitMembers = SchedulerFormat.Members(limitsElement);
        }
        var badLimit = limitMembers.Keys.Where(key => !LimitFields.Contains(key)).OrderBy(key => key, StringComparer.Ordinal).FirstOrDefault();
        if (badLimit is not null) throw new MachineProfileException($"machine.json: limite desconhecido '{badLimit}'");
        foreach (var key in LimitFields)
        {
            var value = DefaultLimit;
            if (limitMembers.TryGetValue(key, out var element) && (!SchedulerFormat.IsNumber(element, out value) || value < 10 || value > 100))
                throw new MachineProfileException($"machine.json: limits.{key} deve ser um número de 10 a 100");
            limits[key] = value;
        }

        string? hint = null;
        if (members.TryGetValue("gpuNameHint", out var hintElement) && !SchedulerFormat.IsNull(hintElement))
        {
            hint = hintElement.ValueKind == JsonValueKind.String ? hintElement.GetString() : null;
            if (hint is null || string.IsNullOrWhiteSpace(hint) || SchedulerFormat.CodePoints(hint) > 128)
                throw new MachineProfileException("machine.json: gpuNameHint deve ser um texto de 1 a 128 caracteres");
            hint = hint.Trim();
        }

        var priority = BelowNormal;
        if (members.TryGetValue("longJobPriority", out var priorityElement))
        {
            priority = priorityElement.ValueKind == JsonValueKind.String ? priorityElement.GetString()! : "";
            if (!PriorityClasses.Contains(priority))
                throw new MachineProfileException("machine.json: longJobPriority deve ser um de ['belowNormal', 'normal']");
        }

        return new MachineProfile
        {
            CpuSlots = (int)slots,
            CpuLimit = limits["cpuPercent"],
            RamLimit = limits["ramPercent"],
            VramLimit = limits["vramPercent"],
            GpuNameHint = hint,
            LongJobPriority = priority,
            Source = source,
        };
    }

    /// <summary>Reads <c>machine.json</c> of <paramref name="directory"/>: missing = <see cref="SafeDefault"/>;
    /// unreadable or invalid = <see cref="MachineProfileException"/>. A UTF-8 BOM (PowerShell's Set-Content) is accepted.</summary>
    public static MachineProfile Load(string directory, int? logical = null)
    {
        var path = Path.Combine(directory, "machine.json");
        string text;
        try
        {
            text = File.ReadAllText(path, SchedulerFormat.Utf8);   // ReadAllText strips a UTF-8 BOM (utf-8-sig)
        }
        catch (Exception error) when (error is FileNotFoundException or DirectoryNotFoundException)
        {
            return SafeDefault;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            throw new MachineProfileException($"machine.json: não consegui ler {path}: {error.Message}", error);
        }
        try
        {
            using var document = JsonDocument.Parse(text);
            return Parse(document.RootElement, logical, path);
        }
        catch (JsonException error)
        {
            throw new MachineProfileException($"machine.json: JSON inválido em {path}: {error.Message}", error);
        }
    }
}
