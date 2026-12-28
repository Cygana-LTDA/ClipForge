using System.Globalization;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>
/// How the 16:9 window treats the person (docs/index.html#pessoa-deitada). Closeness has no starting value, because it is the look of
/// the shot; the others have one, and the report repeats all of them as they were used. Distances are fractions of the window.
/// </summary>
/// <param name="Size">Fraction of the largest 16:9 window that fits the original, as in <see cref="SourceFraming.Size"/>: smaller is closer.</param>
/// <param name="Amount">How much of the person's travel the camera goes along with, from 0 (still) to 1. Null is 1 when following and 0
/// when not.</param>
/// <param name="Slack">How far the person moves from their place before the camera starts.</param>
/// <param name="Speed">The fastest the camera moves, in windows per second.</param>
/// <param name="Headroom">Space between the head and the top of the screen.</param>
/// <param name="LookRoom">Extra space on the side the person walks to, or looks at.</param>
/// <param name="Facing">Where the person looks, <c>left</c> or <c>right</c>. The detector does not say; null uses the movement alone.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record PersonFramingOptions([property: JsonRequired] double Size, double? Amount = null, double Slack = .08, double Speed = .4,
    double Headroom = .1, double LookRoom = .08, [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Facing = null);

/// <summary>What there is between a shot and the one before it.</summary>
public enum PersonSeam
{
    /// <summary>A gap, an effect or a shot that was not measured: the camera starts again.</summary>
    Apart,
    /// <summary>They touch on the screen, and the original skips something.</summary>
    Skip,
    /// <summary>They touch and the original goes on: nobody should notice the cut.</summary>
    Same
}

/// <summary>One segment with what was seen in it. The frames count from its first one.</summary>
public sealed record PersonShot(long Length, IReadOnlyList<FollowObservation> Observations, PersonSeam Seam = PersonSeam.Apart);

/// <summary>The window of one shot; or, without it, why there is none. With neither, the whole original is already the answer.</summary>
/// <param name="Message">For the user, in words that say what to do.</param>
public sealed record PersonFraming(SourceFraming? Framing, IReadOnlyList<FollowReview> Review, string? Reason = null, string? Message = null);

/// <summary>Finds the 16:9 window that shows a person in the horizontal, and says what <see cref="SequenceHorizontal"/> still refuses
/// about it. It only proposes, and never stretches: what does not fit is refused with the size that would.</summary>
public static class SequenceHorizontalPerson
{
    public const string ConfidenceLoss = "confidence-loss";
    public const string PersonTooLarge = "person-too-large";
    public const string SubjectMovement = "subject-movement";
    public const string SeamJump = "seam-jump";

    public const double MaxSlack = .3, MinSpeed = .05, MaxSpeed = 2, MaxHeadroom = .4, MaxLookRoom = .3;

    private static readonly string[] Sides = ["left", "right"];
    // Below this share of the original hidden, the window is the original.
    private const double Whole = .98;
    // Two shots of the same take with the person this close to the same place keep the same camera, or the cut would show as a twitch.
    private const double SameSpot = .1;
    // The pace, in windows per second, that earns the whole look room, and the time over which it is measured.
    private const double Pace = .2;
    private const long PaceFrames = 15;
    private const long Grid = 3;
    private const double Smoothing = 8;
    // 4 thousandths of 1920 are 8 pixels: a path of straight stretches stays that close to the smooth one.
    private const double Detail = .004;
    private const double HeadClipped = .05;

    /// <summary>What a request may ask, for whoever fills it in: the same limits <see cref="Require"/> holds it to, and the starting points
    /// of <see cref="PersonFramingOptions"/>. The size comes without one.</summary>
    public static object Capabilities()
    {
        var start = new PersonFramingOptions(1);
        return new
        {
            size = new { min = SequenceFraming.MinSize, max = 1d, unit = "window" },
            // Null follows all the way when the camera follows. Still, the only value taken is zero.
            amount = new FinishParameter(1, 0, 1, "factor"),
            slack = new FinishParameter(start.Slack, 0, MaxSlack, "window"),
            speed = new FinishParameter(start.Speed, MinSpeed, MaxSpeed, "window/s"),
            headroom = new FinishParameter(start.Headroom, 0, MaxHeadroom, "window"),
            lookRoom = new FinishParameter(start.LookRoom, 0, MaxLookRoom, "window"),
            facing = Sides
        };
    }

