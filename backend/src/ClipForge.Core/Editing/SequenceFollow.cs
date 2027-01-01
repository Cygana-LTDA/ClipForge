namespace ClipForge.Core.Editing;

/// <summary>What the detector saw at one frame of the segment, in fractions of the source picture. Without a region the
/// person was not found, and <paramref name="Gap"/> says why.</summary>
public sealed record FollowObservation(long Frame, double Left, double Top, double Right, double Bottom, string? Gap = null)
{
    internal double CentreX => (Left + Right) / 2;
    internal double CentreY => (Top + Bottom) / 2;
}

/// <summary>Frames [StartFrame, EndFrame) that someone has to look at before accepting the path.</summary>
public sealed record FollowReview(long StartFrame, long EndFrame, string Reason);
public sealed record FollowPath(SourceFraming Framing, IReadOnlyList<FollowReview> Review);

/// <summary>Turns observations of a person into a full-screen window that travels with them
/// (docs/index.html#seguir-pessoa). It only proposes: where the person is not seen, or moves faster than a camera would, the
/// path goes on and the stretch is listed for review.</summary>
public static class SequenceFollow
{
    public const string PersonLost = "person-lost";
    public const string MoreThanOne = "more-than-one";
    public const string FastMove = "fast-move";
    public const string PersonOutside = "person-outside";

    // Distances are fractions of the window; speeds, windows per second.
    private const double Still = .08;
    private const double MaxSpeed = 1.5;
    internal const double Tolerance = .008;
    private const long Grid = 3;
    private const double Smoothing = 8;
    // A detector misses a frame now and then. Seen again almost at once and almost in the same place, nobody was lost.
    private const long Blink = 24;
    private const double BlinkTravel = .25;
    // An elbow at the edge is still the person in the picture; more than this share of them cut is not.
    private const double Clipped = .15;

    /// <summary>Null when fewer than half of the observations found the person: there is no path to propose. Also null when
    /// the picture has no room for a 9:16 window to travel.</summary>
    public static FollowPath? Plan(IReadOnlyList<FollowObservation> observations, long length, int width, int height)
    {
        var seen = observations.Where(item => item.Gap is null).OrderBy(item => item.Frame).ToArray();
        if (length <= 0 || seen.Length == 0 || seen.Length * 2 < observations.Count) return null;
        var windowX = Math.Min(1, height * SequenceFraming.CanvasAspect / width);
        var windowY = Math.Min(1, width / SequenceFraming.CanvasAspect / height);
        if (windowX > .98 && windowY > .98) return null;

        var frames = new List<long>();
        for (var frame = 0L; frame < length - 1; frame += Grid) frames.Add(frame);
        frames.Add(length - 1);
        var x = Travel(seen.Select(item => item.CentreX).ToArray(), windowX);
        var y = Travel(seen.Select(item => item.CentreY).ToArray(), windowY);
        var framing = new SourceFraming(Simplify(frames, x, y, windowX, windowY));
        return new(framing, Review(framing, observations, length, width, height, windowX, windowY, Clipped));

        double[] Travel(double[] centres, double window)
        {
            // Hold the target inside the picture first: past the edge the window cannot follow, and smoothing would drag it.
            var path = new double[frames.Count];
            for (int index = 0, next = 0; index < path.Length; index++)
            {
                while (next < seen.Length && seen[next].Frame < frames[index]) next++;
                var target = next == 0 ? centres[0] : next == seen.Length ? centres[^1] : centres[next - 1] +
                    (centres[next] - centres[next - 1]) * (frames[index] - seen[next - 1].Frame) / (seen[next].Frame - seen[next - 1].Frame);
                target = Math.Clamp(target, window / 2, 1 - window / 2);
                // The camera rests while the person stays near the centre, so it does not copy every nod.
                path[index] = index == 0 ? target : Math.Clamp(path[index - 1], target - Still * window, target + Still * window);
            }
            return Smooth(frames, path, Smoothing);
        }
    }

    /// <summary>A weighted average over time, so that a camera starts and stops without a corner.</summary>
    internal static double[] Smooth(IReadOnlyList<long> frames, double[] path, double smoothing)
    {
        var smooth = new double[path.Length];
        for (var index = 0; index < path.Length; index++)
        {
            double total = 0, weight = 0;
            for (var other = 0; other < path.Length; other++)
            {
                var distance = (frames[other] - frames[index]) / smoothing;
                if (Math.Abs(distance) > 3) continue;
                var share = Math.Exp(-distance * distance / 2);
                total += path[other] * share;
                weight += share;
            }
            smooth[index] = total / weight;
        }
        return smooth;
    }

