using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>Turns what a detector saw of a face into the keys of an ellipse (docs/index.html#cor-mascaras). They are ordinary keys: whoever edits the mask may move, add
/// or remove them. Where nobody saw the face there is no key: the window waits at the last place, and the stretch goes in <see cref="GradeMaskPart.Unseen"/>.</summary>
public static class MaskFollow
{
    /// <summary>What the ellipse has more than the box of the face, so that its soft edge falls outside the chin and the ears.</summary>
    private const double Wider = 1.2, Taller = 1.15;
    private const double Feather = .06;
    // A detector misses a frame now and then. Seen again almost at once and near the same place, the face was there all the time.
    private const long Blink = 24;
    private const double BlinkTravel = .6;
    private const long Grid = 3;
    /// <summary>Frames of the average over time. The size changes more slowly than the place, and the detector measures it worse.</summary>
    private const double PlaceSmoothing = 7, SizeSmoothing = 20;
    /// <summary>What the keys may miss of the smoothed path, as a part of the face: less than the soft edge hides.</summary>
    private const double Tolerance = .02;

    /// <summary>Null when the face was seen in fewer than a third of the observations: there is nothing to follow.</summary>
    /// <param name="observations">Of the segment, frame 0 being its first one, and in fractions of the recording.</param>
    /// <param name="length">Of the segment, in frames.</param>
    /// <param name="offset">Of the clock of its keys.</param>
    public static GradeMaskPart? Plan(string id, IReadOnlyList<FollowObservation> observations, long length, long offset = 0)
    {
        var seen = observations.Where(one => one.Gap is null).OrderBy(one => one.Frame).ToArray();
        if (length <= 0 || seen.Length == 0 || seen.Length * 3 < observations.Count) return null;
        var runs = new List<List<FollowObservation>> { new() { seen[0] } };
        var gaps = new List<MaskGap>();
        Miss(0, seen[0].Frame);
        for (var index = 1; index < seen.Length; index++)
        {
            var (before, now) = (seen[index - 1], seen[index]);
            var missed = observations.Any(one => one.Gap is not null && one.Frame > before.Frame && one.Frame < now.Frame);
            var travel = Math.Max(Math.Abs(now.CentreX - before.CentreX) / (now.Right - now.Left), Math.Abs(now.CentreY - before.CentreY) / (now.Bottom - now.Top));
            if (missed && (now.Frame - before.Frame > Blink || travel > BlinkTravel))
            {
                Miss(before.Frame + 1, now.Frame);
                runs.Add([]);
            }
            runs[^1].Add(now);
        }
        Miss(seen[^1].Frame + 1, length);

        // The detector looks at the middle of three frames, so the first and the last frame of a segment are never the ones it looked at.
        var starts = observations.All(one => one.Frame >= seen[0].Frame) && seen[0].Frame is >= Grid and < 2 * Grid;
        var ends = observations.All(one => one.Frame <= seen[^1].Frame) && length - 1 - seen[^1].Frame is >= Grid and < 2 * Grid;
        var paths = runs.Select((run, index) => Path(run, starts && index == 0, ends && index == runs.Count - 1)).ToArray();
        var keys = new Dictionary<string, FinishKey[]>();
        // The same share of the face for every value, and one tolerance for all: what does not fit in the keys is spread, not left at the end.
        for (var tolerance = Tolerance; ; tolerance *= 1.4)
        {
            keys.Clear();
            foreach (var (name, value, size) in new (string, Func<Track, double[]>, Func<Track, double>)[]
                { ("x", track => track.X, track => track.Width.Average()), ("y", track => track.Y, track => track.Height.Average()),
                  ("width", track => track.Width, track => track.Width.Average()), ("height", track => track.Height, track => track.Height.Average()) })
            {
                var points = new List<FinishKey>();
                foreach (var track in paths)
                {
                    // Waits here until the next stretch where the face was seen.
                    if (points.Count > 0) points[^1] = points[^1] with { Curve = "hold" };
                    points.AddRange(Simplify(track.Frames, value(track), tolerance * size(track)).Select(at => new FinishKey(track.Frames[at] + offset, Math.Round(value(track)[at], 4))));
                }
                keys.Add(name, points.All(point => point.Value == points[0].Value) ? [points[0]] : [.. points]);
            }
            if (keys.Values.All(points => points.Length <= GradeMasks.MaxKeys)) break;
        }
        return new(id, GradeMasks.Ellipse, Values: new Dictionary<string, double> { ["feather"] = Feather }, Keys: keys, Unseen: gaps.Count == 0 ? null : [.. gaps]);

        void Miss(long from, long to)
        {
            // Between two observations there are always a few frames that nobody looked at: only an observation without a face is a miss.
            if (observations.FirstOrDefault(one => one.Gap is not null && one.Frame >= from && one.Frame < to) is { } first) gaps.Add(new(from + offset, to + offset, first.Gap!));
        }
    }

    private sealed record Track(long[] Frames, double[] X, double[] Y, double[] Width, double[] Height);

    /// <param name="before">The path goes on one step before the first observation, and <paramref name="after"/> one after the last.</param>
    private static Track Path(List<FollowObservation> run, bool before, bool after)
    {
        var frames = new List<long>();
        for (var frame = run[0].Frame; frame < run[^1].Frame; frame += Grid) frames.Add(frame);
        frames.Add(run[^1].Frame);
        // One observation far from its two neighbours is a mistake of the detector, not a face that jumped and came back.
        double[] Smooth(Func<FollowObservation, double> value, double smoothing)
        {
            var values = run.Select(value).ToArray();
            var steady = values.Select((_, index) => values[Math.Max(0, index - 1)..Math.Min(values.Length, index + 2)].Order().ToArray() is { Length: 3 } three ? three[1] : values[index]).ToArray();
            var path = new double[frames.Count];
            for (int index = 0, next = 0; index < path.Length; index++)
            {
                while (next < run.Count - 1 && run[next].Frame < frames[index]) next++;
                path[index] = next == 0 ? steady[0] : steady[next - 1] + (steady[next] - steady[next - 1]) * (frames[index] - run[next - 1].Frame) / (run[next].Frame - run[next - 1].Frame);
            }
            return Steady(frames, path, smoothing, before ? 1 : 0, after ? 1 : 0);
        }
        long[] all = [.. before ? new[] { frames[0] - Grid } : [], .. frames, .. after ? new[] { frames[^1] + Grid } : []];
        return new(all, Smooth(one => one.CentreX, PlaceSmoothing), Smooth(one => one.CentreY, PlaceSmoothing),
            Smooth(one => (one.Right - one.Left) * Wider, SizeSmoothing), Smooth(one => (one.Bottom - one.Top) * Taller, SizeSmoothing));
    }

    /// <summary>An average over time that does not hold back at the ends. A camera should start and stop slowly; a window that did so would leave a walking face
    /// at the first frame, and would wait far from where it was last seen. So the path goes on past each end by the line of its last frames.</summary>
    private static double[] Steady(IReadOnlyList<long> frames, double[] path, double smoothing, int before, int after)
    {
        var beyond = (int)Math.Ceiling(3 * smoothing / Grid);
        var (first, last) = (Line(frames[0]), Line(frames[^1]));
        var around = Enumerable.Range(1, beyond).Select(step => step * Grid).ToArray();
        long[] longer = [.. around.Reverse().Select(away => frames[0] - away), .. frames, .. around.Select(away => frames[^1] + away)];
        double[] whole = [.. around.Reverse().Select(away => first(-away)), .. path, .. around.Select(away => last(away))];
        return SequenceFollow.Smooth(longer, whole, smoothing)[(beyond - before)..^(beyond - after)];

        // Least squares, from an end.
        Func<long, double> Line(long end)
        {
            var near = Enumerable.Range(0, path.Length).Where(index => Math.Abs(frames[index] - end) <= 2 * smoothing).ToArray();
            var (time, value) = (near.Average(index => (double)(frames[index] - end)), near.Average(index => path[index]));
            var spread = near.Sum(index => (frames[index] - end - time) * (frames[index] - end - time));
            var slope = spread == 0 ? 0 : near.Sum(index => (frames[index] - end - time) * (path[index] - value)) / spread;
            return away => value + slope * (away - time);
        }
    }

    /// <summary>The places where a path bends (Ramer–Douglas–Peucker over time).</summary>
    private static IEnumerable<int> Simplify(long[] frames, double[] values, double tolerance)
    {
        var kept = new SortedSet<int> { 0, frames.Length - 1 };
        var pending = new Stack<(int From, int To)>([(0, frames.Length - 1)]);
        while (pending.TryPop(out var range))
        {
            var (worst, at) = (tolerance, -1);
            for (var index = range.From + 1; index < range.To; index++)
            {
                var ratio = (double)(frames[index] - frames[range.From]) / (frames[range.To] - frames[range.From]);
                var error = Math.Abs(values[range.From] + (values[range.To] - values[range.From]) * ratio - values[index]);
                if (error > worst) (worst, at) = (error, index);
            }
            if (at < 0) continue;
            kept.Add(at);
            pending.Push((range.From, at));
            pending.Push((at, range.To));
        }
        return kept;
    }
}
