using System.Globalization;
using System.Text.RegularExpressions;
using static System.FormattableString;

namespace ClipForge.Core.Motion;

/// <summary>A place inside the segment where the value turns back: <c>U</c> is the share of the time, <c>Value</c> the progress there.</summary>
public readonly record struct MotionCurveTurn(double U, double Value);

/// <summary>Code (stable, the same in every language) and message in Portuguese.</summary>
public sealed record MotionCurveError(string Code, string Message);

/// <summary>
/// Motion curve written as text: <c>bezier(.16,1,.3,1)</c>, <c>speed(0.1,0.3)</c>, <c>ease-out</c>. Twin of
/// animation/src/time/curve.ts: both give the same numbers to the last bit, compared by equality with
/// animation/fixtures/curves/curves.json. So only + - * / and Math.Sqrt, in the ORDER written here, with fixed
/// iteration counts: no Math.Pow, no Math.Round, no FusedMultiplyAdd. An equivalent formula in another order changes the
/// video. Once a video used a curve, its arithmetic is frozen.
/// The simple curves are the engine's: <c>SequenceFinishing</c> keeps its own <c>ease-in-out</c>, which is another one.
/// </summary>
public sealed partial class MotionCurve
{
    public const string Linear = "linear";
    public const string Hold = "hold";
    public const string Bezier = "bezier";
    public const string Speed = "speed";

    public static readonly IReadOnlyList<string> Simple = [Linear, Hold, "ease-in", "ease-out", "ease-in-out"];

    /// <summary>Names kept for <c>elastic(n,strength)</c> and <c>bounce(n,height)</c>: refused until their arithmetic exists.</summary>
    public static readonly IReadOnlyList<string> Reserved = ["elastic", "bounce"];

    private const int Bisections = 30;

    /// <summary>A root this close to an end is the end itself, moved by rounding.</summary>
    private const double EndNoise = 1e-9;

    private const string Examples = "linear, hold, ease-in, ease-out, ease-in-out, bezier(0.16,1,0.3,1) ou speed(0.2,0.4)";
    private static readonly char[] Spaces = [' ', '\t', '\r', '\n'];

    private readonly Func<double, double> inside;

    private MotionCurve(string text, string kind, Func<double, double> inside, IReadOnlyList<MotionCurveTurn>? turns = null)
    {
        Text = text;
        Kind = kind;
        this.inside = inside;
        Turns = turns ?? [];
        Max = 1;
        foreach (var turn in Turns)
        {
            if (turn.Value < Min) Min = turn.Value;
            if (turn.Value > Max) Max = turn.Value;
        }
    }

    /// <summary>As written. Never normalized: the document keeps its bytes.</summary>
    public string Text { get; }

    /// <summary>One of <see cref="Simple"/>, <see cref="Bezier"/> or <see cref="Speed"/>.</summary>
    public string Kind { get; }

    /// <summary>Extremes of the progress in continuous time, so the answer does not depend on which frames exist.</summary>
    public double Min { get; }

    public double Max { get; }

    /// <summary>In time order. Empty for a curve that never turns back.</summary>
    public IReadOnlyList<MotionCurveTurn> Turns { get; }

    /// <summary><c>speed</c> only: shares of the time spent speeding up and braking.</summary>
    public (double Up, double Down)? Ramps { get; private init; }

    /// <summary>Progress at <paramref name="u"/>, the share of the segment's time: exactly 0 up to 0 and exactly 1 from 1 on.</summary>
    public double At(double u) => u <= 0 ? 0 : u >= 1 ? 1 : inside(u);

