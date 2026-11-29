using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using static ClipForge.Api.Services.Opportunities.OpportunityRules;

namespace ClipForge.Api.Services.Opportunities;

public sealed class OpportunityService(IDbContextFactory<AppDbContext> dbFactory, AppPaths paths, TimeProvider clock)
{
    public async Task<OpportunityList> ListAsync(string? search, string? status, string? source, string? region,
        string? language, int limit, int offset, CancellationToken ct)
    {
        if (status is not (null or Pending or Approved or Rejected))
            throw Invalid("invalid_status", "O estado informado não existe.");
        if (source is not (null or Manual or Trends or VidIq))
            throw Invalid("invalid_source", "A fonte informada não existe.");
        if (search?.Length > 200 || limit is < 1 or > 100 || offset < 0)
            throw Invalid("invalid_filter", "Use busca de até 200 caracteres, limit de 1 a 100 e offset não negativo.");

        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var query = db.Set<Opportunity>().AsNoTracking();
        if (!string.IsNullOrWhiteSpace(search))
        {
            string term;
            try { term = NormalizeTerm(search); }
            catch (ArgumentException) { throw Invalid("invalid_filter", "A busca deve conter texto Unicode válido."); }
            query = query.Where(row => row.NormalizedTerm.Contains(term));
        }
        if (status is not null)
            query = query.Where(row => row.Status == status);
        if (source is not null)
            query = query.Where(row => row.Source == source);
        if (NormalizeRegion(region) is { } regionCode)
            query = query.Where(row => row.Region == regionCode);
        if (NormalizeLanguage(language) is { } languageCode)
            query = query.Where(row => row.Language == languageCode);

        var total = await query.CountAsync(ct);
        var items = await query
            .OrderByDescending(row => row.Observations.OrderByDescending(obs => obs.ObservedAtMs)
                .ThenByDescending(obs => obs.RecordedAtMs).ThenByDescending(obs => obs.Fingerprint)
                .Select(obs => obs.RankScore).First())
            .ThenByDescending(row => row.CreatedAtMs).ThenBy(row => row.Id)
            .Skip(offset).Take(limit)
            .Include(row => row.Observations.OrderByDescending(obs => obs.ObservedAtMs)
                .ThenByDescending(obs => obs.RecordedAtMs).ThenByDescending(obs => obs.Fingerprint).Take(1))
            .ToListAsync(ct);
        return new OpportunityList(items.Select(Summary).ToArray(), total, limit, offset);
    }

    public async Task<OpportunityDetail> GetAsync(Guid id, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // Read the evidence, decision and audit from the same SQLite snapshot.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: true);
        await db.Database.UseTransactionAsync(transaction, ct);
        return await ReadDetailAsync(db, id, ct);
    }

    public Task<OpportunityDetail> CreateManualAsync(ManualOpportunityInput input, string key, CancellationToken ct)
    {
        ValidateActor(input.Actor);
        var now = clock.GetUtcNow().ToUnixTimeMilliseconds();
        var candidate = Candidate(Manual, input.Term, input.Region, input.Language, now);
        var identity = Identity(candidate);
        return MutateAsync("manual", key, new { identity }, input.Actor, async (db, token) =>
        {
            var old = await db.Set<Opportunity>().AsNoTracking().SingleOrDefaultAsync(row => row.Fingerprint == identity, token);
            if (old is not null)
                return old.Id;

            var entry = NewOpportunity(candidate, identity, now);
            db.Set<Opportunity>().Add(entry);
            db.Set<OpportunityObservation>().Add(NewObservation(entry.Id, identity, candidate, now, null));
            return entry.Id;
        }, ct);
    }

