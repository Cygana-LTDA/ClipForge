using System.Text.RegularExpressions;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Scheduling;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Jobs;

/// <summary>
/// Says to the person why a queued job has not started. The machine scheduler writes the reason in the job's ticket
/// (rule 9 of docs/index.html#agendador-regras) for whoever runs the scripts, with slots, limits and process numbers;
/// here it becomes one short sentence. Only reads the scheduler's files, and never holds or cleans a ticket.
/// </summary>
internal static partial class JobWaitReasons
{
    /// <summary>What <see cref="JobQueue"/> writes in the ticket, and the way back from a ticket to its job.</summary>
    internal static string Describe(string kind, Guid jobId) => $"API ClipForge: {kind} (job {jobId})";

    /// <summary>The sentence of every job of the API that waits for the machine now.</summary>
    internal static IReadOnlyDictionary<Guid, string> Read(MachineScheduler? scheduler)
    {
        var reasons = new Dictionary<Guid, string>();
        if (scheduler is null) return reasons;
        string[] files;
        try { files = Directory.GetFiles(Path.Combine(scheduler.Directory, "queue"), "*.job.json"); }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException) { return reasons; }
        // A ticket left by an API that died can name the same job; the file names begin with the time, so the newest wins.
        foreach (var file in files.Order(StringComparer.Ordinal))
            if (SidecarInfo.Read(file) is { State: MachineJob.Waiting, Source: MachineScheduler.Source, Description: { } description } info
                && Ticket().Match(description) is { Success: true } match)
                reasons[Guid.Parse(match.Groups[1].Value)] = Friendly(info.WaitReason);
        return reasons;
    }

    /// <summary>
    /// Why this job is still queued, whatever its kind, or null when it already started. A job without a ticket waits inside the
    /// API, for a job of its own queue or for a slot of <see cref="HeavyWorkGate"/>; downloads take no slot, so they only wait
    /// for each other.
    /// </summary>
    internal static async Task<string?> ForAsync(AppDbContext db, Job job, MachineScheduler? scheduler, CancellationToken ct)
    {
        if (job.Status != JobStatus.Queued) return null;
        if (Read(scheduler).GetValueOrDefault(job.Id) is { } reason) return reason;
        var others = await db.Jobs.AsNoTracking().Where(row => row.Id != job.Id && (row.Status == JobStatus.Running || row.Status == JobStatus.Queued))
            .Select(row => new { row.Kind, row.Status, row.CreatedAt }).ToListAsync(ct);
        return others.Any(row => JobKinds.IsDownload(row.Kind) == JobKinds.IsDownload(job.Kind)
            && (row.Status == JobStatus.Running || row.CreatedAt < job.CreatedAt)) ? "Esperando outro trabalho do ClipForge terminar." : null;
    }

    /// <summary>
    /// The scheduler's texts are for the log and may gain new ones, so an unknown reason still gives a true sentence.
    /// </summary>
    internal static string Friendly(string? reason)
    {
        if (reason is null) return "Esperando a vez no computador.";
        if (Behind().Match(reason) is { Success: true } behind)
            return behind.Groups[1].Value == "1" ? "Esperando a vez no computador: há 1 trabalho na frente."
                : $"Esperando a vez no computador: há {behind.Groups[1].Value} trabalhos na frente.";
        if (reason.StartsWith("medição pesada", StringComparison.Ordinal)) return "Esperando uma medição de desempenho terminar no computador.";
        if (Usage().IsMatch(reason)) return "Esperando o computador ficar menos ocupado.";
        if (reason.StartsWith("vagas de CPU", StringComparison.Ordinal) || reason.StartsWith("GPU ocupada", StringComparison.Ordinal)
            || reason.StartsWith("vaga de render", StringComparison.Ordinal) || reason.StartsWith("cópia antiga", StringComparison.Ordinal))
            return "Esperando outro trabalho terminar no computador.";
        return "Esperando a vez no computador.";
    }

    [GeneratedRegex(@"^API ClipForge: .+ \(job ([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\)$", RegexOptions.CultureInvariant)]
    private static partial Regex Ticket();

    [GeneratedRegex(@"^na fila atrás de (\d{1,6}) trabalho", RegexOptions.CultureInvariant)]
    private static partial Regex Behind();

    // Memory, processor or video memory above the limit of the machine profile.
    [GeneratedRegex(@"^(CPU|RAM|VRAM): ", RegexOptions.CultureInvariant)]
    private static partial Regex Usage();
}
