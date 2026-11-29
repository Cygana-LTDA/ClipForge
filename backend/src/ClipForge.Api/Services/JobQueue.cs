using System.Collections.Concurrent;
using System.Text.Json;
using System.Threading.Channels;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Timeline;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed class JobQueue(IDbContextFactory<AppDbContext> factory, AppPaths paths, MediaService media, TranscriptService transcripts,
    TranscriptRevisionService transcriptRevisions,
    YoutubeDownloadService youtube, DownloadedVideoStorage downloadedVideos,
    TranscriptionAudioCache audioCache, RenderValidationService renderValidation,
    DownloadProgressStore downloadProgress, IConfiguration configuration, ILogger<JobQueue> logger,
    NarrationService? narration = null, TimelineService? narrativeTimeline = null) : BackgroundService
{
    private readonly Channel<Guid> _intake = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = false });
    private readonly Channel<Guid> _downloads = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleWriter = true });
    private readonly Channel<Guid> _transcriptions = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleWriter = true });
    private readonly Channel<Guid> _narrations = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = true });
    private readonly Channel<Guid> _narrativeRenders = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = true });
    private readonly Channel<Guid> _renders = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleWriter = true });
    private readonly ConcurrentDictionary<Guid, CancellationTokenSource> _running = new();
    private readonly ConcurrentDictionary<Guid, byte> _scheduled = new();
    private readonly JobQueueOptions _options = JobQueueOptions.From(configuration);
    private readonly HeavyWorkGate _heavyWork = new(JobQueueOptions.From(configuration).HeavyWorkSlots);

    public bool Enqueue(Guid id)
    {
        if (!_scheduled.TryAdd(id, 0)) return false;
        if (_intake.Writer.TryWrite(id)) return true;
        _scheduled.TryRemove(id, out _);
        return false;
    }

    public async Task<Job?> CancelAsync(Guid id, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var job = await db.Jobs.FirstOrDefaultAsync(j => j.Id == id, ct);
        if (job is null || job.Status is JobStatus.Completed or JobStatus.Failed or JobStatus.Cancelled) return job;
        if (job.Status == JobStatus.Queued)
        {
            job.Status = JobStatus.Cancelled; job.ErrorMessage = "Operação cancelada antes de iniciar."; job.CompletedAt = DateTimeOffset.UtcNow;
            PipelineTimings.Record(job, "queue_wait", job.CompletedAt.Value - job.CreatedAt, "cancelled_before_start");
            await CleanupDownloadProjectAsync(db, job, ct);
            await UpdateAnalysisStatusAsync(db, job, AnalysisStatuses.Cancelled, job.ErrorMessage, ct);
            await db.SaveChangesAsync(ct);
            if (job.Kind == JobKinds.Download) downloadProgress.Set(id, new("cancelled", job.Progress, null, null, null, null));
            else downloadProgress.Remove(id);
        }
        else if (_running.TryGetValue(id, out var cancellation))
        {
            job.ErrorMessage = "Cancelamento solicitado.";
            await db.SaveChangesAsync(ct);
            cancellation.Cancel();
        }
        return job;
    }

    public override async Task StartAsync(CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var legacyAnalyses = await db.Jobs
            .Where(j => j.Kind == JobKinds.Analyze &&
                (j.Status == JobStatus.Queued || j.Status == JobStatus.Running))
            .ToListAsync(ct);
        foreach (var job in legacyAnalyses)
        {
            job.Status = JobStatus.Cancelled;
            job.ErrorMessage = "A seleção editorial local foi removida; este job histórico não será retomado.";
            job.CompletedAt = DateTimeOffset.UtcNow;
            await UpdateAnalysisStatusAsync(db, job, AnalysisStatuses.Cancelled, job.ErrorMessage, ct);
        }
        var interrupted = await db.Jobs
            .Where(j => j.Status == JobStatus.Running && j.Kind != JobKinds.Analyze)
            .ToListAsync(ct);
        foreach (var job in interrupted)
        {
            job.Status = JobStatus.Queued;
            job.StartedAt = null;
            job.CompletedAt = null;
            job.ErrorMessage = "Recuperado após interrupção da aplicação.";
        }
        await db.SaveChangesAsync(ct);
        var queued = await db.Jobs
            .Where(j => j.Status == JobStatus.Queued && j.Kind != JobKinds.Analyze)
            .ToListAsync(ct);
        foreach (var id in queued.OrderBy(j => j.CreatedAt).Select(j => j.Id)) Enqueue(id);
        await base.StartAsync(ct);
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var workers = new List<Task>
        {
            DispatchAsync(stoppingToken)
        };
        workers.AddRange(Enumerable.Range(0, _options.DownloadWorkers).Select(_ => ConsumeAsync(_downloads.Reader, stoppingToken)));
        workers.AddRange(Enumerable.Range(0, _options.TranscriptionWorkers).Select(_ => ConsumeAsync(_transcriptions.Reader, stoppingToken)));
        workers.Add(ConsumeAsync(_narrations.Reader, stoppingToken));
        workers.Add(ConsumeAsync(_narrativeRenders.Reader, stoppingToken));
        workers.AddRange(Enumerable.Range(0, _options.RenderWorkers).Select(_ => ConsumeAsync(_renders.Reader, stoppingToken)));
        await Task.WhenAll(workers);
    }

    private async Task DispatchAsync(CancellationToken ct)
    {
        await foreach (var id in _intake.Reader.ReadAllAsync(ct))
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var job = await db.Jobs.AsNoTracking().FirstOrDefaultAsync(item => item.Id == id, ct);
            if (job is null || job.Status != JobStatus.Queued)
            {
                _scheduled.TryRemove(id, out _);
                continue;
            }
            var writer = job.Kind switch
            {
                JobKinds.Download => _downloads.Writer,
                JobKinds.Transcribe => _transcriptions.Writer,
                JobKinds.Narrate => _narrations.Writer,
                JobKinds.NarrativeRender => _narrativeRenders.Writer,
                JobKinds.Render => _renders.Writer,
                _ => null
            };
            if (writer is null)
            {
                _scheduled.TryRemove(id, out _);
                logger.LogWarning("Job {JobId} de tipo desconhecido {Kind} não foi encaminhado.", id, job.Kind);
                continue;
            }
            await writer.WriteAsync(id, ct);
        }
    }

    private async Task ConsumeAsync(ChannelReader<Guid> reader, CancellationToken stoppingToken)
    {
        await foreach (var id in reader.ReadAllAsync(stoppingToken))
        {
            try { await ProcessAsync(id, stoppingToken); }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { break; }
            catch (Exception ex) { logger.LogError(ex, "Falha inesperada ao processar job {JobId}", id); }
        }
    }

    private async Task ProcessAsync(Guid id, CancellationToken stoppingToken)
    {
        await using var initialDb = await factory.CreateDbContextAsync(stoppingToken);
        var initialJob = await initialDb.Jobs.AsNoTracking().FirstOrDefaultAsync(j => j.Id == id, stoppingToken);
        if (initialJob is null || initialJob.Status != JobStatus.Queued)
        {
            _scheduled.TryRemove(id, out _);
            return;
        }
        using var resource = await _heavyWork.AcquireAsync(initialJob.Kind, stoppingToken);
        await using var db = await factory.CreateDbContextAsync(stoppingToken);
        var job = await db.Jobs.FirstOrDefaultAsync(j => j.Id == id, stoppingToken);
        if (job is null || job.Status != JobStatus.Queued)
        {
            _scheduled.TryRemove(id, out _);
            return;
        }
        using var cancellation = new CancellationTokenSource();
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(stoppingToken, cancellation.Token);
        if (!_running.TryAdd(id, cancellation))
        {
            _scheduled.TryRemove(id, out _);
            return;
        }
        var ct = linked.Token;
        job.Status = JobStatus.Running; job.StartedAt = DateTimeOffset.UtcNow; job.Progress = 5; job.ErrorMessage = null;
        PipelineTimings.Record(job, "queue_wait", job.StartedAt.Value - job.CreatedAt);
        try { await db.SaveChangesAsync(stoppingToken); }
        catch
        {
            _running.TryRemove(id, out _);
            _scheduled.TryRemove(id, out _);
            throw;
        }
        try
        {
            if (job.Kind == JobKinds.Transcribe) await ProcessTranscriptionAsync(db, job, ct);
            else if (job.Kind == JobKinds.Narrate && narration is not null) await narration.ProcessJobAsync(job.Id, ct);
            else if (job.Kind == JobKinds.NarrativeRender && narrativeTimeline is not null) await narrativeTimeline.ProcessJobAsync(job.Id, ct);
            else if (job.Kind == JobKinds.Render) await ProcessRenderAsync(db, job, ct);
            else if (job.Kind == JobKinds.Download) await ProcessDownloadAsync(db, job, ct);
            else throw new InvalidOperationException($"Tipo de job desconhecido: {job.Kind}");
            // Once the external work and any atomic promotion have committed,
            // a late cancellation must not turn a completed result into a
            // cancelled job.
            job.Status = JobStatus.Completed; job.Progress = 100; job.CompletedAt = DateTimeOffset.UtcNow; await db.SaveChangesAsync(CancellationToken.None);
            if (job.Kind == JobKinds.Download) downloadProgress.Set(job.Id, new("completed", 100, null, null, null, null));
            else downloadProgress.Remove(job.Id);
        }
        catch (OperationCanceledException) when (cancellation.IsCancellationRequested)
        {
            job.Status = JobStatus.Cancelled; job.ErrorMessage = "Operação cancelada pelo usuário."; job.CompletedAt = DateTimeOffset.UtcNow;
            await CleanupDownloadProjectAsync(db, job, CancellationToken.None);
            await UpdateAnalysisStatusAsync(db, job, AnalysisStatuses.Cancelled, job.ErrorMessage, CancellationToken.None);
            await db.SaveChangesAsync(CancellationToken.None);
            if (job.Kind == JobKinds.Download) downloadProgress.Set(job.Id, new("cancelled", job.Progress, null, null, null, null));
            else downloadProgress.Remove(job.Id);
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            logger.LogError(ex, "Job {JobId} falhou", job.Id);
            job.Status = JobStatus.Failed; job.ErrorMessage = ex.Message; job.CompletedAt = DateTimeOffset.UtcNow;
            if (job.ClipId is not null)
            {
                var clip = await db.Clips.FindAsync([job.ClipId.Value], ct);
                if (clip is not null && clip.CurrentEditRevisionId == job.EditRevisionId)
                {
                    clip.Status = "failed";
                    clip.ErrorMessage = ex.Message;
                }
            }
            await CleanupDownloadProjectAsync(db, job, CancellationToken.None);
            await UpdateAnalysisStatusAsync(db, job, AnalysisStatuses.Failed, ex.Message, CancellationToken.None);
            await db.SaveChangesAsync(CancellationToken.None);
            if (job.Kind == JobKinds.Download) downloadProgress.Set(job.Id, new("failed", job.Progress, null, null, null, null));
            else downloadProgress.Remove(job.Id);
        }
        finally
        {
            _running.TryRemove(id, out _);
            _scheduled.TryRemove(id, out _);
        }
    }

    private async Task ProcessTranscriptionAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var project = await db.Projects.FindAsync([job.ProjectId!.Value], ct) ?? throw new InvalidOperationException("Projeto não encontrado.");
        var revisionId = Guid.NewGuid();
        var folder = paths.Project(project.Id);
        var output = Path.Combine(folder, "transcript", "revisions", revisionId.ToString("N"));
        var promoted = false;
        try
        {
            downloadProgress.Set(job.Id, new("extracting_audio", 5, null, null, null, null));
            var cachedAudio = await audioCache.GetOrCreateAsync(project, ct);
            PipelineTimings.Record(job, "source_fingerprint", cachedAudio.FingerprintDuration, cachedAudio.SourceFingerprint);
            PipelineTimings.Record(job, "audio_extraction", cachedAudio.ExtractionDuration,
                cachedAudio.Reused ? "cache_hit" : "cache_miss");
            PipelineTimings.Record(job, "audio_cache_validation", cachedAudio.ValidationDuration, cachedAudio.SourceFingerprint);
            job.Progress = 25;
            await db.SaveChangesAsync(ct);
            downloadProgress.Set(job.Id, new("loading_model", 25, null, null, null, null));
            var transcriptionTimer = PipelineTimings.Start();
            var result = await transcripts.TranscribeAsync(cachedAudio.AudioPath, output, ct, progress =>
            {
                var overall = progress.Stage switch
                {
                    "loading_model" => 25,
                    "finalizing" => 95,
                    _ => 25 + progress.Percent * 0.68
                };
                downloadProgress.Set(job.Id, new(progress.Stage, Math.Clamp(overall, 25, 95), null, null, null, progress.EtaSeconds));
            });
            PipelineTimings.Record(job, "transcription", transcriptionTimer.Elapsed);
            downloadProgress.Set(job.Id, new("finalizing", 96, null, null, null, null));
            var validationTimer = PipelineTimings.Start();
            var revision = await transcriptRevisions.InspectAsync(project, revisionId, result.Json, result.Srt, true, ct);
            PipelineTimings.Record(job, "transcript_validation", validationTimer.Elapsed);
            job.Progress = 95;
            await TranscriptRevisionService.PromoteAsync(db, project, revision, ct);
            promoted = true;
        }
        finally
        {
            if (!promoted && Directory.Exists(output))
            {
                try { Directory.Delete(output, true); }
                catch (Exception ex) { logger.LogWarning(ex, "Não foi possível limpar a revisão incompleta em {Folder}", output); }
            }
        }
    }

    private async Task ProcessRenderAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var clip = await db.Clips.Include(c => c.Project).FirstOrDefaultAsync(c => c.Id == job.ClipId, ct) ?? throw new InvalidOperationException("Corte não encontrado.");
        clip.Status = "rendering"; clip.ErrorMessage = null; await db.SaveChangesAsync(ct);
        var editRevision = job.EditRevisionId is Guid revisionId
            ? await db.EditRevisions.AsNoTracking().FirstOrDefaultAsync(item => item.Id == revisionId && item.ClipId == clip.Id, ct)
                ?? throw new InvalidOperationException("A revisão de edição usada pelo job não existe mais.")
            : null;
        var edit = editRevision is null ? null : EditRevisionService.Parse(editRevision);
        if (edit is not null) EditRevisionService.Validate(edit, clip.Project.DurationSeconds);
        var folder = editRevision is null
            ? paths.Clip(clip.Id)
            : Path.Combine(paths.Clip(clip.Id), "revisions", editRevision.Id.ToString("N"));
        Directory.CreateDirectory(folder);
        var temporaryOutput = Path.Combine(folder, "rendering.mp4");
        var output = paths.ClipOutput(clip.Project.Name, clip.SequenceNumber, clip.Title);
        var start = edit?.StartSeconds ?? clip.StartSeconds;
        var end = edit?.EndSeconds ?? clip.EndSeconds;
        var ass = Path.Combine(folder, "captions-and-motion.ass");
        var captionOptions = edit?.Captions.StyleOptions ?? CaptionStyles.ParseOptions(clip.CaptionStyleOptionsJson);
        var captionStyle = edit?.Captions.Style ?? clip.CaptionStyle;
        var captionsExpected = edit?.Captions.Enabled ?? clip.SubtitlesEnabled;
        var captionsGenerated = await TranscriptService.CreateAnimatedClipAssAsync(
            clip.Project.TranscriptJsonPath,
            ass,
            start,
            end,
            clip.SequenceNumber,
            clip.Title,
            ct,
            captionsExpected,
            captionStyle,
            captionOptions);
        if (captionsExpected && !captionsGenerated)
            throw new InvalidOperationException("As legendas foram solicitadas, mas não há palavras oficiais no intervalo do corte.");
        var renderTimer = PipelineTimings.Start();
        if (edit is null)
            await media.RenderVerticalAsync(clip.Project.SourcePath, temporaryOutput, clip.StartSeconds, clip.EndSeconds, ass, ct);
        else
            await media.RenderEditAsync(clip.Project.SourcePath, temporaryOutput, edit, ass, clip.Project.HasAudio, ct);
        PipelineTimings.Record(job, "render", renderTimer.Elapsed);
        var validationTimer = PipelineTimings.Start();
        await renderValidation.ValidateAsync(temporaryOutput, end - start, clip.Project.HasAudio,
            captionsExpected, ass, captionStyle, captionOptions, ct);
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
            File.Delete(temporaryOutput);
            var currentRenderPending = await db.Jobs.AsNoTracking().AnyAsync(item =>
                item.Id != job.Id && item.ClipId == clip.Id && item.Kind == JobKinds.Render &&
                item.EditRevisionId == clip.CurrentEditRevisionId &&
                (item.Status == JobStatus.Queued || item.Status == JobStatus.Running), ct);
            clip.Status = currentRenderPending ? "queued" : clip.OutputPath is not null ? "completed" : "draft";
            clip.ErrorMessage = null;
        }
        job.Progress = 95;
    }

    private async Task ProcessDownloadAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var project = await db.Projects.FindAsync([job.ProjectId!.Value], ct) ?? throw new InvalidOperationException("Projeto de download não encontrado.");
        var folder = paths.Project(project.Id);
        var requestPath = Path.Combine(folder, "download-request.json");
        if (!File.Exists(requestPath)) throw new InvalidOperationException("Configuração do download não encontrada.");
        await using var requestStream = File.OpenRead(requestPath);
        var payload = await JsonSerializer.DeserializeAsync<DownloadJobPayload>(requestStream, cancellationToken: ct)
            ?? throw new InvalidOperationException("Configuração do download inválida.");
        downloadProgress.Set(job.Id, new("starting", 1, null, null, null, null));
        var destination = downloadedVideos.PathFor(payload.VideoId);
        var destinationExisted = File.Exists(destination);
        var downloadTimer = PipelineTimings.Start();
        var source = await youtube.DownloadToFileAsync(payload.Url, payload.Quality, destination,
            p => downloadProgress.Set(job.Id, p), ct, payload.LiveFromStart);
        PipelineTimings.Record(job, "download", downloadTimer.Elapsed, destinationExisted ? "existing_destination" : null);
        if (!destinationExisted) await File.WriteAllTextAsync(Path.Combine(folder, "download-created-source"), source, ct);
        var validationTimer = PipelineTimings.Start();
        var probe = await media.ProbeAsync(source, ct);
        if (!probe.HasVideo) throw new InvalidOperationException("O arquivo baixado não contém uma trilha de vídeo válida.");
        PipelineTimings.Record(job, "validation", validationTimer.Elapsed);
        project.SourcePath = source; project.OriginalFileName = $"{payload.VideoId}.mp4";
        project.DurationSeconds = probe.DurationSeconds; project.Width = probe.Width; project.Height = probe.Height;
        project.Fps = probe.Fps; project.VideoCodec = probe.VideoCodec; project.AudioCodec = probe.AudioCodec;
        project.HasAudio = probe.HasAudio; project.FileSizeBytes = new FileInfo(source).Length;
        job.Progress = 99;
    }

    private async Task CleanupDownloadProjectAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        if (job.Kind != JobKinds.Download || job.ProjectId is null) return;
        var project = await db.Projects.FindAsync([job.ProjectId.Value], ct);
        if (project is not null && File.Exists(Path.Combine(paths.Project(job.ProjectId.Value), "download-created-source")))
        {
            try { downloadedVideos.DeleteIfManaged(project.SourcePath); }
            catch (Exception ex) { logger.LogWarning(ex, "Não foi possível limpar o vídeo incompleto em {Path}", project.SourcePath); }
        }
        if (project is not null) db.Projects.Remove(project);
        var folder = paths.Project(job.ProjectId.Value);
        if (Directory.Exists(folder))
        {
            try { Directory.Delete(folder, true); }
            catch (Exception ex) { logger.LogWarning(ex, "Não foi possível limpar o download incompleto em {Folder}", folder); }
        }
    }

    private static async Task UpdateAnalysisStatusAsync(
        AppDbContext db,
        Job job,
        string status,
        string? error,
        CancellationToken ct)
    {
        if (job.Kind != JobKinds.Analyze || job.AnalysisRunId is null) return;
        var run = await db.AnalysisRuns.FindAsync([job.AnalysisRunId.Value], ct);
        if (run is null) return;
        run.Status = status;
        run.ErrorMessage = error is null || error.Length <= 2000 ? error : error[..2000];
        run.CompletedAt = DateTimeOffset.UtcNow;
        run.UpdatedAt = DateTimeOffset.UtcNow;
    }
}

// The default preserves compatibility with download-request.json files queued
// before live-from-start support was introduced.
public sealed record DownloadJobPayload(string Url, string Quality, string VideoId, bool LiveFromStart = false);
