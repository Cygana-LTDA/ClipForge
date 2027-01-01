using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>The video of a cut (<see cref="JobKinds.Render"/>).</summary>
public sealed class ClipRenderJob(AppPaths paths, MediaService media, RenderValidationService renderValidation, ILogger<ClipRenderJob> logger)
{
    internal JobDefinition Definition => new(JobKinds.Render, JobLane.Renders, RunAsync)
    {
        Demand = new(JobWeight.Slot, "api-ffmpeg-render", "clip"),
        CleanupAsync = MarkEndedAsync,
        RecoverAsync = ReleaseStuckAsync,
        ProjectsAsync = RecordedJobProjects.Find,
    };

    /// <summary>A cut that was edited or asked again belongs to its newer job, and keeps the status of that one.</summary>
    private static async Task MarkEndedAsync(AppDbContext db, Job job, string status, string error, CancellationToken ct)
    {
        if (job.ClipId is not { } clipId) return;
        var clip = await db.Clips.FindAsync([clipId], ct);
        // The render has held this row since it began, and an edit may have been saved meanwhile.
        if (clip is not null) await db.Entry(clip).ReloadAsync(ct);
        if (clip is null || db.Entry(clip).State == EntityState.Detached || clip.CurrentEditRevisionId != job.EditRevisionId) return;
        if (await db.Jobs.Where(JobRequests.Serves).AnyAsync(other => other.Id != job.Id && other.ClipId == clipId && other.Kind == JobKinds.Render && other.EditRevisionId == job.EditRevisionId, ct)) return;
        if (status == JobStatus.Failed) (clip.Status, clip.ErrorMessage) = ("failed", error);
        else MarkCancelled(clip);
    }

    /// <summary>Saving an edit forgets the video, so one that is there is still the video of this cut and only its new render was given up.</summary>
    private static void MarkCancelled(Clip clip) =>
        (clip.Status, clip.ErrorMessage) = (clip.OutputPath is null ? "cancelled" : "completed", null);

    /// <summary>
    /// Until 2026-12 a cancelled render left its cut waiting for ever, with no way to ask again, and databases still have cuts like that.
    /// Can go once no database is older than that.
    /// </summary>
    private static async Task ReleaseStuckAsync(AppDbContext db, CancellationToken ct)
    {
        var stuck = await db.Clips.Where(clip => (clip.Status == "queued" || clip.Status == "rendering") && !db.Jobs.Any(job =>
            job.ClipId == clip.Id && job.Kind == JobKinds.Render && (job.Status == JobStatus.Queued || job.Status == JobStatus.Running))).ToListAsync(ct);
        stuck.ForEach(MarkCancelled);
    }

    /// <summary>The files of a render are of its job: one that was given up may still be closing its own while the next one of the same cut begins.</summary>
    private async Task RunAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var folder = Path.Combine(paths.Clip(job.ClipId ?? throw new InvalidOperationException(NotFoundSentences.NoClip)), job.Id.ToString("N"));
        Directory.CreateDirectory(folder);
        try { await RenderAsync(db, job, folder, ct); }
        finally
        {
            try { Directory.Delete(folder, true); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { logger.LogWarning(error, "Não foi possível limpar a pasta do render {JobId}", job.Id); }
        }
    }

