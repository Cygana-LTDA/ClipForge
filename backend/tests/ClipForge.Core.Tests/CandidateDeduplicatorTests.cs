using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

public sealed class CandidateDeduplicatorTests
{
    [Fact]
    public void Strong_temporal_overlap_keeps_the_highest_score_and_records_the_group()
    {
        var candidates = new[]
        {
            Candidate("lower", 0, 10, "A useful complete story", 7),
            Candidate("winner", 1, 10.5, "A different description", 9),
            Candidate("other", 30, 40, "Unrelated moment", 8)
        };

        var result = new CandidateDeduplicator().Deduplicate(candidates);

        Assert.Equal(["winner", "other"], result.Kept.Select(candidate => candidate.Id));
        var group = Assert.Single(result.Groups);
        Assert.Equal("winner", group.Winner.Id);
        var suppressed = Assert.Single(group.Suppressed);
        Assert.Equal("lower", suppressed.Candidate.Id);
        Assert.True(suppressed.Reason.HasFlag(DeduplicationReason.TemporalIntersection));
    }

    [Fact]
    public void Text_normalization_detects_distant_duplicates_with_case_and_accents()
    {
        var candidates = new[]
        {
            Candidate("first", 0, 5, "A solução prática para edição rápida", 5),
            Candidate("second", 50, 55, "Solução PRATICA para a edição rápida!", 8)
        };

        var result = new CandidateDeduplicator().Deduplicate(candidates, new(TextJaccardThreshold: 0.8));

        Assert.Single(result.Kept);
        Assert.Equal("second", result.Kept[0].Id);
        Assert.True(result.Groups[0].Suppressed[0].Reason.HasFlag(DeduplicationReason.TextualSimilarity));
    }

    [Fact]
    public void Distinct_candidates_are_preserved()
    {
        var candidates = new[]
        {
            Candidate("one", 0, 5, "alpha beta gamma", 5),
            Candidate("two", 20, 25, "delta epsilon zeta", 6)
        };

        var result = new CandidateDeduplicator().Deduplicate(candidates);

        Assert.Equal(2, result.Kept.Count);
        Assert.Empty(result.Groups);
    }

    [Fact]
    public void Boundary_proximity_is_configurable()
    {
        var candidates = new[]
        {
            Candidate("one", 10, 20, "alpha", 5),
            Candidate("two", 11, 21, "beta", 6)
        };

        var grouped = new CandidateDeduplicator().Deduplicate(candidates, new(
            IntersectionOverUnionThreshold: 1,
            ShorterIntervalCoverageThreshold: 1,
            BoundaryDistanceSeconds: 1,
            TextJaccardThreshold: 1));
        var separate = new CandidateDeduplicator().Deduplicate(candidates, new(
            IntersectionOverUnionThreshold: 1,
            ShorterIntervalCoverageThreshold: 1,
            BoundaryDistanceSeconds: 0.5,
            TextJaccardThreshold: 1));

        Assert.Single(grouped.Groups);
        Assert.Empty(separate.Groups);
    }

    [Fact]
    public void Ties_are_resolved_deterministically_by_time_then_id()
    {
        var candidates = new[]
        {
            Candidate("z", 10, 20, "same words", 8),
            Candidate("b", 9, 19, "same words", 8),
            Candidate("a", 9, 19, "same words", 8)
        };

        var first = new CandidateDeduplicator().Deduplicate(candidates);
        var second = new CandidateDeduplicator().Deduplicate(candidates.Reverse().ToArray());

        Assert.Equal("a", first.Kept.Single().Id);
        Assert.Equal("a", second.Kept.Single().Id);
    }

    [Fact]
    public void Transitive_duplicates_form_one_group()
    {
        var candidates = new[]
        {
            Candidate("a", 0, 10, "alpha one", 9),
            Candidate("b", 5, 15, "beta two", 8),
            Candidate("c", 10, 20, "gamma three", 7)
        };
        var options = new CandidateDeduplicationOptions(
            IntersectionOverUnionThreshold: 0.3,
            ShorterIntervalCoverageThreshold: 1,
            BoundaryDistanceSeconds: 0,
            TextJaccardThreshold: 1);

        var result = new CandidateDeduplicator().Deduplicate(candidates, options);

        Assert.Single(result.Kept);
        Assert.Equal(2, result.Groups.Single().Suppressed.Count);
    }

    [Theory]
    [InlineData("one two three", "one two three", 1)]
    [InlineData("one two", "two three", 0.3333333333333333)]
    [InlineData("", "two", 0)]
    public void Jaccard_is_exact_and_deterministic(string left, string right, double expected)
    {
        Assert.Equal(expected, CandidateDeduplicator.TextJaccard(left, right), 12);
    }

    private static CandidateForDeduplication Candidate(
        string id,
        double start,
        double end,
        string text,
        double score) =>
        new(id, new((int)start, (int)end), new(start, end), text, score);
}
