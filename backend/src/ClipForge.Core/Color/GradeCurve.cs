namespace ClipForge.Core.Color;

/// <summary>A curve through every point that never passes them: monotone cubic (PCHIP), with the slopes of Fritsch and Butland, the
/// same as SciPy's <c>PchipInterpolator</c>. A curve of hue goes around, with no seam at 0°.</summary>
public sealed class GradeCurve
{
    private readonly double[] x, y, slope;
    private readonly GradeCurveEnds ends;
    private readonly double period;

    /// <param name="points">Already checked: growing, with the least number the ends ask for.</param>
    public GradeCurve(IReadOnlyList<GradePoint> points, GradeCurveSpec spec)
    {
        ends = spec.Ends;
        period = spec.MaxX - spec.MinX;
        var all = points.ToList();
        if (ends == GradeCurveEnds.Around) all.Add(new(points[0].X + period, points[0].Y));
        x = [.. all.Select(point => point.X)];
        y = [.. all.Select(point => point.Y)];
        slope = new double[x.Length];
        var last = x.Length - 1;
        if (last == 0) return;
        for (var i = 1; i < last; i++) slope[i] = Inner(Width(i - 1), Rise(i - 1), Width(i), Rise(i));
        if (ends == GradeCurveEnds.Around) slope[0] = slope[last] = Inner(Width(last - 1), Rise(last - 1), Width(0), Rise(0));
        else if (last == 1) slope[0] = slope[1] = Rise(0);
        else
        {
            slope[0] = End(Width(0), Width(1), Rise(0), Rise(1));
            slope[last] = End(Width(last - 1), Width(last - 2), Rise(last - 1), Rise(last - 2));
        }
    }

    /// <summary>The steepest fall of the curve, or 0 when it never falls.</summary>
    public double SteepestFall
    {
        get
        {
            var least = 0d;
            for (var i = 0; i < x.Length - 1; i++)
            {
                // The slope inside an interval is a parabola: its least value is at an end or at the vertex.
                var (from, to, rise) = (slope[i], slope[i + 1], Rise(i));
                var bend = 3 * (from + to - 2 * rise);
                least = Math.Min(least, Math.Min(from, to));
                if (bend <= 0) continue;
                var at = (2 * from + to - 3 * rise) / bend;
                if (at is > 0 and < 1) least = Math.Min(least, from + at * (at * bend - 2 * (2 * from + to - 3 * rise)));
            }
            return least;
        }
    }

    public double At(double position)
    {
        var last = x.Length - 1;
        if (ends == GradeCurveEnds.Around)
        {
            position = x[0] + (position - x[0]) % period;
            if (position < x[0]) position += period;
        }
        if (position <= x[0]) return ends == GradeCurveEnds.Extend ? y[0] + (position - x[0]) * slope[0] : y[0];
        if (position >= x[last]) return ends == GradeCurveEnds.Extend ? y[last] + (position - x[last]) * slope[last] : y[last];
        var i = 0;
        while (position >= x[i + 1]) i++;
        var width = Width(i);
        var t = (position - x[i]) / width;
        var rest = 1 - t;
        return y[i] * (1 + 2 * t) * rest * rest + y[i + 1] * t * t * (3 - 2 * t) + width * t * rest * (slope[i] * rest - slope[i + 1] * t);
    }

    private double Width(int i) => x[i + 1] - x[i];
    private double Rise(int i) => (y[i + 1] - y[i]) / Width(i);

    // Zero at a turn or beside a flat interval: that is what keeps the curve between its points.
    private static double Inner(double before, double riseBefore, double after, double riseAfter)
    {
        if (riseBefore * riseAfter <= 0) return 0;
        var (first, second) = (2 * after + before, after + 2 * before);
        return (first + second) / (first / riseBefore + second / riseAfter);
    }

    private static double End(double near, double far, double riseNear, double riseFar)
    {
        var estimate = ((2 * near + far) * riseNear - near * riseFar) / (near + far);
        if (estimate * riseNear <= 0) return 0;
        return riseNear * riseFar <= 0 && Math.Abs(estimate) > 3 * Math.Abs(riseNear) ? 3 * riseNear : estimate;
    }
}