    /// <summary>Checks the options against the screen and the review they came with. Nothing is adjusted to fit.</summary>
    /// <returns>The options with every value written, or null in the vertical, which has its own measures.</returns>
    /// <exception cref="ArgumentException">The message is for the user.</exception>
    public static PersonFramingOptions? Require(string? format, bool reframing, bool follow, PersonFramingOptions? options)
    {
        if (!reframing || !SequenceHorizontal.Is(format))
            return options is null ? null : throw new SequenceChoiceException("personFraming",
                SequenceChoiceException.PersonFramingUnused, "A escolha de quanto aproximar a pessoa só vale no reenquadramento de um vídeo deitado.");
        if (options is null)
            throw new SequenceChoiceException("personFraming.size", SequenceChoiceException.PersonFramingMissing,
                "Diga quanto aproximar, de 0,1 a 1. Em 1, a janela é a maior que cabe na gravação. Em 0,5, é metade dela, e a pessoa aparece com o dobro do tamanho.");
        Range("size", options.Size, SequenceFraming.MinSize, 1, "Tamanho da janela");
        Range("amount", options.Amount ?? 0, 0, 1, "Quanto seguir");
        Range("slack", options.Slack, 0, MaxSlack, "Folga antes de a câmera andar");
        Range("speed", options.Speed, MinSpeed, MaxSpeed, "Velocidade da câmera");
        Range("headroom", options.Headroom, 0, MaxHeadroom, "Espaço acima da cabeça");
        Range("lookRoom", options.LookRoom, 0, MaxLookRoom, "Espaço no sentido do olhar");
        if (options.Facing is not (null or "left" or "right"))
            throw new SequenceChoiceException("personFraming.facing", SequenceChoiceException.PersonFramingInvalid, "Escolha para que lado a pessoa olha: esquerda ou direita.", Sides);
        if (!follow && options.Amount > 0)
            throw new SequenceChoiceException("followPerson", SequenceChoiceException.PersonFramingInvalid,
                "Para a câmera andar com a pessoa, peça também para seguir a pessoa. Com a câmera parada, não diga quanto seguir.", [true]);
        return options with { Amount = options.Amount ?? (follow ? 1 : 0) };

        static void Range(string field, double value, double min, double max, string name)
        {
            try { SequenceFinishing.Range(value, min, max, name); }
            catch (ArgumentException error) { throw new SequenceChoiceException("personFraming." + field, SequenceChoiceException.PersonFramingInvalid, error.Message); }
        }
    }

