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

/// <summary>A delivery render was refused because the revision's lint has errors (422 with the issues).</summary>
public sealed class AnimationLintBlockedException(AnimationLintReport report)
    : Exception($"O lint da revisão tem {report.Errors} erro(s); o render de entrega fica bloqueado até corrigi-los.")
{
    public AnimationLintReport Report { get; } = report;
}

public sealed partial class AnimationRendering
{
    /// <summary>A 180 s document is ~5400 quarter-size captures plus ~600 full-size ones; generous on purpose. Longer ones: <see cref="LongLimit"/>.</summary>
    internal static readonly TimeSpan LintTimeout = TimeSpan.FromMinutes(20);
    private const int MaxLintFileBytes = 8 * 1024 * 1024;

    /// <summary>
    /// Lints a saved revision through the renderer, or returns the cached result. Deterministic like the frame PNGs, so
    /// the result is cached per revision, runtime bundle, manifest and lint rules (the analyzers in
    /// <c>animation/src/lint</c> run outside the bundle, so their sources are part of the key). One Chromium at a time,
    /// shared with the frame requests; a lint never goes through the job queue.
    /// </summary>
    public async Task<(AnimationLintReport Report, bool Cached)> LintAsync(Guid projectId, Guid revisionId, CancellationToken ct)
    {
        var revision = await store.LoadValidatedAsync(projectId, revisionId, ct);
        var cache = LintCachePath(revision);
        if (await ReadLintCacheAsync(cache, revision, ct) is { } cached) return (cached, true);
        await _frames.WaitAsync(ct);
        try
        {
            if (await ReadLintCacheAsync(cache, revision, ct) is { } raced) return (raced, true);
            var report = await RunLintAsync(revision, ct);
            await AnimationStore.WriteAsync(cache, report, ct);
            return (report, false);
        }
        finally { _frames.Release(); }
    }

    /// <summary>The cached lint of a revision for the current environment, or null; never starts a browser.</summary>
    public async Task<AnimationLintReport?> CachedLintAsync(Guid projectId, Guid revisionId, CancellationToken ct)
    {
        var revision = await store.LoadValidatedAsync(projectId, revisionId, ct);
        return await ReadLintCacheAsync(LintCachePath(revision), revision, ct);
    }

    /// <summary>
    /// Render gate. A draft is a preview: it never waits for a lint and is allowed with errors (the response shows the
    /// cached lint when there is one). A delivery job is created only after a lint without errors; an existing delivery
    /// job of the revision is reused without linting again.
    /// </summary>
    private async Task RequireLintAsync(Guid projectId, Guid revisionId, string profile, CancellationToken ct)
    {
        if (profile != AnimationRenderProfiles.Delivery || await HasReusableJobAsync(projectId, revisionId, profile, ct)) return;
        var (report, _) = await LintAsync(projectId, revisionId, ct);
        if (AnimationLint.BlocksProfile(profile, report.Issues)) throw new AnimationLintBlockedException(report);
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

    private async Task<AnimationLintReport> RunLintAsync(AnimationValidatedRevision revision, CancellationToken ct)
    {
        var scratch = store.ScratchPath();
        var work = Path.Combine(scratch, "work");
        var inputFile = Path.Combine(scratch, "render-input.json");
        try
        {
            var composition = revision.Composition;
            AnimationDiskBudget.Require(composition.GetFormat(),
                PlannedVideoFrames(revision, composition, AnimationRenderProfiles.Lint, null, null) * AnimationDiskBudget.VideoFrameBytes, scratch, FreeBytes);
            Directory.CreateDirectory(work);
            var environment = await tools.ResolveAsync(ct);
            var frames = AnimationLint.SampleFrames(composition);
            var input = BuildInput(null, revision, AnimationRenderProfiles.Lint, environment, work, frames, null, null);
            await File.WriteAllBytesAsync(inputFile, AnimationCanonicalJson.SerializeToUtf8(input), ct);
            var protocol = new AnimationRendererProtocol(frames.Count + composition.DurationFrames);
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
