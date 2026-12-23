using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record AnalysisPackageFile(string FileName, byte[] Content);

public sealed record CandidateImportResult(
    AnalysisRun Run,
    IReadOnlyList<CandidateValidationError> Errors,
    bool AlreadyImported);

public sealed class CandidateImportRejectedException(
    string message,
    IReadOnlyList<CandidateValidationError> errors) : InvalidOperationException(message)
{
    public IReadOnlyList<CandidateValidationError> Errors { get; } = errors;
}

public sealed class AnalysisExchangeService(
    IDbContextFactory<AppDbContext> factory,
    ITranscriptSnapshotReader snapshotReader,
    ICandidateParserValidator candidateValidator,
    IBoundaryRefiner boundaryRefiner,
    ICandidateDeduplicator deduplicator)
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        WriteIndented = true,
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.SnakeCaseLower) }
    };
    private static readonly CandidateValidationOptions ValidationOptions = new();

    public Task<AnalysisPackageFile> ExportPackageAsync(Guid projectId, CancellationToken ct) =>
        ExportPackageAsync(projectId, null, ct);

    /// <param name="chosen">Limits of this request; null keeps the program's own and the package without the extra field.</param>
    public async Task<AnalysisPackageFile> ExportPackageAsync(Guid projectId, CandidateLimits? chosen, CancellationToken ct)
    {
        if (chosen?.Problem() is { } problem)
            throw new InvalidOperationException(problem);
        var limits = chosen ?? CandidateLimits.Default;
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.AsNoTracking().FirstOrDefaultAsync(item => item.Id == projectId, ct)
            ?? throw new KeyNotFoundException("Projeto não encontrado.");
        var revision = await db.TranscriptRevisions.AsNoTracking()
            .SingleOrDefaultAsync(item => item.ProjectId == projectId && item.IsCurrent, ct)
            ?? throw new InvalidOperationException("O projeto ainda não possui uma revisão de transcrição atual.");
        var snapshot = await snapshotReader.ReadAsync(Source(revision), ct);
        snapshot.EnsureWordAnalysisCompatible();

        var package = new
        {
            contract = AnalysisExchangeContract.PackageContract,
            schemaVersion = AnalysisExchangeContract.PackageSchemaVersion,
            exportedAt = DateTimeOffset.UtcNow,
            project = new
            {
                id = project.Id,
                project.Name,
                project.OriginalFileName
            },
            transcriptRevision = new
            {
                id = revision.Id,
                schemaVersion = revision.SchemaVersion,
                contentHash = snapshot.ContentHash,
                language = snapshot.Language,
                durationSeconds = snapshot.DurationSeconds,
                wordCount = snapshot.Words.Count
            },
            context = new
            {
                originalCreator = EmptyToNull(project.OriginalCreator),
                sourceReference = EmptyToNull(project.SourceReference)
            },
            candidateLimits = new
            {
                minimumDurationSeconds = limits.MinimumDurationSeconds,
                maximumDurationSeconds = limits.MaximumDurationSeconds,
                minimumSpokenWordCount = limits.MinimumSpokenWordCount,
                minimumSpeechCoverageRatio = limits.MinimumSpeechCoverageRatio,
                maximumCandidates = ValidationOptions.MaximumCandidates,
                candidateSchemaVersion = CandidateJsonContract.SchemaVersion
            },
            instructions = new[]
            {
                "Use índices globais de palavras e evidências literais da transcrição.",
                "Não envie timestamps; o ClipForge deriva os tempos das palavras locais.",
                $"Devolva {AnalysisExchangeContract.CandidateImportContract} v{AnalysisExchangeContract.CandidateImportSchemaVersion} para este projeto, revisão e hash."
            },
            expectedImportIdentity = new
            {
                contract = AnalysisExchangeContract.CandidateImportContract,
                schemaVersion = AnalysisExchangeContract.CandidateImportSchemaVersion,
                projectId = project.Id,
                transcriptRevisionId = revision.Id,
                transcriptContentHash = snapshot.ContentHash,
                producer = new
                {
                    skillName = AnalysisExchangeContract.EditorialSkillName,
                    skillVersion = AnalysisExchangeContract.CurrentEditorialSkillVersion,
                    rubricVersion = AnalysisExchangeContract.CurrentEditorialRubricVersion
                },
                candidateDocument = new
                {
                    schemaVersion = CandidateJsonContract.SchemaVersion,
                    candidates = Array.Empty<object>()
                }
            },
            words = snapshot.Words.Select(word => new
            {
                index = word.Index,
                startSeconds = word.StartSeconds,
                endSeconds = word.EndSeconds,
                text = word.Text,
                probability = word.Probability
            })
        };

        var safeName = string.Concat(project.Name.Select(character =>
            Path.GetInvalidFileNameChars().Contains(character) ? '_' : character)).Trim();
        if (string.IsNullOrWhiteSpace(safeName)) safeName = "projeto";
        var fileName = $"{safeName}-clipforge-analysis-v1.json";
        if (chosen is null)
            return new(fileName, JsonSerializer.SerializeToUtf8Bytes(package, JsonOptions));
        // The import is checked against the limits it brings back, so a package with chosen limits names them there too.
        var json = JsonSerializer.SerializeToNode(package, JsonOptions)!;
        json["expectedImportIdentity"]!["candidateLimits"] = JsonSerializer.SerializeToNode(chosen, JsonOptions);
        return new(fileName, JsonSerializer.SerializeToUtf8Bytes(json, JsonOptions));
    }

    public async Task<CandidateImportResult> ImportCandidatesAsync(
        Guid routeProjectId,
        string importJson,
        CancellationToken ct)
    {
        var importTimer = PipelineTimings.Start();
        var envelope = CandidateImportEnvelopeParser.Parse(importJson);
        if (!envelope.IsValid)
            throw Rejected("O envelope de importação é inválido.", envelope.Errors);

        var reference = envelope.Reference!;
        var identityErrors = new List<CandidateValidationError>();
        if (reference.ProjectId != routeProjectId)
            identityErrors.Add(new("project_mismatch", "$.projectId", "O arquivo pertence a outro projeto."));

        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.AsNoTracking().FirstOrDefaultAsync(item => item.Id == routeProjectId, ct)
            ?? throw new KeyNotFoundException("Projeto não encontrado.");
        var revision = await db.TranscriptRevisions.AsNoTracking()
            .FirstOrDefaultAsync(item => item.Id == reference.TranscriptRevisionId, ct);
        if (revision is null || revision.ProjectId != routeProjectId)
            identityErrors.Add(new("revision_mismatch", "$.transcriptRevisionId", "A revisão não pertence ao projeto informado."));
        else
        {
            if (!revision.IsCurrent)
                identityErrors.Add(new("revision_not_current", "$.transcriptRevisionId", "A revisão informada não é mais a revisão atual do projeto."));
            if (!string.Equals(reference.TranscriptContentHash, revision.ContentHash, StringComparison.OrdinalIgnoreCase))
                identityErrors.Add(new("hash_mismatch", "$.transcriptContentHash", "O hash não corresponde à revisão local."));
        }
        if (identityErrors.Count > 0)
            throw Rejected("A identidade do pacote não corresponde ao projeto local.", identityErrors);

        var snapshot = await snapshotReader.ReadAsync(Source(revision!), ct);
        snapshot.EnsureWordAnalysisCompatible();
        if (!string.Equals(reference.TranscriptContentHash, snapshot.ContentHash, StringComparison.OrdinalIgnoreCase))
            throw Rejected("A transcrição local mudou desde a exportação.",
                [new("hash_mismatch", "$.transcriptContentHash", "O hash do arquivo local não corresponde ao pacote.")]);

        var fullTranscript = new TranscriptChunk(
            0,
            0,
            snapshot.Words.Count - 1,
            snapshot.Words[0].StartSeconds,
            snapshot.Words[^1].EndSeconds,
            0,
            snapshot.Words);
        var options = reference.Limits?.Apply(ValidationOptions) ?? ValidationOptions;
        var validation = candidateValidator.ParseAndValidate(
            reference.CandidateDocumentJson, snapshot, fullTranscript, options);
        if (!validation.IsValid && !validation.HasUsableCandidateSubset)
            throw Rejected("Nenhum lote seguro pôde ser importado.", PrefixCandidateDocument(validation.Errors));

        var fingerprint = Hash(string.Join('|',
            AnalysisExchangeContract.CandidateImportContract,
            reference.ImportSchemaVersion,
            reference.Producer?.SkillName ?? "unreported",
            reference.Producer?.SkillVersion ?? "unreported",
            reference.Producer?.RubricVersion ?? "unreported",
            routeProjectId.ToString("N"),
            revision!.Id.ToString("N"),
            snapshot.ContentHash,
            // Only imports with chosen limits add them: the fingerprint of every earlier import stays the same.
            Hash(reference.CandidateDocumentJson) + (reference.Limits is null ? "" : "|" + JsonSerializer.Serialize(reference.Limits))));
        var existing = await db.AnalysisRuns.AsSplitQuery()
            .Include(item => item.Chunks)
            .Include(item => item.Candidates)
            .FirstOrDefaultAsync(item => item.AnalysisFingerprint == fingerprint, ct);
        if (existing is not null)
            return new(existing, PrefixCandidateDocument(validation.Errors), true);

        var now = DateTimeOffset.UtcNow;
        var run = new AnalysisRun
        {
            Id = Guid.NewGuid(),
            ProjectId = project.Id,
            TranscriptRevisionId = revision.Id,
            Status = validation.Errors.Count == 0 ? AnalysisStatuses.Completed : AnalysisStatuses.CompletedWithErrors,
            Provider = "gpt-file-import",
            Model = "external",
            PromptVersion = reference.Producer?.SkillVersion ?? "unreported-v1",
            RubricVersion = reference.Producer?.RubricVersion ?? "unreported-v1",
            CandidateSchemaVersion = CandidateJsonContract.SchemaVersion,
            ContentType = "external",
            EffectiveContentType = "generic",
            ContentTypeSource = "external_import",
            AudioSignalStatus = AudioSignalStatuses.Unavailable,
            RequestedCandidateCount = validation.Candidates.Count,
            TranscriptFingerprint = snapshot.ContentHash,
            ModelFingerprint = Hash("external"),
            ChunkingFingerprint = Hash("full-transcript-import"),
            ConfigurationJson = JsonSerializer.Serialize(new
            {
                importContract = AnalysisExchangeContract.CandidateImportContract,
                importSchemaVersion = reference.ImportSchemaVersion,
                producer = reference.Producer,
                validation = options
            }, JsonOptions),
            ConfigurationFingerprint = Hash(string.Join('|',
                AnalysisExchangeContract.CandidateImportContract,
                reference.ImportSchemaVersion,
                reference.Producer?.SkillVersion ?? "unreported",
                reference.Producer?.RubricVersion ?? "unreported",
                CandidateJsonContract.SchemaVersion) + (reference.Limits is null ? "" : "|" + JsonSerializer.Serialize(reference.Limits))),
            AnalysisFingerprint = fingerprint,
            ErrorMessage = validation.Errors.Count == 0 ? null : $"{validation.Errors.Count} erro(s) de candidato foram rejeitados.",
            CreatedAt = now,
            StartedAt = now,
            CompletedAt = now,
            UpdatedAt = now
        };

        var prefixedErrors = PrefixCandidateDocument(validation.Errors);
        var checkpoint = new AnalysisChunk
        {
            Id = Guid.NewGuid(),
            AnalysisRunId = run.Id,
            WindowIndex = 0,
            StartWordIndex = 0,
            EndWordIndex = snapshot.Words.Count - 1,
            Status = AnalysisChunkStatuses.Completed,
            Checksum = snapshot.ContentHash,
            CandidateCount = validation.Candidates.Count,
            ValidationErrorsJson = prefixedErrors.Count == 0 ? null : JsonSerializer.Serialize(prefixedErrors, JsonOptions),
            StartedAt = now,
            CompletedAt = now
        };
        run.Chunks.Add(checkpoint);

        foreach (var candidate in validation.Candidates)
            run.Candidates.Add(Materialize(run, snapshot, candidate, options));
        ApplyDeduplication(run, snapshot);
        run.StageTimingsJson = PipelineTimings.Record(run.StageTimingsJson, "selection_import", importTimer.Elapsed,
            $"accepted={run.Candidates.Count};rejected={validation.Errors.Count}");

        db.AnalysisRuns.Add(run);
        try
        {
            await db.SaveChangesAsync(ct);
        }
        catch (DbUpdateException)
        {
            db.ChangeTracker.Clear();
            var concurrent = await db.AnalysisRuns.AsSplitQuery()
                .Include(item => item.Chunks)
                .Include(item => item.Candidates)
                .FirstOrDefaultAsync(item => item.AnalysisFingerprint == fingerprint, ct);
            if (concurrent is null) throw;
            return new(concurrent, prefixedErrors, true);
        }
        return new(run, prefixedErrors, false);
    }

    private ClipCandidate Materialize(
        AnalysisRun run,
        TranscriptSnapshot snapshot,
        ValidatedCandidate candidate,
        CandidateValidationOptions options)
    {
        var refined = boundaryRefiner.Refine(snapshot, candidate.WordRange);
        var refinedTime = WordTimestampMapper.Map(snapshot, refined);
        if (refinedTime.DurationSeconds < options.MinimumDurationSeconds ||
            refinedTime.DurationSeconds > options.MaximumDurationSeconds)
        {
            refined = candidate.WordRange;
            refinedTime = candidate.TimeRange;
        }
        var objective = ObjectiveSignalCalculator.Calculate(snapshot, refined, refinedTime);
        return new()
        {
            Id = Guid.NewGuid(),
            AnalysisRunId = run.Id,
            TranscriptRevisionId = run.TranscriptRevisionId,
            SourceChunkIndex = 0,
            SourceCandidateIndex = candidate.SourceIndex,
            StartWordIndex = refined.StartWordIndex,
            EndWordIndex = refined.EndWordIndex,
            StartSeconds = refinedTime.StartSeconds,
            EndSeconds = refinedTime.EndSeconds,
            Title = candidate.Title,
            Hook = candidate.Hook,
            Justification = candidate.Justification,
            NarrativeRecipe = Snake(candidate.NarrativeRecipe),
            NarrativeElementsJson = JsonSerializer.Serialize(candidate.NarrativeElements, JsonOptions),
            EvidenceJson = JsonSerializer.Serialize(candidate.Evidence, JsonOptions),
            HookStrengthScore = candidate.Scores.HookStrength,
            SelfContainmentScore = candidate.Scores.SelfContainment,
            PayoffScore = candidate.Scores.Payoff,
            ClarityScore = candidate.Scores.Clarity,
            ValueScore = candidate.Scores.Value,
            PacingScore = candidate.Scores.Pacing,
            ContentFitScore = candidate.Scores.ContentFit,
            SpokenWordCount = objective.SpokenWordCount,
            SpeechCoverageRatio = objective.SpeechCoverageRatio,
            ObjectiveSignalsJson = JsonSerializer.Serialize(objective, JsonOptions)
        };
    }

    private void ApplyDeduplication(AnalysisRun run, TranscriptSnapshot snapshot)
    {
        var inputs = run.Candidates.Select(candidate => new CandidateForDeduplication(
            candidate.Id.ToString("N"),
            new(candidate.StartWordIndex, candidate.EndWordIndex),
            new(candidate.StartSeconds, candidate.EndSeconds),
            string.Join(' ', snapshot.Words.Skip(candidate.StartWordIndex)
                .Take(candidate.EndWordIndex - candidate.StartWordIndex + 1).Select(word => word.Text)),
            MeanScore(candidate))).ToArray();
        var result = deduplicator.Deduplicate(inputs);
        var byId = run.Candidates.ToDictionary(item => item.Id.ToString("N"), StringComparer.Ordinal);
        foreach (var group in result.Groups)
        {
            var groupId = DeterministicGuid($"{run.Id:N}:{group.Winner.Id}");
            byId[group.Winner.Id].DeduplicationGroupId = groupId;
            foreach (var suppressed in group.Suppressed)
            {
                var candidate = byId[suppressed.Candidate.Id];
                candidate.DeduplicationGroupId = groupId;
                candidate.DeduplicationState = CandidateDeduplicationStates.Suppressed;
                candidate.DeduplicationReason = suppressed.Reason.ToString();
                candidate.RankingState = CandidateRankingStates.Suppressed;
            }
        }
    }

    internal static TranscriptRevisionSource Source(TranscriptRevision revision) => new(
        revision.SchemaVersion,
        revision.JsonPath,
        revision.DurationSeconds,
        revision.WordCount,
        revision.IsWordAnalysisCompatible,
        revision.IncompatibilityReason,
        revision.ContentHash);

    private static IReadOnlyList<CandidateValidationError> PrefixCandidateDocument(
        IReadOnlyList<CandidateValidationError> errors) => errors
        .Select(error => error with
        {
            Path = error.Path == "$"
                ? "$.candidateDocument"
                : "$.candidateDocument" + error.Path[1..]
        })
        .ToArray();

    private static CandidateImportRejectedException Rejected(
        string message,
        IReadOnlyList<CandidateValidationError> errors) => new(message, errors);

    private static string? EmptyToNull(string value) => string.IsNullOrWhiteSpace(value) ? null : value;
    private static string Hash(string value) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();
    private static Guid DeterministicGuid(string value) => new(SHA256.HashData(Encoding.UTF8.GetBytes(value)).AsSpan(0, 16));
    private static double MeanScore(ClipCandidate candidate) =>
        (candidate.HookStrengthScore + candidate.SelfContainmentScore + candidate.PayoffScore +
         candidate.ClarityScore + candidate.ValueScore + candidate.PacingScore + candidate.ContentFitScore) / 7d;
    private static string Snake<T>(T value) where T : Enum =>
        JsonNamingPolicy.SnakeCaseLower.ConvertName(value.ToString());
}
