using System.Globalization;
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
    private const string Sidecar = ".job.json";

    /// <summary>What <see cref="JobQueue"/> writes in the ticket, and the way back from a ticket to its job.</summary>
    internal static string Describe(string kind, Guid jobId) => $"API ClipForge: {kind} (job {jobId})";

    /// <summary>A job that waits for the machine: the sentence, and its turn in the queue of the machine.</summary>
    internal sealed record Ticket(string Reason, MachineOrderKey Turn);

    /// <summary>The sentence of every job of the API that waits for the machine now.</summary>
    internal static IReadOnlyDictionary<Guid, string> Read(MachineScheduler? scheduler) => ReadTickets(scheduler).ToDictionary(one => one.Key, one => one.Value.Reason);

    /// <summary>Every job of the API that waits for the machine now. It reads every ticket of the queue: once for each request, whatever the number of jobs.</summary>
    internal static IReadOnlyDictionary<Guid, Ticket> ReadTickets(MachineScheduler? scheduler)
    {
        var tickets = new Dictionary<Guid, Ticket>();
        if (scheduler is null) return tickets;
        string[] files;
        var queue = Path.Combine(scheduler.Directory, "queue");
        try { files = Directory.GetFiles(queue, "*" + Sidecar); }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException) { return tickets; }
        if (files.Length == 0) return tickets;
        var fifo = !TicketQueue.ShortsFirst(queue);
        // A ticket left by an API that died can name the same job; the file names begin with the time, so the newest wins.
        foreach (var file in files.Order(StringComparer.Ordinal))
            if (SidecarInfo.Read(file) is { State: MachineJob.Waiting, Source: MachineScheduler.Source, Description: { } description } info
                && Described().Match(description) is { Success: true } match)
                tickets[Guid.Parse(match.Groups[1].Value)] = new(Friendly(info.WaitReason),
                    MachineScheduler.MachineKey(new(TicketQueue.Parse(file[..^Sidecar.Length] + ".ticket"), info), fifo));
        return tickets;
    }

    /// <summary>
    /// Why this job is still queued, whatever its kind, or null when it already started. A job without a ticket waits inside the
    /// API, for a job of its own queue or for a slot of <see cref="HeavyWorkGate"/>; downloads take no slot, so they only wait
    /// for each other.
    /// </summary>
    internal static async Task<string?> ForAsync(AppDbContext db, Job job, MachineScheduler? scheduler, CancellationToken ct)
    {
        if (job.Status != JobStatus.Queued) return null;
        var tickets = ReadTickets(scheduler);
        return For(job, tickets, tickets.ContainsKey(job.Id) ? []
            : await db.Jobs.AsNoTracking().Where(row => row.Status == JobStatus.Running || row.Status == JobStatus.Queued).ToListAsync(ct));
    }

    /// <param name="active">Every job that is queued or running.</param>
    internal static string? For(Job job, IReadOnlyDictionary<Guid, Ticket> tickets, IReadOnlyCollection<Job> active)
    {
        if (job.Status != JobStatus.Queued) return null;
        if (tickets.TryGetValue(job.Id, out var ticket)) return ticket.Reason;
        return active.Any(row => row.Id != job.Id && JobKinds.IsDownload(row.Kind) == JobKinds.IsDownload(job.Kind)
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
        if (reason.StartsWith("CPU: ", StringComparison.Ordinal) || reason.StartsWith("RAM: ", StringComparison.Ordinal)
            || reason.StartsWith("VRAM: ", StringComparison.Ordinal))
        {
            var lacking = reason.Split("; ").Select(part => Usage().Match(part)).ToArray();
            return lacking.All(match => match.Success) ? $"Esperando {string.Join("; ", lacking.Select(Lacking))}."
                : "Esperando o computador ficar menos ocupado.";
        }
        if (reason.StartsWith("vagas de CPU", StringComparison.Ordinal) || reason.StartsWith("GPU ocupada", StringComparison.Ordinal)
            || reason.StartsWith("vaga de render", StringComparison.Ordinal) || reason.StartsWith("cópia antiga", StringComparison.Ordinal))
            return "Esperando outro trabalho terminar no computador.";
        return "Esperando a vez no computador.";
    }

    [GeneratedRegex(@"^API ClipForge: .+ \(job ([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\)$", RegexOptions.CultureInvariant)]
    private static partial Regex Described();

    [GeneratedRegex(@"^na fila atrás de (\d{1,6}) trabalho", RegexOptions.CultureInvariant)]
    private static partial Regex Behind();

    /// <summary>One resource in short: what it is, how much is taken and where the limit of the queue is.</summary>
    private static string Lacking(Match match)
    {
        var (resource, used, limit) = (match.Groups["resource"].Value, match.Groups["used"].Value, match.Groups["limit"].Value);
        var percent = double.Parse(match.Groups["percent"].Value, CultureInfo.InvariantCulture);
        // What is reserved is not what is in use: a job that just started holds its share before it takes it.
        var how = match.Groups["how"].Value.StartsWith("reservados", StringComparison.Ordinal) ? "reservados por outros trabalhos" : "em uso";
        var asked = match.Groups["asked"].Value is { Length: > 0 } declared ? $", este trabalho pede {declared}" : "";
        if (resource == "CPU") return $"processador: {used}% {how}{asked}, e o limite da fila é {match.Groups["percent"].Value}%";
        var total = match.Groups["total"].Value;
        // The scheduler only writes the limit in GB when the job is alone; with others it writes the percentage.
        if (limit.Length == 0)
            limit = (double.Parse(total.Replace(',', '.'), CultureInfo.InvariantCulture) * percent / 100).ToString("0.0", CultureInfo.InvariantCulture).Replace('.', ',');
        return $"{(resource == "RAM" ? "memória" : "memória de vídeo")}: {used} de {total} GB {how}{asked}, e o limite da fila é {limit} GB";
    }

    // Memory, processor or video memory above the limit of the machine profile, as `scheduler.admission` writes it.
    [GeneratedRegex(@"^(?<resource>CPU|RAM|VRAM): (?<used>[\d,]+)(?:%| GB)(?: de (?<total>[\d,]+) GB)? (?<how>em uso|reservados pelos trabalhos em curso \([^)]*\))" +
        @"(?: por outros programas, acima do limite de (?<percent>[\d.]+)%(?: \((?<limit>[\d,]+) GB\))?|, faltam .+? \(limite (?<percent>[\d.]+)%, este trabalho declara (?<asked>[^)]+)\))$",
        RegexOptions.CultureInvariant)]
    private static partial Regex Usage();
}
