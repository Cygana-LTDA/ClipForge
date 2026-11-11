using ClipForge.Core.Transcripts;
using System.Text.Json.Serialization;

namespace ClipForge.Benchmarking;

public static class BenchmarkProtocol
{
    public const string CurrentVersion = "phase2f-benchmark-v2";
    public const int CurrentReviewSchemaVersion = 2;
    public const int MinimumIndependentSources = 5;
    public const int MinimumContentTypes = 3;
    public const int MinimumExpectedMoments = 5;
    public const int MinimumReviewedCandidatesPerModel = 5;

    public static readonly IReadOnlySet<string> ExpectedMomentKinds = new HashSet<string>(StringComparer.Ordinal)
    {
        "cross_chunk_story",
        "near_window_start",
        "near_window_end"
    };

    public static readonly IReadOnlySet<string> RejectionReasons = new HashSet<string>(StringComparer.Ordinal)
    {
        "incomplete",
        "missing_payoff",
        "abrupt_ending",
        "context_dependency",
        "weak_editorial_value",
        "inaccurate_justification",
        "redundant",
        "other"
    };

    public static ManifestValidation ValidateManifest(BenchmarkManifest manifest)
    {
        var errors = new List<string>();
        if (manifest.Items.Count == 0) errors.Add("The manifest must contain at least one corpus item.");
        if (manifest.Models.Count == 0) errors.Add("The manifest must contain at least one model.");
        if (string.IsNullOrWhiteSpace(manifest.SourceTranscript)) errors.Add("sourceTranscript is required.");
        if (!string.Equals(manifest.ProtocolVersion, CurrentVersion, StringComparison.Ordinal))
            errors.Add($"protocolVersion must be '{CurrentVersion}'.");
        var duplicateModels = manifest.Models.GroupBy(model => model, StringComparer.Ordinal)
            .Where(group => group.Count() > 1).Select(group => group.Key).ToArray();
        if (duplicateModels.Length > 0)
            errors.Add($"Model names must be unique: {string.Join(", ", duplicateModels)}.");

        var duplicateItemIds = manifest.Items.GroupBy(item => item.Id, StringComparer.Ordinal)
            .Where(group => group.Count() > 1).Select(group => group.Key).ToArray();
        if (duplicateItemIds.Length > 0)
            errors.Add($"Corpus item ids must be unique: {string.Join(", ", duplicateItemIds)}.");

        var allMoments = manifest.Items.SelectMany(item => item.ExpectedMoments ?? []).ToArray();
        var duplicateMomentIds = allMoments.GroupBy(moment => moment.Id, StringComparer.Ordinal)
            .Where(group => group.Count() > 1).Select(group => group.Key).ToArray();
        if (duplicateMomentIds.Length > 0)
            errors.Add($"Expected moment ids must be unique across the manifest: {string.Join(", ", duplicateMomentIds)}.");

        foreach (var item in manifest.Items)
        {
            if (string.IsNullOrWhiteSpace(item.Id)) errors.Add("Every corpus item needs a non-empty id.");
            if (string.IsNullOrWhiteSpace(item.Title)) errors.Add($"Corpus item '{item.Id}' needs a non-empty title.");
            if (!EditorialContentTypes.Supported.Contains(item.ContentType) || item.ContentType == EditorialContentTypes.Auto)
                errors.Add($"Corpus item '{item.Id}' has unsupported content type '{item.ContentType}'.");
            if (string.IsNullOrWhiteSpace(item.IndependentSourceId))
                errors.Add($"Corpus item '{item.Id}' needs an independentSourceId; source diversity cannot be inferred from file paths.");
            if (!double.IsFinite(item.StartSeconds) || !double.IsFinite(item.EndSeconds) ||
                item.StartSeconds < 0 || item.EndSeconds <= item.StartSeconds)
                errors.Add($"Corpus item '{item.Id}' has an invalid source interval.");

            foreach (var moment in item.ExpectedMoments ?? [])
            {
                if (string.IsNullOrWhiteSpace(moment.Id) || string.IsNullOrWhiteSpace(moment.Label))
                    errors.Add($"Expected moments in '{item.Id}' need non-empty ids and labels.");
                if (!ExpectedMomentKinds.Contains(moment.Kind))
                    errors.Add($"Expected moment '{moment.Id}' has unsupported kind '{moment.Kind}'.");
                if (!double.IsFinite(moment.StartSeconds) || !double.IsFinite(moment.EndSeconds) ||
                    moment.StartSeconds < item.StartSeconds || moment.EndSeconds > item.EndSeconds ||
                    moment.EndSeconds <= moment.StartSeconds)
                    errors.Add($"Expected moment '{moment.Id}' must be a non-empty absolute interval inside corpus item '{item.Id}'.");
                if (string.IsNullOrWhiteSpace(moment.Description))
                    errors.Add($"Expected moment '{moment.Id}' needs a description explaining the independently reviewed moment.");
            }
        }

        var sources = manifest.Items.Select(item => item.IndependentSourceId)
            .Where(source => !string.IsNullOrWhiteSpace(source)).Cast<string>()
            .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
        var contentTypes = manifest.Items.Select(item => item.ContentType)
            .Where(type => !string.IsNullOrWhiteSpace(type)).Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
        var sourcesWithMoments = manifest.Items.Where(item => (item.ExpectedMoments?.Count ?? 0) > 0)
            .Select(item => item.IndependentSourceId).Where(source => !string.IsNullOrWhiteSpace(source)).Cast<string>()
            .Distinct(StringComparer.Ordinal).ToHashSet(StringComparer.Ordinal);
        var sourcesWithoutMoments = sources.Where(source => !sourcesWithMoments.Contains(source)).ToArray();
        var itemsWithoutSourceId = manifest.Items.Where(item => string.IsNullOrWhiteSpace(item.IndependentSourceId))
            .Select(item => item.Id).ToArray();
        var reasons = new List<string>();
        if (sources.Length < MinimumIndependentSources)
            reasons.Add($"independent sources {sources.Length}/{MinimumIndependentSources}");
        if (contentTypes.Length < MinimumContentTypes)
            reasons.Add($"content types {contentTypes.Length}/{MinimumContentTypes}");
        if (allMoments.Length < MinimumExpectedMoments)
            reasons.Add($"expected edge moments {allMoments.Length}/{MinimumExpectedMoments}");
        if (sourcesWithoutMoments.Length > 0)
            reasons.Add($"sources without expected moments: {string.Join(", ", sourcesWithoutMoments)}");

        var readiness = new CorpusReadiness(
            sources.Length, contentTypes.Length, allMoments.Length,
            itemsWithoutSourceId, sourcesWithoutMoments,
            MinimumIndependentSources, MinimumContentTypes, MinimumExpectedMoments,
            errors.Count == 0 && reasons.Count == 0, reasons);
        return new(errors, readiness);
    }

