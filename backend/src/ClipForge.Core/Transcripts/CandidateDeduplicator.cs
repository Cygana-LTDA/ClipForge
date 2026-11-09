using System.Globalization;
using System.Text;

namespace ClipForge.Core.Transcripts;

[Flags]
public enum DeduplicationReason
{
    None = 0,
    TemporalIntersection = 1,
    ShorterIntervalCoverage = 2,
    NearbyBoundaries = 4,
    TextualSimilarity = 8
}

public sealed record CandidateForDeduplication(
    string Id,
    WordRange WordRange,
    TimestampRange TimeRange,
    string Text,
    double Score);

public sealed record CandidateDeduplicationOptions(
    double IntersectionOverUnionThreshold = 0.65,
    double ShorterIntervalCoverageThreshold = 0.85,
    double BoundaryDistanceSeconds = 1.5,
    double TextJaccardThreshold = 0.8);

public sealed record SuppressedCandidate(
    CandidateForDeduplication Candidate,
    DeduplicationReason Reason);

public sealed record CandidateDuplicateGroup(
    CandidateForDeduplication Winner,
    IReadOnlyList<SuppressedCandidate> Suppressed);

public sealed record CandidateDeduplicationResult(
    IReadOnlyList<CandidateForDeduplication> Kept,
    IReadOnlyList<CandidateDuplicateGroup> Groups);

public interface ICandidateDeduplicator
{
    CandidateDeduplicationResult Deduplicate(
        IReadOnlyList<CandidateForDeduplication> candidates,
        CandidateDeduplicationOptions? options = null);
}

public sealed class CandidateDeduplicator : ICandidateDeduplicator
{
    public CandidateDeduplicationResult Deduplicate(
        IReadOnlyList<CandidateForDeduplication> candidates,
        CandidateDeduplicationOptions? options = null)
    {
        ArgumentNullException.ThrowIfNull(candidates);
        options ??= new();
        ValidateOptions(options);
        ValidateCandidates(candidates);

        var parents = Enumerable.Range(0, candidates.Count).ToArray();
        var pairReasons = new Dictionary<(int, int), DeduplicationReason>();
        for (var left = 0; left < candidates.Count; left++)
        {
            for (var right = left + 1; right < candidates.Count; right++)
            {
                var reason = Compare(candidates[left], candidates[right], options);
                if (reason == DeduplicationReason.None) continue;
                Union(parents, left, right);
                pairReasons[(left, right)] = reason;
            }
        }

        var groups = Enumerable.Range(0, candidates.Count)
            .GroupBy(index => Find(parents, index))
            .Select(group => group.ToArray())
            .ToArray();
        var kept = new List<CandidateForDeduplication>();
        var duplicateGroups = new List<CandidateDuplicateGroup>();

        foreach (var indexes in groups)
        {
            var winnerIndex = indexes
                .OrderByDescending(index => candidates[index].Score)
                .ThenBy(index => candidates[index].TimeRange.StartSeconds)
                .ThenBy(index => candidates[index].Id, StringComparer.Ordinal)
                .First();
            var winner = candidates[winnerIndex];
            kept.Add(winner);
            if (indexes.Length == 1) continue;

            var suppressed = indexes
                .Where(index => index != winnerIndex)
                .Select(index => new SuppressedCandidate(
                    candidates[index],
                    Compare(winner, candidates[index], options) is var direct && direct != DeduplicationReason.None
                        ? direct
                        : ReasonsWithinGroup(indexes, index, pairReasons)))
                .OrderByDescending(item => item.Candidate.Score)
                .ThenBy(item => item.Candidate.Id, StringComparer.Ordinal)
                .ToArray();
            duplicateGroups.Add(new(winner, suppressed));
        }

        kept.Sort(CandidateComparer.Instance);
        duplicateGroups.Sort((left, right) => CandidateComparer.Instance.Compare(left.Winner, right.Winner));
        return new(kept, duplicateGroups);
    }

    public static double TextJaccard(string left, string right)
    {
        var leftTokens = Tokenize(left);
        var rightTokens = Tokenize(right);
        if (leftTokens.Count == 0 || rightTokens.Count == 0) return 0;
        var intersection = leftTokens.Intersect(rightTokens).Count();
        var union = leftTokens.Union(rightTokens).Count();
        return (double)intersection / union;
    }

