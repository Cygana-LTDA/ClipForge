using System.Text.Json;
using static System.FormattableString;

namespace ClipForge.Core.Motion;

/// <summary><c>Curve</c> shapes the way to the NEXT point, fitted to its frames; unused in the last one.</summary>
public sealed record MotionPoint(int Frame, double Value, MotionCurve Curve);

/// <summary><c>Code</c> is stable and <c>Path</c> is a JSON Pointer inside the value ("" is the value itself): the same in TypeScript.</summary>
public sealed record MotionIssue(string Code, string Path, string Message);

/// <summary>What the points of a value are counted against.</summary>
/// <param name="DurationFrames">
/// Frames of the owner of the value: points go from 0 to DurationFrames - 1. Null when a validator does not know it
/// because of another error: what depends on it is then not reported.
/// </param>
/// <param name="WordFrame">
/// First frame of a transcript word, local to the owner; null for a word that does not exist. Absent when there is no
/// narration (a point by word is an error).
/// </param>
/// <param name="WordsUnknown">The words cannot be told now, because the narration has an error: they are not reported.</param>
public sealed record MotionTiming(int? DurationFrames, Func<int, int?>? WordFrame = null, bool WordsUnknown = false);

/// <summary>
/// <c>Track</c> is null when there is an issue, or when a point has no frame yet because the timing is not known.
/// <c>Issues</c> has errors only; the warnings of a good track come from <see cref="MotionTrack.Warnings"/>.
/// </summary>
public sealed record MotionTrackResult(MotionTrack? Track, IReadOnlyList<MotionIssue> Issues);

/// <summary>
/// Animated value: where a number is at each frame. Twin of animation/src/time/track.ts, with the same shared fixture,
/// codes, paths and arithmetic.
/// Written as an object whose KEY says what it is, so a new kind of source never changes an old document:
/// <c>{ "value": 40 }</c> (fixed) or <c>{ "points": [{ "frame", "value", "curve" }, …] }</c>. <c>link</c>, <c>formula</c>,
/// <c>repeat</c> and <c>wobble</c> are reserved and refused. A point says when with <c>frame</c>, <c>frame</c> with
/// <c>"from": "end"</c> (0 is the last frame) or <c>word</c>; the three become frames BEFORE order and duration are
/// checked, because two words can start on the same frame.
/// </summary>
public sealed class MotionTrack
{
    public const int MaxPoints = 64;

    /// <summary>Far beyond any pixel, degree or factor; it keeps b - a finite. Each property has its own range on top of it.</summary>
    public const double MaxValue = 1_000_000;

    /// <summary>Rounding noise accepted in a comparison with a limit.</summary>
    private const double Slack = 1e-9;

    /// <summary>A shaped segment needs this many frames for the shape to be seen, and a ramp of speed this many to be one.</summary>
    private const int MinShapedFrames = 4;
    private const int MinRampFrames = 2;

    /// <summary>A hop of <c>bounce</c> or a swing of <c>elastic</c> shorter than this has no frame that shows it away from the end.</summary>
    private const int MinStretchFrames = 2;

    private const string ValueMessage = "Falta um número em value, entre -1000000 e 1000000.";
    private static readonly string[] Sources = ["value", "points", "link", "formula"];
    private static readonly (string Key, string Message)[] ReservedKeys =
    [
        ("link", "Vínculo com outra propriedade ainda não existe: o nome está reservado. Use value ou points."),
        ("formula", "Fórmula não é aceita: o lugar está reservado. Use value ou points."),
        ("repeat", "Repetição ainda não existe: o nome está reservado para uma entrega futura. Escreva os pontos."),
        ("wobble", "Tremor ainda não existe: o nome está reservado para uma entrega futura."),
    ];
    private static readonly string[] TrackKeys = [.. Sources, "repeat", "wobble"];
    private static readonly string[] PointKeys = ["frame", "from", "word", "value", "curve"];

    private readonly double fixedValue;

    private MotionTrack(double value)
    {
        fixedValue = value;
        Points = [];
    }

