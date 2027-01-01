using ClipForge.Api.Models;

namespace ClipForge.Api.Services.Animation;

/// <summary>The jobs of the animation engine in the queue (docs/index.html#animacao-lint-fila).</summary>
internal static class AnimationJobs
{
    // One worker: a render takes every slot of HeavyWorkGate, so a second one could only wait for the first.
    private static readonly JobLane Renders = new("animation-renders");
    // Lints asked on their own and the first step of a delivery: one browser at a time, apart from the renders so that a
    // short lint does not wait behind a long one.
    private static readonly JobLane Lints = new("animation-lints");
    private static readonly JobDemand LintDemand = new(JobWeight.Slot, "animation-lint");

    internal static JobDefinition Render(AnimationRendering animation) => new(JobKinds.AnimationRender, Renders, (_, job, ct) => animation.ProcessAsync(job.Id, ct))
    {
        Demand = new(JobWeight.Whole, "animation-render"),
        TurnAsync = async (_, job, ct) => new(await animation.RenderEstimateAsync(job.Id, ct)),
        // A delivery whose lint is still to run takes the small turn of a lint first, and comes back for the turn of the
        // render, so one browser never keeps the whole machine.
        FirstStep = LintStep(animation, workFollows: true),
        ProjectsAsync = JobProjects.InFiles(animation.ProjectOfAsync),
    };

    internal static JobDefinition Lint(AnimationRendering animation) => new(JobKinds.AnimationLint, Lints, (_, job, ct) => animation.ProcessAsync(job.Id, ct))
    {
        Demand = LintDemand,
        FirstStep = LintStep(animation, workFollows: false),
        ProjectsAsync = JobProjects.InFiles(animation.ProjectOfAsync),
    };

    private static JobFirstStep LintStep(AnimationRendering animation, bool workFollows) => new(JobKinds.AnimationLint, "lint", Lints, LintDemand, workFollows,
        // A lint another job already did takes no turn at all.
        async (job, ct) => await animation.LintTurnAsync(job.Id, ct) is { } lint ? new(lint.EstimateS, Ready: lint.Cached) : null,
        (job, ct) => animation.ProcessLintAsync(job.Id, ct));
}
