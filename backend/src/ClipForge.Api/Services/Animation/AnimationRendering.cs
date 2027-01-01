using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core;
using ClipForge.Core.Animation;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Animation;

/// <summary><see cref="Overlay"/> is the frame range of an <c>overlay</c> job; absent (not written) for the other profiles.</summary>
internal sealed record AnimationRenderRequest(Guid ProjectId, Guid RevisionId, string Profile, DateTimeOffset CreatedAt,
    [property: System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    AnimationRenderOverlay? Overlay = null,
    // A delivery created before its lint existed: the job runs the lint first (AnimationRendering.Lint.cs). Absent in the older
    // requests, whose lint had passed before the job was created.
    [property: System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingDefault)]
    bool LintFirst = false);
internal sealed record AnimationRenderPointer(Guid JobId);

/// <summary>
/// Written next to the promoted MP4: the probe that admitted it, what the renderer reported and, when the document has
/// audio, the sources and loudness of the mix (<see cref="Audio"/>; null for renders without audio and older results).
/// </summary>
public sealed record AnimationRenderOutcome(
    string Profile, int DurationFrames, string Sha256, long Bytes, AnimationProbeResult Probe, string? Encoder, string? CaptureMethod,
    long? ElapsedMs, JsonNode? Environment, IReadOnlyList<AnimationRenderWarning> Warnings, DateTimeOffset CompletedAt,
    AnimationMixReport? Audio = null)
{
    /// <summary>Frames reused from an interrupted render of the same revision; absent when there were none.</summary>
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public int? ResumedFrames { get; init; }
}

/// <summary>Why a render or a frame request failed, as an agent needs it: stable code, exit code and bounded diagnostics.</summary>
public sealed record AnimationRenderFailure(
    string Code, string Message, int? ExitCode, JsonNode? Detail, IReadOnlyList<string> StderrTail, int GarbageLines,
    IReadOnlyList<string> GarbageSamples, IReadOnlyList<AnimationRenderWarning> Warnings, DateTimeOffset FailedAt);

/// <summary>The renderer or the API's checks refused the output. <see cref="Exception.Message"/> starts with the code.</summary>
public sealed class AnimationRenderFailedException(AnimationRenderFailure failure) : Exception($"{failure.Code}: {failure.Message}")
{
    public AnimationRenderFailure Failure { get; } = failure;
}

public sealed record AnimationRenderStatus(Job Job, Guid ProjectId, Guid RevisionId, string Profile, AnimationRenderOutcome? Output,
    AnimationRenderFailure? Failure, AnimationRenderOverlay? Overlay = null)
{
    /// <summary>The lint this job ran: the result of a lint job, or the first step of a delivery. Null when it ran none (yet).</summary>
    public AnimationLintReport? Lint { get; init; }
    /// <summary>A delivery whose lint did not run yet.</summary>
    public bool LintPending { get; init; }
}

/// <summary>The overlay range was refused by <see cref="AnimationOverlay.Check"/> (422 <c>animation.overlay_invalid</c>).</summary>
public sealed class AnimationOverlayRefusedException(string message, IReadOnlyList<AnimationIssue> issues) : Exception(message)
{
    public IReadOnlyList<AnimationIssue> Issues { get; } = issues;
}

/// <summary>A completed overlay render: the promoted MOV and the bytes it was admitted with.</summary>
public sealed record AnimationOverlayFile(Guid JobId, string Path, string Sha256, long Bytes, int StartFrame, int EndFrame);

public sealed record AnimationFrameFile(int Frame, string Path, string Sha256);

/// <summary>One tile of a contact sheet: a frame and the scene that shows it.</summary>
public sealed record AnimationSheetTile(int Frame, int SceneIndex, string SceneName, bool SceneMiddle);