    private async Task RenderAsync(AppDbContext db, Job job, string folder, CancellationToken ct)
    {
        var clip = await db.Clips.Include(c => c.Project).FirstOrDefaultAsync(c => c.Id == job.ClipId, ct) ?? throw new InvalidOperationException(NotFoundSentences.NoClip);
        clip.Status = "rendering"; clip.ErrorMessage = null; await db.SaveChangesAsync(ct);
        var editRevision = job.EditRevisionId is Guid revisionId
            ? await db.EditRevisions.AsNoTracking().FirstOrDefaultAsync(item => item.Id == revisionId && item.ClipId == clip.Id, ct)
                ?? throw new InvalidOperationException("A revisão de edição usada pelo job não existe mais.")
            : null;
        var edit = editRevision is null ? null : EditRevisionService.Parse(editRevision);
        if (edit is not null) EditRevisionService.Validate(edit, clip.Project.DurationSeconds);
        var temporaryOutput = Path.Combine(folder, "rendering.mp4");
        var output = paths.ClipOutput(clip.Project.Name, clip.SequenceNumber, clip.Title);
        var start = edit?.StartSeconds ?? clip.StartSeconds;
        var end = edit?.EndSeconds ?? clip.EndSeconds;
        var ass = Path.Combine(folder, "captions-and-motion.ass");
        var captionOptions = edit is null ? CaptionStyles.ParseOptions(clip.CaptionStyleOptionsJson) : edit.Captions.StyleOptions;
        var captionStyle = edit?.Captions.Style ?? clip.CaptionStyle;
        // A saved edit is the whole document: without the field it is a classic cut, whatever the cut was created with.
        var appearance = edit is null ? ClipAppearance.Parse(clip.AppearanceJson) : edit.Appearance;
        var captionsExpected = edit is null ? clip.SubtitlesEnabled : edit.Captions is { Enabled: true, Cues.Count: > 0 };
        var transcriptJsonPath = editRevision is null ? clip.Project.TranscriptJsonPath
            : captionsExpected ? await FindEditTranscriptPathAsync(db, clip.ProjectId, editRevision.CreatedAt, ct) : null;
        var captionsGenerated = await TranscriptService.CreateAnimatedClipAssAsync(
            transcriptJsonPath,
            ass,
            start,
            end,
            clip.SequenceNumber,
            clip.Title,
            ct,
            captionsExpected,
            captionStyle,
            captionOptions,
            edit?.Captions.Cues,
            appearance);
        if (captionsExpected && !captionsGenerated)
            throw new InvalidOperationException("As legendas foram solicitadas, mas não há palavras oficiais no intervalo do corte.");
        KeptSource.Of(clip.Project)?.Require((decimal)start, (decimal)end);
        var drawing = new ProgressSpan(new JobBar(db, job, logger, ct).AtAsync, job.Progress, ProgressSpan.Drawn);
        var renderTimer = PipelineTimings.Start();
        var picture = await media.ReadPictureAsync(clip.Project.SourcePath, start, end, appearance, ct);
        if (edit is null)
            await media.RenderVerticalAsync(clip.Project.SourcePath, temporaryOutput, clip.StartSeconds, clip.EndSeconds, ass, ct, appearance, picture, drawing.AtAsync);
        else
            await media.RenderEditAsync(clip.Project.SourcePath, temporaryOutput, edit, ass, clip.Project.HasAudio, ct, picture, drawing.AtAsync);
        PipelineTimings.Record(job, "render", renderTimer.Elapsed);
        var validationTimer = PipelineTimings.Start();
        await renderValidation.ValidateAsync(temporaryOutput, end - start, clip.Project.HasAudio,
            captionsExpected, ass, captionStyle, captionOptions, ct, appearance);
        PipelineTimings.Record(job, "validation", validationTimer.Elapsed);
        await db.Entry(clip).ReloadAsync(ct);
        if (clip.CurrentEditRevisionId == job.EditRevisionId)
        {
            File.Move(temporaryOutput, output, true);
            clip.OutputPath = output;
            clip.Status = "completed";
            clip.ErrorMessage = null;
        }
        else
        {
            var currentRenderPending = await db.Jobs.AsNoTracking().AnyAsync(item =>
                item.Id != job.Id && item.ClipId == clip.Id && item.Kind == JobKinds.Render &&
                item.EditRevisionId == clip.CurrentEditRevisionId &&
                (item.Status == JobStatus.Queued || item.Status == JobStatus.Running), ct);
            clip.Status = currentRenderPending ? "queued" : clip.OutputPath is not null ? "completed" : "draft";
            clip.ErrorMessage = null;
        }
        job.Progress = 95;
    }

    private static async Task<string?> FindEditTranscriptPathAsync(
        AppDbContext db, Guid projectId, DateTimeOffset editCreatedAt, CancellationToken ct)
    {
        var revisions = await db.TranscriptRevisions.AsNoTracking()
            .Where(revision => revision.ProjectId == projectId)
            .Select(revision => new { revision.Id, revision.CreatedAt, revision.JsonPath, revision.IsWordAnalysisCompatible }).ToListAsync(ct);
        // Edit v1 does not store word timings. Only the latest compatible immutable transcript
        // available at the time of the edit may supply optional karaoke timing.
        var matching = revisions.Where(revision => revision.CreatedAt <= editCreatedAt)
            .OrderByDescending(revision => revision.CreatedAt).ThenBy(revision => revision.Id)
            .FirstOrDefault();
        return matching is { IsWordAnalysisCompatible: true } ? matching.JsonPath : null;
    }
}
