using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.VisualAssets;
using ClipForge.Core.Timeline;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Timeline;

public sealed partial class TimelineService(IDbContextFactory<AppDbContext> dbFactory, AppPaths paths, TimeProvider clock,
    INarrativeRenderer renderer, VisualAssetStorage visualAssetStorage) : IApprovedTimelineOutput
{
    private const string Approved = "approved";
    private const string Rejected = "rejected";
    private const string Preview = "preview";
    private const string Final = "final";

    public Task<TimelineState> GetAsync(Guid id, CancellationToken ct) => InTransactionAsync(false, (db, token) => ReadStateAsync(db, id, token), ct);

    public Task<TimelineTemplate> GetTemplateAsync(Guid id, CancellationToken ct) => InTransactionAsync(false, async (db, token) =>
        await TemplateAsync(db, id, await CurrentNarrationAsync(db, id, token), token), ct);

    public Task<TimelineRevisionDetail> GetRevisionAsync(Guid id, Guid revisionId, CancellationToken ct) => InTransactionAsync(false,
        async (db, token) => await RevisionDetailAsync(db, await FindRevisionAsync(db, id, revisionId, token), token), ct);

    public Task<TimelineRevisionDetail> CreateRevisionAsync(Guid id, CreateTimelineRevisionRequest input, string key, CancellationToken ct)
    {
        if (TimelineValidation.Validate(input.Document) is { } error)
            throw BadRequest("invalid_timeline_document", error);
        if (input.ExpectedRevisionId == Guid.Empty)
            throw BadRequest("invalid_timeline_revision", "Informe a revisão atual esperada ou null para a primeira revisão.");
        var document = input.Document!;
        var json = JsonSerializer.Serialize(document, ProductionJson.Options);
        var documentHash = ContentDigest.GetHash(System.Text.Encoding.UTF8.GetBytes(json));
        return MutateAsync(id, "create_timeline_revision", new { input.ExpectedRevisionId, documentHash }, key, input.Actor,
            async (db, now, token) =>
            {
                await NarrationTests.RefuseAsync(db, document.NarrationRevisionId, token);
                var current = await CurrentRevisionAsync(db, id, token);
                if (current?.Id != input.ExpectedRevisionId)
                    throw Conflict("stale_timeline_revision", "A revisão atual da timeline mudou. Releia o estado antes de salvar.");
                if (current?.DocumentSha256 == documentHash)
                    throw Conflict("unchanged_timeline_document", "O documento já está na revisão atual.");
                var narration = await CurrentNarrationAsync(db, id, token);
                var selections = await CurrentVisualSelectionsAsync(db, narration.ScriptRevisionId, token);
                RequireCurrentVisuals(document, selections);
                await ResolveSourcesAsync(db, id, narration, document, token);
                // Existing receipts and revisions remain readable, but a new revision cannot select a soundtrack.
                if (document.Music is not null)
                    throw BadRequest("timeline_music_retired", "Uma nova revisão da timeline narrativa deve ser salva sem música.");
                var revision = new TimelineRevision
                {
                    Id = Guid.NewGuid(), ProductionProjectId = id, NarrationRevisionId = narration.Id, ScriptRevisionId = narration.ScriptRevisionId,
                    Number = (current?.Number ?? 0) + 1, DocumentJson = json, DocumentSha256 = documentHash, CreatedAt = now,
                };
                db.Set<TimelineRevision>().Add(revision);
                return new ReceiptTarget(RevisionId: revision.Id);
            }, async (db, target, token) => await RevisionDetailAsync(db, await FindRevisionAsync(db, id, target.RevisionId!.Value, token), token), ct);
    }

    public Task<TimelineJobPreview> PreviewJobAsync(Guid id, EnqueueTimelineJobRequest input, CancellationToken ct)
    {
        ValidateJobCommand(input);
        return InTransactionAsync(false, async (db, token) =>
        {
            var request = await CurrentRenderRequestAsync(db, id, input, token);
            return new TimelineJobPreview(input.RevisionId, input.Mode!, request.Scenes.Count,
                request.Scenes.Sum(row => row.FrameCount), TimelineDocument.FramesPerSecond);
        }, ct);
    }

    internal static async Task<IReadOnlyDictionary<Guid, JobProject>> JobProjectsAsync(AppDbContext db, IReadOnlyList<Job> jobs, CancellationToken ct)
    {
        var ids = jobs.Select(job => job.Id).ToArray();
        return await ProductionJobProjects.NameAsync(db, await db.Set<TimelineWork>().AsNoTracking().Where(work => ids.Contains(work.JobId))
            .Join(db.Set<TimelineRevision>(), work => work.RevisionId, revision => revision.Id, (work, revision) => new { work.JobId, revision.ProductionProjectId })
            .ToDictionaryAsync(link => link.JobId, link => link.ProductionProjectId, ct), ct);
    }

    public Task<TimelineJobDetail> EnqueueAsync(Guid id, EnqueueTimelineJobRequest input, string key, CancellationToken ct)
    {
        ValidateJobCommand(input);
        return MutateAsync(id, "enqueue_timeline_" + input.Mode, new { input.RevisionId, input.Mode }, key, input.Actor,
            async (db, now, token) =>
            {
                await CurrentRenderRequestAsync(db, id, input, token);
                var existing = await db.Set<TimelineWork>().AsNoTracking().Where(row => row.RevisionId == input.RevisionId && row.Mode == input.Mode
                    && (row.OutputId != null || row.Job.Status == JobStatus.Queued || row.Job.Status == JobStatus.Running))
                    .Select(row => (Guid?)row.JobId).SingleOrDefaultAsync(token);
                if (existing is { } jobId)
                    return new ReceiptTarget(RevisionId: input.RevisionId, JobId: jobId);

                var job = Job.Create(JobKinds.NarrativeRender);
                job.CreatedAt = now;
                db.Jobs.Add(job);
                db.Set<TimelineWork>().Add(new TimelineWork { JobId = job.Id, RevisionId = input.RevisionId, Mode = input.Mode! });
                return new ReceiptTarget(RevisionId: input.RevisionId, JobId: job.Id);
            }, async (db, target, token) => JobDetail(await FindWorkAsync(db, target.JobId!.Value, token)), ct);
    }

    public Task<TimelineOutputDetail> ReviewOutputAsync(Guid id, Guid outputId, ReviewTimelineOutputRequest input, string key, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(input.Actor);
        if (input.Actor?.IsAgent == true)
            throw new ProductionRequestException(403, "human_review_required", "Somente uma pessoa pode aprovar ou rejeitar o vídeo final.");
        ProductionProjectService.ValidateConfirmation(input.Confirmed, input.Reason);
        if (input.Decision is not (Approved or Rejected))
            throw BadRequest("invalid_timeline_decision", "Informe approved ou rejected.");
        return MutateAsync(id, input.Decision == Approved ? "approve_timeline_output" : "reject_timeline_output",
            new { outputId, input.Decision, input.Reason }, key, input.Actor, async (db, now, token) =>
            {
                var output = await FindOutputAsync(db, id, outputId, token);
                if (output.Mode != Final || output.Review is not null)
                    throw Conflict("timeline_output_not_reviewable", "Somente o vídeo final sem decisão pode ser revisado.");
                var revision = await RequireCurrentRevisionAsync(db, id, output.RevisionId, token);
                if (input.Decision == Approved)
                    await CheckOutputFileAsync(output, token);
                db.Set<TimelineOutputReview>().Add(new TimelineOutputReview
                {
                    OutputId = output.Id, Decision = input.Decision!, Reason = input.Reason, ReviewedAt = now,
                });
                return new ReceiptTarget(RevisionId: revision.Id, OutputId: outputId);
            }, async (db, target, token) => OutputDetail(await FindOutputAsync(db, id, target.OutputId!.Value, token)), ct, true, input.Reason);
    }

    public Task<TimelineVideoFile> ReadVideoAsync(Guid id, Guid outputId, CancellationToken ct) => InTransactionAsync(false, async (db, token) =>
    {
        var output = await FindOutputAsync(db, id, outputId, token);
        return new TimelineVideoFile(RequireLocalFile(OutputPath(output)), output.VideoSha256);
    }, ct);

    public Task<TimelineApprovedOutput> GetApprovedOutputAsync(Guid id, CancellationToken ct) => InTransactionAsync(false,
        (db, token) => RequireCurrentApprovedOutputAsync(db, id, null, token), ct);

    public async Task<TimelineApprovedOutput> RequireCurrentApprovedOutputAsync(AppDbContext db, Guid id, Guid? expectedOutputId, CancellationToken ct)
    {
        await RequireActiveProjectAsync(db, id, ct);
        if (expectedOutputId is { } requested)
            await NarrationTests.RefuseAsync(db, requested, ct);
        var revision = await CurrentRevisionAsync(db, id, ct) ?? throw ApprovedOutputRequired();
        await RequireCurrentRevisionAsync(db, id, revision.Id, ct);
        var output = await db.Set<TimelineOutput>().AsNoTracking().Include(row => row.Review)
            .SingleOrDefaultAsync(row => row.RevisionId == revision.Id && row.Mode == Final, ct);
        if (output?.Review?.Decision != Approved || expectedOutputId is { } expected && expected != output.Id)
            throw ApprovedOutputRequired();
        return await ApprovedOutputAsync(db, revision, output, ct);
    }

    public Task<TimelineApprovedOutput> ReadApprovedOutputAsync(Guid id, Guid outputId, CancellationToken ct) => InTransactionAsync(false, async (db, token) =>
    {
        var output = await FindOutputAsync(db, id, outputId, token);
        if (output.Mode != Final || output.Review?.Decision != Approved)
            throw ApprovedOutputRequired();
        return await ApprovedOutputAsync(db, await FindRevisionAsync(db, id, output.RevisionId, token), output, token);
    }, ct);

    public async Task ProcessJobAsync(Guid jobId, CancellationToken ct)
    {
        var request = await InTransactionAsync(false, async (db, token) =>
        {
            var work = await FindWorkAsync(db, jobId, token);
            if (work.OutputId is not null)
                return null;
            if (work.Job.Status != JobStatus.Running)
                throw new InvalidOperationException("O job da timeline já não está em execução.");
            var revision = await db.Set<TimelineRevision>().AsNoTracking().SingleAsync(row => row.Id == work.RevisionId, token);
            var document = ReadDocument(revision);
            return PrepareRenderRequest(revision, work.Mode, await ResolveRevisionAsync(db, revision, document, token), document,
                await ReadMusicAsync(db, revision.ProductionProjectId, document, token));
        }, ct);
        if (request is null)
            return;

        var rendered = await renderer.RenderAsync(request, (progress, token) => ReportProgressAsync(jobId, progress, token), ct);
        if (rendered.ReusedScenes > 0) Scheduling.JobMemoryMeter.NoteReused();      // a sealed output counts them all
        var expectedFrames = request.Scenes.Sum(row => row.FrameCount);
        var path = paths.SafeUnderRoot(rendered.AbsolutePath);
        var outputFolder = Path.Combine(paths.Root, "production", "timeline", "outputs") + Path.DirectorySeparatorChar;
        var dimensionsValid = request.Mode == Final ? rendered.Width == TimelineDocument.Width && rendered.Height == TimelineDocument.Height
            : rendered.Width > 0 && rendered.Height > 0 && rendered.Width <= TimelineDocument.Width && rendered.Height <= TimelineDocument.Height
                && (long)rendered.Width * TimelineDocument.Height == (long)rendered.Height * TimelineDocument.Width;
        if (!path.StartsWith(outputFolder, StringComparison.OrdinalIgnoreCase) || !dimensionsValid || rendered.DurationFrames != expectedFrames
            || rendered.ReusedScenes < 0 || rendered.ReusedScenes > request.Scenes.Count || await FileHashAsync(path, ct) != rendered.Sha256)
            throw new InvalidOperationException("Resultado de render incompatível com a revisão solicitada.");

        await InTransactionAsync(true, async (db, token) =>
        {
            var work = await db.Set<TimelineWork>().Include(row => row.Job).SingleAsync(row => row.JobId == jobId, token);
            if (work.OutputId is not null)
                return false;
            if (work.Job.Status != JobStatus.Running)
                throw new InvalidOperationException("O job da timeline já não está em execução.");
            // The file is finalized and verified before a receipt makes it visible. Older outputs remain available.
            var output = new TimelineOutput
            {
                Id = Guid.NewGuid(), RevisionId = work.RevisionId, Mode = work.Mode,
                VideoSha256 = rendered.Sha256, RelativePath = Path.GetRelativePath(paths.Root, path), DurationFrames = rendered.DurationFrames,
                Width = rendered.Width, Height = rendered.Height, ReusedScenes = rendered.ReusedScenes, CreatedAt = clock.GetUtcNow(),
            };
            db.Set<TimelineOutput>().Add(output);
            work.OutputId = output.Id;
            await db.SaveChangesAsync(token);
            return true;
        }, ct);
    }

    private async Task ReportProgressAsync(Guid id, int progress, CancellationToken ct)
    {
        var bounded = Math.Clamp(progress, 5, 98);
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Jobs.Where(row => row.Id == id && row.Status == JobStatus.Running && row.Progress < bounded)
            .ExecuteUpdateAsync(setter => setter.SetProperty(row => row.Progress, bounded), ct);
    }

    private async Task<TimelineRevision> RequireCurrentRevisionAsync(AppDbContext db, Guid id, Guid revisionId, CancellationToken ct)
    {
        await NarrationTests.RefuseAsync(db, revisionId, ct);
        var revision = await CurrentRevisionAsync(db, id, ct);
        if (revision?.Id != revisionId)
            throw Conflict("stale_timeline_revision", "A revisão atual da timeline mudou. Selecione a revisão vigente.");
        var approvedNarration = await CurrentNarrationAsync(db, id, ct);
        if (approvedNarration.Id != revision.NarrationRevisionId)
            throw Conflict("stale_timeline_narration", "A timeline está vinculada a uma narração anterior. Crie uma revisão da timeline.");
        RequireCurrentVisuals(ReadDocument(revision), await CurrentVisualSelectionsAsync(db, revision.ScriptRevisionId, ct));
        return revision;
    }

    private async Task<NarrativeRenderRequest> CurrentRenderRequestAsync(AppDbContext db, Guid id, EnqueueTimelineJobRequest command, CancellationToken ct)
    {
        var revision = await RequireCurrentRevisionAsync(db, id, command.RevisionId, ct);
        var document = ReadDocument(revision);
        var sources = await ResolveRevisionAsync(db, revision, document, ct);
        return PrepareRenderRequest(revision, command.Mode!, sources, document, await ReadMusicAsync(db, id, document, ct));
    }

    private static void ValidateJobCommand(EnqueueTimelineJobRequest command)
    {
        ProductionProjectService.ValidateActor(command.Actor);
        if (command.RevisionId == Guid.Empty || command.Mode is not (Preview or Final))
            throw BadRequest("invalid_timeline_job", "Informe a revisão e o modo preview ou final.");
    }

    private async Task<TimelineApprovedOutput> ApprovedOutputAsync(AppDbContext db, TimelineRevision revision, TimelineOutput output, CancellationToken ct)
    {
        var path = await CheckOutputFileAsync(output, ct);
        var document = ReadDocument(revision);
        var music = await ReadMusicAsync(db, revision.ProductionProjectId, document, ct);
        return new TimelineApprovedOutput(output.Id, revision.ProductionProjectId, revision.Id, revision.NarrationRevisionId,
            revision.ScriptRevisionId, revision.DocumentSha256, output.VideoSha256, path, output.DurationFrames, TimelineDocument.FramesPerSecond,
            output.Width, output.Height, output.Review!.ReviewedAt, document,
            music is null ? null : new TimelineLicensedMusic(music.Id, music.Title, music.Creator, music.License, music.Sha256, music.Authorization, music.SourceUrl),
            SceneSpans(await ResolveRevisionAsync(db, revision, document, ct)));
    }

    private async Task<string> CheckOutputFileAsync(TimelineOutput output, CancellationToken ct)
    {
        var path = RequireLocalFile(OutputPath(output));
        if (await FileHashAsync(path, ct) != output.VideoSha256)
            throw Conflict("timeline_output_changed", "O vídeo local difere do resultado renderizado. Verifique o armazenamento.");
        return path;
    }

    private string OutputPath(TimelineOutput output) => paths.SafeUnderRoot(Path.Combine(paths.Root, output.RelativePath));

    private static async Task<string> FileHashAsync(string filename, CancellationToken ct)
    {
        await using var stream = File.OpenRead(filename);
        return Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct));
    }

    private static ProductionRequestException ApprovedOutputRequired() => Conflict("approved_timeline_output_required", "Aprove o vídeo final da timeline vigente antes de empacotar.");
    private static ProductionRequestException BadRequest(string code, string text) => new(400, code, text);
    private static ProductionRequestException NotFound(string code, string text) => new(404, code, text);
    private static ProductionRequestException Conflict(string code, string text) => new(409, code, text);

    private async Task<T> InTransactionAsync<T>(bool write, Func<AppDbContext, CancellationToken, Task<T>> run, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // Reserve the SQLite writer before checking expected revisions, active jobs and the audit receipt.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: !write);
        await db.Database.UseTransactionAsync(transaction, ct);
        var result = await run(db, ct);
        if (write)
            await transaction.CommitAsync(ct);
        return result;
    }

    private Task<T> MutateAsync<T>(Guid id, string action, object payload, string key, ProductionActor? actor,
        Func<AppDbContext, DateTimeOffset, CancellationToken, Task<ReceiptTarget>> apply,
        Func<AppDbContext, ReceiptTarget, CancellationToken, Task<T>> read, CancellationToken ct, bool? confirmed = null, string? reason = null)
    {
        ProductionProjectService.ValidateActor(actor);
        if (!RequestIdentifier.IsIdentifier(key))
            throw BadRequest("invalid_idempotency_key", "Informe um único Idempotency-Key válido de até 128 caracteres.");
        var fingerprint = ContentDigest.GetHash(JsonSerializer.SerializeToUtf8Bytes(new { version = 1, id, action, payload }, ProductionJson.Options));
        return InTransactionAsync(true, async (db, token) =>
        {
            var previous = await db.Set<TimelineOperation>().AsNoTracking().SingleOrDefaultAsync(row => row.IdempotencyKey == key, token);
            if (previous is not null)
            {
                if (previous.Fingerprint != fingerprint)
                    throw Conflict("idempotency_conflict", "O Idempotency-Key já foi usado com outra operação da timeline.");
                return await read(db, new(previous.RevisionId, previous.JobId, previous.OutputId, previous.MusicId), token);
            }
            var now = clock.GetUtcNow();
            var target = await apply(db, now, token);
            db.Set<TimelineOperation>().Add(new TimelineOperation
            {
                ProductionProjectId = id, RevisionId = target.RevisionId, JobId = target.JobId, OutputId = target.OutputId, MusicId = target.MusicId,
                IdempotencyKey = key, Fingerprint = fingerprint, Action = action, RequestId = actor?.RequestId ?? key,
                AgentRunId = actor?.AgentRunId, Skill = actor?.Skill, SkillVersion = actor?.SkillVersion, Confirmed = confirmed, Reason = reason, CreatedAt = now,
            });
            await db.SaveChangesAsync(token);
            return await read(db, target, token);
        }, ct);
    }

    private sealed record ReceiptTarget(Guid? RevisionId = null, Guid? JobId = null, Guid? OutputId = null, Guid? MusicId = null);
}
