using ClipForge.Api.Data;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services.Jobs;

/// <summary>
/// Everything <see cref="JobQueue"/> knows about a kind of job (docs/index.html#fila-tipos). The module that makes the job describes it and
/// registers the description beside its services; the queue only follows it, so a new kind changes neither the queue nor the gate.
/// </summary>
/// <param name="Kind">The name saved in the row: one of <see cref="JobKinds"/>, never renamed, because old databases have it.</param>
/// <param name="Lane">Null only for a kind that no longer runs (<see cref="Retired"/>).</param>
/// <param name="RunAsync">The work. The queue has already claimed the row, and writes how it ended.</param>
public sealed record JobDefinition(string Kind, JobLane? Lane, Func<AppDbContext, Job, CancellationToken, Task>? RunAsync)
{
    /// <summary>What it takes of the machine; null takes nothing, as a download, that only waits for the network.</summary>
    public JobDemand? Demand { get; init; }

    /// <summary>What this one job says of its turn, beyond its kind. Null for the kinds that say nothing.</summary>
    public Func<AppDbContext, Job, CancellationToken, Task<JobTurn>>? TurnAsync { get; init; }

    /// <summary>Something short that some of the jobs do before the work, in another lane and with another demand.</summary>
    public JobFirstStep? FirstStep { get; init; }

    /// <summary>
    /// What a job that was cancelled or failed leaves to clean: gets the row, the final status and the message. It runs in the transaction that
    /// writes that status, so it never acts on a job whose end somebody else decided. An application that closes does not call it: the job
    /// goes back to the queue, and starts again from what it left.
    /// </summary>
    public Func<AppDbContext, Job, string, string, CancellationToken, Task>? CleanupAsync { get; init; }

    /// <summary>What an earlier version of the program left wrong in the rows of the module, put right at the start, before any job is dispatched. It only
    /// changes the rows: the queue saves them.</summary>
    public Func<AppDbContext, CancellationToken, Task>? RecoverAsync { get; init; }

    /// <summary>The jobs that the work saved for after itself. Closing the application before they are dispatched loses nothing: every queued row is
    /// dispatched at the start.</summary>
    public Func<Guid, CancellationToken, Task<IReadOnlyList<Guid>>>? FollowUpsAsync { get; init; }

    /// <summary>The screen of the downloads still reads the progress of the ones that ended. The others leave it when they end.</summary>
    public bool KeepsOutcome { get; init; }

    /// <summary>
    /// The project of some jobs of the kind, by job. Who keeps the link knows where it is: in the row, in a table or in a file. A job whose project is
    /// gone is left out. A kind whose jobs are of no project says so with <see cref="JobProjects.None"/>; one that says nothing fails JobDefinitionTests.
    /// </summary>
    public FindJobProjects? ProjectsAsync { get; init; }

    /// <summary>Why a kind that no longer runs is not resumed. Its jobs, in old databases, are cancelled with this message at the start.</summary>
    public string? Retired { get; init; }
}

/// <summary>
/// Where jobs wait for each other, in the order they arrived. Kinds in one lane run one at a time, or as many as it has workers; different lanes
/// only meet at <see cref="HeavyWorkGate"/>. A module whose jobs wait for nobody else makes a lane of its own.
/// </summary>
/// <param name="Workers">Null for one.</param>
public sealed record JobLane(string Name, Func<JobQueueOptions, int>? Workers = null)
{
    // The lanes that more than one module shares.
    public static readonly JobLane Downloads = new("downloads", options => options.DownloadWorkers);
    public static readonly JobLane Renders = new("renders", options => options.RenderWorkers);
    public static readonly JobLane NarrativeRenders = new("narrative-renders");
}

/// <summary>How much of the internal slots of <see cref="HeavyWorkGate"/> a job takes.</summary>
public enum JobWeight
{
    /// <summary>One slot.</summary>
    Slot,
    /// <summary>One slot, only one of them at a time, ahead of everybody who waits.</summary>
    Speech,
    /// <summary>Every slot.</summary>
    Whole,
}

/// <param name="MachineRow">The row of <c>job-resources.json</c>.</param>
/// <param name="MemoryLabel">Jobs that share a row and take very different memory learn apart (docs/index.html#reserva-de-memoria): a remix of
/// 100 MiB must not lower what a clip of 1.8 GB reserves. Part of the keys of <c>job-memory.json</c>: a new name starts again.</param>
public sealed record JobDemand(JobWeight Weight, string MachineRow, string? MemoryLabel = null);

/// <summary>A step before the work, with a turn of its own, so that something short does not wait for, nor hold, the turn of something long.</summary>
/// <param name="Kind">What the ticket of the machine says while the step waits.</param>
/// <param name="Timing">The name of the step in the times of the job.</param>
/// <param name="WorkFollows">The job goes back to the queue after the step, for the turn of the work. False when the step is all there is.</param>
/// <param name="TurnAsync">The turn of the step, or null when this job has none, or none left.</param>
public sealed record JobFirstStep(string Kind, string Timing, JobLane Lane, JobDemand Demand, bool WorkFollows,
    Func<Job, CancellationToken, Task<JobTurn?>> TurnAsync, Func<Job, CancellationToken, Task> RunAsync);