    /// <summary>
    /// Reads a curve. Closed grammar: a known name, numbers with a decimal point and up to 4 decimals, commas, no spaces.
    /// Anything else is refused, never repaired. The checks run in the order of <c>parseCurve</c> (curve.ts), so a text
    /// with two mistakes gets the same code: name, parentheses, spaces, how many numbers, each number, ranges.
    /// </summary>
    public static MotionCurve? Parse(string text, out MotionCurveError? error)
    {
        error = null;
        if (Simple.Contains(text, StringComparer.Ordinal)) return new(text, text, SimpleFunction(text));

        var open = text.IndexOf('(');
        var name = open < 0 ? text : text[..open];
        if (Reserved.Contains(name, StringComparer.Ordinal))
        {
            error = new("curve.reserved", $"A curva «{name}» ainda não existe: o nome está reservado para uma entrega futura. Por enquanto, use {Examples}.");
            return null;
        }

        if (name == "cubic-bezier")
        {
            error = new("curve.unknown", "A forma do CSS não é aceita. Escreva bezier(x1,y1,x2,y2), sem espaços e com até 4 casas: bezier(0.16,1,0.3,1).");
            return null;
        }

        if (name is not (Bezier or Speed))
        {
            error = name.IndexOfAny(Spaces) >= 0
                ? new("curve.space", $"A curva {Quoted(text)} tem espaço. Escreva sem espaços: {Examples}.")
                : Simple.Contains(name, StringComparer.Ordinal)
                    ? new("curve.arguments", $"A curva «{name}» não leva números nem parênteses: escreva só {name}.")
                    : new("curve.unknown", $"Curva desconhecida: {Quoted(text)}. Use {Examples}, em minúsculas.");
            return null;
        }

        var shape = name == Bezier ? "bezier(x1,y1,x2,y2)" : "speed(a,b)";
        if (open < 0)
        {
            error = new("curve.arguments", $"Faltam os números de «{name}». Escreva {shape}.");
            return null;
        }

        var close = text.IndexOf(')', open);
        if (close != text.Length - 1)
        {
            error = new("curve.syntax", $"A curva {Quoted(text)} precisa abrir e fechar um parêntese só, no fim do texto: {shape}.");
            return null;
        }

        var body = text[(open + 1)..close];
        if (body.IndexOfAny(Spaces) >= 0)
        {
            error = new("curve.space", $"A curva {Quoted(text)} tem espaço. Escreva sem espaços: {shape}.");
            return null;
        }

        var parts = body.Split(',');
        var count = name == Bezier ? 4 : 2;
        if (parts.Length != count)
        {
            error = new("curve.arguments", Invariant($"«{name}» leva {count} números e recebeu {(body.Length == 0 ? 0 : parts.Length)}: {shape}. A vírgula separa os números; a casa decimal é com ponto."));
            return null;
        }

        if (parts.FirstOrDefault(part => !NumberText().IsMatch(part)) is { } wrong)
        {
            error = new("curve.number", $"{Quoted(wrong)} não é um número aceito em {Quoted(text)}. Use ponto decimal e até 4 casas, como 0.25.");
            return null;
        }

        // The machine may run in pt-BR, where "0.16" would be 16.
        var numbers = parts.Select(part => double.Parse(part, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture)).ToArray();
        return name == Speed ? ReadSpeed(text, numbers[0], numbers[1], out error) : ReadBezier(text, numbers, out error);
    }

    private static MotionCurve? ReadSpeed(string text, double a, double b, out MotionCurveError? error)
    {
        error = null;
        if (a >= 0 && a <= b && b <= 1) return new(text, Speed, u => SpeedAt(a, b, u)) { Ramps = (a, 1 - b) };

        error = new("curve.range", $"Em {Quoted(text)}, vale 0 ≤ a ≤ b ≤ 1: a é onde chega à velocidade máxima e b, onde começa a frear.");
        return null;
    }