    public Task<OpportunityDetail> ReviewAsync(Guid id, OpportunityReviewInput input, string key, CancellationToken ct)
    {
        ValidateActor(input.Actor);
        if (input.Actor?.IsAgent == true)
            throw new OpportunityRequestException(403, "human_review_required", "Uma pessoa deve registrar a decisão.");
        if (!input.Confirmed)
            throw Invalid("confirmation_required", "Confirme a decisão com confirmed=true.");
        if (input.Decision is not (Approved or Rejected) || input.ExpectedObservationId == Guid.Empty)
            throw Invalid("invalid_review", "Informe a observação atual e uma decisão approved ou rejected.");
        if (string.IsNullOrWhiteSpace(input.Reason) || input.Reason.Length > 1000)
            throw Invalid("invalid_reason", "Informe o motivo da decisão com até 1000 caracteres.");

        return MutateAsync("review", key, new { id, input.ExpectedObservationId, input.Decision, input.Reason }, input.Actor,
            async (db, token) =>
            {
                var row = await FindAsync(db.Set<Opportunity>().Include(opportunity => opportunity.Observations), id, token);
                if (row.Status != Pending)
                    throw Conflict("already_reviewed", "A decisão desta oportunidade já foi registrada.");
                if (Ordered(row).First().Id != input.ExpectedObservationId)
                    throw Conflict("stale_observation", "Uma observação mais recente foi registrada. Confira os dados para decidir.");

                row.Status = input.Decision;
                row.DecidedAtMs = clock.GetUtcNow().ToUnixTimeMilliseconds();
                row.ReviewedObservationId = input.ExpectedObservationId;
                row.DecisionReason = input.Reason.Trim();
                return row.Id;
            }, ct);
    }

    private async Task<OpportunityDetail> MutateAsync(string action, string key, object effect, ProductionActor? actor,
        Func<AppDbContext, CancellationToken, Task<Guid>> apply, CancellationToken ct)
    {
        RequireKey(key);
        var fingerprint = Hash(new { action, effect });
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // Hold the SQLite write reservation before reading the receipt or current evidence.
        // Concurrent reviews and collection runs must see previously committed observations.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: false);
        await db.Database.UseTransactionAsync(transaction, ct);
        var receipt = await ReceiptAsync(db, key, fingerprint, ct);
        if (receipt is not null)
            return await ReadDetailAsync(db, JsonSerializer.Deserialize<Guid>(receipt.ReceiptJson), ct);

        var id = await apply(db, ct);
        RecordReceipt(db, key, fingerprint, action, id, actor, id);
        await db.SaveChangesAsync(ct);
        var detail = await ReadDetailAsync(db, id, ct);
        await transaction.CommitAsync(ct);
        return detail;
    }

    public Task<OpportunityIngestResult> ImportAsync(byte[] bytes, string? key, CancellationToken ct)
    {
        var parsed = JsonSerializer.Deserialize<OpportunityImportInput>(bytes, ProductionJson.Options)
            ?? throw Invalid("invalid_json", "O arquivo precisa conter um objeto JSON.");
        ValidateActor(parsed.Producer);
        var candidates = ValidateImport(parsed);
        return IngestAsync(VidIq, candidates, bytes, key is null, key, ct, parsed.Producer);
    }

    internal async Task<OpportunityIngestResult> IngestAsync(string source, IReadOnlyList<ObservationCandidate> candidates,
        byte[] bytes, bool dryRun, string? key, CancellationToken ct, ProductionActor? actor = null)
    {
        var payloadHash = ProductionArtifactStore.GetHash(bytes);
        var fingerprint = Hash(new { action = "import", source, payloadHash });
        if (key is not null)
            RequireKey(key);

        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: dryRun);
        await db.Database.UseTransactionAsync(transaction, ct);
        if (key is not null && await ReceiptAsync(db, key, fingerprint, ct) is { } receipt)
            return JsonSerializer.Deserialize<OpportunityIngestResult>(receipt.ReceiptJson, ProductionJson.Options)
                ?? throw new InvalidOperationException("O recibo de importação persistido está incompleto.");

