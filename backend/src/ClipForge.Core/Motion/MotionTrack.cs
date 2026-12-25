using System.Text.Json;
using static System.FormattableString;

namespace ClipForge.Core.Motion;

/// <summary><c>Curve</c> shapes the way to the NEXT point, fitted to its frames; unused in the last one. The frame is whole, except in a link.</summary>
public sealed record MotionPoint(double Frame, double Value, MotionCurve Curve);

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
/// <param name="NodeAt">
/// Value of a node, by id, for the progress along a path (<see cref="MotionPath"/>); null for a node the path does not have.
/// Absent in any other value (a point by node is an error).
/// </param>
/// <param name="NodesUnknown">The path has an error of its own: a point by node is not reported.</param>
/// <param name="Links">A link may be read (<see cref="MotionLink"/>). Where nothing can be followed (Edição), it is refused.</param>
/// <param name="Clock">Of a link: a clock in frames of the owner, where it starts and how many it has. Absent in a validator, which only checks the shape.</param>
/// <param name="Prop">Name of the property: x, y and the angle of one seed wobble each in its own way. Whoever reads values must say it.</param>
public sealed record MotionTiming(int? DurationFrames, Func<int, int?>? WordFrame = null, bool WordsUnknown = false, string Prop = "x",
    Func<string, double?>? NodeAt = null, bool NodesUnknown = false,
    bool Links = false, Func<string, (int Start, int Frames)>? Clock = null);

/// <summary>
/// <c>Track</c> is null when there is an issue, or when a point has no frame yet because the timing is not known.
/// <c>Issues</c> has errors only; the warnings of a good track come from <see cref="MotionTrack.Warnings"/>.
/// </summary>
public sealed record MotionTrackResult(MotionTrack? Track, IReadOnlyList<MotionIssue> Issues);

