using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Models;
using ClipForge.Core.Animation;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Animation;

/// <summary>
/// The layout lint of a saved revision (docs/index.html#animacao-lint): what the renderer's <c>lint</c> profile measured,
/// after the Core validated the file. <see cref="Blocking"/> says whether a delivery render would be refused.
/// </summary>
public sealed record AnimationLintReport(
    Guid ProjectId, Guid RevisionId, string DocumentSha256, bool Blocking, int Errors, int Warnings, IReadOnlyList<AnimationIssue> Issues,
    int LayoutFrames, int MotionFrames, string? CaptureMethod, JsonNode? Environment, DateTimeOffset LintedAt);

/// <summary>The lint a queued job runs before anything else: whether the result already exists, and how long it should take.</summary>
internal sealed record AnimationLintTurn(bool Cached, double? EstimateS);

/// <summary>A delivery render was refused because the revision's lint has errors (422 with the issues).</summary>
public sealed class AnimationLintBlockedException(AnimationLintReport report)
    : Exception($"O lint da revisão tem {report.Errors} erro(s); o render de entrega fica bloqueado até corrigi-los.")
{
    /// <summary>The same code in the 422 of a request and in the failure of the job that linted first.</summary>
    public const string Code = "animation.lint_blocking";
    public AnimationLintReport Report { get; } = report;
}

public sealed partial class AnimationRendering
{
    /// <summary>A 180 s document is ~5400 quarter-size captures plus ~600 full-size ones; generous on purpose. Longer ones: <see cref="LongLimit"/>.</summary>
    internal static readonly TimeSpan LintTimeout = TimeSpan.FromMinutes(20);
    private const int MaxLintFileBytes = 8 * 1024 * 1024;

