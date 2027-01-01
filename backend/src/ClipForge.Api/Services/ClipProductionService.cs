using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record CreatedClip(Clip Clip, Job Job);
public sealed record ClipPreparationFailure(int Index, string Error);
public sealed record ClipBatchProductionResult(
    IReadOnlyList<CreatedClip> Created,
    IReadOnlyList<ClipPreparationFailure> Failures);

public sealed class ClipProductionService(
    IDbContextFactory<AppDbContext> factory,
    JobQueue queue)
{
    private readonly ConcurrentDictionary<Guid, SemaphoreSlim> _projectLocks = new();

    public async Task<IReadOnlyList<CreatedClip>> CreateAsync(
        Guid projectId,
        IReadOnlyList<CreateClipRequest> requests,
        CancellationToken ct)
    {
        if (requests.Count is < 1 or > 100)
            throw new ArgumentException("O lote deve conter entre 1 e 100 cortes.");
        var result = await CreatePipelineAsync(projectId, requests, null, stopOnFailure: true, ct);
        return result.Created;
    }

    public async Task<ClipBatchProductionResult> CreatePipelineAsync(
        Guid projectId,
        IReadOnlyList<CreateClipRequest> requests,
        string? requestId,
        bool stopOnFailure,
        CancellationToken ct)
    {
        if (requests.Count is < 1 or > 100)
            throw new ArgumentException("O lote deve conter entre 1 e 100 cortes.");
        requestId = NormalizeRequestId(requestId);
        var gate = _projectLocks.GetOrAdd(projectId, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(ct);
        try
        {
            await using (var verification = await factory.CreateDbContextAsync(ct))
                if (!await verification.Projects.AnyAsync(item => item.Id == projectId, ct))
                    throw new KeyNotFoundException(NotFoundSentences.NoProject);

            var created = new List<CreatedClip>(requests.Count);
            var failures = new List<ClipPreparationFailure>();
            for (var index = 0; index < requests.Count; index++)
            {
                try
                {
                    var item = await CreateOneAsync(projectId, requests[index], requestId, index, ct);
                    created.Add(item);
                    // The persisted job is visible before it is dispatched. Rendering
                    // can overlap preparation of the next item in this batch.
                    queue.Enqueue(item.Job.Id);
                }
                catch (Exception exception) when (!stopOnFailure && exception is ArgumentException or InvalidOperationException)
                {
                    failures.Add(new(index + 1, exception.Message));
                }
            }
            return new(created, failures);
        }
        finally { gate.Release(); }
    }

    public async Task<Job> ScheduleRenderAsync(Guid clipId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var clip = await db.Clips.FirstOrDefaultAsync(item => item.Id == clipId, ct)
            ?? throw new KeyNotFoundException(NotFoundSentences.NoClip);
        var active = await db.Jobs.FirstOrDefaultAsync(item => item.ClipId == clipId && item.Kind == JobKinds.Render &&
            (item.Status == JobStatus.Queued || item.Status == JobStatus.Running) &&
            item.EditRevisionId == clip.CurrentEditRevisionId, ct);
        if (active is not null) return active;
        var job = Job.Create(JobKinds.Render, clip.ProjectId, clip.Id);
        job.EditRevisionId = clip.CurrentEditRevisionId;
        db.Jobs.Add(job); clip.Status = "queued"; clip.ErrorMessage = null;
        await db.SaveChangesAsync(ct); queue.Enqueue(job.Id);
        return job;
    }

    private async Task<CreatedClip> CreateOneAsync(
        Guid projectId,
        CreateClipRequest request,
        string? requestId,
        int index,
        CancellationToken ct)
    {
        var timer = PipelineTimings.Start();
        await using var db = await factory.CreateDbContextAsync(ct);
        var productionKey = requestId is null ? null : ProductionKey(projectId, requestId, index);
        if (productionKey is not null)
        {
            var existing = await db.Clips.AsNoTracking().FirstOrDefaultAsync(item => item.ProductionKey == productionKey, ct);
            if (existing is not null)
            {
                EnsureIdempotentMatch(existing, request);
                var existingJobs = await db.Jobs.AsNoTracking()
                    .Where(item => item.ClipId == existing.Id && item.Kind == JobKinds.Render).ToListAsync(ct);
                var existingJob = existingJobs.MaxBy(item => item.CreatedAt);
                if (existingJob is null) existingJob = await ScheduleRenderAsync(existing.Id, ct);
                return new(existing, existingJob);
            }
        }

        var project = await db.Projects.FirstAsync(item => item.Id == projectId, ct);
        var error = ProjectValidation.ValidateInterval(request.StartSeconds, request.EndSeconds, project.DurationSeconds);
        if (error is not null) throw new ArgumentException(error);
        var metadata = await TranscriptService.CreateClipMetadataAsync(
            project.TranscriptJsonPath, request.StartSeconds, request.EndSeconds, request.Title, ct);
        var captionStyle = CaptionStyles.Normalize(request.CaptionStyle);
        var captionStyleOptions = CaptionStyles.NormalizeOptions(captionStyle, request.CaptionStyleOptions);
        var nextNumber = (await db.Clips.Where(item => item.ProjectId == projectId)
            .Select(item => (int?)item.SequenceNumber).MaxAsync(ct) ?? 0) + 1;
        var clip = new Clip
        {
            Id = Guid.NewGuid(),
            ProjectId = project.Id,
            SequenceNumber = nextNumber,
            Title = metadata.Title,
            Description = metadata.Description,
            CaptionStyle = captionStyle,
            CaptionStyleOptionsJson = CaptionStyles.SerializeOptions(captionStyleOptions),
            AppearanceJson = ClipAppearance.Serialize(request.Appearance),
            ProductionKey = productionKey,
            StartSeconds = request.StartSeconds,
            EndSeconds = request.EndSeconds,
            SubtitlesEnabled = request.SubtitlesEnabled && project.TranscriptJsonPath is not null,
            Status = "queued"
        };
        var job = Job.Create(JobKinds.Render, project.Id, clip.Id);
        PipelineTimings.Record(job, "preparation", timer.Elapsed);
        db.Clips.Add(clip);
        db.Jobs.Add(job);
        try
        {
            await db.SaveChangesAsync(ct);
            return new(clip, job);
        }
        catch (DbUpdateException) when (productionKey is not null)
        {
            db.ChangeTracker.Clear();
            var concurrent = await db.Clips.AsNoTracking().FirstOrDefaultAsync(item => item.ProductionKey == productionKey, ct);
            if (concurrent is null) throw;
            var concurrentJobs = await db.Jobs.AsNoTracking()
                .Where(item => item.ClipId == concurrent.Id && item.Kind == JobKinds.Render).ToListAsync(ct);
            var concurrentJob = concurrentJobs.MaxBy(item => item.CreatedAt)
                ?? throw new InvalidOperationException("O corte idempotente não possui job de render.");
            return new(concurrent, concurrentJob);
        }
    }

    private static string? NormalizeRequestId(string? requestId)
    {
        if (string.IsNullOrWhiteSpace(requestId)) return null;
        requestId = requestId.Trim();
        if (requestId.Length > 200) throw new ArgumentException("O requestId do lote excede 200 caracteres.");
        return requestId;
    }

    private static string ProductionKey(Guid projectId, string requestId, int index) =>
        Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes($"{projectId:N}|{requestId}|{index}")));

    private static void EnsureIdempotentMatch(Clip existing, CreateClipRequest request)
    {
        var style = CaptionStyles.Normalize(request.CaptionStyle);
        var options = CaptionStyles.SerializeOptions(CaptionStyles.NormalizeOptions(style, request.CaptionStyleOptions));
        var titleDiffers = !string.IsNullOrWhiteSpace(request.Title) &&
            !string.Equals(existing.Title, request.Title.Trim(), StringComparison.Ordinal);
        if (Math.Abs(existing.StartSeconds - request.StartSeconds) > .001 ||
            Math.Abs(existing.EndSeconds - request.EndSeconds) > .001 ||
            !string.Equals(existing.CaptionStyle, style, StringComparison.Ordinal) ||
            !string.Equals(existing.CaptionStyleOptionsJson, options, StringComparison.Ordinal) ||
            !string.Equals(existing.AppearanceJson, ClipAppearance.Serialize(request.Appearance), StringComparison.Ordinal) ||
            titleDiffers)
            throw new InvalidOperationException("O requestId já foi usado com conteúdo diferente neste item.");
    }
}
