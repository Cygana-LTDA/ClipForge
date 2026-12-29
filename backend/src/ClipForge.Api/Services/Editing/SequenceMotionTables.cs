using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// Values that C# already computed, written as FFmpeg expressions (docs/index.html#ritmo-edicao). Used only where a segment has a
/// shaped curve (<see cref="SequenceCurves.HasShape"/>), a repetition or a tremble (<see cref="SequenceLive"/>): every other segment keeps the filter text it always had.
/// </summary>
internal sealed partial record SequenceRenderPlan
{
    /// <summary>Frames told to one <c>perspective</c>. The filter reads its whole text again on every frame, so one long table
    /// makes the time grow with the square of the length; and it keeps a map of the canvas in memory, so shorter windows only
    /// spend more of it. Measured at 1080x1920 on 24/12/2026.</summary>
    internal const int MotionWindow = 100;

    /// <summary>The value of each frame as a balanced tree of ifs. <paramref name="clock"/> is <paramref name="first"/> on the
    /// first one. The depth grows with the logarithm of the length, far from the 100 levels FFmpeg accepts.</summary>
    private static string Table(ReadOnlySpan<double> values, string clock, long first)
    {
        if (values.IndexOfAnyExcept(values[0]) < 0) return Num(values[0]);
        var half = values.Length / 2;
        return $"if(lt({clock},{first + half}),{Table(values[..half], clock, first)},{Table(values[half..], clock, first + half)})";
    }

    /// <summary>A finishing parameter on each frame of the window that is being rendered.</summary>
    private static double[] Values(FinishKey[]? keys, double fallback, long start, long count) =>
        Frames(count, frame => SequenceFinishing.Sample(keys, start + frame, fallback));

    private static double[] Frames(long count, Func<long, double> value)
    {
        var values = new double[count];
        for (var frame = 0L; frame < count; frame++) values[frame] = value(frame);
        return values;
    }

    /// <summary>The movement as a chain of filters, each one switched on for its own frames. A stretch that stands still has one
    /// filter whatever its length.</summary>
    private string MovingCorners(VideoFinish finish, long start, long count)
    {
        var now = SequenceFinishing.Geometry.ToDictionary(name => name, name => SequenceLive.Sampler(finish, name, SequenceFinishing.Video[name].Default));
        var names = new[] { "x0", "y0", "x1", "y1", "x2", "y2", "x3", "y3" };
        var corners = names.Select(_ => new double[count]).ToArray();
        for (var frame = 0L; frame < count; frame++)
        {
            var places = Corners(Width, Height, now, start + frame);
            for (var i = 0; i < names.Length; i++) corners[i][frame] = places[i];
        }

        var chain = new List<string>();
        for (int from = 0, to; from < count; from = to)
        {
            for (to = from + 1; to < count && corners.All(values => values[to] == values[from]);) to++;
            var still = to - from >= MotionWindow || from == 0 && to == count;
            if (!still) to = (int)Math.Min(count, from + MotionWindow);
            // `on` counts the frames from 1, and `n` of enable counts them from 0.
            var told = string.Join(':', names.Select((name, i) => $"{name}='{Table(corners[i].AsSpan(from, to - from), "on", from + 1)}'"));
            var enable = from == 0 && to == count ? "" : $":enable='between(n,{from},{to - 1})'";
            chain.Add($"perspective=sense=destination:{(still ? "" : "eval=frame:")}{told}{enable}");
        }
        return string.Join(',', chain);
    }

    /// <summary>One value of transparency for each frame, computed on a picture of 2x2 and enlarged. A shaped curve
    /// always comes here: its table on every pixel of the canvas (<see cref="Alpha"/>) would be much slower. A simple one, when asked. The
    /// value has 256 levels, like the transparency of the video itself, so the two ways differ by one level at most.</summary>
    /// <param name="composed">The filters that draw the picture, without the label of their end.</param>
    /// <param name="translucent">Whether that picture may already be see-through somewhere.</param>
    /// <param name="end">What comes after the fade, its label included.</param>
    private void FadeByMask(List<string> graph, int i, string composed, string value, long count, bool translucent, string end)
    {
        graph.Add($"color=c=black:s=2x2:r={Fps},format=gray,trim=end_frame={count},geq=lum='255*({value})',scale={Width}:{Height}:flags=neighbor[m{i}]");
        if (!translucent)
        {
            graph.Add($"{composed}[c{i}]");
            graph.Add($"[c{i}][m{i}]alphamerge{end}");
            return;
        }
        // What was already see-through around the picture stays so.
        graph.Add($"{composed},split=2[c{i}][s{i}]");
        graph.Add($"[s{i}]alphaextract,format=gray[a{i}]");
        graph.Add($"[a{i}][m{i}]blend=all_mode=multiply[t{i}]");
        graph.Add($"[c{i}][t{i}]alphamerge{end}");
    }

    /// <summary>The transparency of a simple curve, a fade or a transition, drawn the way the segment asked for.</summary>
    private void Fade(List<string> graph, int i, string composed, string value, long count, bool fast, bool translucent, string end)
    {
        if (fast && value != "1") FadeByMask(graph, i, composed, value, count, translucent, end);
        else graph.Add($"{composed}{Alpha(value)}{end}");
    }

    /// <summary>Where the four corners of the padded picture go: the same arithmetic as the expressions in
    /// <see cref="FinishVideo"/>, which stay for the simple curves. The stage of the screen does it too (Fixtures/sequence-stage.json).</summary>
    internal static double[] Corners(int screenWidth, int screenHeight, IReadOnlyDictionary<string, Func<long, double>> values, long clock)
    {
        double width = screenWidth + 4, height = screenHeight + 4;
        double Now(string name) => values[name](clock);
        var (sin, cos) = Math.SinCos(Now("rotation") * Math.PI / 180);
        var (pivotX, pivotY) = (2 + screenWidth * Now("anchorX"), 2 + screenHeight * Now("anchorY"));
        var (scaleX, scaleY) = (Now("scaleX"), Now("scaleY"));
        var (centreX, centreY) = (width / 2 + Now("x"), height / 2 + Now("y"));
        return new[] { (0d, 0d), (width, 0d), (0d, height), (width, height) }.SelectMany(corner =>
        {
            var (x, y) = ((corner.Item1 - pivotX) * scaleX, (corner.Item2 - pivotY) * scaleY);
            return new[] { Pixels(centreX + x * cos - y * sin), Pixels(centreY + x * sin + y * cos) };
        }).ToArray();

        // The filter works in 1/256 of a pixel: more digits only make the text longer.
        static double Pixels(double value) => Math.Round(value, 4);
    }
}
