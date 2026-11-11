using ClipForge.Benchmarking;

namespace ClipForge.Benchmark.Tests;

public sealed class BenchmarkProtocolTests
{
    [Fact]
    public void Harness_http_client_defers_timeout_to_the_versioned_provider_option()
    {
        using var client = BenchmarkProtocol.CreateHttpClient();

        Assert.Equal(Timeout.InfiniteTimeSpan, client.Timeout);
    }

    [Fact]
    public void Manifest_reports_honest_gate_readiness_without_rejecting_small_corpus()
    {
        var manifest = Manifest([
            new("item-1", "One", "sport", 0, 120, null, "source-1",
                [new("edge-1", "Story over overlap", 40, 70, "cross_chunk_story", "Setup and payoff cross the overlap.")])
        ]);

        var validation = BenchmarkProtocol.ValidateManifest(manifest);

        Assert.Empty(validation.Errors);
        Assert.False(validation.Readiness.ReadyForEditorialGate);
        Assert.Equal(1, validation.Readiness.IndependentSourceCount);
        Assert.Equal(1, validation.Readiness.ExpectedMomentCount);
        Assert.Contains("independent sources 1/5", validation.Readiness.Reasons);
    }

    [Fact]
    public void Manifest_rejects_implicit_sources_and_out_of_range_expected_moments()
    {
        var manifest = Manifest([
            new("item-1", "One", "sport", 10, 20, null, null,
                [new("edge-1", "Outside", 5, 15, "cross_chunk_story", "Invalid on purpose.")])
        ]);

        var validation = BenchmarkProtocol.ValidateManifest(manifest);

        Assert.Contains(validation.Errors, error => error.Contains("independentSourceId", StringComparison.Ordinal));
        Assert.Contains(validation.Errors, error => error.Contains("inside corpus item", StringComparison.Ordinal));
    }

    [Fact]
    public void Review_v2_scores_completeness_payoff_rejections_and_expected_moment_recall()
    {
        var review = new BlindReview("seed", [
            Candidate("model-A:one:1", "model-A", true, 5, true, 4, null),
            Candidate("model-A:one:2", "model-A", false, 2, true, 1, "missing_payoff")
        ], BenchmarkProtocol.CurrentReviewSchemaVersion, BenchmarkProtocol.CurrentVersion,
            BenchmarkProtocol.CreateRubric(), ReadyCorpus(), [
                Moment("model-A:expected:1", "model-A", true, 1),
                Moment("model-A:expected:2", "model-A", false, null)
            ]);

        var validation = BenchmarkProtocol.Score(review);

        Assert.Empty(validation.Errors);
        var model = Assert.Single(validation.Report!.Models);
        Assert.Equal(0.5, model.PrecisionAtFive);
        Assert.Equal(0.5, model.CompletenessAcceptanceRate);
        Assert.Equal(0.5, model.PayoffAcceptanceRate);
        Assert.Equal(1, model.RejectionReasons["missing_payoff"]);
        var moments = Assert.Single(validation.Report.ExpectedMoments);
        Assert.Equal(0.5, moments.Recall);
        Assert.Equal(0.5, moments.BoundaryAcceptanceRate);
        Assert.False(validation.Report.Coverage.MetricsEligibleForEditorialGate);
        Assert.Contains("model-A", validation.Report.Coverage.ModelsBelowCandidateMinimum);
    }

    [Fact]
    public void Review_v2_requires_payoff_observation_and_rejection_reason()
    {
        var invalid = Candidate("model-A:one:1", "model-A", false, 2, null, null, null);
        var review = new BlindReview("seed", [invalid], BenchmarkProtocol.CurrentReviewSchemaVersion,
            BenchmarkProtocol.CurrentVersion, BenchmarkProtocol.CreateRubric(), ReadyCorpus(),
            [Moment("model-A:expected:1", "model-A", false, null)]);

        var validation = BenchmarkProtocol.Score(review);

        Assert.Contains(validation.Errors, error => error.Contains("whether payoff is applicable", StringComparison.Ordinal));
        Assert.Contains(validation.Errors, error => error.Contains("rejection reason", StringComparison.Ordinal));
    }

    [Fact]
    public void Legacy_review_remains_scoreable_under_its_original_fields()
    {
        var item = new BlindReviewItem("legacy:1", "model-A", "one", "One", "sport", 1,
            0, 20, "Title", "Hook", "Why", "Text", true, 1, false, false, 4);

        var validation = BenchmarkProtocol.Score(new BlindReview("seed", [item]));

        Assert.Empty(validation.Errors);
        Assert.Equal(0, Assert.Single(validation.Report!.Models).EdgeMomentMissRate);
    }

    private static BenchmarkManifest Manifest(IReadOnlyList<BenchmarkItem> items) =>
        new("transcript.json", "source.mp4", ["model"], items);

    private static BlindReviewItem Candidate(string id, string model, bool keep, int completeness,
        bool? payoffApplicable, int? payoff, string? rejection) =>
        new(id, model, "one", "One", "sport", 1, 0, 20, "Title", "Hook", "Why", "Text",
            keep, 1, false, null, 4, completeness, payoffApplicable, payoff, rejection);

    private static BlindExpectedMoment Moment(string id, string model, bool recovered, double? adjustment) =>
        new(id, model, "one", "One", "edge", "Moment", "cross_chunk_story", "Description",
            5, 15, recovered ? ["model-A:one:1"] : [], recovered, adjustment, null);

    private static CorpusReadiness ReadyCorpus() =>
        new(5, 3, 5, [], [], 5, 3, 5, true, []);
}