    private MotionTrack(IReadOnlyList<MotionPoint> points) => Points = points;

    /// <summary>Every point on a frame, in order. Empty in a fixed value.</summary>
    public IReadOnlyList<MotionPoint> Points { get; }

    public bool IsFixed => Points.Count == 0;

    /// <summary>
    /// Reads an animated value and turns <c>word</c> and <c>from: "end"</c> into frames. Reports every problem at once;
    /// nothing is repaired, sorted or cut.
    /// </summary>
    public static MotionTrackResult Resolve(JsonElement input, MotionTiming timing)
    {
        if (timing.DurationFrames < 1) throw new ArgumentOutOfRangeException(nameof(timing), "DurationFrames precisa ser positivo.");
        var issues = new List<MotionIssue>();
        if (input.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("track.type", "", "O valor animado é um objeto: { \"value\": 0 } ou { \"points\": [ … ] }."));
            return new(null, issues);
        }

        UnknownKeys(input, TrackKeys, "", issues);
        foreach (var (key, message) in ReservedKeys)
        {
            if (input.TryGetProperty(key, out _)) issues.Add(new("track.reserved", "/" + key, message));
        }

        var sources = Sources.Where(key => input.TryGetProperty(key, out _)).ToArray();
        if (sources.Length != 1)
        {
            issues.Add(new("track.source", "", sources.Length == 0
                ? "Falta dizer o valor: use value (fixo) ou points (pontos no tempo)."
                : $"O valor só pode ter uma fonte, e tem {string.Join(" e ", sources)}. Escolha uma."));
        }

        double? value = input.TryGetProperty("value", out var valueElement) ? ReadValue(valueElement, "/value", issues) : null;
        var points = input.TryGetProperty("points", out var pointsElement) ? ReadPoints(pointsElement, timing, issues) : null;