    public static ScoreValidation Score(BlindReview review)
    {
        var errors = new List<string>();
        if (review.SchemaVersion is < 1 or > CurrentReviewSchemaVersion)
            errors.Add($"Unsupported review schema version {review.SchemaVersion}.");
        var isV2 = review.SchemaVersion == CurrentReviewSchemaVersion;
        if (isV2 && !string.Equals(review.ProtocolVersion, CurrentVersion, StringComparison.Ordinal))
            errors.Add($"Review protocolVersion must be '{CurrentVersion}'.");
        if (isV2 && review.Rubric is null)
            errors.Add("Review schema v2 requires its embedded rubric.");
        if (isV2 && review.CorpusReadiness is null)
            errors.Add("Review schema v2 requires corpus readiness evidence.");
        if (isV2 && (review.ExpectedMoments?.Count ?? 0) == 0)
            errors.Add("Review schema v2 requires expected moment observations.");
        var duplicateReviewIds = review.Items.Select(item => item.Id)
            .Concat((review.ExpectedMoments ?? []).Select(moment => moment.Id))
            .GroupBy(id => id, StringComparer.Ordinal).Where(group => group.Count() > 1)
            .Select(group => group.Key).ToArray();
        if (duplicateReviewIds.Length > 0)
            errors.Add($"Review ids must be unique: {string.Join(", ", duplicateReviewIds)}.");

        foreach (var item in review.Items)
        {
            if (item.Keep is null || item.BoundaryAdjustmentSeconds is null ||
                item.Redundant is null || item.JustificationUsefulness is null)
            {
                errors.Add($"Candidate '{item.Id}' is missing a legacy review field.");
                continue;
            }
            if (item.BoundaryAdjustmentSeconds < 0)
                errors.Add($"Candidate '{item.Id}' has a negative boundary adjustment.");
            if (item.JustificationUsefulness is < 1 or > 5)
                errors.Add($"Candidate '{item.Id}' justification usefulness must be between 1 and 5.");
            if (!isV2)
            {
                if (item.EdgeMomentMissed is null)
                    errors.Add($"Legacy candidate '{item.Id}' is missing edgeMomentMissed.");
                continue;
            }
            if (item.CompletenessRating is < 1 or > 5 || item.CompletenessRating is null)
                errors.Add($"Candidate '{item.Id}' completeness rating must be between 1 and 5.");
            if (item.PayoffApplicable is null)
                errors.Add($"Candidate '{item.Id}' must state whether payoff is applicable.");
            else if (item.PayoffApplicable.Value && (item.PayoffRating is < 1 or > 5 || item.PayoffRating is null))
                errors.Add($"Candidate '{item.Id}' payoff rating must be between 1 and 5 when payoff is applicable.");
            else if (!item.PayoffApplicable.Value && item.PayoffRating is not null)
                errors.Add($"Candidate '{item.Id}' payoff rating must be null when payoff is not applicable.");
            if (item.Keep == false && (string.IsNullOrWhiteSpace(item.RejectionReason) || !RejectionReasons.Contains(item.RejectionReason)))
                errors.Add($"Rejected candidate '{item.Id}' needs a supported rejection reason.");
            if (item.Keep == true && item.RejectionReason is not null)
                errors.Add($"Kept candidate '{item.Id}' must not have a rejection reason.");
        }

        foreach (var moment in review.ExpectedMoments ?? [])
        {
            if (moment.Recovered is null)
                errors.Add($"Expected moment '{moment.Id}' is missing recovered.");
            else if (moment.Recovered.Value && (moment.BoundaryAdjustmentSeconds is null || moment.BoundaryAdjustmentSeconds < 0))
                errors.Add($"Recovered expected moment '{moment.Id}' needs a non-negative boundary adjustment.");
            else if (moment.Recovered.Value && moment.OverlappingCandidateIds.Count == 0)
                errors.Add($"Recovered expected moment '{moment.Id}' must reference at least one overlapping candidate.");
            else if (!moment.Recovered.Value && moment.BoundaryAdjustmentSeconds is not null)
                errors.Add($"Missed expected moment '{moment.Id}' must have a null boundary adjustment.");
        }

        if (errors.Count > 0) return new(errors, null);

        var modelScores = review.Items.GroupBy(item => item.ModelAlias, StringComparer.Ordinal)
            .OrderBy(group => group.Key, StringComparer.Ordinal)
            .Select(group =>
            {
                var items = group.ToArray();
                var payoffItems = items.Where(item => item.PayoffApplicable == true).ToArray();
                var rejectionReasons = items.Where(item => isV2 && item.Keep == false)
                    .GroupBy(item => item.RejectionReason!, StringComparer.Ordinal)
                    .OrderBy(reason => reason.Key, StringComparer.Ordinal)
                    .ToDictionary(reason => reason.Key, reason => reason.Count(), StringComparer.Ordinal);
                return new BlindModelScore(group.Key, items.Length,
                    Ratio(items.Count(item => item.Keep!.Value), items.Length),
                    Ratio(items.Count(item => item.BoundaryAdjustmentSeconds!.Value <= 2), items.Length),
                    Ratio(items.Count(item => item.Redundant!.Value), items.Length),
                    !isV2 ? Ratio(items.Count(item => item.EdgeMomentMissed == true), items.Length) : null,
                    items.Average(item => item.JustificationUsefulness!.Value),
                    !isV2 ? null : Ratio(items.Count(item => item.CompletenessRating >= 4), items.Length),
                    !isV2 ? null : items.Average(item => item.CompletenessRating!.Value),
                    !isV2 || payoffItems.Length == 0 ? null : Ratio(payoffItems.Count(item => item.PayoffRating >= 4), payoffItems.Length),
                    !isV2 || payoffItems.Length == 0 ? null : payoffItems.Average(item => item.PayoffRating!.Value),
                    !isV2 ? null : items.Length - payoffItems.Length,
                    rejectionReasons);
            }).ToArray();
        var momentScores = (review.ExpectedMoments ?? []).GroupBy(moment => moment.ModelAlias, StringComparer.Ordinal)
            .OrderBy(group => group.Key, StringComparer.Ordinal)
            .Select(group =>
            {
                var moments = group.ToArray();
                return new ExpectedMomentModelScore(group.Key, moments.Length,
                    moments.Count(moment => moment.Recovered == true),
                    Ratio(moments.Count(moment => moment.Recovered == true), moments.Length),
                    moments.Count(moment => moment.Recovered == true && moment.BoundaryAdjustmentSeconds <= 2),
                    Ratio(moments.Count(moment => moment.Recovered == true && moment.BoundaryAdjustmentSeconds <= 2), moments.Length));
            }).ToArray();
        var allAliases = review.Items.Select(item => item.ModelAlias)
            .Concat((review.ExpectedMoments ?? []).Select(moment => moment.ModelAlias))
            .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
        var modelsBelowCandidateMinimum = allAliases
            .Where(alias => modelScores.SingleOrDefault(model => string.Equals(model.ModelAlias, alias, StringComparison.Ordinal))
                is not { ReviewedCandidates: >= MinimumReviewedCandidatesPerModel })
            .ToArray();
        var modelsBelowMomentMinimum = allAliases
            .Where(alias => momentScores.SingleOrDefault(score => string.Equals(score.ModelAlias, alias, StringComparison.Ordinal))
                is not { ExpectedMoments: >= MinimumExpectedMoments })
            .ToArray();
        var coverage = new ScoreCoverage(
            review.CorpusReadiness?.ReadyForEditorialGate == true,
            isV2,
            MinimumReviewedCandidatesPerModel,
            modelsBelowCandidateMinimum,
            MinimumExpectedMoments,
            modelsBelowMomentMinimum,
            allAliases.Length > 0 && review.CorpusReadiness?.ReadyForEditorialGate == true && isV2 &&
            modelsBelowCandidateMinimum.Length == 0 && modelsBelowMomentMinimum.Length == 0);
        var report = new BlindScoreReport(DateTimeOffset.UtcNow, review.SchemaVersion,
            review.ProtocolVersion ?? "phase2f-legacy-v1", review.CorpusReadiness, coverage,
            modelScores, momentScores);
        return new([], report);
    }

