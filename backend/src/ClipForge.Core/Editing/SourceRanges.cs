namespace ClipForge.Core.Editing;

/// <summary>A stretch of an original, on the clock every cut of the project already uses: seconds from its first frame.</summary>
public sealed record SourceRange(decimal StartSeconds, decimal EndSeconds);

/// <summary>Arithmetic of the pieces kept from a long original (docs/index.html#fonte-trechos).</summary>
public static class SourceRanges
{
    /// <summary>Widens every range by the margin, inside the original, and joins the ones that touch.</summary>
    public static IReadOnlyList<SourceRange> Merge(IEnumerable<SourceRange> ranges, decimal margin, decimal duration)
    {
        var merged = new List<SourceRange>();
        foreach (var range in ranges.Select(range => new SourceRange(Math.Max(0, range.StartSeconds - margin), Math.Min(duration, range.EndSeconds + margin)))
            .Where(range => range.EndSeconds > range.StartSeconds).OrderBy(range => range.StartSeconds))
        {
            if (merged.Count > 0 && range.StartSeconds <= merged[^1].EndSeconds)
                merged[^1] = merged[^1] with { EndSeconds = Math.Max(merged[^1].EndSeconds, range.EndSeconds) };
            else merged.Add(range);
        }
        return merged;
    }

    /// <summary>Whether one kept stretch holds the whole range. Two neighbours never do: there is nothing between them.</summary>
    public static bool Covers(IReadOnlyList<SourceRange> kept, decimal start, decimal end)
    {
        // Durations reach the documents rounded in different places, always by less than one frame.
        const decimal rounding = .02m;
        return kept.Any(range => start >= range.StartSeconds - rounding && end <= range.EndSeconds + rounding);
    }
}
