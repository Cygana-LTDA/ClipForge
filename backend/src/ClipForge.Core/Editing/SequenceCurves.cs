using ClipForge.Core.Motion;

namespace ClipForge.Core.Editing;

/// <summary>
/// Which curves the sequence takes (docs/index.html#ritmo-edicao). The five of <see cref="SequenceFinishing.Curves"/> keep the
/// arithmetic and the filter text they always had. The shaped ones, <c>bezier(...)</c>, <c>speed(...)</c>, <c>elastic(...)</c>
/// and <c>bounce(...)</c>, are <see cref="MotionCurve"/>: only C# computes them, and FFmpeg receives the value of every frame.
/// </summary>
public static class SequenceCurves
{
    /// <summary>Two minutes. The filter that moves the picture gets slower and larger with every frame it has to be told about.</summary>
    public const int MaxMovingFrames = 3600;
    public static IReadOnlyList<string> Shapes { get; } = Array.AsReadOnly(new[] { "bezier(x1,y1,x2,y2)", "speed(a,b)", "elastic(n,força)", "bounce(n,altura)" });

    /// <summary>Null for the five simple curves.</summary>
    /// <exception cref="ArgumentException">The text is not a curve; the message says what to write.</exception>
    public static MotionCurve? Shaped(string? curve)
    {
        if (curve is null) throw new ArgumentException("Falta a curva. Use linear, por exemplo.");
        if (SequenceFinishing.Curves.Contains(curve)) return null;
        return MotionCurve.Parse(curve, out var error) ?? throw new ArgumentException(error!.Message);
    }

    /// <summary>The curve between two points: the hits of <c>elastic</c> and <c>bounce</c> fall on its whole frames.</summary>
    public static MotionCurve? Shaped(string? curve, long frames) => Shaped(curve)?.Fit((int)Math.Min(frames, int.MaxValue));

    /// <summary>A place that only takes the five simple curves.</summary>
    internal static void RequireSimple(string? curve, string name, string reason)
    {
        if (Shaped(curve) is not null)
            throw new ArgumentException($"{name} não aceita a curva {curve}: {reason}. Use {string.Join(", ", SequenceFinishing.Curves)}.");
    }

    /// <summary>True when a shaped curve really moves something. Between two equal values no curve does.</summary>
    public static bool HasShape(FinishKey[]? keys) => keys is not null &&
        Pairs(keys).Any(pair => pair.From.Value != pair.To.Value && !SequenceFinishing.Curves.Contains(pair.From.Curve));

    /// <summary>Refuses a curve that passes its two ends and takes the value out of the range, with the number it reaches.</summary>
    /// <param name="unit">As in <see cref="SequenceFinishing.Range(double, double, double, string, string, string?)"/>.</param>
    internal static void RequireRange(FinishKey[] keys, double min, double max, string name, string unit = "")
    {
        foreach (var (from, to) in Pairs(keys))
        {
            if (from.Value == to.Value || Shaped(from.Curve, to.Frame - from.Frame) is not { } curve) continue;
            foreach (var turn in curve.Turns)
            {
                var value = from.Value + (to.Value - from.Value) * turn.Value;
                // Rounding noise of the turn, not a real excess.
                if (value >= min - 1e-9 && value <= max + 1e-9) continue;
                throw EditRefusal.Of(EditRefusal.CurvePasses, EditRefusal.Say(
                    $"{name}: a curva {from.Curve} leva o valor a {value:0.####} perto do quadro {from.Frame + (to.Frame - from.Frame) * turn.U:0}, fora de {min} a {max}. Use uma curva que não passe do ponto ou afaste os valores do limite."),
                    [("control", name), ("frame", Math.Round(from.Frame + (to.Frame - from.Frame) * turn.U)), ("min", min), ("max", max), .. unit == "" ? [] : new (string, object)[] { ("unit", unit) }]);
            }
        }
    }

    /// <summary>Refuses a shaped movement that is too long to compute. Values that share a filter are counted together, and only
    /// while the segment is on screen.</summary>
    internal static void RequireShort(string name, long start, long length, params FinishKey[]?[] keys)
    {
        if (!keys.Any(HasShape)) return;
        var moving = MovingFrames(start, length, keys);
        if (moving > MaxMovingFrames)
            throw new ArgumentException(FormattableString.Invariant(
                $"{name}: com curva de números ({string.Join(", ", Shapes.Select(shape => shape[..shape.IndexOf('(')]))}), o movimento soma até {MaxMovingFrames / 1800} minutos por trecho, e aqui soma {moving / 30d:0} s. Divida o trecho e anime cada parte, ou use linear, ease-in, ease-out ou ease-in-out."));
    }

    /// <summary>Frames where at least one of the values changes, inside <c>[start, start + length)</c>.</summary>
    internal static long MovingFrames(long start, long length, params FinishKey[]?[] keys)
    {
        long moving = 0, counted = start;
        foreach (var (from, to) in keys.Where(points => points is not null).SelectMany(points => Pairs(points!))
            .Where(pair => pair.From.Value != pair.To.Value && pair.From.Curve != "hold").OrderBy(pair => pair.From.Frame))
        {
            var end = Math.Min(to.Frame, start + length);
            moving += Math.Max(0, end - Math.Max(from.Frame, counted));
            counted = Math.Max(counted, end);
        }
        return moving;
    }

    internal static IEnumerable<(FinishKey From, FinishKey To)> Pairs(FinishKey[] keys) => keys.Zip(keys.Skip(1));
}