    public static BlindReviewRubric CreateRubric() => new(
        "Rate 1 when the excerpt is only setup or stops abruptly; 3 when the main beat is understandable but context or closure is weak; 5 when setup, development and closure form a self-contained unit. Ratings 4-5 are accepted.",
        "First mark whether a payoff is editorially applicable. If applicable, rate 1 when promised resolution is absent, 3 when partial or weak, and 5 when the setup is clearly resolved inside the excerpt. Ratings 4-5 are accepted.",
        "Measure the total absolute trim/extension needed at both boundaries; acceptance is at most 2 seconds.",
        RejectionReasons.Order(StringComparer.Ordinal).ToArray());

    public static HttpClient CreateHttpClient() => new() { Timeout = Timeout.InfiniteTimeSpan };

    private static double Ratio(int numerator, int denominator) => denominator == 0 ? 0 : numerator / (double)denominator;
}

public sealed record BenchmarkManifest(
    string SourceTranscript,
    string? SourceVideo,
    IReadOnlyList<string> Models,
    IReadOnlyList<BenchmarkItem> Items,
    string OllamaBaseUrl = "http://127.0.0.1:11434",
    double TimeoutSeconds = 900,
    int MaximumCandidatesPerChunk = 3,
    int ContextTokens = 8192,
    int MaximumOutputTokens = 2048,
    string BlindSeed = "clipforge-phase2f-v1",
    double ChunkMaximumDurationSeconds = 120,
    double ChunkOverlapSeconds = 45,
    int ChunkMaximumEstimatedTokens = 3500,
    int ChunkBoundarySearchWords = 24,
    double ChunkMinimumWindowFillRatio = 0.65,
    double MinimumCandidateDurationSeconds = 15,
    double MaximumCandidateDurationSeconds = 75,
    int MinimumSpokenWordCount = 8,
    double MinimumSpeechCoverageRatio = 0.35,
    int HookSearchWindowWords = 24,
    bool UnloadModelsBeforeRun = true,
    bool RequireEditorialGateReadiness = true,
    string ProtocolVersion = BenchmarkProtocol.CurrentVersion);