    /// <summary>The stretches of a path that someone has to look at. The horizontal asks the same questions of its own window.</summary>
    /// <param name="headClipped">How much of the person may be hidden above the window; the other sides accept the same as always.</param>
    internal static FollowReview[] Review(SourceFraming framing, IReadOnlyList<FollowObservation> observations, long length, int width, int height,
        double windowX, double windowY, double headClipped)
    {
        var seen = observations.Where(item => item.Gap is null).OrderBy(item => item.Frame).ToArray();
        var marks = new List<FollowReview>();
        for (var index = 0; index <= seen.Length; index++)
        {
            var from = index == 0 ? null : seen[index - 1];
            var to = index == seen.Length ? null : seen[index];
            var start = from?.Frame + 1 ?? 0;
            var end = to?.Frame ?? length;
            var missed = observations.Where(item => item.Gap is not null && item.Frame >= start && item.Frame < end).ToArray();
            var travel = from is null || to is null ? 0 :
                Math.Max(Math.Abs(to.CentreX - from.CentreX) / windowX, Math.Abs(to.CentreY - from.CentreY) / windowY);
            if (from is not null && to is not null && travel * 30 / (to.Frame - from.Frame) > MaxSpeed) marks.Add(new(start, end, FastMove));
            else if (missed.Length != 0 && (from is null || to is null || to.Frame - from.Frame > Blink || travel > BlinkTravel ||
                missed.Any(item => item.Gap != PersonLost)))
                marks.Add(new(start, end, missed.Select(item => item.Gap!).FirstOrDefault(gap => gap != PersonLost) ?? PersonLost));
        }
        for (var index = 0; index < seen.Length; index++)
        {
            var item = seen[index];
            var window = SequenceFraming.Window(framing, item.Frame, width, height);
            if (Hidden(item.Left * width, item.Right * width, window.Left, window.Width) <= Clipped &&
                Hidden(item.Top * height, item.Bottom * height, window.Top, window.Height) <= Clipped &&
                Math.Max(0, window.Top - item.Top * height) / ((item.Bottom - item.Top) * height) <= headClipped) continue;
            marks.Add(new(index == 0 ? 0 : seen[index - 1].Frame + 1, index + 1 == seen.Length ? length : seen[index + 1].Frame, PersonOutside));
        }
        // Neighbouring stretches read as one. Being out of the window is the effect, so any other reason explains it better.
        var result = new List<FollowReview>();
        foreach (var mark in marks.OrderBy(mark => mark.StartFrame).ThenByDescending(mark => mark.EndFrame))
            if (result.Count != 0 && mark.StartFrame <= result[^1].EndFrame + 1 && (mark.Reason == result[^1].Reason ||
                mark.Reason == PersonOutside || result[^1].Reason == PersonOutside || mark.EndFrame <= result[^1].EndFrame))
                result[^1] = new(result[^1].StartFrame, Math.Max(result[^1].EndFrame, mark.EndFrame),
                    result[^1].Reason == PersonOutside ? mark.Reason : result[^1].Reason);
            else result.Add(mark with { StartFrame = Math.Max(mark.StartFrame, result.LastOrDefault()?.EndFrame ?? 0) });
        return result.Where(mark => mark.StartFrame < mark.EndFrame).ToArray();
    }

    internal static double Hidden(double from, double to, double window, double size) =>
        (Math.Max(0, window - from) + Math.Max(0, to - window - size)) / (to - from);

    /// <summary>Ramer–Douglas–Peucker over time: keep the frames where the path bends. The smoothed path has no corners, so straight
    /// stretches between the kept points read as one continuous movement.</summary>
    /// <param name="mayRest">False keeps both ends of a stretch that hardly moves, so that it still meets its neighbours.</param>
    internal static FramingPoint[] Simplify(IReadOnlyList<long> frames, IReadOnlyList<double> x, IReadOnlyList<double> y, double windowX, double windowY,
        double detail = Tolerance, bool mayRest = true)
    {
        if (mayRest && (x.Max() - x.Min()) / windowX < 2 * detail && (y.Max() - y.Min()) / windowY < 2 * detail)
            return [Point(0)];
        for (var tolerance = detail; ; tolerance *= 1.4)
        {
            var kept = new SortedSet<int> { 0, frames.Count - 1 };
            var pending = new Stack<(int From, int To)>([(0, frames.Count - 1)]);
            while (pending.TryPop(out var range))
            {
                var worst = tolerance;
                var at = -1;
                for (var index = range.From + 1; index < range.To; index++)
                {
                    var ratio = (double)(frames[index] - frames[range.From]) / (frames[range.To] - frames[range.From]);
                    var error = Math.Max(Math.Abs(x[range.From] + (x[range.To] - x[range.From]) * ratio - x[index]) / windowX,
                        Math.Abs(y[range.From] + (y[range.To] - y[range.From]) * ratio - y[index]) / windowY);
                    if (error > worst) (worst, at) = (error, index);
                }
                if (at < 0) continue;
                kept.Add(at);
                pending.Push((range.From, at));
                pending.Push((at, range.To));
            }
            if (kept.Count <= SequenceFraming.MaxPoints) return kept.Select(Point).ToArray();
        }

        FramingPoint Point(int index) => new(frames[index], Math.Round(x[index], 4), Math.Round(y[index], 4));
    }
}