    /// <summary>
    /// The cached lint of a revision, or the job that makes it. Idempotent like <see cref="CreateAsync"/>: a queued or running
    /// lint of the revision is returned as is. The job is saved before it is dispatched, runs in its turn of the machine
    /// (<see cref="JobKinds.AnimationLint"/>) and ends with the result in the cache, where asking again finds it.
    /// </summary>
    public async Task<(AnimationLintReport? Report, Job? Job)> RequestLintAsync(Guid projectId, Guid revisionId, CancellationToken ct)
    {
        var revision = await store.LoadValidatedAsync(projectId, revisionId, ct);
        if (await ReadLintCacheAsync(LintCachePath(revision), revision, ct) is { } cached) return (cached, null);
        // What cannot run is refused now, not after the wait: assets, disk and machine (nothing written).
        RenderAssets(revision, revision.Composition, AnimationRenderProfiles.Lint, null, null);
        RequireLintDiskSpace(revision, store.RendersRoot, FreeBytes);
        await tools.ResolveAsync(ct);
        await _requests.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var pointer = store.RenderPointer(projectId, revisionId, AnimationRenderProfiles.Lint);
            if (await AnimationStore.ReadAsync<AnimationRenderPointer>(pointer, ct) is { } previous &&
                await db.Jobs.AsNoTracking().FirstOrDefaultAsync(job => job.Id == previous.JobId && job.Kind == JobKinds.AnimationLint, ct) is
                    { Status: JobStatus.Queued or JobStatus.Running } existing)
                return (null, existing);
            var next = Job.Create(JobKinds.AnimationLint);
            // Same ordering as CreateAsync: files and pointer first, then the job row.
            await AnimationStore.WriteAsync(Request(next.Id),
                new AnimationRenderRequest(projectId, revisionId, AnimationRenderProfiles.Lint, DateTimeOffset.UtcNow), ct);
            await AnimationStore.WriteAsync(pointer, new AnimationRenderPointer(next.Id), ct);
            db.Jobs.Add(next);
            await db.SaveChangesAsync(ct);
            return (null, next);
        }
        finally { _requests.Release(); }
    }

    /// <summary>
    /// The lint a queued job still has to run, or null: every lint job has one, and a delivery created without a known lint
    /// has one until its own <c>lint.json</c> exists. That file is the only mark of the step, so a restart between the lint and
    /// the render goes straight to the render.
    /// </summary>
    internal async Task<AnimationLintTurn?> LintTurnAsync(Guid jobId, CancellationToken ct)
    {
        if (await AnimationStore.ReadAsync<AnimationRenderRequest>(Request(jobId), ct) is not { } request ||
            request.Profile != AnimationRenderProfiles.Lint && !(request.LintFirst && await JobLintAsync(jobId, ct) is null))
            return null;
        try
        {
            var revision = await store.LoadValidatedAsync(request.ProjectId, request.RevisionId, ct);
            return new(await ReadLintCacheAsync(LintCachePath(revision), revision, ct) is not null, LintEstimate(revision.Composition));
        }
        // The job says what is wrong with the revision or the machine when it runs, not the queue.
        catch (Exception error) when (error is not OperationCanceledException) { return new(false, null); }
    }

    /// <summary>The lint step of a job (<see cref="LintTurnAsync"/>), called by the queue.</summary>
    internal Task ProcessLintAsync(Guid jobId, CancellationToken ct) => WithFailureFileAsync(jobId, async () =>
    {
        try
        {
            await RunJobLintAsync(jobId, await AnimationStore.ReadAsync<AnimationRenderRequest>(Request(jobId), ct)
                ?? throw new InvalidOperationException("Pedido de lint de animação não encontrado."), ct);
        }
        finally { progress.Remove(jobId); }
    });

    /// <summary>
    /// Leaves the lint in the job's <c>lint.json</c>, so the issues stay with the job even after the rules change, and refuses a
    /// delivery with errors: a failed job with the same issues of the 422.
    /// </summary>
    private async Task RunJobLintAsync(Guid jobId, AnimationRenderRequest request, CancellationToken ct)
    {
        if (await JobLintAsync(jobId, ct) is not { } report)
        {
            progress.Set(jobId, new("lint", 1, null, null, null, null));
            (report, _) = await LintAsync(request.ProjectId, request.RevisionId, ct,
                percent => progress.Set(jobId, new("lint", percent, null, null, null, null)));
            await AnimationStore.WriteAsync(JobLint(jobId), report, ct);
        }
        if (AnimationLint.BlocksProfile(request.Profile, report.Issues))
            throw new AnimationRenderFailedException(new(AnimationLintBlockedException.Code, new AnimationLintBlockedException(report).Message,
                null, null, [], 0, [], [], DateTimeOffset.UtcNow));
    }

    private Task<AnimationLintReport?> JobLintAsync(Guid jobId, CancellationToken ct) =>
        AnimationStore.ReadAsync<AnimationLintReport>(JobLint(jobId), ct);

    /// <summary>
    /// Seconds a lint should take, only to order the machine queue. The history of the row has no lengths: a lint of 20
    /// minutes would enter as one of 20 seconds.
    /// </summary>
    internal static double LintEstimate(AnimationComposition composition) =>
        LintStartS + AnimationLint.SampleFrames(composition).Count * LintLayoutFrameS + composition.DurationFrames * LintMotionFrameS;

    // Fitted to pieces measured on the desktop on 25/12/2026, with the four browsers of LINT_WORKERS
    // (animation/render/lib/lint.mjs): 102 + 820 frames in 18 s, 671 + 4530 in 87 s and 2685 + 18735 in 314 s. Only
    // the sum was measured: the split between the two kinds of frame is an estimate.
    private const double LintStartS = 3;
    private const double LintLayoutFrameS = 0.04;
    private const double LintMotionFrameS = 0.013;

    /// <summary>
    /// Lints a saved revision through the renderer, or returns the cached result. Deterministic like the frame PNGs, so
    /// the result is cached per revision, runtime bundle, manifest and lint rules (the analyzers in
    /// <c>animation/src/lint</c> run outside the bundle, so their sources are part of the key). It starts browsers for as long
    /// as minutes: only a job calls it, in its turn (<see cref="RequestLintAsync"/>).
    /// </summary>
    internal async Task<(AnimationLintReport Report, bool Cached)> LintAsync(Guid projectId, Guid revisionId, CancellationToken ct,
        Action<double>? onPercent = null)
    {
        var revision = await store.LoadValidatedAsync(projectId, revisionId, ct);
        var cache = LintCachePath(revision);
        if (await ReadLintCacheAsync(cache, revision, ct) is { } cached) return (cached, true);
        var report = await RunLintAsync(revision, onPercent, ct);
        await AnimationStore.WriteAsync(cache, report, ct);
        return (report, false);
    }

    /// <summary>The cached lint of a revision for the current environment, or null; never starts a browser.</summary>
    public async Task<AnimationLintReport?> CachedLintAsync(Guid projectId, Guid revisionId, CancellationToken ct)
    {
        var revision = await store.LoadValidatedAsync(projectId, revisionId, ct);
        return await ReadLintCacheAsync(LintCachePath(revision), revision, ct);
    }

    /// <summary>Same rule as the idempotency check of <see cref="CreateAsync"/>.</summary>
    private async Task<bool> HasReusableJobAsync(Guid projectId, Guid revisionId, string profile, CancellationToken ct)
    {
        if (await AnimationStore.ReadAsync<AnimationRenderPointer>(store.RenderPointer(projectId, revisionId, profile), ct) is not { } pointer)
            return false;
        await using var db = await factory.CreateDbContextAsync(ct);
        var job = await db.Jobs.AsNoTracking().FirstOrDefaultAsync(item => item.Id == pointer.JobId && item.Kind == JobKinds.AnimationRender, ct);
        return job is not null && (job.Status is JobStatus.Queued or JobStatus.Running || job.Status == JobStatus.Completed && File.Exists(Output(job.Id)));
    }

    private static void RequireLintDiskSpace(AnimationValidatedRevision revision, string folder, Func<string, long> freeBytes) =>
        AnimationDiskBudget.Require(revision.Composition.GetFormat(),
            PlannedVideoFrames(revision, revision.Composition, AnimationRenderProfiles.Lint, null, null) * AnimationDiskBudget.VideoFrameBytes, folder, freeBytes);

    private async Task<AnimationLintReport> RunLintAsync(AnimationValidatedRevision revision, Action<double>? onPercent, CancellationToken ct)
    {
        var scratch = store.ScratchPath();
        var work = Path.Combine(scratch, "work");
        var inputFile = Path.Combine(scratch, "render-input.json");
        try
        {
            var composition = revision.Composition;
            RequireLintDiskSpace(revision, scratch, FreeBytes);
            Directory.CreateDirectory(work);
            var environment = await tools.ResolveAsync(ct);
            var frames = AnimationLint.SampleFrames(composition);
            var input = BuildInput(null, revision, AnimationRenderProfiles.Lint, environment, work, frames, null, null);
            await File.WriteAllBytesAsync(inputFile, AnimationCanonicalJson.SerializeToUtf8(input), ct);
            var total = frames.Count + composition.DurationFrames;
            var protocol = new AnimationRendererProtocol(total, (done, _) => onPercent?.Invoke(Math.Clamp(100d * done / total, 1, 99)));
            await RunRendererAsync(inputFile, protocol, LongLimit(LintTimeout, composition.DurationFrames), ct);
            // The lint file is untrusted renderer output: size-bounded and validated by the Core before anything uses it.
            var file = new FileInfo(input.Output.LintPath!);
            if (!file.Exists || file.Length > MaxLintFileBytes)
                throw Failed("render.output_missing", "O renderer não gravou o lint.json (ou o arquivo passou de 8 MiB).", protocol);
            AnimationLintResult result;
            try { result = AnimationLint.ParseResult(await File.ReadAllBytesAsync(file.FullName, ct), composition); }
            catch (InvalidDataException error) { throw Failed("render.lint_invalid", "O lint.json do renderer não segue o formato: " + error.Message, protocol); }
            var terminal = protocol.Terminal!;
            var environmentNode = terminal["environment"] is { } node && node.ToJsonString().Length <= 8192 ? node.DeepClone() : null;
            return new AnimationLintReport(revision.Project.Id, revision.Revision.Id, composition.DocumentSha256,
                AnimationLint.BlocksProfile(AnimationRenderProfiles.Delivery, result.Issues), result.Errors, result.Warnings, result.Issues,
                result.LayoutFrames, composition.DurationFrames, AnimationRendererProtocol.Text(terminal, "captureMethod"), environmentNode,
                DateTimeOffset.UtcNow);
        }
        finally { await DeleteDirectoryAsync(scratch); }
    }

    private static async Task<AnimationLintReport?> ReadLintCacheAsync(string file, AnimationValidatedRevision revision, CancellationToken ct)
    {
        try
        {
            var report = await AnimationStore.ReadAsync<AnimationLintReport>(file, ct);
            // The cache is the API's own file, but it is still read from disk: a foreign or truncated one is ignored.
            return report is not null && report.RevisionId == revision.Revision.Id && report.DocumentSha256 == revision.Composition.DocumentSha256
                ? report : null;
        }
        catch (JsonException) { return null; }
    }

    private string LintCachePath(AnimationValidatedRevision revision) => Path.Combine(PreviewDirectory(revision), $"lint-{LintRulesKey()}.json");

    /// <summary>
    /// SHA-256 (16 hex digits) of the lint rules that run outside the runtime bundle: <c>animation/src/lint/*.ts</c> and
    /// the renderer's <c>lib/lint.mjs</c> and <c>lib/png.mjs</c>, plus the static template checks the lint profile runs from
    /// the sources (<c>animation/src/templates/static-checks.ts</c> and <c>dev-board/pen-check.ts</c>, F5; the step and
    /// pencil geometry they reuse is in the runtime bundle, already in the key). Changing a threshold invalidates the
    /// cached results.
    /// </summary>
    private string LintRulesKey()
    {
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var folder = Path.Combine(tools.Root, "animation", "src", "lint");
        var files = (Directory.Exists(folder) ? Directory.GetFiles(folder, "*.ts") : [])
            .Concat([Path.Combine(tools.RendererDirectory, "lib", "lint.mjs"), Path.Combine(tools.RendererDirectory, "lib", "png.mjs"),
                Path.Combine(tools.Root, "animation", "src", "templates", "static-checks.ts"),
                Path.Combine(tools.Root, "animation", "src", "templates", "dev-board", "pen-check.ts")])
            .Where(File.Exists)
            .OrderBy(path => Path.GetFileName(path), StringComparer.Ordinal);
        foreach (var path in files)
        {
            hash.AppendData(Encoding.UTF8.GetBytes(Path.GetFileName(path) + "\n"));
            hash.AppendData(File.ReadAllBytes(path));
        }
        return Convert.ToHexStringLower(hash.GetHashAndReset())[..16];
    }
}