public sealed record BenchmarkItem(string Id, string Title, string ContentType, double StartSeconds, double EndSeconds,
    string? SourceTranscript = null, string? IndependentSourceId = null,
    IReadOnlyList<ExpectedMoment>? ExpectedMoments = null, string? SourceVideo = null);

public sealed record ExpectedMoment(string Id, string Label, double StartSeconds, double EndSeconds,
    string Kind, string Description);

public sealed record ManifestValidation(IReadOnlyList<string> Errors, CorpusReadiness Readiness);

public sealed record CorpusReadiness(int IndependentSourceCount, int ContentTypeCount, int ExpectedMomentCount,
    IReadOnlyList<string> ItemsWithoutIndependentSourceId, IReadOnlyList<string> IndependentSourcesWithoutExpectedMoments,
    int MinimumIndependentSources, int MinimumContentTypes, int MinimumExpectedMoments,
    bool ReadyForEditorialGate, IReadOnlyList<string> Reasons);

public sealed record BlindReview(string Seed, IReadOnlyList<BlindReviewItem> Items,
    int SchemaVersion = 1, string? ProtocolVersion = null, BlindReviewRubric? Rubric = null,
    CorpusReadiness? CorpusReadiness = null, IReadOnlyList<BlindExpectedMoment>? ExpectedMoments = null);

