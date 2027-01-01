using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>The project of the jobs that work on a recorded video: the row of the job names it, or names a cut of it.</summary>
internal static class RecordedJobProjects
{
    internal const string Type = "recorded";

    internal static readonly FindJobProjects Find = async (db, jobs, ct) =>
    {
        var cuts = jobs.Where(job => job.ProjectId is null && job.ClipId is not null).Select(job => job.ClipId!.Value).Distinct().ToArray();
        var projectOf = cuts.Length == 0 ? [] : await db.Clips.AsNoTracking().Where(clip => cuts.Contains(clip.Id)).ToDictionaryAsync(clip => clip.Id, clip => clip.ProjectId, ct);
        var links = jobs.Select(job => (job.Id, Project: job.ProjectId ?? projectOf.GetValueOrDefault(job.ClipId ?? Guid.Empty))).ToArray();
        var ids = links.Select(link => link.Project).Distinct().ToArray();
        var names = await db.Projects.AsNoTracking().Where(project => ids.Contains(project.Id)).ToDictionaryAsync(project => project.Id, project => project.Name, ct);
        return links.Where(link => names.ContainsKey(link.Project)).ToDictionary(link => link.Id, link => new JobProject(Type, link.Project.ToString(), names[link.Project]));
    };
}
