using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

public sealed class EditorialRankingTests
{
    public static TheoryData<string> ContentTypes => new()
    {
        EditorialContentTypes.PodcastInterview,
        EditorialContentTypes.Tutorial,
        EditorialContentTypes.Vlog,
        EditorialContentTypes.Stream,
        EditorialContentTypes.Sport,
        EditorialContentTypes.Generic
    };

    [Theory]
    [MemberData(nameof(ContentTypes))]
    public void Every_content_rubric_produces_an_explainable_deterministic_score(string contentType)
    {
        var policy = new EditorialRankingPolicy();
        var input = StrongInput();

        var first = policy.Evaluate(contentType, input);
        var second = policy.Evaluate(contentType, input);

        Assert.Equal(first.Score, second.Score);
        Assert.Equal(first.PolicyFingerprint, second.PolicyFingerprint);
        Assert.Equal(first.Components, second.Components);
        Assert.Equal(first.RejectionReasons, second.RejectionReasons);
        Assert.True(first.MeetsMinimumQuality);
        Assert.InRange(first.Score, 0, 10);
        Assert.Equal(EditorialRankingOptions.CurrentPolicyVersion, first.PolicyVersion);
        Assert.Equal(15, first.Components.Count);
        Assert.Contains(first.Components, component => component.Name == "narrative_coherence");
        Assert.Contains(first.Components, component => component.Name == "word_confidence");
        Assert.DoesNotContain("viral", string.Join(' ', first.Notes), StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void Not_applicable_elements_are_excluded_without_a_penalty()
    {
        var policy = new EditorialRankingPolicy();
        var input = StrongInput() with
        {
            NarrativeElements = new(
                CandidateNarrativeElementStatus.Present,
                CandidateNarrativeElementStatus.NotApplicable,
                CandidateNarrativeElementStatus.Present,
                CandidateNarrativeElementStatus.NotApplicable,
                CandidateNarrativeElementStatus.Present,
                CandidateNarrativeElementStatus.Present)
        };

        var result = policy.Evaluate(EditorialContentTypes.PodcastInterview, input);

        Assert.True(result.MeetsMinimumQuality);
        Assert.Contains("not_applicable_narrative_elements_excluded", result.Notes);
        Assert.Equal(10, result.Components.Single(component => component.Name == "narrative_coherence").Score);
    }

    [Fact]
    public void Contextless_candidate_is_rejected_even_with_a_strong_hook()
    {
        var policy = new EditorialRankingPolicy();
        var input = StrongInput() with
        {
            Scores = new(10, 2, 2, 8, 8, 8, 8),
            NarrativeElements = new(
                CandidateNarrativeElementStatus.Present,
                CandidateNarrativeElementStatus.Absent,
                CandidateNarrativeElementStatus.Present,
                CandidateNarrativeElementStatus.Absent,
                CandidateNarrativeElementStatus.Absent,
                CandidateNarrativeElementStatus.Present)
        };

        var result = policy.Evaluate(EditorialContentTypes.Vlog, input);

        Assert.False(result.MeetsMinimumQuality);
        Assert.Contains("insufficient_context", result.RejectionReasons);
        Assert.Contains("required_payoff_missing", result.RejectionReasons);
    }

    [Fact]
    public void Missing_optional_signals_renormalize_weights()
    {
        var policy = new EditorialRankingPolicy();
        var objective = StrongInput().ObjectiveSignals with
        {
            MeanWordConfidence = null,
            LeadingPauseSeconds = null,
            TrailingPauseSeconds = null,
            AudioEnergyPercentile = null,
            AudioPeakPercentile = null,
            AudioBoundarySilenceRatio = null
        };

        var result = policy.Evaluate(EditorialContentTypes.Generic, StrongInput() with { ObjectiveSignals = objective });

        Assert.True(result.MeetsMinimumQuality);
        Assert.All(result.Components.Where(component => !component.Available), component => Assert.Equal(0, component.EffectiveWeight));
        Assert.Equal(1, result.Components.Where(component => component.Source == "measured" && component.Available)
            .Sum(component => component.EffectiveWeight), 10);
        Assert.Contains("audio_signal_unavailable_weights_renormalized", result.Notes);
    }

    [Fact]
    public void Objective_signal_calculator_measures_confidence_pauses_density_and_repetition()
    {
        var words = new[]
        {
            new TranscriptWordSnapshot(0, 1, 1.5, "Hello", 0.8),
            new TranscriptWordSnapshot(1, 1.6, 2, "hello", 1),
            new TranscriptWordSnapshot(2, 3, 3.5, "world", 0.9)
        };
        var snapshot = new TranscriptSnapshot(1, "en", 5, [], words, "hash", true, null);

        var result = ObjectiveSignalCalculator.Calculate(snapshot, new(0, 2), new(1, 3.5));

        Assert.Equal(2.5, result.DurationSeconds);
        Assert.Equal(3, result.SpokenWordCount);
        Assert.Equal(0.9, result.MeanWordConfidence!.Value, 10);
        Assert.Equal(1, result.LeadingPauseSeconds);
        Assert.Equal(1.5, result.TrailingPauseSeconds);
        Assert.Equal(1d / 3d, result.TextRepetitionRatio, 10);
    }

    [Fact]
    public void Configured_thresholds_change_the_fingerprint_and_rejection_decision()
    {
        var standard = new EditorialRankingPolicy();
        var strict = new EditorialRankingPolicy(new EditorialRankingOptions { MinimumScore = 9.9 });

        var standardResult = standard.Evaluate(EditorialContentTypes.Generic, StrongInput());
        var strictResult = strict.Evaluate(EditorialContentTypes.Generic, StrongInput());

        Assert.True(standardResult.MeetsMinimumQuality);
        Assert.False(strictResult.MeetsMinimumQuality);
        Assert.Contains("editorial_score_below_minimum", strictResult.RejectionReasons);
        Assert.NotEqual(standard.Fingerprint, strict.Fingerprint);
    }

    private static EditorialCandidateInput StrongInput() => new(
        new(8, 9, 8, 9, 8, 8, 9),
        new(
            CandidateNarrativeElementStatus.Present,
            CandidateNarrativeElementStatus.Present,
            CandidateNarrativeElementStatus.Present,
            CandidateNarrativeElementStatus.Present,
            CandidateNarrativeElementStatus.Present,
            CandidateNarrativeElementStatus.Present),
        2,
        new(45, 100, 0.75, 2.2, 0.92, 0.4, 0.5, 0.08, 0.7, 0.9, 0.1));
}