public sealed record BlindReviewRubric(string CompletenessScale, string PayoffScale, string BoundaryMeasurement,
    IReadOnlyList<string> RejectionReasons);

public sealed record BlindReviewItem(string Id, string ModelAlias, string CorpusItemId, string CorpusTitle,
    string ContentType, int Rank, double StartSeconds, double EndSeconds, string Title, string Hook,
    string Justification, string TranscriptText, bool? Keep, double? BoundaryAdjustmentSeconds,
    bool? Redundant,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? EdgeMomentMissed,
    int? JustificationUsefulness,
    int? CompletenessRating = null, bool? PayoffApplicable = null, int? PayoffRating = null,
    string? RejectionReason = null);

public sealed record BlindExpectedMoment(string Id, string ModelAlias, string CorpusItemId, string CorpusTitle,
    string ExpectedMomentId, string Label, string Kind, string Description,
    double StartSeconds, double EndSeconds, IReadOnlyList<string> OverlappingCandidateIds,
    bool? Recovered, double? BoundaryAdjustmentSeconds, string? Notes);

public sealed record BlindModelScore(string ModelAlias, int ReviewedCandidates, double PrecisionAtFive,
    double BoundaryAcceptanceRate, double RedundancyRate, double? EdgeMomentMissRate,
    double MeanJustificationUsefulness, double? CompletenessAcceptanceRate, double? MeanCompletenessRating,
    double? PayoffAcceptanceRate, double? MeanPayoffRating, int? PayoffNotApplicableCount,
    IReadOnlyDictionary<string, int> RejectionReasons);

public sealed record ExpectedMomentModelScore(string ModelAlias, int ExpectedMoments, int RecoveredMoments,
    double Recall, int BoundaryAcceptedMoments, double BoundaryAcceptanceRate);

public sealed record ScoreCoverage(bool CorpusReadyForEditorialGate, bool UsesCurrentReviewProtocol,
    int MinimumReviewedCandidatesPerModel, IReadOnlyList<string> ModelsBelowCandidateMinimum,
    int MinimumExpectedMomentsPerModel, IReadOnlyList<string> ModelsBelowExpectedMomentMinimum,
    bool MetricsEligibleForEditorialGate);

public sealed record BlindScoreReport(DateTimeOffset CreatedAt, int ReviewSchemaVersion, string ProtocolVersion,
    CorpusReadiness? CorpusReadiness, ScoreCoverage Coverage,
    IReadOnlyList<BlindModelScore> Models, IReadOnlyList<ExpectedMomentModelScore> ExpectedMoments);

public sealed record ScoreValidation(IReadOnlyList<string> Errors, BlindScoreReport? Report);
