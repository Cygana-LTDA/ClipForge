using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Scheduling;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Jobs;

/// <summary>What is queued and running now, of every kind, and, when asked, what ended (docs/index.html#api-trabalhos).</summary>
public sealed class JobList(IDbContextFactory<AppDbContext> factory, IEnumerable<JobDefinition> definitions, DownloadProgressStore progress, MachineScheduler? machine = null)
{
    internal const int UsualEnded = 50, MostEnded = 200;
    internal static readonly string[] Active = [JobStatus.Running, JobStatus.Queued];
    internal static readonly string[] Statuses = [.. Active, JobStatus.Completed, JobStatus.Failed, JobStatus.Cancelled];
    private readonly Dictionary<string, JobDefinition> byKind = definitions.ToDictionary(definition => definition.Kind, StringComparer.Ordinal);

    internal IEnumerable<string> Kinds => byKind.Keys.Order(StringComparer.Ordinal);

    public async Task<JobDto?> FindAsync(Guid id, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        if (await db.Jobs.AsNoTracking().FirstOrDefaultAsync(row => row.Id == id, ct) is not { } job) return null;
        return Show(job, await JobWaitReasons.ForAsync(db, job, machine, ct), (await ProjectsAsync(db, [job], ct)).GetValueOrDefault(id));
    }

    /// <summary>Running first, then the queue in the order it runs, then what ended, the newest first.</summary>
    /// <param name="statuses">None asks for what is queued and running.</param>
    /// <param name="project">The id of a project of any type.</param>
    /// <param name="ended">How many of the ones that ended. What is queued and running always comes whole.</param>
    public async Task<IReadOnlyList<JobDto>> ReadAsync(IReadOnlyCollection<string> statuses, IReadOnlyCollection<string> kinds, string? project, int ended, CancellationToken ct)
    {
        if (statuses.Count == 0) statuses = Active;
        await using var db = await factory.CreateDbContextAsync(ct);
        var list = new List<JobDto>();
        if (statuses.Intersect(Active).Any())
        {
            // All of them, whatever was asked: why one waits is also told by the others.
            var active = await db.Jobs.AsNoTracking().Where(job => job.Status == JobStatus.Queued || job.Status == JobStatus.Running).ToListAsync(ct);
            var tickets = JobWaitReasons.ReadTickets(machine);
            var shown = active.Where(job => statuses.Contains(job.Status) && (kinds.Count == 0 || kinds.Contains(job.Kind)))
                // Who already has a place in the queue of the machine is ahead of who still waits inside the API, in the order of arrival.
                .OrderBy(job => job.Status == JobStatus.Running ? 0 : tickets.ContainsKey(job.Id) ? 1 : 2)
                .ThenBy(job => job.Status == JobStatus.Queued && tickets.TryGetValue(job.Id, out var ticket) ? ticket.Turn : default)
                .ThenBy(job => job.StartedAt ?? job.CreatedAt).ThenBy(job => job.Id).ToList();
            await AddAsync(shown, int.MaxValue, job => JobWaitReasons.For(job, tickets, active));
        }
        var over = statuses.Except(Active).ToArray();
        if (over.Length == 0) return list;
        // SQLite does not order dates, so the order is made here, of the dates alone: the rows are read only as far as the limit asks for.
        var dates = await db.Jobs.AsNoTracking().Where(job => over.Contains(job.Status) && (kinds.Count == 0 || kinds.Contains(job.Kind)))
            .Select(job => new { job.Id, job.CreatedAt, job.CompletedAt }).ToListAsync(ct);
        var most = list.Count + ended;
        foreach (var page in dates.OrderByDescending(job => job.CompletedAt ?? job.CreatedAt).ThenBy(job => job.Id).Select(job => job.Id).Chunk(project is null ? ended : MostEnded))
        {
            var rows = await db.Jobs.AsNoTracking().Where(job => page.Contains(job.Id)).ToDictionaryAsync(job => job.Id, ct);
            await AddAsync([.. page.Where(rows.ContainsKey).Select(id => rows[id])], most, _ => null);
            if (list.Count == most) break;
        }
        return list;

        async Task AddAsync(IReadOnlyList<Job> jobs, int upTo, Func<Job, string?> waits)
        {
            var projects = await ProjectsAsync(db, jobs, ct);
            list.AddRange(jobs.Select(job => (Job: job, Project: projects.GetValueOrDefault(job.Id)))
                .Where(one => project is null || string.Equals(one.Project?.Id, project, StringComparison.OrdinalIgnoreCase))
                .Take(upTo - list.Count).Select(one => Show(one.Job, waits(one.Job), one.Project)));
        }
    }

    private JobDto Show(Job job, string? waits, JobProject? project) => JobDto.From(job, progress.Get(job.Id)) with { WaitReason = waits, Project = project };

    /// <summary>A kind that this version does not know, left by a newer one, has no project to say.</summary>
    private async Task<Dictionary<Guid, JobProject>> ProjectsAsync(AppDbContext db, IReadOnlyList<Job> jobs, CancellationToken ct)
    {
        var found = new Dictionary<Guid, JobProject>();
        foreach (var kind in jobs.GroupBy(job => job.Kind))
            if (byKind.GetValueOrDefault(kind.Key)?.ProjectsAsync is { } find)
                foreach (var (job, project) in await find(db, [.. kind], ct)) found[job] = project;
        return found;
    }
}