        if (issues.Count > 0) return new(null, issues);
        return new(value is { } number ? new(number) : points is null ? null : new(Fitted(points)), issues);
    }

    private static MotionPoint[] Fitted(List<MotionPoint> points) =>
        points.Select((point, i) => i == points.Count - 1 ? point : point with { Curve = point.Curve.Fit(points[i + 1].Frame - point.Frame) }).ToArray();

    /// <summary>
    /// Value at a frame, whole or not. The first and the last value are held outside the points. No memory between
    /// calls: any frame can be asked first.
    /// </summary>
    public double At(double frame)
    {
        if (!double.IsFinite(frame)) throw new ArgumentOutOfRangeException(nameof(frame), "O quadro precisa ser finito.");
        if (IsFixed) return fixedValue;
        if (frame <= Points[0].Frame) return Points[0].Value;
        if (frame >= Points[^1].Frame) return Points[^1].Value;
        // Greatest i with Points[i].Frame <= frame: the frame of a point is u = 0 of ITS segment, which gives its value
        // exactly. As u = 1 of the segment before, a + (b - a) can miss b by one bit.
        var i = 0;
        var above = Points.Count - 1;
        while (above - i > 1)
        {
            var middle = (i + above) / 2;
            if (Points[middle].Frame <= frame) i = middle;
            else above = middle;
        }

        var from = Points[i];
        var to = Points[i + 1];
        var u = (frame - from.Frame) / (to.Frame - from.Frame);
        return from.Value + (to.Value - from.Value) * from.Curve.At(u);
    }

    /// <summary>
    /// Where the value turns back inside a segment, in time order and usually between two frames: what a check that
    /// samples frames has to look at too.
    /// </summary>
    public IReadOnlyList<(double Frame, double Value)> Turns() =>
        Segments().SelectMany(segment => Turns(segment.From, segment.To)).ToArray();

    /// <summary>Whole frames where a check that samples has to look: every point, and the frames around each turn.</summary>
    public IReadOnlyList<int> Frames() =>
        [.. Points.Select(point => point.Frame), .. Turns().SelectMany(turn => new[] { (int)Math.Floor(turn.Frame), (int)Math.Ceiling(turn.Frame) })];

    /// <summary>Lowest and highest value in continuous time.</summary>
    public (double Min, double Max) Extent()
    {
        if (IsFixed) return (fixedValue, fixedValue);
        var values = Points.Select(point => point.Value).Concat(Turns().Select(turn => turn.Value)).ToArray();
        return (values.Min(), values.Max());
    }

    /// <summary>
    /// Real value outside the range of a property: refused with the number reached, never cut. A written value outside is
    /// reported on the point; a curve that overshoots between two good values, on the curve, once.
    /// </summary>
    public IReadOnlyList<MotionIssue> RangeIssues(double min, double max)
    {
        var issues = new List<MotionIssue>();
        if (IsFixed)
        {
            Written("/value", fixedValue);
            return issues;
        }

        for (var i = 0; i < Points.Count; i++)
        {
            var from = Points[i];
            Written(Invariant($"/points/{i}/value"), from.Value);
            if (i == Points.Count - 1 || Outside(from.Value, 0) || Outside(Points[i + 1].Value, 0)) continue;
            var over = Turns(from, Points[i + 1]).Where(turn => Outside(turn.Value, Slack))
                .OrderByDescending(turn => Math.Max(min - turn.Value, turn.Value - max)).ToArray();
            if (over.Length > 0)
            {
                issues.Add(new("track.range", Invariant($"/points/{i}/curve"),
                    Invariant($"A curva {from.Curve.Text} leva o valor a {over[0].Value:F4} perto do quadro {over[0].Frame:F1}, fora de {min} a {max}. Use uma curva que não passe do ponto ou afaste os valores do limite.")));
            }
        }

        return issues;

        bool Outside(double value, double slack) => value < min - slack || value > max + slack;

        void Written(string path, double value)
        {
            if (Outside(value, 0)) issues.Add(new("track.range", path, Invariant($"O valor {value} está fora de {min} a {max}.")));
        }
    }

    /// <summary>
    /// What a good track asks for and the video does not show: a curve in a segment of 1 to 3 frames, or a ramp of
    /// <c>speed</c> or a hop of <c>bounce</c> or <c>elastic</c> shorter than 2 frames, which looks like a jump. One per segment. A ramp of zero was asked for, and a
    /// segment between equal values does not move: neither is reported.
    /// </summary>
    public IReadOnlyList<MotionIssue> Warnings()
    {
        var warnings = new List<MotionIssue>();
        var index = -1;
        foreach (var (from, to) in Segments())
        {
            index++;
            var curve = from.Curve;
            if (to.Value == from.Value || curve.Kind is MotionCurve.Linear or MotionCurve.Hold) continue;
            var frames = to.Frame - from.Frame;
            var path = Invariant($"/points/{index}/curve");
            if (frames < MinShapedFrames)
            {
                warnings.Add(new("track.segment_short", path,
                    Invariant($"O trecho tem {frames} quadro(s): a curva {curve.Text} não chega a ser vista. Alongue para {MinShapedFrames} ou mais, ou use linear.")));
                continue;
            }

            if (curve.Stretches.Count > 0)
            {
                var lengths = curve.Stretches.Select((end, n) => (end - (n == 0 ? 0 : curve.Stretches[n - 1])) * frames).ToArray();
                var least = lengths.Min();
                if (least < MinStretchFrames - Slack)
                {
                    warnings.Add(new("track.stretch_short", path,
                        Invariant($"Em {curve.Text}, a parte {Array.IndexOf(lengths, least) + 1} de {lengths.Length} dura {least:F0} quadro(s) dos {frames} do trecho: não chega a ser vista. Alongue o trecho ou peça menos.")));
                }

                continue;
            }

            if (curve.Ramps is not { } ramps) continue;
            var small = new[] { ramps.Up * frames, ramps.Down * frames }.Where(ramp => ramp > 0 && ramp < MinRampFrames - Slack).ToArray();
            if (small.Length > 0)
            {
                warnings.Add(new("track.ramp_short", path,
                    Invariant($"Em {curve.Text}, uma rampa dura {small.Min():F1} quadro(s) dos {frames} do trecho: abaixo de {MinRampFrames}, parece um salto. Alongue o trecho ou a rampa.")));
            }
        }

        return warnings;
    }

    /// <summary>Half goes up, for negatives too. The one rounding to a pixel, once, at the end: Math.Round would go to the even one.</summary>
    public static double RoundHalfUp(double value) => Math.Floor(value + 0.5);

    private IEnumerable<(MotionPoint From, MotionPoint To)> Segments() => Points.Zip(Points.Skip(1));

    private static IEnumerable<(double Frame, double Value)> Turns(MotionPoint from, MotionPoint to) =>
        to.Value == from.Value
            ? []
            : from.Curve.Turns.Select(turn => (
                from.Frame + (to.Frame - from.Frame) * turn.U,
                from.Value + (to.Value - from.Value) * turn.Value));

    /// <summary>Null when a point has no frame. The list is only meaningful when nothing was reported.</summary>
    private static List<MotionPoint>? ReadPoints(JsonElement input, MotionTiming timing, List<MotionIssue> issues)
    {
        if (input.ValueKind != JsonValueKind.Array)
        {
            issues.Add(new("track.type", "/points", "points é uma lista de pontos: [{ \"frame\": 0, \"value\": 0 }, … ]."));
            return null;
        }

        var count = input.GetArrayLength();
        if (count is < 1 or > MaxPoints)
        {
            issues.Add(new("track.count", "/points", Invariant($"A lista tem {count} pontos; o aceito é de 1 a {MaxPoints}.")));
            return null;
        }

        var points = new List<MotionPoint>();
        // The previous point, only when its frame is known: a broken point must not make its neighbour look out of order.
        Moment? before = null;
        var index = 0;
        foreach (var point in input.EnumerateArray())
        {
            var path = Invariant($"/points/{index++}");
            if (point.ValueKind != JsonValueKind.Object)
            {
                issues.Add(new("track.type", path, "Cada ponto é um objeto: { \"frame\": 0, \"value\": 0, \"curve\": \"ease-out\" }."));
                before = null;
                continue;
            }

            UnknownKeys(point, PointKeys, path, issues);
            // An absent value is reported like a wrong one: default(JsonElement) is Undefined, not a number.
            var value = ReadValue(point.TryGetProperty("value", out var valueElement) ? valueElement : default, path + "/value", issues);
            var curve = ReadCurve(point, path, issues);
            var moment = ReadMoment(point, path, timing, issues);
            if (moment is { } now && before is { } last && now.Frame <= last.Frame)
            {
                issues.Add(new("track.order", now.Path, now.Frame == last.Frame
                    ? Invariant($"{now.Label} e {last.Label} caem no mesmo quadro ({now.Frame}). Junte os dois ou afaste um; para saltar de um valor a outro, use a curva hold no ponto anterior.")
                    : Invariant($"{now.Label} (quadro {now.Frame}) vem depois de {last.Label} (quadro {last.Frame}). Escreva os pontos na ordem do tempo.")));
            }

            before = moment;
            if (moment is { } placed && value is { } number && curve is not null) points.Add(new((int)placed.Frame, number, curve));
        }

        return points.Count == count ? points : null;
    }

    private static MotionCurve? ReadCurve(JsonElement point, string path, List<MotionIssue> issues)
    {
        var text = MotionCurve.Linear;
        if (point.TryGetProperty("curve", out var element))
        {
            if (element.ValueKind != JsonValueKind.String)
            {
                issues.Add(new("track.type", path + "/curve", "A curva é um texto, como \"ease-out\" ou \"speed(0.2,0.4)\"."));
                return null;
            }

            text = element.GetString()!;
        }

        var curve = MotionCurve.Parse(text, out var error);
        if (error is not null) issues.Add(new(error.Code, path + "/curve", error.Message));
        return curve;
    }

    /// <param name="Frame">64 bits: a word before a far away layer, or a point long after the end, is still reported and not wrapped.</param>
    /// <param name="Path">Pointer of the field that says when.</param>
    /// <param name="Label">How a message names the point.</param>
    private readonly record struct Moment(long Frame, string Path, string Label);

    private static Moment? ReadMoment(JsonElement point, string path, MotionTiming timing, List<MotionIssue> issues)
    {
        var byWord = point.TryGetProperty("word", out var word);
        if (byWord == point.TryGetProperty("frame", out var frameElement))
        {
            issues.Add(new("track.time", path, "Diga quando com um só: frame (quadro) ou word (palavra)."));
            return null;
        }

        var fromEnd = point.TryGetProperty("from", out var from);
        if (fromEnd && (byWord || from.ValueKind != JsonValueKind.String || from.GetString() != "end"))
        {
            issues.Add(new("track.time", path + "/from", "from só aceita \"end\", junto com frame: conta a partir do último quadro."));
            return null;
        }

        var key = byWord ? "word" : "frame";
        var written = byWord ? word : frameElement;
        var at = path + "/" + key;
        if (written.ValueKind == JsonValueKind.Number && !TryFinite(written, out _))
        {
            NotFinite(at, issues);
            return null;
        }

        // Integers are accepted by value (12.0 is 12): JavaScript cannot tell them apart.
        if (written.ValueKind != JsonValueKind.Number || !TryFinite(written, out var number) || Math.Floor(number) != number || number is < 0 or > int.MaxValue)
        {
            issues.Add(new(byWord ? "track.word" : "track.time", at, $"{key} é um número inteiro a partir de 0."));
            return null;
        }

        var index = (int)number;
        var last = timing.DurationFrames - 1;
        long frame;
        string label;
        if (byWord)
        {
            if (timing.WordsUnknown) return null;
            label = Invariant($"A palavra {index}");
            if (timing.WordFrame?.Invoke(index) is not { } start)
            {
                issues.Add(new("track.word", at, timing.WordFrame is null
                    ? "Um ponto por palavra precisa de narração transcrita. Use frame."
                    : Invariant($"A palavra {index} não existe na transcrição.")));
                return null;
            }

            frame = start;
        }
        else if (fromEnd)
        {
            if (last is not { } end) return null;
            frame = (long)end - index;
            label = Invariant($"O ponto a {index} quadros do fim");
        }
        else
        {
            frame = index;
            label = Invariant($"O ponto do quadro {index}");
        }

        if (last is { } limit && (frame < 0 || frame > limit))
        {
            issues.Add(new("track.duration", at, Invariant($"{label} cai no quadro {frame}, fora da duração (0 a {limit}).")));
        }

        return new(frame, at, label);
    }

    private static double? ReadValue(JsonElement element, string path, List<MotionIssue> issues)
    {
        if (element.ValueKind == JsonValueKind.Number)
        {
            if (!TryFinite(element, out var value))
            {
                NotFinite(path, issues);
                return null;
            }

            if (value is >= -MaxValue and <= MaxValue) return value;
        }

        issues.Add(new("track.value", path, ValueMessage));
        return null;
    }

    private static bool TryFinite(JsonElement element, out double value) => element.TryGetDouble(out value) && double.IsFinite(value);

    /// <summary>A literal such as 1e400, where a number is read: the code every other field of a document gives.</summary>
    private static void NotFinite(string path, List<MotionIssue> issues) =>
        issues.Add(new("number.not_finite", path, "O número não cabe num double finito."));

    private static void UnknownKeys(JsonElement obj, string[] allowed, string path, List<MotionIssue> issues)
    {
        foreach (var property in obj.EnumerateObject())
        {
            if (allowed.Contains(property.Name, StringComparer.Ordinal)) continue;
            var pointer = property.Name.Replace("~", "~0", StringComparison.Ordinal).Replace("/", "~1", StringComparison.Ordinal);
            issues.Add(new("track.unknown_key", $"{path}/{pointer}", $"A propriedade «{property.Name}» não existe aqui. Use {string.Join(", ", allowed)}."));
        }
    }
}
