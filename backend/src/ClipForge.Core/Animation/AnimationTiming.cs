using ClipForge.Core.Audio;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Animation;

/// <summary>
/// Seconds-to-frame conversion for word timing. The transcript revision is the temporal
/// authority and is the only place where seconds exist. The conversion is integer so that C#
/// and JavaScript agree bit for bit: <c>µs = round(seconds × 1,000,000)</c> with ties up, then
/// floor or ceiling of <c>µs × 30 / 1,000,000</c>. In plain doubles 8.3 s × 30 is
/// 249.00000000000003, whose ceiling would be 250, and 4.1 s × 30 is 122.99999999999999,
/// whose floor would be 122; in microseconds they are exactly 249 and 123.
/// </summary>
public static class AnimationTiming
{
    public const int Fps = 30;
    public const long MicrosecondsPerSecond = 1_000_000;

    /// <summary>
    /// Rounds to the nearest microsecond with ties toward +∞, the semantics of JavaScript's
    /// Math.round. <see cref="Math.Round(double, MidpointRounding)"/> has no exact equivalent for
    /// negative ties, and <c>Math.Floor(x + 0.5)</c> is wrong for 0.49999999999999994.
    /// </summary>
    public static long SecondsToMicroseconds(double seconds)
    {
        if (!double.IsFinite(seconds))
        {
            throw new ArgumentOutOfRangeException(nameof(seconds), "O tempo precisa ser finito.");
        }

        var scaled = seconds * MicrosecondsPerSecond;
        var floor = Math.Floor(scaled);
        return (long)(scaled - floor >= 0.5 ? floor + 1 : floor);
    }

    /// <summary>Last frame that starts at or before the instant.</summary>
    public static int FloorFrame(long microseconds) =>
        checked((int)FloorDiv(microseconds * Fps, MicrosecondsPerSecond));

    /// <summary>First frame boundary at or after the instant.</summary>
    public static int CeilFrame(long microseconds) =>
        checked((int)-FloorDiv(-(microseconds * Fps), MicrosecondsPerSecond));

    /// <summary>When each word of a composition is spoken, in seconds, from the frames that it was resolved to.</summary>
    public static IEnumerable<AnimationSpeechRegion> Spoken(IReadOnlyList<AnimationCompositionWord>? words) =>
        (words ?? []).Select(word => new AnimationSpeechRegion(word.StartFrame / (double)Fps, word.EndFrame / (double)Fps));

    /// <summary>Frame where the word starts: <c>floor</c> of its start.</summary>
    public static int WordStartFrame(TranscriptWordSnapshot word) =>
        FloorFrame(SecondsToMicroseconds(word.StartSeconds));

    /// <summary>
    /// Exclusive end frame of the word: the ceiling of its end, and at least one frame after its
    /// start so that a zero-length word still occupies a frame.
    /// </summary>
    public static int WordEndFrame(TranscriptWordSnapshot word) =>
        Math.Max(CeilFrame(SecondsToMicroseconds(word.EndSeconds)), WordStartFrame(word) + 1);

    /// <summary>
    /// Exclusive end of a scene timed by words <c>[wordStart, wordEnd]</c> (inclusive indexes):
    /// <c>max(ceil(end of wordEnd), floor(start of wordStart) + 1)</c>.
    /// </summary>
    public static int SceneEndFrame(TranscriptWordSnapshot first, TranscriptWordSnapshot last) =>
        Math.Max(CeilFrame(SecondsToMicroseconds(last.EndSeconds)), WordStartFrame(first) + 1);

    /// <summary>True when an audio of this length plays past <paramref name="durationFrames"/>.</summary>
    public static bool ExtendsPast(double durationSeconds, int durationFrames) =>
        SecondsToMicroseconds(durationSeconds) * Fps > durationFrames * MicrosecondsPerSecond;

    private static long FloorDiv(long dividend, long divisor)
    {
        var quotient = dividend / divisor;
        return dividend % divisor != 0 && (dividend < 0) != (divisor < 0) ? quotient - 1 : quotient;
    }
}
