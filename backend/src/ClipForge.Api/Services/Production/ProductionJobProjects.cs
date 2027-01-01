using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Production;

/// <summary>The production of a job, for the steps that keep in tables of their own which one it is.</summary>
internal static class ProductionJobProjects
{
    internal const string Type = "production";

    /// <param name="links">From the jobs that were asked for to their productions.</param>
    internal static async Task<IReadOnlyDictionary<Guid, JobProject>> NameAsync(AppDbContext db, IReadOnlyDictionary<Guid, Guid> links, CancellationToken ct)
    {
        var ids = links.Values.Distinct().ToArray();
        // The name of a production is the title of its newest brief.
        var titles = (await db.ProductionRevisions.AsNoTracking().Where(revision => ids.Contains(revision.ProductionProjectId))
            .Select(revision => new { revision.ProductionProjectId, revision.Number, revision.Title }).ToListAsync(ct))
            .GroupBy(revision => revision.ProductionProjectId).ToDictionary(group => group.Key, group => group.MaxBy(revision => revision.Number)!.Title);
        return links.Where(link => titles.ContainsKey(link.Value)).ToDictionary(link => link.Key, link => new JobProject(Type, link.Value.ToString(), titles[link.Value]));
    }
}
