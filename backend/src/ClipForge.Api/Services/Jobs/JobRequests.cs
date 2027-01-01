using System.Linq.Expressions;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services.Jobs;

/// <summary>What who asks for something looks at, to know if a job already does it.</summary>
internal static class JobRequests
{
    /// <summary>
    /// Whether a job that is queued or running serves who asks for the same thing again. One that was given up stays running until its program ends, and
    /// then ends cancelled: who got that one would wait for nothing. So the request makes another job, or says that the old one is still stopping when
    /// the two would write the same files at once.
    /// </summary>
    internal static readonly Expression<Func<Job, bool>> Serves = job =>
        job.Status == JobStatus.Queued || job.Status == JobStatus.Running && job.ErrorMessage != JobQueue.CancelRequestedMessage;

    private static readonly Func<Job, bool> serves = Serves.Compile();

    /// <summary><see cref="Serves"/>, for a job that was already read.</summary>
    internal static bool StillServes(this Job job) => serves(job);
}