        var entries = candidates.Select(row =>
        {
            var identity = Identity(row);
            return (Candidate: row, Identity: identity, Fingerprint: ObservationFingerprint(identity, row));
        }).ToArray();
        var identities = entries.Select(row => row.Identity).Distinct().ToArray();
        var fingerprints = entries.Select(row => row.Fingerprint).Distinct().ToArray();
        var opportunities = await db.Set<Opportunity>().Where(row => identities.Contains(row.Fingerprint))
            .ToDictionaryAsync(row => row.Fingerprint, ct);
        var observations = await db.Set<OpportunityObservation>().Where(row => fingerprints.Contains(row.Fingerprint))
            .ToDictionaryAsync(row => row.Fingerprint, ct);
        var items = new List<OpportunityIngestItem>(entries.Length);
        var createdOpportunities = 0;
        var createdObservations = 0;
        var now = clock.GetUtcNow().ToUnixTimeMilliseconds();
        foreach (var (candidate, identity, observationFingerprint) in entries)
        {
            var rank = Rank(source, candidate.SearchVolume, candidate.CompetitionScore, candidate.ProviderOverallScore);
            var knownOpportunity = opportunities.TryGetValue(identity, out var opportunity);
            if (!knownOpportunity)
            {
                opportunity = NewOpportunity(candidate, identity, now, dryRun);
                opportunities.Add(identity, opportunity);
                createdOpportunities++;
                if (!dryRun)
                    db.Set<Opportunity>().Add(opportunity);
            }

            var knownObservation = observations.TryGetValue(observationFingerprint, out var observation);
            if (!knownObservation)
            {
                observation = NewObservation(opportunity!.Id, observationFingerprint, candidate, now, payloadHash, dryRun);
                observations.Add(observationFingerprint, observation);
                createdObservations++;
                if (!dryRun)
                    db.Set<OpportunityObservation>().Add(observation);
            }

            items.Add(new OpportunityIngestItem(candidate.Term, candidate.Region, candidate.Language,
                PublicId(opportunity!.Id), PublicId(observation!.Id),
                knownObservation ? "duplicate" : knownOpportunity ? "new_observation" : "new_opportunity",
                rank, candidate.ObservedCredits, candidate.ObservedCost, candidate.Currency));
        }

