using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>An edge that a montage moved to the frame grid because the recording goes on in the next segment (docs/index.html#montagem-clipe).</summary>
/// <remarks>The words of each side are those of the instant that was asked: without it, the word at the seam would be cut by less than a frame
/// and leave the caption of both. It says nothing once the edge of the segment is somewhere else, and holds again when the edge comes back.</remarks>
/// <param name="AtSeconds">Where the edge is, the same in both segments.</param>
/// <param name="AskedSeconds">Where the request put it.</param>
public sealed record SegmentSeam([property: JsonRequired] decimal AtSeconds, [property: JsonRequired] decimal AskedSeconds);

/// <summary>The one clock of a clip cut from a recording: sound, picture, window and words.</summary>
internal static class SequenceSeams
{
    internal const decimal Frame = 1m / 30;
    private const decimal Near = 1e-9m;

    /// <summary>The first output frame that shows an instant of the recording, counted from the start of the segment. It rounds up, as the sampler of the
    /// picture does (<c>fps=…:round=up</c>): any other rounding moves the window, or the seam, a frame away from the picture.</summary>
    internal static long FrameOf(decimal written, decimal start) =>
        SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, Meant(written) - start);

    /// <summary>«0.067» is how 2/30 s is written in milliseconds. Read to the letter it comes after that frame, and a recording of 30 or 60 frames would have
    /// its window one frame late at every third cut. Only what rounding to the last digit explains is taken back, and never more than half a millisecond.</summary>
    private static decimal Meant(decimal written)
    {
        var frame = decimal.Round(written * 60) / 60;
        return Math.Abs(frame - written) <= new decimal(5, 0, 0, false, (byte)(Math.Clamp((int)written.Scale, 3, 27) + 1)) ? frame : written;
    }

    /// <summary>The instant <paramref name="frames"/> after another one.</summary>
    internal static decimal After(decimal start, long frames) =>
        // Never a hair past it: a third of a second recurs, and the clock of the recording would round that hair up to another sample.
        decimal.Round(start + SequenceProjection.FrameRate.SecondsFor(frames), 20, MidpointRounding.ToZero);

    internal static bool Same(decimal one, decimal other) => Math.Abs(one - other) < Near;

    /// <summary>A word of the transcript as this segment has it, or null when it is not whole inside.</summary>
    internal static AssemblyWord? Inside(AssemblySegment entry, AssemblyWord word) =>
        Holds(entry.Input.StartSeconds, entry.Input.EndSeconds, entry.Seams, word) ? Fit(entry, word) : null;

    /// <summary>Whether a word of the transcript is whole between two edges, which count as they were asked when they are a seam.</summary>
    internal static bool Holds(decimal start, decimal end, IReadOnlyList<SegmentSeam>? seams, AssemblyWord word)
    {
        var last = Asked(seams, end);
        // A word without duration right at the seam belongs to the side that comes next, like any other that starts there.
        return word.StartSeconds >= (Asked(seams, start) ?? start) && word.EndSeconds <= (last ?? end) && !(last is { } seam && word.StartSeconds >= seam);
    }

    /// <summary>The time of a word kept inside a segment that has a seam. Less than a frame changes, and only at the seam.</summary>
    internal static AssemblyWord Fit(AssemblySegment entry, AssemblyWord word) => entry.Seams is null ? word : word with
    {
        StartSeconds = Math.Clamp(word.StartSeconds, entry.Input.StartSeconds, entry.Input.EndSeconds),
        EndSeconds = Math.Clamp(word.EndSeconds, entry.Input.StartSeconds, entry.Input.EndSeconds)
    };

    private static decimal? Asked(IReadOnlyList<SegmentSeam>? seams, decimal edge) => seams?.FirstOrDefault(seam => Same(seam.AtSeconds, edge))?.AskedSeconds;
}
