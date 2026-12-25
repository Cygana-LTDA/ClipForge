using System.Text.Json;
using static System.FormattableString;

namespace ClipForge.Core.Motion;

/// <summary>A wobbling value of a document: where it is written, and when its layer is on screen.</summary>
/// <param name="Path">Pointer of the value.</param>
/// <param name="Owner">Who moves: two properties of one layer may share the seed.</param>
/// <param name="Prop">Name of the property.</param>
/// <param name="Start">First frame of the document.</param>
/// <param name="End">Exclusive.</param>
/// <param name="Wobble">What it does.</param>
public sealed record MotionPlacedWobble(string Path, string Owner, string Prop, int Start, int End, MotionWobble Wobble);

/// <summary>
/// Wobble of an animated value (docs/index.html#animacao-documento): chance that anyone can repeat. Twin of
/// animation/src/time/wobble.ts, where the arithmetic is explained, bit by bit: whole numbers for the draw, then only
/// + - * / in the order written there. Once a video used it, the arithmetic is frozen.
/// </summary>
public sealed class MotionWobble
{
    /// <summary>Above this, 30 frames a second show something else, slower.</summary>
    public const double MaxHz = 3.5;
    private const double MinHz = 0.05;

    /// <summary>Frames per second of every document; <c>hz</c> is the only number here that is not in frames.</summary>
    private const int Fps = 30;
    private const int PointsPerSwing = 4;
    private const int FadeFrames = 8;
    private const int MinLoopPoints = 3;
    private const string Path = "/wobble";
    private static readonly string[] Keys = ["amount", "hz", "smooth", "seed", "loopFrames"];

    private const long Prime = 67108859;
    private const long Step = 15485863;
    private const long First = 12345701;
    private const long Second = 33554393;

    private readonly long start;
    private readonly double rate;
    private readonly double last;

    /// <summary>Closed in this many frames, with this many points, and then no stop at the ends.</summary>
    private readonly (double Frames, double Points)? loop;

    private MotionWobble(double amount, double hz, double smooth, double seed, long start, double rate, double last, (double, double)? loop)
    {
        (Amount, Hz, Smooth, Seed) = (amount, hz, smooth, seed);
        (this.start, this.rate, this.last, this.loop) = (start, rate, last, loop);
    }

    public double Amount { get; }

    public double Hz { get; }

    public double Smooth { get; }

    public double Seed { get; }

    /// <summary>The letter of a property in the key of the draw, so that x, y and the angle of one seed are not the same movement.</summary>
    private static string Axis(string prop) => prop == "rotation" ? "r" : prop;

    /// <summary>Null after a problem, and when <paramref name="durationFrames"/> was needed and is not known.</summary>
    internal static MotionWobble? Read(JsonElement input, string prop, int? durationFrames, List<MotionIssue> issues)
    {
        if (input.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("track.type", Path, "wobble é um objeto: { \"amount\": 6, \"hz\": 0.5, \"smooth\": 0.8, \"seed\": 7 }."));
            return null;
        }

        var before = issues.Count;
        MotionFields.UnknownKeys(input, Keys, Path, issues);
        var amount = Number("amount", value => value is > 0 and <= MotionTrack.MaxValue, "amount é o máximo que o valor se afasta, para cada lado: um número maior que 0.");
        var hz = Number("hz", value => value is >= MinHz and <= MaxHz, Invariant($"hz é quantas vezes por segundo ele vai e volta, de {MinHz} a {MaxHz}. Acima disso, {Fps} quadros por segundo não mostram."));
        var smooth = Number("smooth", value => value is >= 0 and <= 1, "smooth vai de 0 (seco) a 1 (macio).");
        var seed = Number("seed", MotionFields.IsIndex, "seed é um número inteiro a partir de 0. O mesmo número dá sempre o mesmo tremor; camadas diferentes pedem números diferentes.");
        var loopFrames = input.TryGetProperty("loopFrames", out _)
            ? Number("loopFrames", value => MotionFields.IsIndex(value) && value >= 1, "loopFrames é em quantos quadros o tremor fecha a volta: um número inteiro a partir de 1.")
            : null;
        if (issues.Count > before) return null;

