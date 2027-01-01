using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services.Jobs;

/// <summary>Finds the project of many jobs of one kind at once, so that a list of them asks the database once (<see cref="JobDefinition.ProjectsAsync"/>).</summary>
public delegate Task<IReadOnlyDictionary<Guid, JobProject>> FindJobProjects(AppDbContext db, IReadOnlyList<Job> jobs, CancellationToken ct);

/// <summary>The ways of <see cref="FindJobProjects"/> that are of no module in particular.</summary>
internal static class JobProjects
{
    /// <summary>For the kinds whose jobs are of no project, as an MP3 that was only downloaded.</summary>
    internal static readonly FindJobProjects None = (_, _, _) => Task.FromResult<IReadOnlyDictionary<Guid, JobProject>>(new Dictionary<Guid, JobProject>());

    /// <summary>For who keeps the link in a file of each job. A file that is missing or cannot be read costs that job its project, never the list.</summary>
    internal static FindJobProjects InFiles(Func<Guid, CancellationToken, Task<JobProject?>> read) => async (_, jobs, ct) =>
    {
        var found = new Dictionary<Guid, JobProject>();
        foreach (var job in jobs)
            try { if (await read(job.Id, ct) is { } project) found[job.Id] = project; }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException) { }
        return found;
    };
}