/// <summary>
/// Animation renders (<see cref="JobKinds.AnimationRender"/>, profiles <c>draft</c> and <c>delivery</c>), layout lints
/// (AnimationRendering.Lint.cs) and one-off frame PNGs (profile <c>frame</c>) through the Node renderer
/// (<c>animation/render/cli.mjs</c>).
/// </summary>
/// <remarks>
/// <para>Job folder <c>data/animation/renders/{job}</c>: <c>request.json</c> and <c>render-input.json</c> are written,
/// together with the per-(revision, profile) pointer, before the job row is saved; the renderer writes only inside the
/// empty <c>work/</c>; the API probes <c>work/partial.mp4</c> and then promotes it to <c>animation.mp4</c> with a
/// non-overwriting move after <c>result.json</c> and <c>frame-hashes.json</c>. The MP4 is the completion marker, so a
/// restart after promotion finds it and does not render again.</para>
/// <para>Cancellation closes the renderer's stdin (<c>--watch-stdin</c>) so it stops its headless-shell workers and
/// FFmpeg, with a process-tree kill as the fallback (<see cref="AnimationRendererProcess"/>); the API then deletes
/// <c>work/</c> in every case, so nothing depends on the renderer cleaning up after a hard kill.</para>
/// <para>Resuming (docs/index.html#animacao-retomada): a video of more than one chunk keeps the finished ones in
/// <see cref="AnimationStore.RenderChunksPath"/>. They stay after a crash, a failure or a cancellation, and the next
/// render of the same revision and profile starts from them; the renderer decides which ones still belong to it. The API
/// deletes them once the MP4 is promoted, or when its probe refuses it. <see cref="PruneLeftoversAsync"/> takes the ones
/// nobody came back for.</para>
/// <para>Overlay (profile <c>overlay</c>, F5): the same job kind and gate, keyed by (revision, frame range); the renderer
/// packs RGBA PNG captures in <c>work/partial.mov</c>, the API probes codec png, pix_fmt rgba, 30 fps and the frame count,
/// and promotes it to <c>overlay.mov</c>. No audio mix is built: an overlay is silent (<see cref="AnimationOverlay"/>).</para>
/// <para>Audio: when the document has narration, music or Sonify, the API builds the final mix in <c>audio/</c>
/// (<see cref="AnimationAudioMixer"/>) before starting the renderer and hands it over as <c>audio.mix</c> of the
/// render input (v2); <c>audio/</c> is deleted together with <c>work/</c>.</para>
/// </remarks>
public sealed partial class AnimationRendering(AnimationStore store, AnimationTools tools, IDbContextFactory<AppDbContext> factory,
    IExternalProcessRunner processes, IAnimationRendererProcess renderer, DownloadProgressStore progress, AnimationAssetStore? assetStore = null)
{
    private readonly AnimationAudioMixer mixer = new(processes);
    public const int MaxFramesPerRequest = 32;
    public const int MaxContactSheetTiles = 48;
    public const int MaxContactSheetSamples = 24;
    /// <summary>A tile of the contact sheet is a quarter of the frame, on each side.</summary>
    private const int TileScale = 4;
    private const int LabelHeight = 44;
    internal static readonly TimeSpan VideoTimeout = TimeSpan.FromMinutes(30);
    internal static readonly TimeSpan FrameTimeout = TimeSpan.FromMinutes(3);
    /// <summary>Interrupted renders whose chunks stay for a while: the most recent ones, for a week.</summary>
    internal const int KeptInterruptedRenders = 3;
    internal static readonly TimeSpan KeptChunksAge = TimeSpan.FromDays(7);
    /// <summary>No work of the API takes this long, so an older temporary folder is of a process that died.</summary>
    private static readonly TimeSpan LeftoverAge = TimeSpan.FromDays(1);
    /// <summary>Free bytes in the disk of a folder; replaced only by tests.</summary>
    internal Func<string, long> FreeBytes { get; set; } = AnimationDiskBudget.FreeBytes;
    private readonly SemaphoreSlim _requests = new(1, 1);
    private readonly SemaphoreSlim _frames = new(1, 1);

    /// <summary>
    /// The limit of a step for a document of <paramref name="frames"/> frames: the vertical's own up to its longest
    /// document, and the same time per frame above it. Twin of <c>longLimitMs</c> in <c>render/lib/plan.mjs</c>.
    /// </summary>
    internal static TimeSpan LongLimit(TimeSpan vertical, int frames) =>
        vertical * Math.Max(1, frames / (double)FrameFormat.Vertical.MaxFrames);

    public static bool IsVideoProfile(string? profile) => profile is AnimationRenderProfiles.Draft or AnimationRenderProfiles.Delivery;

    /// <summary>
    /// Creates (or returns) the overlay render of animation frames <c>[startFrame, endFrame)</c>. Idempotent per revision and
    /// range like <see cref="CreateAsync"/>; the range is checked by <see cref="AnimationOverlay.Check"/> before any job
    /// exists (422 <c>animation.overlay_invalid</c>). No lint gate: the overlay is an intermediate asset, and the sequence
    /// that composes it has its own review.
    /// </summary>
    public async Task<Job> CreateOverlayAsync(Guid projectId, Guid revisionId, int startFrame, int endFrame, CancellationToken ct)
    {
        var revision = await store.LoadValidatedAsync(projectId, revisionId, ct);
        var issues = AnimationOverlay.Check(revision.Composition, revision.Context.Manifest.Manifest, startFrame, endFrame);
        if (issues.Count > 0)
            throw new AnimationOverlayRefusedException("Este trecho da revisão não pode virar overlay.", issues);
        var range = new AnimationRenderOverlay(startFrame, endFrame);
        // Assets and the video frame bound are checked before any file or job exists (422 / 500, nothing written).
        RenderAssets(revision, revision.Composition, AnimationRenderProfiles.Overlay, null, range);
        await _requests.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var pointer = OverlayPointer(projectId, revisionId, range);
            if (await AnimationStore.ReadAsync<AnimationRenderPointer>(pointer, ct) is { } previous &&
                await db.Jobs.AsNoTracking().FirstOrDefaultAsync(job => job.Id == previous.JobId && job.Kind == JobKinds.AnimationRender, ct) is { } existing &&
                Serves(existing, OverlayOutput(existing.Id)))
                return existing;

            var environment = await tools.ResolveAsync(ct);
            var next = Job.Create(JobKinds.AnimationRender);
            // Same ordering as CreateAsync: files and pointer first, then the job row.
            await AnimationStore.WriteAsync(Request(next.Id),
                new AnimationRenderRequest(projectId, revisionId, AnimationRenderProfiles.Overlay, DateTimeOffset.UtcNow, range), ct);
            await WriteInputAsync(next.Id, revision, AnimationRenderProfiles.Overlay, environment, null, ct, range);
            await AnimationStore.WriteAsync(pointer, new AnimationRenderPointer(next.Id), ct);
            db.Jobs.Add(next);
            await db.SaveChangesAsync(ct);
            return next;
        }
        finally { _requests.Release(); }
    }

    /// <summary>
    /// The completed overlay of exactly <c>[startFrame, endFrame)</c> of a revision, with the SHA-256 of its MOV; null when
    /// there is none (never rendered, still running, failed or its file is gone). The sequence pins what this returns.
    /// </summary>
    public async Task<AnimationOverlayFile?> FindOverlayAsync(Guid projectId, Guid revisionId, int startFrame, int endFrame,
        CancellationToken ct)
    {
        if (startFrame < 0 || endFrame <= startFrame) return null;
        var range = new AnimationRenderOverlay(startFrame, endFrame);
        if (await AnimationStore.ReadAsync<AnimationRenderPointer>(OverlayPointer(projectId, revisionId, range), ct) is not { } pointer)
            return null;
        var status = await GetStatusAsync(pointer.JobId, ct);
        if (status is not { Output: { } output, Overlay: { } overlay } || status.ProjectId != projectId || status.RevisionId != revisionId ||
            overlay != range)
            return null;
        return new(pointer.JobId, OverlayOutput(pointer.JobId), output.Sha256, output.Bytes, startFrame, endFrame);
    }

    /// <summary>Where a completed overlay job keeps its MOV (the sequence opens it read-only and checks the pinned hash).</summary>
    public string OverlayOutput(Guid jobId) => Path.Combine(store.RenderPath(jobId), "overlay.mov");

    private string OverlayPointer(Guid projectId, Guid revisionId, AnimationRenderOverlay range) =>
        store.RenderPointer(projectId, revisionId,
            string.Create(CultureInfo.InvariantCulture, $"{AnimationRenderProfiles.Overlay}-{range.StartFrame}-{range.EndFrame}"));

    /// <summary>Whether who asks for the same thing again gets this job. One that was given up stays running until its program ends, and would end cancelled.</summary>
    private static bool Serves(Job job, string output) => job.Status == JobStatus.Queued ||
        job.Status == JobStatus.Running && job.ErrorMessage != JobQueue.CancelRequestedMessage || job.Status == JobStatus.Completed && File.Exists(output);

    /// <summary>
    /// Creates (or returns) the render job of a revision and profile. Idempotent: a queued or running job, or a completed
    /// one whose MP4 still exists, is returned as is. The revision is validated again and the environment resolved
    /// first, so a broken document (422) or machine (503) is reported before any job exists.
    /// </summary>
    public async Task<Job> CreateAsync(Guid projectId, Guid revisionId, string profile, CancellationToken ct)
    {
        if (!IsVideoProfile(profile))
            throw new ArgumentException("Use o perfil draft (rascunho, 2/3 do tamanho) ou delivery (tamanho cheio). Quadros avulsos usam o endpoint de frames.");
        var revision = await store.LoadValidatedAsync(projectId, revisionId, ct);
        // Assets and the video frame bound are checked before any file or job exists (422 / 500, nothing written).
        RenderAssets(revision, revision.Composition, profile, null, null);
        // ProcessAsync checks again: the queue may take hours. A job that already exists is returned below as is.
        if (!await HasReusableJobAsync(projectId, revisionId, profile, ct))
        {
            RequireDiskSpace(revision, profile);
            // Lint gate: known errors refuse the delivery at once (422). A lint nobody ran yet is the first step of the job.
            if (profile == AnimationRenderProfiles.Delivery && await CachedLintAsync(projectId, revisionId, ct) is { Blocking: true } known)
                throw new AnimationLintBlockedException(known);
        }
        await _requests.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var pointer = store.RenderPointer(projectId, revisionId, profile);
            if (await AnimationStore.ReadAsync<AnimationRenderPointer>(pointer, ct) is { } previous &&
                await db.Jobs.AsNoTracking().FirstOrDefaultAsync(job => job.Id == previous.JobId && job.Kind == JobKinds.AnimationRender, ct) is { } existing &&
                Serves(existing, Output(existing.Id)))
                return existing;

            var environment = await tools.ResolveAsync(ct);
            var next = Job.Create(JobKinds.AnimationRender);
            // Request, render input and pointer exist before the job row: a worker never finds a job without its files.
            // A dangling pointer after a failed DB write names no job and is replaced on the next request.
            var lintFirst = profile == AnimationRenderProfiles.Delivery && await CachedLintAsync(projectId, revisionId, ct) is not { Blocking: false };
            await AnimationStore.WriteAsync(Request(next.Id),
                new AnimationRenderRequest(projectId, revisionId, profile, DateTimeOffset.UtcNow, LintFirst: lintFirst), ct);
            // Provisional input: the GPU LUID, the bundle and the audio mix (audio stays null here) are resolved again when
            // the job runs, and ProcessAsync rewrites the file before the renderer reads it.
            await WriteInputAsync(next.Id, revision, profile, environment, null, ct);
            await AnimationStore.WriteAsync(pointer, new AnimationRenderPointer(next.Id), ct);
            db.Jobs.Add(next);
            await db.SaveChangesAsync(ct);
            return next;
        }
        finally { _requests.Release(); }
    }

    internal async Task<JobProject?> ProjectOfAsync(Guid jobId, CancellationToken ct) =>
        await AnimationStore.ReadAsync<AnimationRenderRequest>(Request(jobId), ct) is { } request && await store.ProjectNameAsync(request.ProjectId, ct) is { } name
            ? new("animation", request.ProjectId.ToString(), name) : null;

    /// <summary>Runs a claimed job. Called by the queue, also after a restart (the job was re-queued as interrupted).</summary>
    internal Task ProcessAsync(Guid jobId, CancellationToken ct) => WithFailureFileAsync(jobId, () => RenderAsync(jobId, ct));

    private async Task RenderAsync(Guid jobId, CancellationToken ct)
    {
        var request = await AnimationStore.ReadAsync<AnimationRenderRequest>(Request(jobId), ct)
            ?? throw new InvalidOperationException("Pedido de render de animação não encontrado.");
        var overlay = request.Profile == AnimationRenderProfiles.Overlay
            ? request.Overlay ?? throw new InvalidOperationException("Pedido de overlay sem o trecho de quadros.")
            : null;
        var final = OutputFor(jobId, request.Profile);
        if (File.Exists(final) && File.Exists(Outcome(jobId))) return; // restart after the atomic promotion
        var work = WorkDirectory(jobId);
        var audio = AudioDirectory(jobId);
        try
        {
            // The queue ran it in a turn of its own (LintTurnAsync). Here it only stops a delivery that was refused, or lints
            // one that got here without that step: nothing with lint errors is ever rendered as a delivery.
            if (request.LintFirst) await RunJobLintAsync(jobId, request, ct);
            progress.Set(jobId, new("preparing", 2, null, null, null, null));
            var revision = await store.LoadValidatedAsync(request.ProjectId, request.RevisionId, ct);
            // The input is written again: the GPU LUID changes at every boot and the bundle may have been rebuilt
            // since the job was created. The plan and the composition depend only on the revision.
            var environment = await tools.ResolveAsync(ct);
            await ResetDirectoryAsync(work);
            await ResetDirectoryAsync(audio);
            await PruneLeftoversAsync(request.RevisionId, request.Profile);
            if (overlay is null) RequireDiskSpace(revision, request.Profile);
            if (overlay is not null &&
                AnimationOverlay.Check(revision.Composition, revision.Context.Manifest.Manifest, overlay.StartFrame, overlay.EndFrame) is
                    { Count: > 0 } refused)
                throw new AnimationValidationFailedException("O trecho do overlay deixou de ser aceito.", refused);
            AnimationMixResult? mix = null;
            // An overlay never carries audio: no mix, even if a later manifest change let audio in (checked above).
            if (overlay is null && AnimationAudioMixer.HasAudio(revision.Composition))
            {
                progress.Set(jobId, new("audio", 3, null, null, null, null));
                mix = await mixer.MixAsync(revision, environment.Ffmpeg, audio, ct);
            }

            progress.Set(jobId, new("preparing", 5, null, null, null, null));
            var input = await WriteInputAsync(jobId, revision, request.Profile, environment, mix?.Mix, ct, overlay);
            var composition = revision.Composition;
            var totalFrames = overlay?.Frames ?? composition.DurationFrames;
            var protocol = new AnimationRendererProtocol(totalFrames, (frames, phase) =>
                progress.Set(jobId, new(phase ?? "capture", phase switch
                {
                    "concat" or "pack" => 92,
                    "mux" => 94,
                    _ => Math.Clamp(5 + 85d * frames / totalFrames, 5, 90),
                }, null, null, null, null)));
            // One chunk alone has nothing to resume from. The renderer never creates the folder.
            var chunks = overlay is null && input.Plan.Chunks.Count > 1 ? store.RenderChunksPath(request.RevisionId, request.Profile) : null;
            if (chunks is not null)
            {
                Directory.CreateDirectory(chunks);
                Directory.SetLastWriteTimeUtc(chunks, DateTime.UtcNow);
            }
            await RunRendererAsync(InputFile(jobId), protocol, LongLimit(VideoTimeout, totalFrames), ct, chunks);

            progress.Set(jobId, new("probing", 96, null, null, null, null));
            var partial = input.Output.PartialPath!;
            if (!File.Exists(partial)) throw Failed("render.output_missing", "O renderer terminou sem gravar o arquivo parcial.", protocol);
            var probe = await ProbeAsync(environment.Ffprobe, partial, totalFrames, ct);
            var problems = overlay is not null
                ? AnimationProbe.OverlayProblems(probe, input.Capture.OutputWidth, input.Capture.OutputHeight, overlay.Frames)
                : AnimationProbe.Problems(probe, input.Capture.OutputWidth, input.Capture.OutputHeight, composition.DurationFrames,
                    input.Audio is not null);
            if (problems.Count > 0 && chunks is not null) await DeleteDirectoryAsync(chunks); // joined again, they would fail again
            if (problems.Count > 0)
                throw Failed("render.probe_mismatch", (overlay is null ? "O MP4" : "O overlay") + " não passou na conferência da API: " +
                    string.Join("; ", problems) + ".", protocol);

            ct.ThrowIfCancellationRequested();
            var folder = store.RenderPath(jobId);
            var hashes = input.Output.FrameHashesPath;
            if (File.Exists(hashes)) File.Move(hashes, FrameHashes(jobId), true);
            var result = protocol.Terminal!;
            var outcome = new AnimationRenderOutcome(request.Profile, totalFrames, Sha256(partial), new FileInfo(partial).Length,
                probe, AnimationRendererProtocol.Text(result, "encoder"), AnimationRendererProtocol.Text(result, "captureMethod"),
                result["elapsedMs"] is JsonValue elapsed && elapsed.TryGetValue<long>(out var ms) ? ms : null,
                result["environment"]?.DeepClone(), protocol.Warnings, DateTimeOffset.UtcNow, mix?.Report)
            {
                ResumedFrames = result["resumed"]?["frames"] is JsonValue resumed && resumed.TryGetValue<int>(out var reused) &&
                    reused > 0 && reused <= totalFrames ? reused : null,
            };
            if (outcome.ResumedFrames is not null) Scheduling.JobMemoryMeter.NoteReused();
            await AnimationStore.WriteAsync(Outcome(jobId), outcome, ct);
            ct.ThrowIfCancellationRequested();
            // Promotion is the last step and never overwrites: the MP4 (or the overlay MOV) appears complete or not at all.
            File.Move(partial, final, false);
            File.Delete(Failure(jobId));
            if (chunks is not null) await DeleteDirectoryAsync(chunks);
        }
        finally
        {
            await DeleteDirectoryAsync(work);
            await DeleteDirectoryAsync(audio);
            progress.Remove(jobId);
        }
    }

    /// <summary>Runs a step of a job and leaves why it failed in <c>failure.json</c>, for whoever follows the job.</summary>
    private async Task WithFailureFileAsync(Guid jobId, Func<Task> step)
    {
        try { await step(); }
        catch (AnimationRenderFailedException error)
        {
            await AnimationStore.WriteAsync(Failure(jobId), error.Failure, CancellationToken.None);
            throw;
        }
        catch (AnimationValidationFailedException error)
        {
            var failure = new AnimationRenderFailure("animation.document_invalid", error.Message, null,
                JsonValue.Create(string.Join(", ", error.Issues.Where(issue => issue.IsError).Select(issue => $"{issue.Code} {issue.Path}"))),
                [], 0, [], [], DateTimeOffset.UtcNow);
            await AnimationStore.WriteAsync(Failure(jobId), failure, CancellationToken.None);
            throw new AnimationRenderFailedException(failure);
        }
        catch (AnimationEnvironmentException error)
        {
            var failure = new AnimationRenderFailure(error.Code, error.Message + " " + error.Hint, null, null, [], 0, [], [], DateTimeOffset.UtcNow);
            await AnimationStore.WriteAsync(Failure(jobId), failure, CancellationToken.None);
            throw new AnimationRenderFailedException(failure);
        }
        catch (AnimationVideoFramesException error)
        {
            var failure = new AnimationRenderFailure(AnimationEndpoints.VideoFramesCode(error.Code), error.Message, null, null, [], 0, [], [], DateTimeOffset.UtcNow);
            await AnimationStore.WriteAsync(Failure(jobId), failure, CancellationToken.None);
            throw new AnimationRenderFailedException(failure);
        }
    }

    /// <summary>
    /// PNGs of frames of a saved revision (profile <c>frame</c>, full size), cached per revision and environment:
    /// renders are deterministic, so a cached PNG stays valid until the runtime or the manifest changes. One Chromium at
    /// a time; frame requests do not go through the job queue.
    /// </summary>
    public async Task<IReadOnlyList<AnimationFrameFile>> RenderFramesAsync(Guid projectId, Guid revisionId, IReadOnlyCollection<int> frames,
        CancellationToken ct)
    {
        var revision = await store.LoadValidatedAsync(projectId, revisionId, ct);
        var wanted = frames.Distinct().Order().ToArray();
        if (wanted.Length is 0 or > MaxFramesPerRequest * 5)
            throw new ArgumentException($"Peça de 1 a {MaxFramesPerRequest * 5} quadros.");
        var last = revision.Composition.DurationFrames - 1;
        if (wanted.Any(frame => frame < 0 || frame > last))
            throw new ArgumentException($"Os quadros vão de 0 a {last} nesta revisão.");
        var cache = PreviewDirectory(revision);
        var missing = wanted.Where(frame => !File.Exists(FramePath(cache, frame))).ToArray();
        if (missing.Length > 0)
        {
            await _frames.WaitAsync(ct);
            try
            {
                missing = missing.Where(frame => !File.Exists(FramePath(cache, frame))).ToArray();
                if (missing.Length > 0)
                {
                    var environment = await tools.ResolveAsync(ct);
                    foreach (var batch in missing.Chunk(MaxFramesPerRequest))
                        await RenderFrameBatchAsync(revision, environment, batch, cache, ct);
                }
            }
            finally { _frames.Release(); }
        }
        return wanted.Select(frame => new AnimationFrameFile(frame, FramePath(cache, frame), Sha256(FramePath(cache, frame)))).ToArray();
    }

    private async Task RenderFrameBatchAsync(AnimationValidatedRevision revision, AnimationRenderEnvironment environment, int[] frames,
        string cache, CancellationToken ct)
    {
        var scratch = store.ScratchPath();
        var work = Path.Combine(scratch, "work");
        var inputFile = Path.Combine(scratch, "render-input.json");
        try
        {
            Directory.CreateDirectory(work);
            var input = BuildInput(null, revision, AnimationRenderProfiles.Frame, environment, work, frames, null, null);
            await File.WriteAllBytesAsync(inputFile, AnimationCanonicalJson.SerializeToUtf8(input), ct);
            var protocol = new AnimationRendererProtocol(frames.Length);
            await RunRendererAsync(inputFile, protocol, FrameTimeout, ct);
            foreach (var frame in frames)
            {
                var file = Path.Combine(input.Output.FramesDir!, $"frame-{frame}.png");
                // Renderer output is untrusted: only a PNG of the size of the document is cached.
                if (!IsPng(file, input.Capture.OutputWidth, input.Capture.OutputHeight))
                    throw Failed("render.output_missing", $"O renderer não gravou um PNG {input.Capture.OutputWidth} × {input.Capture.OutputHeight} do quadro {frame}.", protocol);
                Directory.CreateDirectory(cache);
                File.Move(file, FramePath(cache, frame), true);
            }
        }
        finally { await DeleteDirectoryAsync(scratch); }
    }

    /// <summary>
    /// A labelled grid of the middle frame of every scene plus <paramref name="samples"/> evenly spaced frames, for an
    /// agent to check a revision at a glance. Tiles are a quarter of the frame (270 × 480, or 480 × 270) with the frame number
    /// and the scene name below, six per row, or four of the lying ones.
    /// </summary>
    public async Task<(string Path, IReadOnlyList<AnimationSheetTile> Tiles)> ContactSheetAsync(Guid projectId, Guid revisionId, int samples,
        CancellationToken ct)
    {
        if (samples is < 0 or > MaxContactSheetSamples)
            throw new ArgumentException($"samples vai de 0 a {MaxContactSheetSamples}.");
        var revision = await store.LoadValidatedAsync(projectId, revisionId, ct);
        var tiles = SelectContactSheet(revision.Composition, samples);
        var cache = PreviewDirectory(revision);
        var sheet = Path.Combine(cache, $"contact-sheet-{samples}.png");
        if (File.Exists(sheet)) return (sheet, tiles);
        var frames = await RenderFramesAsync(projectId, revisionId, tiles.Select(tile => tile.Frame).ToArray(), ct);
        var font = revision.Context.Manifest.Manifest.FindBrand(revision.Composition.Brand)?.Fonts.FirstOrDefault()
            ?? throw new InvalidOperationException("A marca da revisão não tem fonte para os rótulos.");
        var scratch = Path.Combine(cache, "sheet-" + Guid.NewGuid().ToString("N"));
        try
        {
            Directory.CreateDirectory(scratch);
            File.Copy(tools.RepositoryFile(font.File), Path.Combine(scratch, "font.ttf"));
            var (tileWidth, tileHeight) = (revision.Composition.Width / TileScale, revision.Composition.Height / TileScale);
            var columns = tileWidth > tileHeight ? 4 : 6;
            var arguments = new List<string> { "-v", "error", "-y" };
            var graph = new StringBuilder();
            for (var index = 0; index < tiles.Count; index++)
            {
                var tile = tiles[index];
                File.Copy(frames.Single(frame => frame.Frame == tile.Frame).Path, Path.Combine(scratch, $"f{index}.png"));
                var name = tile.SceneName.Length <= 26 ? tile.SceneName : tile.SceneName[..25] + "…";
                // Labels go through textfile with expansion=none: scene names are user text and are never parsed as
                // filter syntax or drawtext expansions. Relative names (cwd = scratch) avoid escaping Windows paths.
                await File.WriteAllTextAsync(Path.Combine(scratch, $"l{index}.txt"),
                    $"{tile.Frame} · {name}" + (tile.SceneMiddle ? " (meio)" : ""), new UTF8Encoding(false), ct);
                arguments.AddRange(["-i", $"f{index}.png"]);
                graph.Append(CultureInfo.InvariantCulture,
                    $"[{index}:v]scale={tileWidth}:{tileHeight}:flags=area,pad={tileWidth}:{tileHeight + LabelHeight}:0:0:color=0x161616," +
                    $"drawtext=fontfile=font.ttf:textfile=l{index}.txt:expansion=none:fontsize=17:fontcolor=white:x=8:y={tileHeight + 13}[t{index}];");
            }
            if (tiles.Count == 1) graph.Append("[t0]null[out]");
            else
            {
                for (var index = 0; index < tiles.Count; index++) graph.Append(CultureInfo.InvariantCulture, $"[t{index}]");
                var layout = string.Join('|', Enumerable.Range(0, tiles.Count).Select(index =>
                    $"{index % columns * tileWidth}_{index / columns * (tileHeight + LabelHeight)}"));
                graph.Append(CultureInfo.InvariantCulture, $"xstack=inputs={tiles.Count}:layout={layout}:fill=0x0c0c0c[out]");
            }
            arguments.AddRange(["-filter_complex", graph.ToString(), "-map", "[out]", "-frames:v", "1", "sheet.png"]);
            await processes.RunAsync(tools.RequireFfmpeg(), arguments, ct, scratch, TimeSpan.FromMinutes(2));
            if (!IsPng(Path.Combine(scratch, "sheet.png"), null, null))
                throw new InvalidOperationException("O FFmpeg não gravou a folha de contato.");
            File.Move(Path.Combine(scratch, "sheet.png"), sheet, true);
            return (sheet, tiles);
        }
        finally { await DeleteDirectoryAsync(scratch); }
    }

    /// <summary>
    /// Middle frame of each scene (<c>start + (duration − 1) / 2</c>) first, then <paramref name="samples"/> frames spread
    /// from the first to the last, without repeats and at most <see cref="MaxContactSheetTiles"/>, in frame order.
    /// </summary>
    public static IReadOnlyList<AnimationSheetTile> SelectContactSheet(AnimationComposition composition, int samples)
    {
        var chosen = new Dictionary<int, bool>();
        foreach (var scene in composition.Scenes)
        {
            if (chosen.Count >= MaxContactSheetTiles) break;
            chosen.TryAdd(scene.StartFrame + (scene.DurationFrames - 1) / 2, true);
        }
        var last = composition.DurationFrames - 1;
        for (var index = 0; index < samples && chosen.Count < MaxContactSheetTiles; index++)
        {
            var frame = samples == 1 ? 0 : (int)Math.Round(index * (double)last / (samples - 1), MidpointRounding.AwayFromZero);
            chosen.TryAdd(frame, false);
        }
        return chosen.OrderBy(pair => pair.Key).Select(pair =>
        {
            var sceneIndex = composition.Scenes.Select((scene, index) => (scene, index))
                .First(item => pair.Key >= item.scene.StartFrame && pair.Key < item.scene.EndFrame).index;
            return new AnimationSheetTile(pair.Key, sceneIndex, composition.Scenes[sceneIndex].Name, pair.Value);
        }).ToArray();
    }

    public async Task<AnimationRenderStatus?> GetStatusAsync(Guid jobId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var job = await db.Jobs.AsNoTracking().FirstOrDefaultAsync(item => item.Id == jobId &&
            (item.Kind == JobKinds.AnimationRender || item.Kind == JobKinds.AnimationLint), ct);
        if (job is null || await AnimationStore.ReadAsync<AnimationRenderRequest>(Request(jobId), ct) is not { } request) return null;
        var output = job.Status == JobStatus.Completed && File.Exists(OutputFor(jobId, request.Profile))
            ? await AnimationStore.ReadAsync<AnimationRenderOutcome>(Outcome(jobId), ct) : null;
        var failure = job.Status == JobStatus.Failed ? await AnimationStore.ReadAsync<AnimationRenderFailure>(Failure(jobId), ct) : null;
        var lint = request.LintFirst || request.Profile == AnimationRenderProfiles.Lint ? await JobLintAsync(jobId, ct) : null;
        return new(job, request.ProjectId, request.RevisionId, request.Profile, output, failure, request.Overlay)
        {
            Lint = lint, LintPending = request.LintFirst && lint is null,
        };
    }

    /// <summary>Jobs of a revision by profile, from the idempotency pointers.</summary>
    public async Task<IReadOnlyDictionary<string, Guid>> RevisionJobsAsync(Guid projectId, Guid revisionId, CancellationToken ct)
    {
        var jobs = new Dictionary<string, Guid>();
        foreach (var profile in new[] { AnimationRenderProfiles.Draft, AnimationRenderProfiles.Delivery, AnimationRenderProfiles.Lint })
            if (await AnimationStore.ReadAsync<AnimationRenderPointer>(store.RenderPointer(projectId, revisionId, profile), ct) is { } pointer)
                jobs[profile] = pointer.JobId;
        return jobs;
    }

    public async Task<string?> GetOutputAsync(Guid jobId, CancellationToken ct) =>
        await GetStatusAsync(jobId, ct) is { Output: not null } status ? OutputFor(jobId, status.Profile) : null;

    public async Task<string?> GetFrameHashesAsync(Guid jobId, CancellationToken ct) =>
        (await GetStatusAsync(jobId, ct))?.Output is not null && File.Exists(FrameHashes(jobId)) ? FrameHashes(jobId) : null;

    private async Task<AnimationRenderInput> WriteInputAsync(Guid jobId, AnimationValidatedRevision revision, string profile,
        AnimationRenderEnvironment environment, AnimationRenderMix? mix, CancellationToken ct, AnimationRenderOverlay? overlay = null)
    {
        var input = BuildInput(jobId, revision, profile, environment, WorkDirectory(jobId), null, OutputFor(jobId, profile), mix, overlay);
        Directory.CreateDirectory(store.RenderPath(jobId));
        var file = InputFile(jobId);
        var temporary = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            await File.WriteAllBytesAsync(temporary, AnimationCanonicalJson.SerializeToUtf8(input), ct);
            File.Move(temporary, file, true);
        }
        finally { File.Delete(temporary); }
        return input;
    }

    /// <summary>
    /// The render input for one request (docs/index.html#animacao-render-input). <c>allowedRoots</c> lists only the
    /// folders the renderer may read: the runtime bundle, the brand font folders, the folder of the audio mix and, when
    /// the composition uses a project asset, the project's assets folder; none of them contains the work folder, which
    /// the renderer requires. The narration WAV and the music file are read only by the mixer, never by the renderer.
    /// </summary>
    /// <remarks>
    /// <c>assets</c> lists only the project assets the composition references (<see cref="AnimationAssetReferences"/>),
    /// each checked against the size and SHA-256 recorded at import. A composition without assets keeps
    /// <c>assets: []</c> and the same <c>allowedRoots</c>, so its input bytes are what they were before the asset store.
    /// The video frame bound (<see cref="AnimationVideoFrames.MaxExtractedFramesOf"/>) is checked here too, for the frames
    /// the profile shows, so an impossible render is refused (422) before a job or a renderer exists.
    /// </remarks>
    internal AnimationRenderInput BuildInput(Guid? jobId, AnimationValidatedRevision revision, string profile,
        AnimationRenderEnvironment environment, string work, IReadOnlyList<int>? frames, string? finalPath, AnimationRenderMix? mix,
        AnimationRenderOverlay? overlay = null)
    {
        if ((profile == AnimationRenderProfiles.Overlay) != (overlay is not null))
            throw new ArgumentException("O trecho de quadros existe só no perfil overlay.", nameof(overlay));
        var composition = revision.Composition.WithRevisionId(revision.Revision.Id);
        var brand = revision.Context.Manifest.Manifest.FindBrand(composition.Brand)
            ?? throw new InvalidOperationException("Marca da revisão ausente do manifesto.");
        var fonts = brand.Fonts.Select(font => new AnimationRenderFont(font.Token, font.Family, tools.RepositoryFile(font.File), font.Sha256,
            font.Weight, font.Style)).ToArray();
        // frame and lint render no video: no audio, no chunk plan, no encoder (lint: AnimationRendering.Lint.cs).
        var isFrame = AnimationRenderProfiles.IsStill(profile);
        // The sources of the mix must resolve before a job exists; the mixer checks the files again when the job runs.
        if (!isFrame && overlay is null && composition.Narration is not null && revision.Context.NarrationAudio is null)
            throw new InvalidOperationException("A narração da revisão não foi encontrada no armazenamento local.");
        if (!isFrame && overlay is null && composition.Music is not null && revision.Context.MusicFile is null)
            throw new InvalidOperationException($"A faixa \"{composition.Music.TrackId}\" não foi encontrada no catálogo de trilhas.");
        if ((isFrame || overlay is not null) && mix is not null) throw new ArgumentException("Os perfis frame, lint e overlay não têm áudio.", nameof(mix));
        var assets = RenderAssets(revision, composition, profile, frames, overlay);
        var roots = new List<string> { environment.Runtime.Directory };
        roots.AddRange(fonts.Select(font => Path.GetDirectoryName(font.Path)!));
        if (mix is not null) roots.Add(Path.GetDirectoryName(mix.Path)!);
        if (assets.Count > 0) roots.Add(revision.Context.AssetsRoot ?? throw new InvalidOperationException("Assets sem a pasta do projeto."));
        var output = profile == AnimationRenderProfiles.Lint
            ? new AnimationRenderOutput(null, null, null, Path.Combine(work, "frame-hashes.json")) { LintPath = Path.Combine(work, "lint.json") }
            : isFrame
            ? new AnimationRenderOutput(null, null, Path.Combine(work, "frames"), Path.Combine(work, "frame-hashes.json"))
            : overlay is not null
            ? new AnimationRenderOutput(Path.Combine(work, "partial.mov"), finalPath, null, Path.Combine(work, "frame-hashes.json"))
            : new AnimationRenderOutput(Path.Combine(work, "partial.mp4"), finalPath, null, Path.Combine(work, "frame-hashes.json"));
        return new AnimationRenderInput(
            jobId,
            revision.Project.Id,
            revision.Revision.Id,
            profile,
            composition,
            new AnimationRenderRuntime(1, environment.Runtime.Entry, environment.Runtime.BundleSha256),
            environment.Browser,
            new AnimationRenderFfmpeg(environment.Ffmpeg),
            fonts,
            assets,
            roots.Distinct(StringComparer.OrdinalIgnoreCase).ToArray(),
            work,
            AnimationRenderCapture.ForProfile(profile, composition.GetFormat()),
            isFrame ? AnimationRenderPlan.ForFrames()
                : overlay is not null ? AnimationRenderPlan.ForRange(overlay.StartFrame, overlay.EndFrame,
                    AnimationRenderPlan.PerspectiveCuts(composition, revision.Context.Manifest.Manifest, overlay.StartFrame, overlay.EndFrame))
                : AnimationRenderPlan.ForVideo(composition.DurationFrames,
                    AnimationRenderPlan.PerspectiveCuts(composition, revision.Context.Manifest.Manifest, 0, composition.DurationFrames)),
            isFrame ? frames : null,
            // The overlay packs the PNG captures without re-encoding: no H.264 encoder.
            isFrame || overlay is not null ? null : new AnimationRenderEncoder(environment.EncoderPreference),
            mix is null ? null : new AnimationRenderAudio(mix),
            output) { Overlay = overlay };
    }

    /// <summary>
    /// The project assets the composition references, verified against their import record, ordered by id; and the video
    /// frame bound for the frames <paramref name="profile"/> extracts (the overlay range or the frames of a frame request,
    /// plus the frame the runtime mounts in <c>ready</c>; otherwise the whole composition): the same windows the renderer
    /// uses (<see cref="AnimationVideoFrames.ProfileWindows"/>, twin of <c>profileWindows</c> in video-frames.mjs).
    /// </summary>
    internal IReadOnlyList<AnimationRenderAsset> RenderAssets(AnimationValidatedRevision revision, AnimationComposition composition,
        string profile, IReadOnlyList<int>? frames, AnimationRenderOverlay? overlay)
    {
        var files = revision.Context.ProjectAssets;
        if (files.Count == 0) return [];
        var byId = files.ToDictionary(file => file.Asset.AssetId.ToString(), StringComparer.Ordinal);
        PlannedVideoFrames(revision, composition, profile, frames, overlay);
        return AnimationAssetReferences.Find(composition, byId.Keys).Select(id =>
        {
            var file = byId[id];
            (assetStore ?? throw new InvalidOperationException("Store de assets ausente.")).Verify(file);
            return new AnimationRenderAsset(id, file.Asset.Kind, file.Path, file.Asset.Sha256);
        }).ToArray();
    }

    /// <summary>Video frames the renderer extracts for <paramref name="profile"/>, refused above the bound of the format.</summary>
    private static int PlannedVideoFrames(AnimationValidatedRevision revision, AnimationComposition composition, string profile,
        IReadOnlyList<int>? frames, AnimationRenderOverlay? overlay) =>
        AnimationVideoFrames.CheckLimit(AnimationVideoFrames.Usages(composition,
            revision.Context.ProjectAssets.ToDictionary(file => file.Asset.AssetId.ToString(), file => file.Asset.Kind, StringComparer.Ordinal),
            AnimationVideoFrames.ProfileWindows(profile, frames, overlay)), AnimationVideoFrames.MaxExtractedFramesOf(composition.GetFormat()));

    /// <summary>
    /// Seconds a queued render should take, only to order the machine queue; null when the request cannot be read. The history
    /// of the row is mostly of short examples: a resumed render of three minutes entered as one of 21 seconds. The chunks an
    /// interrupted render left are not drawn again (docs/index.html#animacao-retomada).
    /// </summary>
    internal async Task<double?> RenderEstimateAsync(Guid jobId, CancellationToken ct)
    {
        try
        {
            if (await AnimationStore.ReadAsync<AnimationRenderRequest>(Request(jobId), ct) is not { } request) return null;
            if (request.Overlay is { } overlay) return RenderEstimate(overlay.Frames, 0);
            var revision = await store.LoadValidatedAsync(request.ProjectId, request.RevisionId, ct);
            // The renderer signs each finished chunk with a .json; one it later refuses only makes the estimate a little short.
            var chunks = new DirectoryInfo(store.RenderChunksPath(revision.Revision.Id, request.Profile));
            return RenderEstimate(revision.Composition.DurationFrames, chunks.Exists ? chunks.EnumerateFiles("chunk-*.json").Count() : 0);
        }
        // The job says what is wrong with the revision or the machine when it runs, not the queue.
        catch (Exception error) when (error is not OperationCanceledException) { return null; }
    }

    internal static double RenderEstimate(int frames, int readyChunks) =>
        RenderStartS + Math.Max(0, frames - readyChunks * AnimationRenderPlan.DefaultChunkFrames) * RenderFrameS;

    // Two stretches of one 1920x1080 video on the desktop, 24/12/2026: 9,000 frames in 165 s and 9,710 in 180 s.
    private const double RenderStartS = 5;
    private const double RenderFrameS = 0.018;

    private void RequireDiskSpace(AnimationValidatedRevision revision, string profile)
    {
        var composition = revision.Composition;
        var chunks = new DirectoryInfo(store.RenderChunksPath(revision.Revision.Id, profile));
        AnimationDiskBudget.Require(composition.GetFormat(),
            AnimationDiskBudget.Render(composition.DurationFrames, AnimationAudioMixer.HasAudio(composition),
                PlannedVideoFrames(revision, composition, profile, null, null), chunks.Exists ? chunks.EnumerateFiles("chunk-*.mp4").Sum(file => file.Length) : 0),
            store.RendersRoot, FreeBytes);
    }

    /// <summary>
    /// What interrupted work left behind: chunks nobody came back for (<see cref="KeptChunksAge"/>,
    /// <see cref="KeptInterruptedRenders"/>) and temporary folders of an API that died. Runs when a render starts: the queue
    /// runs one animation render at a time, so no other one is using its chunks, and the age protects frame and lint requests.
    /// </summary>
    private async Task PruneLeftoversAsync(Guid revision, string profile)
    {
        var own = store.RenderChunksPath(revision, profile);
        var chunks = Folders(store.RenderChunksRoot).Where(folder => ChunksFolder().IsMatch(folder.Name) && folder.FullName != own)
            .OrderByDescending(folder => folder.LastWriteTimeUtc).ToArray();
        for (var index = 0; index < chunks.Length; index++)
            if (index >= KeptInterruptedRenders - 1 || IsOlder(chunks[index], KeptChunksAge)) await DeleteDirectoryAsync(chunks[index].FullName);
        await DeleteOldAsync(store.ScratchRoot);
        foreach (var render in Folders(store.RendersRoot))
            foreach (var name in new[] { "work", "audio" })
                if (new DirectoryInfo(Path.Combine(render.FullName, name)) is { Exists: true } left && IsOlder(left, LeftoverAge))
                    await DeleteDirectoryAsync(left.FullName);
    }

    [System.Text.RegularExpressions.GeneratedRegex("^[0-9a-f]{32}-(draft|delivery)$")]
    private static partial System.Text.RegularExpressions.Regex ChunksFolder();

    private static DirectoryInfo[] Folders(string root) => Directory.Exists(root) ? new DirectoryInfo(root).GetDirectories() : [];

    private static bool IsOlder(DirectoryInfo folder, TimeSpan age) => DateTime.UtcNow - folder.LastWriteTimeUtc > age;

    /// <summary>Deletes the temporary folders in <paramref name="root"/> that a dead process left.</summary>
    internal static async Task DeleteOldAsync(string root)
    {
        foreach (var folder in Folders(root))
            if (IsOlder(folder, LeftoverAge)) await DeleteDirectoryAsync(folder.FullName);
    }

    /// <summary>
    /// Runs <c>node animation/render/cli.mjs --input &lt;file&gt; --watch-stdin</c>. Success needs exit 0 and a final
    /// <c>result</c> event; otherwise the last <c>error</c> event (or the exit code) becomes the failure. The renderer
    /// never promotes (<c>--promote</c> is for manual use only). Stderr is free-form diagnostics: only a bounded tail is kept.
    /// <paramref name="chunks"/> is the folder of <c>--resume-dir</c>, for a video that can be resumed.
    /// </summary>
    private async Task RunRendererAsync(string inputFile, AnimationRendererProtocol protocol, TimeSpan timeout, CancellationToken ct,
        string? chunks = null)
    {
        tools.RequireRenderer();
        var stderr = new Queue<string>();
        void Stderr(string line)
        {
            lock (stderr)
            {
                stderr.Enqueue(AnimationRendererProtocol.Bounded(line, 300));
                while (stderr.Count > 20) stderr.Dequeue();
            }
        }
        string[] Tail() { lock (stderr) return stderr.ToArray(); }
        int exit;
        try
        {
            exit = await renderer.RunAsync(tools.Options.Node, [tools.RendererCli, "--input", inputFile, "--watch-stdin", .. chunks is null ? Array.Empty<string>() : ["--resume-dir", chunks]], tools.Root,
                protocol.Feed, Stderr, timeout, ct);
        }
        catch (TimeoutException)
        {
            throw new AnimationRenderFailedException(new("render.timeout", $"O renderer passou de {timeout.TotalMinutes:0} minutos e foi encerrado." +
                    (chunks is null ? "" : " Os trechos prontos ficaram guardados: peça o render de novo para continuar deles."),
                null, null, Tail(), protocol.GarbageLines, protocol.GarbageSamples, protocol.Warnings, DateTimeOffset.UtcNow));
        }
        if (exit != 0)
        {
            var (code, message) = protocol.Error ?? ("render.process_failed", $"O renderer saiu com o código {exit} sem evento de erro.");
            throw new AnimationRenderFailedException(new(code, message, exit, BoundedDetail(protocol.Terminal), Tail(),
                protocol.GarbageLines, protocol.GarbageSamples, protocol.Warnings, DateTimeOffset.UtcNow));
        }
        if (!protocol.Completed)
            throw new AnimationRenderFailedException(new("render.protocol_violation",
                "O renderer saiu com 0 sem um evento result completed como última linha JSON.", 0, BoundedDetail(protocol.LastEvent), Tail(),
                protocol.GarbageLines, protocol.GarbageSamples, protocol.Warnings, DateTimeOffset.UtcNow));
    }

    private async Task<AnimationProbeResult> ProbeAsync(string ffprobe, string file, int frames, CancellationToken ct)
    {
        try
        {
            var result = await processes.RunAsync(ffprobe, AnimationProbe.Arguments(file), ct, timeout: LongLimit(TimeSpan.FromMinutes(2), frames));
            return AnimationProbe.Parse(result.StandardOutput);
        }
        catch (Exception error) when (error is ProcessFailedException or System.Text.Json.JsonException)
        {
            throw new AnimationRenderFailedException(new("render.probe_failed", "O ffprobe não conseguiu ler o MP4 parcial.", null, null,
                [], 0, [], [], DateTimeOffset.UtcNow));
        }
    }

    private static AnimationRenderFailedException Failed(string code, string message, AnimationRendererProtocol protocol) =>
        new(new(code, message, 0, null, [], protocol.GarbageLines, protocol.GarbageSamples, protocol.Warnings, DateTimeOffset.UtcNow));

    /// <summary>The renderer's <c>detail</c> is kept only when small: it is untrusted and goes back to agents.</summary>
    private static JsonNode? BoundedDetail(JsonObject? terminal)
    {
        var detail = terminal?["detail"];
        return detail is not null && detail.ToJsonString().Length <= 8192 ? detail.DeepClone() : null;
    }

    private static bool IsPng(string file, int? width, int? height)
    {
        if (!File.Exists(file)) return false;
        Span<byte> header = stackalloc byte[24];
        using (var stream = File.OpenRead(file))
            if (stream.ReadAtLeast(header, 24, throwOnEndOfStream: false) < 24) return false;
        if (!header[..8].SequenceEqual((ReadOnlySpan<byte>)[0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])) return false;
        var w = System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(header[16..20]);
        var h = System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(header[20..24]);
        return (width is null || w == width) && (height is null || h == height);
    }

    private string PreviewDirectory(AnimationValidatedRevision revision)
    {
        var runtime = tools.RequireRuntime();
        var key = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(runtime.BundleSha256 + "|" + revision.Context.Manifest.Sha256)))[..16];
        return store.PreviewPath(revision.Project.Id, revision.Revision.Id, key);
    }

    private static string FramePath(string cache, int frame) => Path.Combine(cache, $"frame-{frame}.png");

    private static string Sha256(string file)
    {
        using var stream = File.OpenRead(file);
        return Convert.ToHexStringLower(SHA256.HashData(stream));
    }

    /// <summary>Recreates an empty folder; the renderer refuses a work folder that is not empty.</summary>
    private static async Task ResetDirectoryAsync(string folder)
    {
        await DeleteDirectoryAsync(folder);
        Directory.CreateDirectory(folder);
    }

    /// <summary>
    /// Deletes a folder, retrying briefly: after a killed render, FFmpeg or Chromium may hold a file for a moment on
    /// Windows. Failing to clean up never hides the job's own outcome.
    /// </summary>
    internal static async Task DeleteDirectoryAsync(string folder)
    {
        for (var attempt = 0; attempt < 10 && Directory.Exists(folder); attempt++)
        {
            try { Directory.Delete(folder, true); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                await Task.Delay(200 * (attempt + 1), CancellationToken.None);
            }
        }
    }

    private string Request(Guid id) => Path.Combine(store.RenderPath(id), "request.json");
    internal string InputFile(Guid id) => Path.Combine(store.RenderPath(id), "render-input.json");
    internal string WorkDirectory(Guid id) => Path.Combine(store.RenderPath(id), "work");
    /// <summary>The mix and its intermediate files; a sibling of <c>work/</c>, which the renderer requires empty.</summary>
    internal string AudioDirectory(Guid id) => Path.Combine(store.RenderPath(id), "audio");
    internal string Output(Guid id) => Path.Combine(store.RenderPath(id), "animation.mp4");
    private string OutputFor(Guid id, string profile) => profile == AnimationRenderProfiles.Overlay ? OverlayOutput(id) : Output(id);
    private string Outcome(Guid id) => Path.Combine(store.RenderPath(id), "result.json");
    private string Failure(Guid id) => Path.Combine(store.RenderPath(id), "failure.json");
    private string JobLint(Guid id) => Path.Combine(store.RenderPath(id), "lint.json");
    private string FrameHashes(Guid id) => Path.Combine(store.RenderPath(id), "frame-hashes.json");
}