    private static DeduplicationReason Compare(
        CandidateForDeduplication left,
        CandidateForDeduplication right,
        CandidateDeduplicationOptions options)
    {
        var overlap = Math.Max(0, Math.Min(left.TimeRange.EndSeconds, right.TimeRange.EndSeconds) -
                                  Math.Max(left.TimeRange.StartSeconds, right.TimeRange.StartSeconds));
        var union = Math.Max(left.TimeRange.EndSeconds, right.TimeRange.EndSeconds) -
                    Math.Min(left.TimeRange.StartSeconds, right.TimeRange.StartSeconds);
        var shorter = Math.Min(left.TimeRange.DurationSeconds, right.TimeRange.DurationSeconds);
        var reason = DeduplicationReason.None;
        if (union > 0 && overlap / union >= options.IntersectionOverUnionThreshold)
            reason |= DeduplicationReason.TemporalIntersection;
        if (shorter > 0 && overlap / shorter >= options.ShorterIntervalCoverageThreshold)
            reason |= DeduplicationReason.ShorterIntervalCoverage;
        if (Math.Abs(left.TimeRange.StartSeconds - right.TimeRange.StartSeconds) <= options.BoundaryDistanceSeconds &&
            Math.Abs(left.TimeRange.EndSeconds - right.TimeRange.EndSeconds) <= options.BoundaryDistanceSeconds)
            reason |= DeduplicationReason.NearbyBoundaries;
        if (TextJaccard(left.Text, right.Text) >= options.TextJaccardThreshold)
            reason |= DeduplicationReason.TextualSimilarity;
        return reason;
    }

    private static HashSet<string> Tokenize(string text)
    {
        var normalized = text.Normalize(NormalizationForm.FormD);
        var builder = new StringBuilder(normalized.Length);
        foreach (var character in normalized)
        {
            var category = CharUnicodeInfo.GetUnicodeCategory(character);
            if (category == UnicodeCategory.NonSpacingMark) continue;
            builder.Append(char.IsLetterOrDigit(character) ? char.ToLowerInvariant(character) : ' ');
        }
        return builder.ToString().Split(' ', StringSplitOptions.RemoveEmptyEntries).ToHashSet(StringComparer.Ordinal);
    }

    private static DeduplicationReason ReasonsWithinGroup(
        IReadOnlyList<int> indexes,
        int candidateIndex,
        IReadOnlyDictionary<(int, int), DeduplicationReason> reasons)
    {
        var combined = DeduplicationReason.None;
        foreach (var other in indexes)
        {
            var key = candidateIndex < other ? (candidateIndex, other) : (other, candidateIndex);
            if (reasons.TryGetValue(key, out var reason)) combined |= reason;
        }
        return combined;
    }

    private static int Find(int[] parents, int value)
    {
        while (parents[value] != value)
        {
            parents[value] = parents[parents[value]];
            value = parents[value];
        }
        return value;
    }

    private static void Union(int[] parents, int left, int right)
    {
        var leftRoot = Find(parents, left);
        var rightRoot = Find(parents, right);
        if (leftRoot != rightRoot) parents[rightRoot] = leftRoot;
    }

    private static void ValidateCandidates(IReadOnlyList<CandidateForDeduplication> candidates)
    {
        if (candidates.Select(candidate => candidate.Id).Distinct(StringComparer.Ordinal).Count() != candidates.Count)
            throw new ArgumentException("Os identificadores dos candidatos devem ser únicos.", nameof(candidates));
        foreach (var candidate in candidates)
        {
            if (string.IsNullOrWhiteSpace(candidate.Id) || !double.IsFinite(candidate.Score) ||
                !double.IsFinite(candidate.TimeRange.StartSeconds) || !double.IsFinite(candidate.TimeRange.EndSeconds) ||
                candidate.TimeRange.StartSeconds < 0 || candidate.TimeRange.EndSeconds <= candidate.TimeRange.StartSeconds ||
                candidate.WordRange.StartWordIndex < 0 || candidate.WordRange.EndWordIndex < candidate.WordRange.StartWordIndex)
                throw new ArgumentException("A lista contém um candidato inválido.", nameof(candidates));
        }
    }

    private static void ValidateOptions(CandidateDeduplicationOptions options)
    {
        if (options.IntersectionOverUnionThreshold is < 0 or > 1 ||
            options.ShorterIntervalCoverageThreshold is < 0 or > 1 ||
            options.BoundaryDistanceSeconds < 0 || options.TextJaccardThreshold is < 0 or > 1)
            throw new ArgumentOutOfRangeException(nameof(options));
    }

    private sealed class CandidateComparer : IComparer<CandidateForDeduplication>
    {
        public static CandidateComparer Instance { get; } = new();

        public int Compare(CandidateForDeduplication? left, CandidateForDeduplication? right)
        {
            if (ReferenceEquals(left, right)) return 0;
            if (left is null) return 1;
            if (right is null) return -1;
            var score = right.Score.CompareTo(left.Score);
            if (score != 0) return score;
            var start = left.TimeRange.StartSeconds.CompareTo(right.TimeRange.StartSeconds);
            return start != 0 ? start : StringComparer.Ordinal.Compare(left.Id, right.Id);
        }
    }
}