    private static MotionCurve? ReadBezier(string text, double[] numbers, out MotionCurveError? error)
    {
        error = null;
        var (x1, y1, x2, y2) = (numbers[0], numbers[1], numbers[2], numbers[3]);
        if (!(x1 >= 0 && x1 <= 1 && x2 >= 0 && x2 <= 1))
        {
            error = new("curve.range", $"Em {Quoted(text)}, x1 e x2 vão de 0 a 1: são o tempo, que não volta.");
            return null;
        }

        if (!(y1 >= -1 && y1 <= 2 && y2 >= -1 && y2 <= 2))
        {
            error = new("curve.range", $"Em {Quoted(text)}, y1 e y2 vão de -1 a 2.");
            return null;
        }

        var x = new Axis(x1, x2);
        var y = new Axis(y1, y2);
        // With both y in [0, 1] the curve never leaves its ends nor turns back: exactly 0 and 1, with no rounding noise
        // that would refuse a full opacity.
        var within = y1 >= 0 && y1 <= 1 && y2 >= 0 && y2 <= 1;
        return new(text, Bezier, u => BezierAt(x, y, u), within ? null : BezierTurns(x, y));
    }

    private static Func<double, double> SimpleFunction(string name) => name switch
    {
        Linear => static u => u,
        Hold => static _ => 0,
        "ease-in" => static u => u * u * u,
        "ease-out" => static u =>
        {
            var w = 1 - u;
            return 1 - w * w * w;
        },
        "ease-in-out" => static u =>
        {
            if (u < 0.5)
            {
                var d = u * 2;
                return d * d * d / 2;
            }

            var e = (1 - u) * 2;
            return 1 - e * e * e / 2;
        },
        _ => throw new ArgumentOutOfRangeException(nameof(name), name, "Curva simples desconhecida."),
    };

    /// <summary>
    /// Speed graph with named moments: speeds up until a, keeps the top speed until b, brakes until the end. The ramps
    /// are S-shaped. The strict comparisons keep a = 0 and b = 1 away from their divisions by zero.
    /// </summary>
    private static double SpeedAt(double a, double b, double u)
    {
        var top = 2 / (1 + b - a);
        if (u < a)
        {
            var z = u / a;
            return top * a * (z * z * z * (1 - z / 2));
        }

        if (u > b)
        {
            var w = (1 - u) / (1 - b);
            return 1 - top * (1 - b) * (w * w * w * (1 - w / 2));
        }

        return top * (u - a / 2);
    }

    /// <summary>Halving in s, not Newton: it needs no derivative, so a vertical tangent costs no precision.</summary>
    private static double BezierAt(Axis x, Axis y, double u)
    {
        double lo = 0;
        double hi = 1;
        for (var i = 0; i < Bisections; i++)
        {
            var middle = (lo + hi) / 2;
            if (x.At(middle) < u) lo = middle;
            else hi = middle;
        }

        return y.At((lo + hi) / 2);
    }

    /// <summary>
    /// Roots of y'(s) = 3a·s² + 2b·s + c inside (0, 1). A double root is a pause, not a turn. a is never zero: that takes
    /// y2 - y1 = 1/3, which 4 decimals cannot write.
    /// </summary>
    private static MotionCurveTurn[] BezierTurns(Axis x, Axis y)
    {
        var qa = 3 * y.A;
        var qb = 2 * y.B;
        var qc = y.C;
        var square = qb * qb - 4 * qa * qc;
        if (!(square > 0)) return [];
        var root = Math.Sqrt(square);
        return new[] { (-qb - root) / (2 * qa), (-qb + root) / (2 * qa) }
            .Where(s => s > EndNoise && s < 1 - EndNoise)
            .Order()
            .Select(s => new MotionCurveTurn(x.At(s), y.At(s)))
            .ToArray();
    }

    private static string Quoted(string text) => $"«{(text.Length > 60 ? text[..60] + "…" : text)}»";

    // ASCII digits only, up to 4 decimals, no exponent and no plus sign. \z, not $: $ also matches before a final line break.
    [GeneratedRegex(@"\A-?(?:(?:0|[1-9][0-9]*)(?:\.[0-9]{1,4})?|\.[0-9]{1,4})\z")]
    private static partial Regex NumberText();

    private readonly struct Axis
    {
        public Axis(double p1, double p2)
        {
            C = 3 * p1;
            B = 3 * (p2 - p1) - C;
            A = 1 - C - B;
        }

        public double A { get; }
        public double B { get; }
        public double C { get; }

        public double At(double s) => ((A * s + B) * s + C) * s;
    }
}