/// <summary>
/// Animated value: where a number is at each frame. Twin of animation/src/time/track.ts, with the same shared fixture,
/// codes, paths and arithmetic.
/// Written as an object whose KEY says what it is, so a new kind of source never changes an old document:
/// <c>{ "value": 40 }</c> (fixed) or <c>{ "points": [{ "frame", "value", "curve" }, …] }</c>. <c>link</c>
/// (<see cref="MotionLink"/>) follows a source, in a document of the animation only; <c>formula</c> is reserved and refused. Two modifiers go beside them: <c>repeat</c> (<see cref="MotionRepeat"/>), which repeats the
/// points, and <c>wobble</c> (<see cref="MotionWobble"/>), which adds chance to the value. A point says when with <c>frame</c>, <c>frame</c> with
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
        ("link", "Vínculo só existe num elemento da animação. Aqui use value ou points."),
        ("formula", "Fórmula não é aceita: o lugar está reservado. Use value ou points."),
    ];
    private static readonly string[] TrackKeys = [.. Sources, "repeat", "wobble"];
    private static readonly string[] PointKeys = ["frame", "from", "word", "value", "node", "curve"];

    private readonly double fixedValue;

    /// <summary>The points of a link still say values of the source, not frames.</summary>
    private bool onSource;

    private MotionTrack(double value, IReadOnlyList<MotionPoint> points, MotionRepeat? repeat, MotionWobble? wobble)
    {
        fixedValue = value;
        Points = points;
        Repeat = repeat;
        Wobble = wobble;
    }

    /// <summary>Every point on a frame, in order. Empty in a fixed value.</summary>
    public IReadOnlyList<MotionPoint> Points { get; }

    /// <summary>No points. It may still wobble.</summary>
    public bool IsFixed => Points.Count == 0;

    /// <summary>The two points are the ends of a link, on frames that may fall between two or outside the time of the owner.</summary>
    public bool IsLinked { get; private init; }

    /// <summary>What a link follows in another layer. It then has no value here (<see cref="MotionLink"/>).</summary>
    public MotionLinkSource? Follows { get; private init; }

    public MotionRepeat? Repeat { get; }

    public MotionWobble? Wobble { get; }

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

        var linked = timing.Links && input.TryGetProperty("link", out _);
        MotionFields.UnknownKeys(input, linked ? [.. TrackKeys, .. MotionLink.Keys] : TrackKeys, "", issues);
        foreach (var (key, message) in ReservedKeys)
        {
            if (input.TryGetProperty(key, out _) && !(linked && key == "link")) issues.Add(new("track.reserved", "/" + key, message));
        }

        var sources = Sources.Where(key => input.TryGetProperty(key, out _)).ToArray();
        if (sources.Length != 1)
        {
            issues.Add(new("track.source", "", sources.Length == 0
                ? "Falta dizer o valor: use value (fixo), points (pontos no tempo) ou link (vínculo)."
                : $"O valor só pode ter uma fonte, e tem {string.Join(" e ", sources)}. Escolha uma."));
        }

        double? value = input.TryGetProperty("value", out var valueElement) ? ReadValue(valueElement, "/value", issues) : null;
        var link = linked ? MotionLink.Read(input, issues) : null;
        var points = input.TryGetProperty("points", out var pointsElement) ? ReadPoints(pointsElement, timing, issues) : null;

        var wobbles = input.TryGetProperty("wobble", out var wobbleElement);
        var wobble = wobbles ? MotionWobble.Read(wobbleElement, timing.Prop, timing.DurationFrames, issues) : null;
        // A repetition is read only over good points: their frames are its length.
        var repeats = input.TryGetProperty("repeat", out var repeatElement);
        var repeat = repeats && issues.Count == 0 ? ReadRepeat(repeatElement, points, value is not null || linked, timing, issues) : null;

        // Without an issue, a missing part needs the duration, or a word that cannot be told now.
        if (issues.Count > 0 || wobbles && wobble is null || repeats && repeat is null) return new(null, issues);
        if (link is not null)
        {
            var clock = link.Clock is { } kind ? timing.Clock?.Invoke(kind) : null;
            return new(new(0, link.Points(clock), null, wobble) { IsLinked = true, Follows = link.Source, onSource = clock is null }, issues);
        }

        return new(value is { } number ? new(number, [], null, wobble) : points is null ? null : new(0, Fitted(points), repeat, wobble), issues);
    }

    private static MotionRepeat? ReadRepeat(JsonElement input, List<MotionPoint>? points, bool isFixed, MotionTiming timing, List<MotionIssue> issues)
    {
        if (isFixed || points is { Count: < 2 })
        {
            issues.Add(new("track.repeat", "/repeat", "Só se repete um movimento: escreva dois pontos ou mais em points."));
            return null;
        }

        if (points is null) return null;
        var repeat = MotionRepeat.Read(input, points[^1].Frame - points[0].Frame, timing.DurationFrames - 1 - points[0].Frame, issues);
        if (input.ValueKind != JsonValueKind.Object) return null;
        var mirrored = input.TryGetProperty("mode", out var mode) && mode.ValueKind == JsonValueKind.String && mode.GetString() == "ping-pong";
        var paced = input.TryGetProperty("periodFrames", out _);
        for (var i = 0; i < points.Count - 1; i++)
        {
            var curve = points[i].Curve;
            var path = Invariant($"/points/{i}/curve");
            if (mirrored && curve.Kind == MotionCurve.Hold)
            {
                issues.Add(new("track.repeat", path, "Em ping-pong a volta mostraria o salto de hold por um quadro só. Use restart, ou outra curva."));
            }

            if (paced && curve.Stretches.Count > 0)
            {
                issues.Add(new("track.repeat", path, $"As batidas de {curve.Text} caem em quadros inteiros, e periodFrames as tira de lá. Tire periodFrames e escreva os pontos no tempo certo."));
            }
        }

        return repeat;
    }

    private static MotionPoint[] Fitted(List<MotionPoint> points) =>
        points.Select((point, i) => i == points.Count - 1 ? point : point with { Curve = point.Curve.Fit((int)(points[i + 1].Frame - point.Frame)) }).ToArray();

    /// <summary>
    /// Value at a frame, whole or not. The first and the last value are held outside the points. No memory between
    /// calls: any frame can be asked first.
    /// </summary>
    public double At(double frame)
    {
        if (!double.IsFinite(frame)) throw new ArgumentOutOfRangeException(nameof(frame), "O quadro precisa ser finito.");
        var value = SteadyAt(frame);
        return Wobble is null ? value : value + Wobble.At(frame);
    }

    /// <summary>Without the wobble.</summary>
    private double SteadyAt(double frame)
    {
        if (IsFixed) return fixedValue;
        if (onSource) throw new InvalidOperationException("O valor de um vínculo depende do que ele segue, que não está aqui.");
        if (Repeat is null || frame <= Points[0].Frame) return PointsAt(frame);
        var (place, pass) = Repeat.At(frame - Points[0].Frame);
        var value = PointsAt(Points[0].Frame + place);
        return Repeat.Mode == "add" ? value + pass * LapGain : value;
    }

    /// <summary>How much farther each pass of <c>add</c> ends.</summary>
    private double LapGain => Points[^1].Value - Points[0].Value;

    private double PointsAt(double frame)
    {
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
    /// Where the value turns back inside a segment, in time order and usually between two frames, in the points as
    /// written: repeat and wobble are apart.
    /// </summary>
    public IReadOnlyList<(double Frame, double Value)> Turns() =>
        Segments().SelectMany(segment => Turns(segment.From, segment.To)).ToArray();

    /// <summary>
    /// Whole frames where a check that samples has to look: every point, and the frames around each turn. A repeated or
    /// wobbling value has too many of them: the two frames where it is lowest and highest while its owner is on screen. A link
    /// to another layer has none of its own: it turns where that layer does.
    /// </summary>
    public IReadOnlyList<int> Frames(int durationFrames)
    {
        if (onSource) return [];
        if (Wobble is null && Repeat is null) return WrittenFrames();
        var (low, high) = (0, 0);
        var (min, max) = (At(0), At(0));
        for (var frame = 1; frame < durationFrames; frame++)
        {
            var value = At(frame);
            if (value < min) (low, min) = (frame, value);
            if (value > max) (high, max) = (frame, value);
        }

        return [low, high];
    }

    private int[] WrittenFrames() =>
        [.. Points.SelectMany(point => IsLinked ? new[] { (int)Math.Floor(point.Frame), (int)Math.Ceiling(point.Frame) } : [(int)point.Frame]), .. Turns().SelectMany(turn => new[] { (int)Math.Floor(turn.Frame), (int)Math.Ceiling(turn.Frame) })];

    /// <summary>Lowest and highest value in continuous time. A wobble counts whole, although it seldom gets there.</summary>
    public (double Min, double Max) Extent()
    {
        var (min, max) = SteadyExtent();
        return Wobble is null ? (min, max) : (min - Wobble.Amount, max + Wobble.Amount);
    }

    private (double Min, double Max) SteadyExtent()
    {
        if (IsFixed) return (fixedValue, fixedValue);
        var values = Points.Select(point => point.Value).Concat(Turns().Select(turn => turn.Value)).ToArray();
        var (min, max) = (values.Min(), values.Max());
        if (Repeat is not { Mode: "add" }) return (min, max);
        var far = (Repeat.Passes - 1) * LapGain;
        return far < 0 ? (min + far, max) : (min, max + far);
    }

    /// <summary>
    /// Real value outside the range of a property: refused with the number reached, never cut. A written value outside is
    /// reported on the point; a curve that overshoots between two good values, on the curve, once; and what only the
    /// repetition or the wobble takes out, on it.
    /// </summary>
    public IReadOnlyList<MotionIssue> RangeIssues(double min, double max)
    {
        var issues = PointRangeIssues(min, max);
        if (issues.Count > 0) return issues;
        if (Repeat is not null && Farther("/repeat/mode", "A soma das repetições", SteadyExtent(), "Repita menos vezes; para girar sem parar, use restart de 0 a 360.") is { } added) return [added];
        return Wobble is not null && Farther("/wobble/amount", "O tremor", Extent(), "Diminua amount ou afaste o valor do limite.") is { } shaken ? [shaken] : [];

        MotionIssue? Farther(string path, string what, (double Min, double Max) reached, string advice) =>
            reached.Min < min - Slack || reached.Max > max + Slack
                ? new("track.range", path, Invariant($"{what} leva o valor de {reached.Min:F4} a {reached.Max:F4}, fora de {min} a {max}. {advice}"))
                : null;
    }

    private List<MotionIssue> PointRangeIssues(double min, double max)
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
            Written(IsLinked ? Invariant($"/to/{i}") : Invariant($"/points/{i}/value"), from.Value);
            if (i == Points.Count - 1 || Outside(from.Value, 0) || Outside(Points[i + 1].Value, 0)) continue;
            var over = Turns(from, Points[i + 1]).Where(turn => Outside(turn.Value, Slack))
                .OrderByDescending(turn => Math.Max(min - turn.Value, turn.Value - max)).ToArray();
            if (over.Length > 0)
            {
                var near = IsLinked ? "" : Invariant($" perto do quadro {over[0].Frame:F1}");
                issues.Add(new("track.range", IsLinked ? "/curve" : Invariant($"/points/{i}/curve"),
                    Invariant($"A curva {from.Curve.Text} leva o valor a {over[0].Value:F4}{near}, fora de {min} a {max}. Use uma curva que não passe do ponto ou afaste os valores do limite.")));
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
    /// segment between equal values does not move: neither is reported. Then what a repetition does badly.
    /// </summary>
    public IReadOnlyList<MotionIssue> Warnings() => IsLinked ? [] : [.. SegmentWarnings(), .. RepeatWarnings()];

    private IEnumerable<MotionIssue> RepeatWarnings()
    {
        if (Repeat is null) yield break;
        var (first, last) = (Points[0].Value, Points[^1].Value);
        if (Repeat.Unfinished)
        {
            yield return new("track.repeat_cut", "/repeat/passes", "As passadas pedidas não cabem no tempo da camada: a última é cortada. Alongue a camada ou peça menos.");
        }

        if (Repeat is { Mode: "restart", HasPause: false, Passes: > 1 } && first != last)
        {
            yield return new("track.repeat_seam", "/repeat/mode",
                Invariant($"A cada volta o valor salta de {last} para {first}. Se o salto não se vê (giro de 360 graus, ou fora da tela), está certo; senão use ping-pong, uma pausa, ou termine no valor em que começou."));
        }

        if (!Repeat.IsMirrored && Repeat.Finish is not ("fit" or "brake")) yield break;
        var index = -1;
        foreach (var (from, to) in Segments())
        {
            index++;
            if (from.Curve.Stretches.Count == 0 || to.Value == from.Value) continue;
            yield return new("track.repeat_curve", Invariant($"/points/{index}/curve"), Repeat.IsMirrored
                ? $"Na volta, {from.Curve.Text} toca de trás para a frente: o balanço vem antes do movimento. Use restart, ou uma curva que não quica."
                : $"finish {Repeat.Finish} estica a passada, e as batidas de {from.Curve.Text} saem dos quadros inteiros. Use lap.");
        }
    }

    private List<MotionIssue> SegmentWarnings()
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

    /// <summary>Null when a point has no frame, or no value because it cannot be told now. The list is only meaningful when nothing was reported.</summary>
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

            MotionFields.UnknownKeys(point, PointKeys, path, issues);
            var value = ReadAmount(point, path, timing, issues);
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

    /// <summary>How much a point asks for; null after reporting, or when the path of its node is broken.</summary>
    private static double? ReadAmount(JsonElement point, string path, MotionTiming timing, List<MotionIssue> issues)
    {
        // An absent value is reported like a wrong one: default(JsonElement) is Undefined, not a number.
        var written = point.TryGetProperty("value", out var valueElement);
        if (!point.TryGetProperty("node", out var node)) return ReadValue(valueElement, path + "/value", issues);
        string? problem = null;
        if (written) problem = "Diga quanto com um só: value ou node.";
        else if (timing.NodeAt is null && !timing.NodesUnknown) problem = "node só existe no andamento de um caminho. Use value.";
        else if (node.ValueKind != JsonValueKind.String) problem = "node é o id de um nó do caminho.";
        else if (!timing.NodesUnknown)
        {
            if (timing.NodeAt!(node.GetString()!) is { } value) return value;
            problem = $"O caminho não tem um nó com o id \"{node.GetString()}\".";
        }

        if (problem is not null) issues.Add(new("track.node", path + "/node", problem));
        return null;
    }

    internal static MotionCurve? ReadCurve(JsonElement point, string path, List<MotionIssue> issues)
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
        if (written.ValueKind == JsonValueKind.Number && !MotionFields.TryFinite(written, out _))
        {
            MotionFields.NotFinite(at, issues);
            return null;
        }

        // Integers are accepted by value (12.0 is 12): JavaScript cannot tell them apart.
        if (written.ValueKind != JsonValueKind.Number || !MotionFields.TryFinite(written, out var number) || Math.Floor(number) != number || number is < 0 or > int.MaxValue)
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
            if (!MotionFields.TryFinite(element, out var value))
            {
                MotionFields.NotFinite(path, issues);
                return null;
            }

            if (value is >= -MaxValue and <= MaxValue) return value;
        }

        issues.Add(new("track.value", path, ValueMessage));
        return null;
    }
}