        var rate = Math.Floor(PointsPerSwing * hz!.Value * 1000 + 0.5);
        var start = Hash(Invariant($"s:wobble:v1:{(long)seed!.Value}:{Axis(prop)}")) % Prime;
        if (loopFrames is { } frames)
        {
            var points = Math.Floor(rate * frames / (Fps * 1000) + 0.5);
            if (points >= MinLoopPoints) return new(amount!.Value, hz.Value, smooth!.Value, seed.Value, start, rate, 0, (frames, points));
            issues.Add(new("track.wobble", Path + "/loopFrames", Invariant($"Em {frames} quadros a {hz} vezes por segundo não cabe uma volta. Aumente loopFrames ou hz.")));
            return null;
        }

        return durationFrames is { } duration ? new(amount!.Value, hz.Value, smooth!.Value, seed.Value, start, rate, duration - 1, null) : null;

        double? Number(string key, Func<double, bool> good, string message) => MotionFields.Number(input, key, Path, good, "track.wobble", message, issues);
    }

    /// <summary>What the wobble adds to the value at a frame of the owner.</summary>
    internal double At(double frame)
    {
        if (loop is not null) return Amount * Noise(frame);
        if (frame <= 0 || frame >= last) return 0;
        var fade = Math.Max(1, Math.Min(FadeFrames, Math.Floor(last / 3)));
        return Amount * (Ramp(frame / fade) * Ramp((last - frame) / fade)) * Noise(frame);
    }

    /// <summary>Layers on screen at the same time that wobble exactly alike: seldom wanted, and what a copied layer does.</summary>
    internal static IEnumerable<MotionIssue> Same(IReadOnlyList<MotionPlacedWobble> values)
    {
        for (var i = 0; i < values.Count; i++)
        {
            var one = values[i];
            var twin = values.Take(i).FirstOrDefault(other => other.Owner != one.Owner && Axis(other.Prop) == Axis(one.Prop) &&
                other.Start < one.End && one.Start < other.End &&
                other.Wobble.Seed == one.Wobble.Seed && other.Wobble.Hz == one.Wobble.Hz && other.Wobble.Smooth == one.Wobble.Smooth);
            if (twin is not null)
            {
                yield return new("track.wobble_same_seed", one.Path + "/wobble/seed",
                    Invariant($"Esta camada treme igual a {twin.Path}: as duas têm seed {one.Wobble.Seed}. Se não é para tremerem juntas, use outro número."));
            }
        }
    }

    private static double Ramp(double share) => share >= 1 ? 1 : share * share * (3 - 2 * share);

    /// <summary>The movement alone, from -1 to 1, without the stop at the ends.</summary>
    private double Noise(double frame)
    {
        double whole = loop?.Frames ?? Fps * 1000;
        var time = loop is { } closed ? (frame - Math.Floor(frame / whole) * whole) * closed.Points : frame * rate;
        var i = Math.Floor(time / whole);
        var u = (time - i * whole) / whole;
        var (p0, p1, p2, p3) = (Point(i), Point(i + 1), Point(i + 2), Point(i + 3));
        var v = 1 - u;
        var soft = (v * v * v * p0 + (3 * u * u * u - 6 * u * u + 4) * p1 + (-3 * u * u * u + 3 * u * u + 3 * u + 1) * p2 + u * u * u * p3) / 6;
        var s = u * u * (3 - 2 * u);
        var dry = p1 * (1 - s) + p2 * s;
        return (1 - Smooth) * dry + Smooth * soft;
    }

    /// <summary>The n-th point drawn, from -1 to 1.</summary>
    private double Point(double n)
    {
        var x = (start + (long)(loop is { } closed ? n % closed.Points : n) * Step) % Prime;
        x = (x * x % Prime * x + First) % Prime;
        x = (x * x % Prime * x + Second) % Prime;
        return (double)x / Prime * 2 - 1;
    }

    /// <summary>From 0 to 1, always the same for the same text: <c>random</c> of the animation package.</summary>
    internal static double Random(string key) => Hash("s:" + key) / 4294967296.0;

    /// <summary>The hash of <c>random</c> (animation/src/time/random.ts): FNV-1a over UTF-16 units, then a finalizer.</summary>
    private static uint Hash(string text)
    {
        unchecked
        {
            var hash = text.Aggregate(0x811c9dc5u, (value, unit) => (value ^ unit) * 0x01000193u);
            var x = hash + 0x9e3779b9u;
            x = (x ^ (x >> 16)) * 0x21f0aaadu;
            x = (x ^ (x >> 15)) * 0x735a2d97u;
            return x ^ (x >> 15);
        }
    }
}
