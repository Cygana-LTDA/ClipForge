namespace ClipForge.Api.Services.Jobs;

/// <summary>
/// What the kind of a job does not say about its turn of the machine (docs/index.html#agendador-regras). It only orders the
/// queue, picks the row of <c>job-resources.json</c> and corrects its memory: a request that cannot be read keeps the careful values, and the job
/// itself says what is wrong with it.
/// </summary>
/// <param name="EstimateS">Seconds it should take; null uses the median of the last runs of the row, which jobs of very
/// different lengths share.</param>
/// <param name="Preview">Something short the user waits for on the screen: it goes first.</param>
/// <param name="MachineRow">Another row than the one of its kind (<see cref="JobDemand.MachineRow"/>), when what was asked takes something else.</param>
/// <param name="RamMiB">Memory of this job, calculated from what was asked, before what the last ones really took corrects it
/// (<see cref="Scheduling.JobMemory"/>); null keeps the one of the row.</param>
/// <param name="CpuPercent">Of the machine, for a job that takes much more than the others of its kind; null keeps the one of the row.</param>
/// <param name="MemoryLabel">Which of the jobs of its kind it learns from, when they take different memory.</param>
/// <param name="Ready">The result is already kept: it takes no turn at all.</param>
public sealed record JobTurn(double? EstimateS = null, bool Preview = false, string? MachineRow = null, double? RamMiB = null,
    string? MemoryLabel = null, double? CpuPercent = null, bool Ready = false);
