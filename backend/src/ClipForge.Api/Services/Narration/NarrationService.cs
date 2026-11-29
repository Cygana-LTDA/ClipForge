using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scriptwriting;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Narration;

public sealed partial class NarrationService(
    IDbContextFactory<AppDbContext> dbFactory, INarrationWorker worker, AppPaths paths, TimeProvider timeProvider)
{
    private const string Approved = "approved";
    private const string Rejected = "rejected";

    public Task<IReadOnlyList<NarrationModel>> GetCatalogAsync(CancellationToken ct) => worker.GetCatalogAsync(ct);

    public Task<NarrationState> GetAsync(Guid id, CancellationToken ct) =>
        WithTransactionAsync(write: false, (db, token) => ReadStateAsync(db, id, token), ct);

    public async Task<NarrationRevisionDetail> GetRevisionAsync(Guid id, Guid revisionId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        return Detail(await FindRevisionAsync(db, id, revisionId, ct));
    }

    public async Task<NarrationAudioFile> GetAudioAsync(Guid id, Guid revisionId, Guid? segmentId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var revision = await FindRevisionAsync(db, id, revisionId, ct);
        var checksum = segmentId is null ? revision.AudioSha256 : FindSegment(revision, segmentId.Value).AudioSha256;
        var path = ArtifactPath(checksum);
        if (!File.Exists(path))
            throw NotFound("narration_audio_not_found", "O arquivo de áudio registrado não está disponível no armazenamento local.");
        return new NarrationAudioFile(path, checksum);
    }

    public Task<NarrationVoiceProfile> CreateProfileAsync(Guid id, CreateNarrationProfileRequest input, string key, CancellationToken ct)
    {
        var language = input.Language ?? "en-us";
        if (input.ExpectedScriptRevisionId == Guid.Empty || string.IsNullOrWhiteSpace(input.ModelId)
            || string.IsNullOrWhiteSpace(input.Voice) || input.Speed is < 0.7m or > 1.3m
            || language is not ("en-us" or "en-gb"))
            throw BadRequest("invalid_narration_profile", "Informe o roteiro aprovado, modelo, voz, idioma en-us ou en-gb e velocidade de 0,7 a 1,3.");
        return MutateAsync("create_narration_profile", id,
            new { input.ExpectedScriptRevisionId, input.ModelId, input.Voice, input.Speed, language }, input.Actor, key, null, null,
            async (db, now, token) =>
            {
                await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, id, input.ExpectedScriptRevisionId, token);
                var catalog = await worker.GetCatalogAsync(token);
                var candidates = catalog.Where(model => model.Id == input.ModelId && model.Voices.Contains(input.Voice)).ToArray();
                if (candidates.Length != 1)
                    throw BadRequest("narration_model_unavailable", "Selecione um modelo instalado e uma voz disponível para ele.");
                var model = candidates[0];
                var document = new NarrationVoiceProfileDocument(model.Id, model.Version, model.ModelSha256, model.VoicesSha256,
                    input.Voice, input.Speed, language);
                var lastNumber = await db.Set<NarrationProfile>().Where(row => row.ProductionProjectId == id)
                    .MaxAsync(row => (int?)row.Number, token) ?? 0;
                var profileId = Guid.NewGuid();
                db.Set<NarrationProfile>().Add(new NarrationProfile
                {
                    Id = profileId, ProductionProjectId = id, Number = lastNumber + 1, CreatedAt = now,
                    DocumentJson = Serialize(document),
                });
                return new OperationTarget(ProfileId: profileId);
            }, async (db, target, token) => ProfileDetail(await FindProfileAsync(db, id, target.ProfileId!.Value, token)), ct);
    }

    public Task<NarrationJobPreview> PreviewJobAsync(Guid id, EnqueueNarrationRequest input, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(input.Actor);
        var forced = ValidateJobInput(input);
        return WithTransactionAsync(write: false, async (db, token) =>
        {
            var setup = await CheckJobStateAsync(db, id, input, forced, token);
            var paragraphs = BuildParagraphs(setup.Script.Document, ReadProfile(setup.Profile));
            var hashes = paragraphs.Select(paragraph => paragraph.InputSha256).ToHashSet(StringComparer.Ordinal);
            var available = await ReusableAudioAsync(db, id, hashes, token);
            var reused = paragraphs.Count(item => !forced.Contains(item.Paragraph.Id) && available.ContainsKey(item.InputSha256));
            return new NarrationJobPreview(input.ScriptRevisionId, input.ProfileId, input.ExpectedRevisionId, paragraphs.Count,
                forced.Length, reused, paragraphs.Count - reused);
        }, ct);
    }

    public Task<NarrationJobDetail> EnqueueAsync(Guid id, EnqueueNarrationRequest input, string key, CancellationToken ct)
    {
        var forced = ValidateJobInput(input);
        return MutateAsync("enqueue_narration", id, new { input.ScriptRevisionId, input.ProfileId, input.ExpectedRevisionId, forced },
            input.Actor, key, null, null, async (db, now, token) =>
            {
                var setup = await CheckJobStateAsync(db, id, input, forced, token);
                await EnsureInstalledAsync(ReadProfile(setup.Profile), token);
                var job = Job.Create(JobKinds.Narrate);
                job.CreatedAt = now;
                db.Jobs.Add(job);
                db.Set<NarrationWork>().Add(new NarrationWork
                {
                    JobId = job.Id, ProductionProjectId = id, ScriptRevisionId = input.ScriptRevisionId,
                    ProfileId = input.ProfileId, ExpectedRevisionId = input.ExpectedRevisionId,
                    RegenerateParagraphIdsJson = Serialize(forced),
                });
                return new OperationTarget(JobId: job.Id, ProfileId: input.ProfileId);
            }, async (db, target, token) =>
                JobDetail(await db.Set<NarrationWork>().AsNoTracking().Include(item => item.Job)
                    .SingleAsync(item => item.JobId == target.JobId, token)), ct);
    }

    public Task<NarrationState> ReviewAsync(Guid id, Guid revisionId, Guid? segmentId, ReviewNarrationRequest input, string key,
        CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(input.Actor);
        if (input.Actor?.IsAgent == true)
            throw new ProductionRequestException(StatusCodes.Status403Forbidden, "human_review_required",
                "Somente uma pessoa pode registrar a aprovação ou rejeição de áudio.");
        ProductionProjectService.ValidateConfirmation(input.Confirmed, input.Reason);
        if (input.Decision is not (Approved or Rejected))
            throw BadRequest("invalid_narration_decision", "Informe approved ou rejected.");
        var action = input.Decision == Approved ? "approve_narration" : "reject_narration";
        if (segmentId is not null)
            action += "_segment";

        return MutateAsync(action, id, new { revisionId, segmentId, input.Decision, input.Reason }, input.Actor, key, true,
            input.Reason, async (db, now, token) =>
            {
                var current = await CurrentRevisionAsync(db, id, token);
                if (current is null || current.Id != revisionId)
                    throw Conflict("stale_narration_revision", "A revisão corrente de narração mudou. Consulte o estado atual.");
                await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, id, current.ScriptRevisionId, token);
                if (await HasActiveJobAsync(db, id, token))
                    throw Conflict("narration_generation_in_progress", "Aguarde a geração ou cancele o job para revisar.");
                if (current.Review is not null)
                    throw Conflict("narration_already_reviewed", "Esta revisão de narração já recebeu uma decisão.");
                if (segmentId is { } targetSegment)
                {
                    var segment = FindSegment(current, targetSegment);
                    if (segment.Review is not null)
                        throw Conflict("narration_segment_already_reviewed", "Este trecho já recebeu uma decisão. Regenere para revisá-lo novamente.");
                    db.Set<NarrationSegmentReview>().Add(new NarrationSegmentReview
                    {
                        SegmentId = segment.Id, Decision = input.Decision!, Reason = input.Reason, ReviewedAt = now,
                    });
                }
                else
                {
                    if (input.Decision == Approved && !AllSegmentsApproved(current))
                        throw Conflict("narration_segments_pending", "Aprove todos os trechos antes de aprovar a narração completa.");
                    db.Set<NarrationRevisionReview>().Add(new NarrationRevisionReview
                    {
                        NarrationRevisionId = revisionId, Decision = input.Decision!, Reason = input.Reason, ReviewedAt = now,
                    });
                }
                return new OperationTarget(RevisionId: revisionId, SegmentId: segmentId);
            }, (db, _, token) => ReadStateAsync(db, id, token), ct);
    }

    // Retries return a consistent state while audit preserves the original request impact.
    private Task<T> MutateAsync<T>(string action, Guid id, object payload, ProductionActor? actor, string key, bool? confirmed, string? reason,
        Func<AppDbContext, DateTimeOffset, CancellationToken, Task<OperationTarget>> apply,
        Func<AppDbContext, OperationTarget, CancellationToken, Task<T>> read, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(actor);
        if (!ProductionProjectService.IsIdentifier(key))
            throw BadRequest("invalid_idempotency_key", "Informe um Idempotency-Key válido de até 128 caracteres.");
        var fingerprint = Hash(new { version = 1, action, id, payload });
        return WithTransactionAsync(write: true, async (db, token) =>
        {
            var previous = await db.Set<NarrationOperation>().AsNoTracking().SingleOrDefaultAsync(row => row.IdempotencyKey == key, token);
            if (previous is not null)
            {
                if (previous.Fingerprint != fingerprint)
                    throw Conflict("idempotency_conflict", "O Idempotency-Key já foi usado para outra operação de narração.");
                return await read(db, new(previous.RevisionId, previous.SegmentId, previous.JobId, previous.ProfileId), token);
            }

            var now = timeProvider.GetUtcNow();
            var target = await apply(db, now, token);
            db.Set<NarrationOperation>().Add(new NarrationOperation
            {
                ProductionProjectId = id, RevisionId = target.RevisionId, SegmentId = target.SegmentId, JobId = target.JobId,
                ProfileId = target.ProfileId, IdempotencyKey = key, Fingerprint = fingerprint, Action = action,
                RequestId = actor?.RequestId ?? key, AgentRunId = actor?.AgentRunId, Skill = actor?.Skill, SkillVersion = actor?.SkillVersion,
                Confirmed = confirmed, Reason = reason, CreatedAt = now,
            });
            await db.SaveChangesAsync(token);
            return await read(db, target, token);
        }, ct);
    }

    private async Task<T> WithTransactionAsync<T>(bool write, Func<AppDbContext, CancellationToken, Task<T>> operation, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // SQLite's write reservation serializes queued-job checks and optimistic revision validation with publication.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: !write);
        await db.Database.UseTransactionAsync(transaction, ct);
        var result = await operation(db, ct);
        if (write)
            await transaction.CommitAsync(ct);
        return result;
    }

    private async Task<JobSetup> CheckJobStateAsync(AppDbContext db, Guid id, EnqueueNarrationRequest input, Guid[] forced, CancellationToken ct)
    {
        var script = await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, id, input.ScriptRevisionId, ct);
        var profile = await FindProfileAsync(db, id, input.ProfileId, ct);
        if (await HasActiveJobAsync(db, id, ct))
            throw Conflict("narration_generation_in_progress", "Já existe um job de narração ativo para esta produção.");
        var previous = await CurrentRevisionAsync(db, id, ct);
        EnsureBase(previous, input.ExpectedRevisionId);
        var sameSetup = previous is not null && previous.ScriptRevisionId == script.Id && previous.ProfileId == profile.Id;
        if (sameSetup && forced.Length == 0)
            throw BadRequest("regeneration_selection_required", "Selecione os parágrafos que deseja regenerar.");
        if (!sameSetup && forced.Length > 0)
            throw BadRequest("regeneration_base_required", "Regeneração seletiva exige a revisão atual com o mesmo roteiro e perfil.");
        var paragraphs = script.Document.Sections.SelectMany(section => section.Paragraphs).Select(paragraph => paragraph.Id).ToHashSet();
        if (forced.Any(paragraphId => !paragraphs.Contains(paragraphId)))
            throw BadRequest("invalid_narration_paragraph", "Selecione parágrafos da revisão aprovada do roteiro.");
        return new JobSetup(script, profile);
    }

    private async Task EnsureInstalledAsync(NarrationVoiceProfileDocument profile, CancellationToken ct)
    {
        var catalog = await worker.GetCatalogAsync(ct);
        if (!catalog.Any(model => model.Id == profile.ModelId && model.Version == profile.ModelVersion
            && model.ModelSha256 == profile.ModelSha256 && model.VoicesSha256 == profile.VoicesSha256 && model.Voices.Contains(profile.Voice)))
            throw Conflict("narration_model_unavailable", "O modelo ou arquivo de vozes do perfil não está disponível com o mesmo hash.");
    }

    private static void EnsureBase(NarrationRevision? current, Guid? expected)
    {
        if (current?.Id != expected)
            throw Conflict("stale_narration_revision", "A revisão corrente de narração mudou. Consulte o estado atual.");
    }

    private static Guid[] ValidateJobInput(EnqueueNarrationRequest input)
    {
        if (input.ScriptRevisionId == Guid.Empty || input.ProfileId == Guid.Empty || input.ExpectedRevisionId == Guid.Empty)
            throw BadRequest("invalid_narration_job", "Informe IDs de roteiro, perfil e revisão inicial ou atual.");
        var forced = input.RegenerateParagraphIds?.ToArray() ?? [];
        if (forced.Length > 400 || forced.Contains(Guid.Empty) || forced.Distinct().Count() != forced.Length)
            throw BadRequest("invalid_narration_paragraph", "Selecione até 400 IDs únicos e válidos de parágrafos.");
        return forced.Order().ToArray();
    }

    private static string Serialize<T>(T value) => JsonSerializer.Serialize(value, ProductionJson.Options);
    private static string Hash<T>(T value) => ProductionArtifactStore.GetHash(JsonSerializer.SerializeToUtf8Bytes(value, ProductionJson.Options));
    private static ProductionRequestException BadRequest(string code, string message) => new(StatusCodes.Status400BadRequest, code, message);
    private static ProductionRequestException Conflict(string code, string message) => new(StatusCodes.Status409Conflict, code, message);
    private static ProductionRequestException NotFound(string code, string message) => new(StatusCodes.Status404NotFound, code, message);

    private sealed record OperationTarget(Guid? RevisionId = null, Guid? SegmentId = null, Guid? JobId = null, Guid? ProfileId = null);
    private sealed record JobSetup(EnglishScriptRevisionDetail Script, NarrationProfile Profile);
}