    /// <summary>One window per shot, in the order of the screen. The size never changes, and where two shots join
    /// (<see cref="PersonSeam"/>) the path goes on through the cut.</summary>
    /// <param name="width">Of the original as it is shown, after its rotation.</param>
    /// <param name="options">As <see cref="Require"/> returned them.</param>
    public static IReadOnlyList<PersonFraming> Plan(IReadOnlyList<PersonShot> shots, int width, int height, PersonFramingOptions options)
    {
        var aspect = SequenceGeometry.Horizontal.Aspect;
        var (fullX, fullY) = (Math.Min(1, height * aspect / width), Math.Min(1, width / aspect / height));
        var (windowX, windowY) = (fullX * options.Size, fullY * options.Size);
        if (windowX > Whole && windowY > Whole) return shots.Select(_ => new PersonFraming(null, [])).ToArray();

        var results = new PersonFraming[shots.Count];
        var seen = shots.Select(shot => shot.Observations.Where(item => item.Gap is null).OrderBy(item => item.Frame).ToArray()).ToArray();
        for (var index = 0; index < shots.Count; index++)
            if (Refusal(shots[index], seen[index]) is { } refusal) results[index] = refusal;
        for (int from = 0, to; from < shots.Count; from = to)
        {
            to = from + 1;
            if (results[from] is not null) continue;
            while (to < shots.Count && results[to] is null && Joins(to)) to++;
            Travel(from, to);
        }
        return results;

        PersonFraming? Refusal(PersonShot shot, FollowObservation[] found)
        {
            var missed = shot.Observations.Where(item => item.Gap is not null).ToArray();
            if (shot.Length <= 0 || found.Length == 0 || missed.Length > found.Length)
                return missed.Count(item => item.Gap == SequenceFollow.MoreThanOne) * 2 > missed.Length
                    ? new(null, [], SequenceFollow.MoreThanOne, "Há mais de uma pessoa possível na maior parte do trecho. Marque uma região em volta de " +
                        "quem seguir ou, para manter todos na tela, uma região em volta de todos, sem seguir.")
                    : new(null, [], ConfidenceLoss, "A pessoa foi vista em menos da metade do trecho. Divida o trecho onde ela some, marque uma região " +
                        "em volta dela ou deixe o original inteiro.");
            // The middle one of what was seen: one bad reading must not refuse the shot, and the review marks it.
            var needed = Math.Max(Middle(found.Select(item => item.Right - item.Left)) / fullX,
                Middle(found.Select(item => item.Bottom - item.Top)) / (1 - options.Headroom) / fullY);
            if (needed <= options.Size) return null;
            var closest = Math.Ceiling(needed * 100) / 100;
            return new(null, [], PersonTooLarge, closest <= 1
                ? $"A pessoa não cabe na janela deste tamanho. Aumente o tamanho da janela para pelo menos {Brazilian(closest)}."
                : $"A pessoa não cabe na tela deitada sem cortar nem esticar: o maior recorte 16:9 deste original de {width} × {height} mostra " +
                    $"{Brazilian(Math.Round(fullX * 100))}% da largura e {Brazilian(Math.Round(fullY * 100))}% da altura. Marque uma região menor, " +
                    "como a cabeça e os ombros, ou use este trecho no vídeo em pé.");
        }

        bool Joins(int index)
        {
            if (shots[index].Seam != PersonSeam.Skip) return shots[index].Seam == PersonSeam.Same;
            var (before, after) = (seen[index - 1][^1], seen[index][0]);
            return Math.Abs(after.CentreX - before.CentreX) <= SameSpot * windowX && Math.Abs(after.Top - before.Top) <= SameSpot * windowY;
        }

        void Travel(int from, int to)
        {
            // One clock for the whole run; each shot keeps its own first and last frame on the grid.
            var starts = new long[to - from];
            var frames = new List<long>();
            var first = new int[to - from + 1];
            var found = new List<(long Frame, FollowObservation Item)>();
            var clock = 0L;
            for (var index = from; index < to; index++)
            {
                starts[index - from] = clock;
                for (var frame = 0L; frame < shots[index].Length - 1; frame += Grid) frames.Add(clock + frame);
                frames.Add(clock + shots[index].Length - 1);
                first[index - from + 1] = frames.Count;
                found.AddRange(seen[index].Select(item => (clock + item.Frame, item)));
                clock += shots[index].Length;
            }
            var amount = options.Amount ?? 0;
            var people = Along(item => item.CentreX);
            var x = Camera(people, windowX, options.Slack, LookRoom(people));
            // The head keeps its distance from the top, so the body fills what is left below. Slack may take half of that distance.
            var y = Camera(Along(item => item.Top - options.Headroom * windowY + windowY / 2), windowY, Math.Min(options.Slack, options.Headroom / 2), null);
            var rests = Rests(x, windowX) && Rests(y, windowY);
            if (rests) (x, y) = (Enumerable.Repeat((x.Min() + x.Max()) / 2, x.Length).ToArray(), Enumerable.Repeat((y.Min() + y.Max()) / 2, y.Length).ToArray());
            for (var index = from; index < to; index++)
            {
                var range = first[index - from]..first[index - from + 1];
                var start = starts[index - from];
                var points = SequenceFollow.Simplify(frames[range].Select(frame => frame - start).ToArray(), x[range], y[range], windowX, windowY, Detail, rests);
                var framing = new SourceFraming(points, options.Size, aspect);
                var review = SequenceFollow.Review(framing, shots[index].Observations, shots[index].Length, width, height, windowX, windowY, HeadClipped);
                var outside = seen[index].Count(item => review.Any(mark => mark.Reason == SequenceFollow.PersonOutside && item.Frame >= mark.StartFrame && item.Frame < mark.EndFrame));
                results[index] = amount == 0 && outside * 2 > seen[index].Length
                    ? new(null, [], SubjectMovement, "A pessoa anda demais para uma câmera parada deste tamanho. Peça para seguir a pessoa ou aumente o tamanho da janela.")
                    : new(framing, review);
            }

            double[] Along(Func<FollowObservation, double> place)
            {
                var path = new double[frames.Count];
                for (int index = 0, next = 0; index < path.Length; index++)
                {
                    while (next < found.Count && found[next].Frame < frames[index]) next++;
                    path[index] = next == 0 ? place(found[0].Item) : next == found.Count ? place(found[^1].Item) : place(found[next - 1].Item) +
                        (place(found[next].Item) - place(found[next - 1].Item)) * (frames[index] - found[next - 1].Frame) / (found[next].Frame - found[next - 1].Frame);
                }
                return path;
            }

            double[] LookRoom(double[] people) => frames.Select((frame, index) =>
            {
                if (options.Facing is { } side) return options.LookRoom * (side == "right" ? 1 : -1);
                var (before, after) = (index, index);
                while (before > 0 && frame - frames[before - 1] <= PaceFrames) before--;
                while (after < people.Length - 1 && frames[after + 1] - frame <= PaceFrames) after++;
                if (before == after) return 0;
                var pace = (people[after] - people[before]) / windowX * 30 / (frames[after] - frames[before]);
                return amount * options.LookRoom * Math.Clamp(pace / Pace, -1, 1);
            }).ToArray();

            double[] Camera(double[] place, double window, double slack, double[]? ahead)
            {
                var still = (place.Min() + place.Max()) / 2;
                // Hold the target inside the picture first: past the edge the window cannot follow, and smoothing would drag it.
                var target = place.Select((value, index) =>
                    Math.Clamp(still + amount * (value - still) + (ahead?[index] ?? 0) * window, window / 2, 1 - window / 2)).ToArray();
                // The camera rests while the person stays near their place, so it does not copy every nod.
                // Who never leaves the slack is framed by the middle of where they were, not by where they happened to start.
                if (target.Max() - target.Min() <= 2 * slack * window) return Enumerable.Repeat((target.Min() + target.Max()) / 2, target.Length).ToArray();
                var calm = BothWays(target, (at, wanted, _) => Math.Clamp(at, wanted - slack * window, wanted + slack * window));
                var paced = BothWays(calm, (at, wanted, elapsed) =>
                    Math.Clamp(wanted, at - options.Speed * window * elapsed / 30, at + options.Speed * window * elapsed / 30));
                return SequenceFollow.Smooth(frames, paced, Smoothing);
            }

            // Forwards alone a limit leaves the camera behind the person, and backwards alone, ahead. Halfway there is no delay.
            double[] BothWays(double[] path, Func<double, double, long, double> next)
            {
                var (late, early) = (path.ToArray(), path.ToArray());
                for (var index = 1; index < path.Length; index++) late[index] = next(late[index - 1], path[index], frames[index] - frames[index - 1]);
                for (var index = path.Length - 2; index >= 0; index--) early[index] = next(early[index + 1], path[index], frames[index + 1] - frames[index]);
                return late.Zip(early, (one, other) => (one + other) / 2).ToArray();
            }
        }
    }

    /// <summary>True when the picture would jump at a cut that the original does not have: the two windows are not in the same place.</summary>
    public static bool Jumps(SourceFraming before, double beforeFrame, SourceFraming after, double afterFrame, int width, int height)
    {
        var (one, other) = (SequenceFraming.Window(before, beforeFrame, width, height), SequenceFraming.Window(after, afterFrame, width, height));
        return new[] { one.Left - other.Left, one.Left + one.Width - other.Left - other.Width }.Any(gap => Math.Abs(gap) > .02 * other.Width) ||
            new[] { one.Top - other.Top, one.Top + one.Height - other.Top - other.Height }.Any(gap => Math.Abs(gap) > .02 * other.Height);
    }

    private static bool Rests(double[] path, double window) => (path.Max() - path.Min()) / window < 2 * Detail;
    private static double Middle(IEnumerable<double> values) => values.Order().ToArray() is var sorted ? sorted[sorted.Length / 2] : 0;
    private static string Brazilian(double value) => value.ToString("0.##", CultureInfo.InvariantCulture).Replace('.', ',');
}
