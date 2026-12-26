using System.Collections.Concurrent;
using System.Text.Json;
using System.Threading.Channels;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Radar;
using ClipForge.Api.Services.Timeline;
using ClipForge.Api.Services.VerticalAds;
using ClipForge.Api.Services.Motion;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Scheduling;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed class JobQueue(IDbContextFactory<AppDbContext> factory, AppPaths paths, MediaService media, TranscriptService transcripts,
    TranscriptRevisionService transcriptRevisions,
    YoutubeDownloadService youtube, DownloadedVideoStorage downloadedVideos,
    TranscriptionAudioCache audioCache, RenderValidationService renderValidation,
    DownloadProgressStore downloadProgress, IConfiguration configuration, ILogger<JobQueue> logger,
    NarrationService? narration = null, TimelineService? narrativeTimeline = null,
    VerticalAdMusicService? verticalAdMusic = null, MotionRendering? motion = null,
    SequenceReviewService? sequenceReview = null, AnimationRendering? animation = null,
    MachineScheduler? machineScheduler = null, Sources.SourcePiecesWriter? sourcePieces = null) : BackgroundService
{
    private readonly Channel<Guid> _intake = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = false });
    private readonly Channel<Guid> _downloads = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleWriter = true });
    private readonly Channel<Guid> _transcriptions = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleWriter = true });
    private readonly Channel<Guid> _narrations = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = true });
    private readonly Channel<Guid> _narrativeRenders = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = true });
    // One worker: remixes of the same workspace write into the same music/<track> folder of the Skill.
    private readonly Channel<Guid> _verticalAdMusic = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = true });
    private readonly Channel<Guid> _renders = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleWriter = true });
    private readonly Channel<Guid> _sequenceReviews = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = true });
    // One worker: an animation render takes every HeavyWorkGate slot, so a second one could only wait for the first.
    private readonly Channel<Guid> _animationRenders = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = true });
    // Lints asked on their own and the first step of a delivery: one browser at a time, apart from the renders so that a
    // short lint does not wait behind a long one (docs/index.html#animacao-lint).
    private readonly Channel<Guid> _animationLints = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = true });
    private readonly ConcurrentDictionary<Guid, CancellationTokenSource> _running = new();
    private readonly ConcurrentDictionary<Guid, byte> _scheduled = new();
    // Jobs waiting for their heavy-work (and machine) slots, so a cancel of the queued job can end the wait.
    private readonly ConcurrentDictionary<Guid, CancellationTokenSource> _waiting = new();
    private readonly JobQueueOptions _options = JobQueueOptions.From(configuration, machineScheduler?.Profile);
    // With the machine scheduler (registered by Program.cs) every heavy job also takes its machine slots, shared with
    // the ClipForge scripts (docs/index.html#agendador-regras); the internal slot count is capped by machine.json.
    private readonly HeavyWorkGate _heavyWork = new(JobQueueOptions.From(configuration, machineScheduler?.Profile).HeavyWorkSlots,
        machineScheduler);

    public bool Enqueue(Guid id)
    {
        if (!_scheduled.TryAdd(id, 0)) return false;
        if (_intake.Writer.TryWrite(id)) return true;
        _scheduled.TryRemove(id, out _);
        return false;
    }

    internal const string CancelledBeforeStartMessage = "Operação cancelada antes de iniciar.";
    internal const string CancelRequestedMessage = "Cancelamento solicitado.";
    internal const string CancelledByUserMessage = "Operação cancelada pelo usuário.";

    /// <summary>
    /// Cancels a job of any kind. Ownership of the Status column is decided by atomic conditional transitions, never
    /// by a read followed by a write: a queued job is cancelled only by <c>Queued → Cancelled WHERE Status = Queued</c>,
    /// which competes with the worker's <c>Queued → Running WHERE Status = Queued</c>; exactly one of them changes a
    /// row. When the worker won, the job is running and its terminal status belongs to the worker, so the cancel only
    /// signals the execution token (registered by the worker before it claims) and records the request.
    /// </summary>
    public async Task<Job?> CancelAsync(Guid id, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var current = await db.Jobs.AsNoTracking().FirstOrDefaultAsync(j => j.Id == id, ct);
        if (current is null || IsTerminal(current.Status)) return current;
        if (current.Status == JobStatus.Queued && await TryCancelQueuedAsync(db, id, ct) is { } cancelled) return cancelled;

        // Running (or the worker claimed it after our read). The message is written only while the job is still
        // running, so it can never land on a job that already finished.
        if (_running.TryGetValue(id, out var cancellation))
        {
            await db.Jobs.Where(j => j.Id == id && j.Status == JobStatus.Running)
                .ExecuteUpdateAsync(set => set.SetProperty(j => j.ErrorMessage, CancelRequestedMessage), ct);
            cancellation.Cancel();
        }
        var after = await db.Jobs.AsNoTracking().FirstOrDefaultAsync(j => j.Id == id, ct);
        // A delivery goes back to the queue between its lint and its render (RequeueAsync), maybe after the first read above.
        // The worker looks at the signal after that transition, and this looks at the row after the signal: one of them cancels.
        return after?.Status == JobStatus.Queued ? await TryCancelQueuedAsync(db, id, ct) ?? after : after;
    }

    private async Task<Job?> TryCancelQueuedAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var now = DateTimeOffset.UtcNow;
        // The conditional update is the decision; the cleanup and the analysis status commit with it or not at all.
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        var won = await db.Jobs.Where(j => j.Id == id && j.Status == JobStatus.Queued)
            .ExecuteUpdateAsync(set => set
                .SetProperty(j => j.Status, JobStatus.Cancelled)
                .SetProperty(j => j.ErrorMessage, CancelledBeforeStartMessage)
                .SetProperty(j => j.CompletedAt, now), ct);
        if (won == 0) return null; // the worker claimed it first; disposing the transaction rolls back nothing
        var job = await db.Jobs.SingleAsync(j => j.Id == id, ct);
        PipelineTimings.Record(job, "queue_wait", now - job.CreatedAt, "cancelled_before_start");
        await CleanupDownloadProjectAsync(db, job, ct);
        CleanupAudioDownload(job);
        if (sequenceReview is not null) await sequenceReview.DiscardPiecesAsync(db, job, ct);
        await UpdateAnalysisStatusAsync(db, job, AnalysisStatuses.Cancelled, job.ErrorMessage, ct);
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        if (JobKinds.IsDownload(job.Kind)) downloadProgress.Set(id, new("cancelled", job.Progress, null, null, null, null));
        else downloadProgress.Remove(id);
        // A worker may already hold the job (slot taken, token registered) without having claimed it. Its claim will
        // find no Queued row; the signal also stops anything it does before trying.
        if (_running.TryGetValue(id, out var worker)) worker.Cancel();
        // A worker still waiting for its heavy-work and machine slots gives up the wait (ProcessAsync).
        if (_waiting.TryGetValue(id, out var waiter))
        {
            try { waiter.Cancel(); }
            catch (ObjectDisposedException) { } // the wait ended between the lookup and the signal
        }
        return job;
    }

    private static bool IsTerminal(string status) => status is JobStatus.Completed or JobStatus.Failed or JobStatus.Cancelled;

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
        workers.Add(ConsumeAsync(_verticalAdMusic.Reader, stoppingToken));
        workers.Add(ConsumeAsync(_sequenceReviews.Reader, stoppingToken));
        workers.Add(ConsumeAsync(_animationRenders.Reader, stoppingToken));
        workers.Add(ConsumeAsync(_animationLints.Reader, stoppingToken));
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
                JobKinds.Download or JobKinds.DownloadAudio or JobKinds.DownloadReference => _downloads.Writer,
                JobKinds.Transcribe => _transcriptions.Writer,
                // Same single consumer as the narration jobs: the Whisper pass queued by a narration job starts only
                // after that job (and its TTS process) finished.
                JobKinds.Narrate or JobKinds.NarrationTranscribe or JobKinds.NarrationTest or JobKinds.NarrationTestTranscribe
                    => _narrations.Writer,
                JobKinds.NarrativeRender or JobKinds.MotionRender => _narrativeRenders.Writer,
                JobKinds.VerticalAdMusic => _verticalAdMusic.Writer,
                JobKinds.SequenceReview => _sequenceReviews.Writer,
                JobKinds.AnimationRender when await LintTurnAsync(job, ct) is null => _animationRenders.Writer,
                JobKinds.AnimationRender or JobKinds.AnimationLint => _animationLints.Writer,
                JobKinds.Render or JobKinds.SourcePieces => _renders.Writer,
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
        // A delivery whose lint is still to run takes the small turn of a lint first, and comes back for the turn of the
        // render, so one browser never keeps the whole machine. A lint another job already did takes no turn at all.
        var lint = await LintTurnAsync(initialJob, stoppingToken);
        var turn = lint is null ? initialJob.Kind : JobKinds.AnimationLint;
        var asked = lint is not null ? new JobTurn(lint.EstimateS) : await JobTurn.ReadAsync(initialDb, initialJob, animation, configuration,
            stoppingToken);
        // A queued job cancelled while it waits for its slot stops waiting at once. Before the machine scheduler the
        // wait only delayed other API jobs and ended in a failed claim; now the waiting job also holds a ticket in the
        // machine queue, and the strict order makes the scripts behind it wait too (docs/index.html#agendador-regras).
        // The job row is already Cancelled by TryCancelQueuedAsync, so leaving here is the whole outcome.
        IDisposable resource;
        using (var waiting = CancellationTokenSource.CreateLinkedTokenSource(stoppingToken))
        {
            _waiting[id] = waiting;
            try
            {
                resource = lint is { Cached: true } ? NoTurn.Instance
                    : await _heavyWork.AcquireAsync(turn, waiting.Token, JobWaitReasons.Describe(turn, id), asked);
            }
            catch (OperationCanceledException) when (!stoppingToken.IsCancellationRequested)
            {
                _scheduled.TryRemove(id, out _);
                return;
            }
            finally
            {
                _waiting.TryRemove(id, out _);
            }
        }
        using var lease = resource;
        // A long render on a profile with longJobPriority belowNormal: every process this job starts (FFmpeg, the
        // animation renderer, music.py) runs «abaixo do normal». The AsyncLocal flag stays inside this job's flow.
        JobProcessPriority.BelowNormal = resource is HeavyWorkLease { LowerProcessPriority: true };
        // Set for every job, so that one without a turn never counts in the meter of another.
        var machine = (resource as HeavyWorkLease)?.Machine;
        JobMemoryMeter.Current = machine?.Meter;
        using var cancellation = new CancellationTokenSource();
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(stoppingToken, cancellation.Token);
        // The token is registered BEFORE the claim: a cancel that loses the Queued race (the job is already Running)
        // must always find a token to signal.
        if (!_running.TryAdd(id, cancellation))
        {
            _scheduled.TryRemove(id, out _);
            return;
        }
        var again = false;
        try
        {
            await OnStageAsync(JobQueueStage.BeforeClaim, id);
            if (!await TryClaimAsync(id, stoppingToken)) return; // cancelled (or claimed elsewhere) while waiting
            await OnStageAsync(JobQueueStage.AfterClaim, id);
            await using var db = await factory.CreateDbContextAsync(stoppingToken);
            var job = await db.Jobs.SingleAsync(j => j.Id == id, stoppingToken);
            again = await RunClaimedAsync(db, job, lint is not null, machine, cancellation, linked.Token, stoppingToken);
            if (again && cancellation.IsCancellationRequested) await CancelAsync(id, CancellationToken.None);
        }
        finally
        {
            _running.TryRemove(id, out _);
            _scheduled.TryRemove(id, out _);
            await OnStageAsync(JobQueueStage.Finished, id);
        }
        if (again) Enqueue(id);
    }

    /// <summary>The lint this animation job runs before anything else, or null when it has none (left).</summary>
    private async Task<AnimationLintTurn?> LintTurnAsync(Job job, CancellationToken ct) =>
        animation is not null && job.Kind is JobKinds.AnimationRender or JobKinds.AnimationLint ? await animation!.LintTurnAsync(job.Id, ct) : null;

    /// <summary>Atomic <c>Queued → Running</c>. Exactly one of this and <see cref="TryCancelQueuedAsync"/> wins.</summary>
    private async Task<bool> TryClaimAsync(Guid id, CancellationToken stoppingToken)
    {
        var now = DateTimeOffset.UtcNow;
        await using var db = await factory.CreateDbContextAsync(stoppingToken);
        return await db.Jobs.Where(j => j.Id == id && j.Status == JobStatus.Queued)
            .ExecuteUpdateAsync(set => set
                .SetProperty(j => j.Status, JobStatus.Running)
                .SetProperty(j => j.StartedAt, now)
                .SetProperty(j => j.CompletedAt, (DateTimeOffset?)null)
                .SetProperty(j => j.Progress, 5)
                .SetProperty(j => j.ErrorMessage, (string?)null), stoppingToken) == 1;
    }

    /// <summary>Runs the work of a claimed job. True when the job went back to the queue for its next step.</summary>
    private async Task<bool> RunClaimedAsync(AppDbContext db, Job job, bool lintStep, MachineLease? machine, CancellationTokenSource cancellation,
        CancellationToken ct, CancellationToken stoppingToken)
    {
        try
        {
            PipelineTimings.Record(job, "queue_wait", job.StartedAt!.Value - job.CreatedAt);
            await db.SaveChangesAsync(ct);
            if (job.Kind == JobKinds.Transcribe) await ProcessTranscriptionAsync(db, job, ct);
            else if (job.Kind == JobKinds.Narrate && narration is not null) await narration.ProcessJobAsync(job.Id, ct);
            else if (job.Kind == JobKinds.NarrationTranscribe && narration is not null)
                await narration.ProcessTranscriptionJobAsync(job.Id, ct);
            else if (job.Kind == JobKinds.NarrationTest && narration is not null) await narration.ProcessTestJobAsync(job.Id, ct);
            else if (job.Kind == JobKinds.NarrationTestTranscribe && narration is not null)
                await narration.ProcessTestTranscriptionJobAsync(job.Id, ct);
            else if (job.Kind == JobKinds.NarrativeRender && narrativeTimeline is not null) await narrativeTimeline.ProcessJobAsync(job.Id, ct);
            else if (job.Kind == JobKinds.MotionRender && motion is not null) await motion.ProcessAsync(job.Id, ct);
            else if (lintStep && animation is not null)
            {
                var timer = PipelineTimings.Start();
                await animation.ProcessLintAsync(job.Id, ct);
                machine?.WorkCompleted();
                PipelineTimings.Record(job, "lint", timer.Elapsed);
                await db.SaveChangesAsync(CancellationToken.None);
                if (job.Kind == JobKinds.AnimationRender) return await RequeueAsync(db, job.Id);
            }
            else if (job.Kind is JobKinds.AnimationRender or JobKinds.AnimationLint && animation is not null) await animation.ProcessAsync(job.Id, ct);
            else if (job.Kind == JobKinds.VerticalAdMusic && verticalAdMusic is not null) await verticalAdMusic.ProcessJobAsync(job.Id, ct);
            else if (job.Kind == JobKinds.SequenceReview && sequenceReview is not null) await sequenceReview.ProcessAsync(db, job, ct);
            else if (job.Kind == JobKinds.SourcePieces && sourcePieces is not null) await sourcePieces.ProcessAsync(db, job, ct);
            else if (job.Kind == JobKinds.Render) await ProcessRenderAsync(db, job, ct);
            else if (job.Kind == JobKinds.Download) await ProcessDownloadAsync(db, job, ct);
            else if (job.Kind == JobKinds.DownloadAudio) await ProcessAudioDownloadAsync(job, ct);
            else if (job.Kind == JobKinds.DownloadReference) await ProcessReferenceDownloadAsync(job, ct);
            else throw new InvalidOperationException($"Tipo de job desconhecido: {job.Kind}");
            machine?.WorkCompleted();
            // Once the external work and any atomic promotion have committed, a late cancellation must not turn a
            // completed result into a cancelled job. A cancel request recorded meanwhile ("Cancelamento solicitado.")
            // is cleared: the job did complete.
            job.Progress = 100;
            if (await FinishAsync(db, job, JobStatus.Completed, null))
            {
                if (JobKinds.IsDownload(job.Kind)) downloadProgress.Set(job.Id, new("completed", 100, null, null, null, null));
                else downloadProgress.Remove(job.Id);
                // The transcription job was persisted with the published revision; dispatch it now. A crash before this
                // line is covered by StartAsync, which re-enqueues every queued job.
                if (job.Kind == JobKinds.Narrate && narration is not null)
                    foreach (var followUp in await narration.QueuedTranscriptionJobsAsync(job.Id, CancellationToken.None))
                        Enqueue(followUp);
                if (job.Kind == JobKinds.NarrationTest && narration is not null
                    && await narration.QueuedTestTranscriptionJobAsync(job.Id, CancellationToken.None) is { } testPass)
                    Enqueue(testPass);
            }
        }
        catch (OperationCanceledException) when (cancellation.IsCancellationRequested)
        {
            await FinishAsync(db, job, JobStatus.Cancelled, CancelledByUserMessage, async () =>
            {
                await CleanupDownloadProjectAsync(db, job, CancellationToken.None);
                CleanupAudioDownload(job);
                if (sequenceReview is not null) await sequenceReview.DiscardPiecesAsync(db, job, CancellationToken.None);
                await UpdateAnalysisStatusAsync(db, job, AnalysisStatuses.Cancelled, CancelledByUserMessage, CancellationToken.None);
            });
            if (JobKinds.IsDownload(job.Kind)) downloadProgress.Set(job.Id, new("cancelled", job.Progress, null, null, null, null));
            else downloadProgress.Remove(job.Id);
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            logger.LogError(ex, "Job {JobId} falhou", job.Id);
            await FinishAsync(db, job, JobStatus.Failed, ex.Message, async () =>
            {
                if (job.ClipId is not null)
                {
                    var clip = await db.Clips.FindAsync([job.ClipId.Value], CancellationToken.None);
                    if (clip is not null && clip.CurrentEditRevisionId == job.EditRevisionId)
                    {
                        clip.Status = "failed";
                        clip.ErrorMessage = ex.Message;
                    }
                }
                await CleanupDownloadProjectAsync(db, job, CancellationToken.None);
                CleanupAudioDownload(job);
                await UpdateAnalysisStatusAsync(db, job, AnalysisStatuses.Failed, ex.Message, CancellationToken.None);
            });
            if (JobKinds.IsDownload(job.Kind)) downloadProgress.Set(job.Id, new("failed", job.Progress, null, null, null, null));
            else downloadProgress.Remove(job.Id);
        }
        return false;
    }

    /// <summary>
    /// <c>Running → Queued</c> of a delivery whose lint passed: the render waits for its own turn, with the job visible and
    /// cancellable as any queued one, and a restart in between finds the lint done. False when the job is no longer running.
    /// </summary>
    private static async Task<bool> RequeueAsync(AppDbContext db, Guid id) =>
        await db.Jobs.Where(j => j.Id == id && j.Status == JobStatus.Running)
            .ExecuteUpdateAsync(set => set
                .SetProperty(j => j.Status, JobStatus.Queued)
                .SetProperty(j => j.StartedAt, (DateTimeOffset?)null)
                .SetProperty(j => j.Progress, 0)
                .SetProperty(j => j.ErrorMessage, (string?)null), CancellationToken.None) == 1;

    private sealed class NoTurn : IDisposable
    {
        public static readonly NoTurn Instance = new();
        public void Dispose() { }
    }

    /// <summary>
    /// Writes a terminal status only while this worker still owns the job (<c>Status = Running</c>), through a
    /// conditional update instead of last-writer-wins. Side effects of the outcome (<paramref name="effects"/>: clip
    /// state, download cleanup, analysis run) and the work's other tracked changes commit in the same transaction, so
    /// they never apply to a job whose status someone else decided. Returns false (and writes nothing) when the job
    /// is no longer running.
    /// </summary>
    private async Task<bool> FinishAsync(AppDbContext db, Job job, string status, string? error, Func<Task>? effects = null)
    {
        var completedAt = DateTimeOffset.UtcNow;
        await using var transaction = await db.Database.BeginTransactionAsync(CancellationToken.None);
        var owned = await db.Jobs.Where(j => j.Id == job.Id && j.Status == JobStatus.Running)
            .ExecuteUpdateAsync(set => set
                .SetProperty(j => j.Status, status)
                .SetProperty(j => j.ErrorMessage, error)
                .SetProperty(j => j.CompletedAt, completedAt), CancellationToken.None);
        if (owned == 0)
        {
            db.ChangeTracker.Clear();
            logger.LogWarning("Job {JobId} já não estava em execução; o resultado {Status} foi descartado.", job.Id, status);
            return false;
        }
        // Mirror the committed values on the tracked entity so SaveChanges cannot write stale ones back.
        job.Status = status;
        job.ErrorMessage = error;
        job.CompletedAt = completedAt;
        if (effects is not null) await effects();
        await db.SaveChangesAsync(CancellationToken.None);
        await transaction.CommitAsync(CancellationToken.None);
        return true;
    }

    /// <summary>
    /// Test seam for deterministic ordering of the worker against <see cref="CancelAsync"/>. Null in production; a
    /// test may block on a stage to force one interleaving of the claim race.
    /// </summary>
    internal Func<JobQueueStage, Guid, Task>? StageHook { get; set; }

    private Task OnStageAsync(JobQueueStage stage, Guid id) => StageHook?.Invoke(stage, id) ?? Task.CompletedTask;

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
        Sources.KeptSource.Of(clip.Project)?.Require((decimal)start, (decimal)end);
        var renderTimer = PipelineTimings.Start();
        var picture = await media.ReadPictureAsync(clip.Project.SourcePath, start, end, appearance, ct);
        if (edit is null)
            await media.RenderVerticalAsync(clip.Project.SourcePath, temporaryOutput, clip.StartSeconds, clip.EndSeconds, ass, ct, appearance, picture);
        else
            await media.RenderEditAsync(clip.Project.SourcePath, temporaryOutput, edit, ass, clip.Project.HasAudio, ct, picture);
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
            p => downloadProgress.Set(job.Id, p), ct, payload.LiveFromStart, section: payload.Section);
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

    private async Task ProcessAudioDownloadAsync(Job job, CancellationToken ct)
    {
        var payload = await AudioDownloadPayload.ReadAsync(paths, job.Id, ct)
            ?? throw new InvalidOperationException("Configuração do download de áudio não encontrada ou inválida.");
        downloadProgress.Set(job.Id, new("starting", 1, null, null, null, null));
        var timer = PipelineTimings.Start();
        var source = await youtube.DownloadAudioToFileAsync(payload.Url, AudioDownloadPayload.OutputPath(paths, job.Id),
            job.Id, progress => downloadProgress.Set(job.Id, progress), ct, payload.LiveFromStart);
        PipelineTimings.Record(job, "download", timer.Elapsed);

        timer = PipelineTimings.Start();
        var probe = await media.ProbeAsync(source, ct);
        if (probe.HasVideo || !probe.HasAudio || probe.AudioCodec != "mp3" || probe.DurationSeconds <= 0)
            throw new InvalidOperationException("O arquivo baixado não contém um MP3 de áudio válido.");
        PipelineTimings.Record(job, "validation", timer.Elapsed);
    }

    private async Task ProcessReferenceDownloadAsync(Job job, CancellationToken ct)
    {
        var payload = await RadarReferencePayload.ReadAsync(paths, job.Id, ct);
        var file = payload.MediaPath(paths);
        var isAudio = payload.Format == DownloadFormats.Audio;
        downloadProgress.Set(job.Id, new("starting", 1, null, null, null, null));
        try
        {
            var timer = PipelineTimings.Start();
            var source = isAudio
                ? await youtube.DownloadAudioToFileAsync(payload.Url, file, job.Id, status => downloadProgress.Set(job.Id, status), ct)
                : await youtube.DownloadToFileAsync(payload.Url, payload.Quality!, file, status => downloadProgress.Set(job.Id, status), ct,
                    stagingKey: $"reference-{job.Id:N}");
            PipelineTimings.Record(job, "download", timer.Elapsed);
            timer = PipelineTimings.Start();
            var probe = await media.ProbeAsync(source, ct);
            if (probe.DurationSeconds <= 0 || (isAudio ? probe.HasVideo || !probe.HasAudio || probe.AudioCodec != "mp3" : !probe.HasVideo))
                throw new InvalidDataException("O arquivo recebido não corresponde ao formato de referência solicitado.");
            PipelineTimings.Record(job, "validation", timer.Elapsed);
        }
        catch
        {
            try
            {
                File.Delete(file);
                if (!isAudio) File.Delete(Path.ChangeExtension(file, ".info.json"));
            }
            catch (IOException error) { logger.LogWarning(error, "Não foi possível limpar a referência incompleta {JobId}", job.Id); }
            throw;
        }
    }

    private void CleanupAudioDownload(Job job)
    {
        if (job.Kind != JobKinds.DownloadAudio) return;
        try { File.Delete(AudioDownloadPayload.OutputPath(paths, job.Id)); }
        catch (Exception ex) { logger.LogWarning(ex, "Não foi possível limpar o MP3 incompleto do job {JobId}", job.Id); }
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

/// <summary>Points of <see cref="JobQueue"/>'s worker exposed to tests through <c>StageHook</c>.</summary>
internal enum JobQueueStage
{
    /// <summary>The worker holds a resource slot and registered its cancellation token, but has not claimed the job.</summary>
    BeforeClaim,
    /// <summary>The worker claimed the job (Queued → Running) and is about to start the work.</summary>
    AfterClaim,
    /// <summary>The worker released the job (whatever the outcome).</summary>
    Finished,
}

// The default preserves compatibility with download-request.json files queued
// before live-from-start and interval support were introduced.
public sealed record DownloadJobPayload(string Url, string Quality, string VideoId, bool LiveFromStart = false, DownloadSection? Section = null);
