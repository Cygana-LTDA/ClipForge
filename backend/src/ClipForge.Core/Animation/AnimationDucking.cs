namespace ClipForge.Core.Animation;

/// <summary>A stretch of narration speech, in seconds from frame 0 (end exclusive).</summary>
public sealed record AnimationSpeechRegion(double StartSeconds, double EndSeconds);

/// <summary>
/// Music ducking under the narration (<c>audio.music.duckUnderSpeech</c>). The speech regions come
/// only from the composition words, i.e. the transcript revision of the narration audio, which is the
/// temporal authority of the project; external timestamps are never used. The gain curve is built
/// here (pure) and the API multiplies the music by it in FFmpeg (<c>amultiply</c>), so the curve is
/// sample-accurate and testable without FFmpeg.
/// </summary>
/// <remarks>
/// Constants of the mix chain (not of the document): −12 dB under speech, 120 ms attack that ends
/// when the first word starts, 350 ms release after the last word, and words closer than 250 ms
/// merged into one region so the music does not pump between words.
/// </remarks>
public static class AnimationDucking
{
    /// <summary>−12 dB.</summary>
    public const double DuckGain = 0.25;
    public const double AttackSeconds = 0.12;
    public const double ReleaseSeconds = 0.35;
    public const double MergeGapSeconds = 0.25;

    /// <summary>Speech regions from the word frames (start = floor, end = ceil, as the composition resolves them).</summary>
    public static IReadOnlyList<AnimationSpeechRegion> SpeechRegions(IReadOnlyList<AnimationCompositionWord>? words)
    {
        var regions = new List<AnimationSpeechRegion>();
        if (words is null)
        {
            return regions;
        }

        foreach (var word in words.OrderBy(word => word.StartFrame).ThenBy(word => word.EndFrame))
        {
            var start = word.StartFrame / (double)AnimationTiming.Fps;
            var end = word.EndFrame / (double)AnimationTiming.Fps;
            if (regions.Count > 0 && start - regions[^1].EndSeconds < MergeGapSeconds)
            {
                regions[^1] = regions[^1] with { EndSeconds = Math.Max(regions[^1].EndSeconds, end) };
            }
            else
            {
                regions.Add(new(start, end));
            }
        }

        return regions;
    }

    /// <summary>Music gain at <paramref name="seconds"/>: 1 away from speech, <see cref="DuckGain"/> during it, linear ramps between.</summary>
    public static double GainAt(double seconds, IReadOnlyList<AnimationSpeechRegion> regions)
    {
        var gain = 1.0;
        foreach (var region in regions)
        {
            double candidate;
            if (seconds >= region.StartSeconds && seconds <= region.EndSeconds)
            {
                candidate = DuckGain;
            }
            else if (seconds < region.StartSeconds && seconds > region.StartSeconds - AttackSeconds)
            {
                candidate = 1 - (1 - DuckGain) * (seconds - (region.StartSeconds - AttackSeconds)) / AttackSeconds;
            }
            else if (seconds > region.EndSeconds && seconds < region.EndSeconds + ReleaseSeconds)
            {
                candidate = DuckGain + (1 - DuckGain) * (seconds - region.EndSeconds) / ReleaseSeconds;
            }
            else
            {
                continue;
            }

            gain = Math.Min(gain, candidate);
        }

        return gain;
    }

    /// <summary>The gain curve, one value per sample at <paramref name="sampleRate"/>, for <paramref name="samples"/> samples.</summary>
    public static float[] Envelope(IReadOnlyList<AnimationSpeechRegion> regions, int samples, int sampleRate)
    {
        ArgumentNullException.ThrowIfNull(regions);
        ArgumentOutOfRangeException.ThrowIfNegative(samples);
        ArgumentOutOfRangeException.ThrowIfLessThan(sampleRate, 1);
        var envelope = new float[samples];
        Fill(envelope, 0, regions, sampleRate);
        return envelope;
    }

    /// <summary>
    /// The part of the curve that starts at <paramref name="firstSample"/>, so that a 20 min document never holds the
    /// whole curve in memory. Each stretch asks only the regions that reach it: with every region per sample, the hundreds
    /// of a long narration would take minutes. The values are the ones of <see cref="GainAt"/> with all of them.
    /// </summary>
    public static void Fill(Span<float> target, long firstSample, IReadOnlyList<AnimationSpeechRegion> regions, int sampleRate)
    {
        const int Stretch = 4096;
        for (var offset = 0; offset < target.Length; offset += Stretch)
        {
            var part = target[offset..Math.Min(offset + Stretch, target.Length)];
            var first = firstSample + offset;
            var from = first / (double)sampleRate;
            var to = (first + part.Length - 1) / (double)sampleRate;
            var near = regions.Where(region => region.StartSeconds - AttackSeconds <= to && region.EndSeconds + ReleaseSeconds >= from).ToArray();
            for (var i = 0; i < part.Length; i++)
            {
                part[i] = (float)GainAt((first + i) / (double)sampleRate, near);
            }
        }
    }
}
