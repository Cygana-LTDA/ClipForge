using System.Collections.Concurrent;
using System.Threading.Channels;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Scheduling;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Jobs;

/// <summary>
/// Dispatches, resumes, cancels and ends the jobs of every kind (docs/index.html#fila-tipos). What a kind does, where it waits, what it takes of
/// the machine and what it leaves to clean is in its <see cref="JobDefinition"/>: no kind is named here.
/// </summary>
public sealed class JobQueue(IDbContextFactory<AppDbContext> factory, IEnumerable<JobDefinition> definitions, DownloadProgressStore downloadProgress,
    IConfiguration configuration, ILogger<JobQueue> logger, MachineScheduler? machineScheduler = null) : BackgroundService
{
    private readonly Channel<Guid> _intake = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true, SingleWriter = false });
    // Two descriptions of one kind stop the start of the program: which of them would run is not a choice of the queue.
    private readonly Dictionary<string, JobDefinition> _definitions = definitions.ToDictionary(definition => definition.Kind, StringComparer.Ordinal);
    private readonly Dictionary<JobLane, Channel<Guid>> _lanes = definitions.SelectMany(definition => new[] { definition.Lane, definition.FirstStep?.Lane })
        .OfType<JobLane>().Distinct().ToDictionary(lane => lane, _ => Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleWriter = true }));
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
        var definition = Definition(job);
        if (definition?.CleanupAsync is { } cleanup) await cleanup(db, job, JobStatus.Cancelled, CancelledBeforeStartMessage, ct);
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        ShowOutcome(definition, job, "cancelled");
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

    /// <summary>Null for a kind that this version does not know, as one that a newer version left in the database.</summary>
    private JobDefinition? Definition(Job job) => _definitions.GetValueOrDefault(job.Kind);

    private void ShowOutcome(JobDefinition? definition, Job job, string stage)
    {
        if (definition is { KeepsOutcome: true }) downloadProgress.Set(job.Id, new(stage, job.Progress, null, null, null, null));
        else downloadProgress.Remove(job.Id);
    }

    private static bool IsTerminal(string status) => status is JobStatus.Completed or JobStatus.Failed or JobStatus.Cancelled;

    public override async Task StartAsync(CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var unfinished = await db.Jobs.Where(j => j.Status == JobStatus.Queued || j.Status == JobStatus.Running).ToListAsync(ct);
        foreach (var job in unfinished)
        {
            if (Definition(job) is not { Retired: { } reason } definition) continue;
            job.Status = JobStatus.Cancelled;
            job.ErrorMessage = reason;
            job.CompletedAt = DateTimeOffset.UtcNow;
            if (definition.CleanupAsync is { } cleanup) await cleanup(db, job, JobStatus.Cancelled, reason, ct);
        }
        // A kind that this version does not know goes back to the queue too, and stays there for the version that knows it.
        foreach (var job in unfinished.Where(job => job.Status == JobStatus.Running))
        {
            job.Status = JobStatus.Queued;
            job.StartedAt = null;
            job.CompletedAt = null;
            job.ErrorMessage = "Recuperado após interrupção da aplicação.";
        }
        foreach (var definition in _definitions.Values)
            if (definition.RecoverAsync is { } recover) await recover(db, ct);
        await db.SaveChangesAsync(ct);
        var queued = await db.Jobs.Where(j => j.Status == JobStatus.Queued).ToListAsync(ct);
        foreach (var id in queued.OrderBy(j => j.CreatedAt).Select(j => j.Id)) Enqueue(id);
        await base.StartAsync(ct);
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var workers = new List<Task>
        {
            DispatchAsync(stoppingToken)
        };
        foreach (var (lane, channel) in _lanes)
            workers.AddRange(Enumerable.Range(0, lane.Workers?.Invoke(_options) ?? 1).Select(_ => ConsumeAsync(channel.Reader, stoppingToken)));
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
            var definition = Definition(job);
            var lane = definition?.FirstStep is { } step && step.Lane != definition.Lane && await step.TurnAsync(job, ct) is not null
                ? step.Lane : definition?.Lane;
            if (lane is null)
            {
                _scheduled.TryRemove(id, out _);
                logger.LogWarning("Job {JobId} de tipo desconhecido {Kind} não foi encaminhado.", id, job.Kind);
                continue;
            }
            await _lanes[lane].Writer.WriteAsync(id, ct);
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
        var definition = _definitions[initialJob.Kind];     // the dispatcher only lets through what is described
        var step = definition.FirstStep is { } first && await first.TurnAsync(initialJob, stoppingToken) is { } stepTurn ? (Does: first, Turn: stepTurn) : default;
        var (kind, demand) = step.Does is null ? (definition.Kind, definition.Demand) : (step.Does.Kind, step.Does.Demand);
        var asked = step.Turn ?? (definition.TurnAsync is { } read ? await read(initialDb, initialJob, stoppingToken) : new());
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
                resource = await _heavyWork.AcquireAsync(asked.Ready ? null : demand, waiting.Token, JobWaitReasons.Describe(kind, id), asked);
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
            again = await RunClaimedAsync(db, job, definition, step.Does, machine, cancellation, linked.Token, stoppingToken);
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
    private async Task<bool> RunClaimedAsync(AppDbContext db, Job job, JobDefinition definition, JobFirstStep? step, MachineLease? machine,
        CancellationTokenSource cancellation, CancellationToken ct, CancellationToken stoppingToken)
    {
        try
        {
            PipelineTimings.Record(job, "queue_wait", job.StartedAt!.Value - job.CreatedAt);
            await db.SaveChangesAsync(ct);
            if (step is not null)
            {
                var timer = PipelineTimings.Start();
                await step.RunAsync(job, ct);
                machine?.WorkCompleted();
                PipelineTimings.Record(job, step.Timing, timer.Elapsed);
                await db.SaveChangesAsync(CancellationToken.None);
                if (step.WorkFollows) return await RequeueAsync(db, job.Id);
            }
            else await definition.RunAsync!(db, job, ct);       // null only without a lane, and those are not dispatched
            machine?.WorkCompleted();
            // Once the external work and any atomic promotion have committed, a late cancellation must not turn a
            // completed result into a cancelled job. A cancel request recorded meanwhile ("Cancelamento solicitado.")
            // is cleared: the job did complete.
            job.Progress = 100;
            if (await FinishAsync(db, job, JobStatus.Completed, null))
            {
                ShowOutcome(definition, job, "completed");
                // The next jobs were persisted with the result of this one; dispatch them now. A crash before this
                // line is covered by StartAsync, which re-enqueues every queued job.
                if (definition.FollowUpsAsync is { } followUps)
                    foreach (var followUp in await followUps(job.Id, CancellationToken.None)) Enqueue(followUp);
            }
        }
        catch (OperationCanceledException) when (cancellation.IsCancellationRequested)
        {
            await FinishAsync(db, job, JobStatus.Cancelled, CancelledByUserMessage, definition.CleanupAsync);
            ShowOutcome(definition, job, "cancelled");
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            logger.LogError(ex, "Job {JobId} falhou", job.Id);
            await FinishAsync(db, job, JobStatus.Failed, ex.Message, definition.CleanupAsync);
            ShowOutcome(definition, job, "failed");
        }
        return false;
    }

    /// <summary>
    /// <c>Running → Queued</c> after a first step, as a delivery whose lint passed: the work waits for its own turn, with the job visible and
    /// cancellable as any queued one, and a restart in between finds the step done. False when the job is no longer running.
    /// </summary>
    private static async Task<bool> RequeueAsync(AppDbContext db, Guid id) =>
        await db.Jobs.Where(j => j.Id == id && j.Status == JobStatus.Running)
            .ExecuteUpdateAsync(set => set
                .SetProperty(j => j.Status, JobStatus.Queued)
                .SetProperty(j => j.StartedAt, (DateTimeOffset?)null)
                .SetProperty(j => j.Progress, 0)
                .SetProperty(j => j.ErrorMessage, (string?)null), CancellationToken.None) == 1;

    /// <summary>
    /// Writes a terminal status only while this worker still owns the job (<c>Status = Running</c>), through a
    /// conditional update instead of last-writer-wins. Side effects of the outcome
    /// (<paramref name="cleanup"/>, <see cref="JobDefinition.CleanupAsync"/>) and the work's other tracked changes commit in the same transaction, so
    /// they never apply to a job whose status someone else decided. Returns false (and writes nothing) when the job
    /// is no longer running.
    /// </summary>
    private async Task<bool> FinishAsync(AppDbContext db, Job job, string status, string? error,
        Func<AppDbContext, Job, string, string, CancellationToken, Task>? cleanup = null)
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
        if (cleanup is not null) await cleanup(db, job, status, error ?? "", CancellationToken.None);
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