        var result = new OpportunityIngestResult(source, dryRun, payloadHash, createdOpportunities, createdObservations,
            entries.Length - createdObservations, items);
        if (dryRun)
            return result;
        if (createdObservations > 0)
            await StorePayloadAsync(source, payloadHash, bytes, ct);
        if (key is not null)
            RecordReceipt(db, key, fingerprint, "vidiq_import", result, actor);
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        return result;
    }

    private async Task StorePayloadAsync(string source, string hash, byte[] bytes, CancellationToken ct)
    {
        var path = paths.SafeUnderRoot(Path.Combine(paths.Root, PayloadPath(source, hash)));
        if (File.Exists(path))
        {
            var stored = await File.ReadAllBytesAsync(path, ct);
            if (!bytes.AsSpan().SequenceEqual(stored))
                throw new IOException("O payload de descoberta não corresponde ao hash gravado no caminho.");
            return;
        }

        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var temporaryPath = $"{path}.{Guid.NewGuid():N}.tmp";
        try
        {
            // Persist complete source bytes before committing their SQLite references. A retry after
            // interruption can reuse an unreferenced blob at the same content address.
            await File.WriteAllBytesAsync(temporaryPath, bytes, ct);
            File.Move(temporaryPath, path);
        }
        finally
        {
            File.Delete(temporaryPath);
        }
    }

    private static async Task<OpportunityOperation?> ReceiptAsync(AppDbContext db, string key, string fingerprint, CancellationToken ct)
    {
        var receipt = await db.Set<OpportunityOperation>().AsNoTracking()
            .SingleOrDefaultAsync(row => row.IdempotencyKey == key, ct);
        if (receipt is not null && receipt.Fingerprint != fingerprint)
            throw Conflict("idempotency_conflict", "O Idempotency-Key já foi usado para outra operação.");
        return receipt;
    }

    private void RecordReceipt(AppDbContext db, string key, string fingerprint, string action, object receipt,
        ProductionActor? actor, Guid? opportunityId = null) =>
        db.Set<OpportunityOperation>().Add(new OpportunityOperation
        {
            IdempotencyKey = key,
            Fingerprint = fingerprint,
            ReceiptJson = JsonSerializer.Serialize(receipt, ProductionJson.Options),
            OpportunityId = opportunityId,
            Action = action,
            RequestId = actor?.RequestId ?? key,
            AgentRunId = actor?.AgentRunId,
            Skill = actor?.Skill,
            SkillVersion = actor?.SkillVersion,
            CreatedAtMs = clock.GetUtcNow().ToUnixTimeMilliseconds(),
        });

    private static void RequireKey(string key)
    {
        if (!IsIdentifier(key))
            throw Invalid("invalid_idempotency_key", "Informe um Idempotency-Key válido de até 128 caracteres.");
    }

    private static Task<Opportunity> FindAsync(IQueryable<Opportunity> query, Guid id, CancellationToken ct) =>
        FindAsync(query.Where(row => row.Id == id), ct);

    private static async Task<Opportunity> FindAsync(IQueryable<Opportunity> query, CancellationToken ct) =>
        await query.SingleOrDefaultAsync(ct) ?? throw NotFound();

    private static async Task<OpportunityDetail> ReadDetailAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var row = await FindAsync(db.Set<Opportunity>().AsNoTracking().Include(opportunity => opportunity.Observations), id, ct);
        var decision = row.DecidedAtMs is { } at && row.ReviewedObservationId is { } reviewedId
            ? new OpportunityDecision(row.Status, DateTimeOffset.FromUnixTimeMilliseconds(at), reviewedId, row.DecisionReason!)
            : null;
        var operations = await db.Set<OpportunityOperation>().AsNoTracking().Where(operation => operation.OpportunityId == id)
            .OrderBy(operation => operation.CreatedAtMs).ThenBy(operation => operation.IdempotencyKey).ToListAsync(ct);
        var audit = operations.Select(operation => new OpportunityAudit(operation.Action, operation.RequestId, operation.AgentRunId,
            operation.Skill, operation.SkillVersion, DateTimeOffset.FromUnixTimeMilliseconds(operation.CreatedAtMs))).ToArray();
        return new OpportunityDetail(Summary(row), Ordered(row).Select(item => View(row.Source, item)).ToArray(), decision, audit);
    }

    private static IOrderedEnumerable<OpportunityObservation> Ordered(Opportunity opportunity) =>
        opportunity.Observations.OrderByDescending(obs => obs.ObservedAtMs).ThenByDescending(obs => obs.RecordedAtMs)
            .ThenByDescending(obs => obs.Fingerprint, StringComparer.Ordinal);

    private static OpportunitySummary Summary(Opportunity row) => new(row.Id, row.Term, row.Source, row.Region, row.Language,
        row.Status, DateTimeOffset.FromUnixTimeMilliseconds(row.CreatedAtMs), View(row.Source, Ordered(row).First()),
        row.Status == Pending);

    private static OpportunityObservationView View(string source, OpportunityObservation observation) =>
        new(observation.Id, DateTimeOffset.FromUnixTimeMilliseconds(observation.ObservedAtMs),
            DateTimeOffset.FromUnixTimeMilliseconds(observation.RecordedAtMs), observation.SearchVolume,
            observation.CompetitionScore, observation.ProviderOverallScore, observation.ObservedCredits,
            observation.ObservedCost, observation.Currency, observation.SourceReference,
            observation.PayloadSha256 is { } hash ? new OpportunityPayload(hash, PayloadPath(source, hash)) : null,
            Rank(source, observation.SearchVolume, observation.CompetitionScore, observation.ProviderOverallScore));

    private static string PayloadPath(string source, string hash) =>
        $"production/opportunity-payloads/{hash}.{(source == Trends ? "xml" : "json")}";

    private static Guid? PublicId(Guid id) => id == Guid.Empty ? null : id;

    private static Opportunity NewOpportunity(ObservationCandidate candidate, string identity, long now, bool dryRun = false) =>
        new()
        {
            Id = dryRun ? Guid.Empty : Guid.NewGuid(),
            Fingerprint = identity,
            Source = candidate.Source,
            Term = candidate.Term,
            NormalizedTerm = candidate.NormalizedTerm,
            Region = candidate.Region,
            Language = candidate.Language,
            Status = Pending,
            CreatedAtMs = now,
        };

    private static OpportunityObservation NewObservation(Guid id, string fingerprint, ObservationCandidate candidate, long now,
        string? payloadHash, bool dryRun = false) => new()
        {
            Id = dryRun ? Guid.Empty : Guid.NewGuid(),
            OpportunityId = id,
            Fingerprint = fingerprint,
            ObservedAtMs = candidate.ObservedAtMs,
            RecordedAtMs = now,
            SearchVolume = candidate.SearchVolume,
            CompetitionScore = candidate.CompetitionScore,
            ProviderOverallScore = candidate.ProviderOverallScore,
            ObservedCredits = candidate.ObservedCredits,
            ObservedCost = candidate.ObservedCost,
            Currency = candidate.Currency,
            SourceReference = candidate.SourceReference,
            PayloadSha256 = payloadHash,
            RankScore = Rank(candidate.Source, candidate.SearchVolume, candidate.CompetitionScore, candidate.ProviderOverallScore).Score,
        };
}
