using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Editing;

/// <summary>The points of a parameter, again and again: the same fields and arithmetic as <c>repeat</c> in the animation engine.</summary>
public sealed record LiveRepeat([property: JsonRequired] string Mode,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Passes = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Finish = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? PauseFrames = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? PeriodFrames = null);

/// <summary>A tremble with a seed: the same fields and draw as <c>wobble</c> in the animation engine.</summary>
public sealed record LiveWobble([property: JsonRequired] double Amount, [property: JsonRequired] double Hz,
    [property: JsonRequired] double Smooth, [property: JsonRequired] int Seed,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? LoopFrames = null);

/// <summary>Written only when asked for: a document without it stays byte for byte the same.</summary>
/// <param name="Frames">How long it lasts, on the clock of the finish. The editor fills it with the length of the segment, so that
/// cutting the segment later does not change the draw nor the end of a repetition.</param>
public sealed record LiveMotion(
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] LiveRepeat? Repeat = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] LiveWobble? Wobble = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] long? Frames = null);

/// <summary>Repetition and tremble of the picture of a segment (docs/index.html#ritmo-edicao).</summary>
public static class SequenceLive
{
    /// <summary>Position, size and angle. An anchor that moves by itself only makes the same movement harder to foresee.</summary>
    public static IReadOnlyList<string> Parameters { get; } = Array.AsReadOnly(new[] { "x", "y", "rotation", "scaleX", "scaleY" });

    /// <summary>The value of a parameter at each frame of the clock, with what makes it live.</summary>
    public static Func<long, double> Sampler(VideoFinish finish, string name, double fallback) => Read(finish, name, fallback).At;

    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    private sealed record Live(FinishKey[]? Keys, double Fallback, long Last, MotionRepeat? Repeat, MotionWobble? Wobble)
    {
        public double Steady(long frame)
        {
            if (Repeat is null || frame <= Keys![0].Frame) return SequenceFinishing.Sample(Keys, frame, Fallback);
            var (place, pass) = Repeat.At(Math.Min(frame, Last) - Keys[0].Frame);
            var value = SequenceFinishing.Sample(Keys, Keys[0].Frame + place, Fallback);
            return Repeat.Mode == "add" ? value + pass * (Keys[^1].Value - Keys[0].Value) : value;
        }

        public double At(long frame) => Steady(frame) + (Wobble?.At(Math.Min(frame, Last)) ?? 0);
    }

    private static Live Read(VideoFinish finish, string name, double fallback)
    {
        var keys = finish.Keys?.GetValueOrDefault(name);
        if (finish.Live?.GetValueOrDefault(name) is not { } live) return new(keys, fallback, 0, null, null);
        var issues = new List<MotionIssue>();
        var last = (live.Frames ?? 1) - 1;
        MotionRepeat? repeat = null;
        if (live.Repeat is { } asked)
        {
            if (keys is not { Length: >= 2 }) throw new ArgumentException($"{name}: só se repete um movimento. Escreva dois quadros-chave ou mais.");
            repeat = MotionRepeat.Read(JsonSerializer.SerializeToElement(asked, Json), keys[^1].Frame - keys[0].Frame, Math.Max(0, last - keys[0].Frame), issues);
            if (asked.Mode == "ping-pong" && keys.SkipLast(1).Any(key => key.Curve == "hold"))
                throw new ArgumentException($"{name}: em ping-pong a volta mostraria o salto de hold por um quadro só. Use restart, ou outra curva.");
            if (asked.PeriodFrames is not null && keys.SkipLast(1).Any(key => SequenceCurves.Shaped(key.Curve)?.Kind is "elastic" or "bounce"))
                throw new ArgumentException($"{name}: as batidas de elastic e bounce caem em quadros inteiros, e periodFrames as tira de lá.");
        }
        var wobble = live.Wobble is { } shaken ? MotionWobble.Read(JsonSerializer.SerializeToElement(shaken, Json), name, (int)(last + 1), issues) : null;
        if (issues.Count > 0) throw new ArgumentException($"{name}: {issues[0].Message}");
        return new(keys, fallback, last, repeat, wobble);
    }

    /// <summary>The finish with the time of each live parameter written down, when it is not yet.</summary>
    internal static VideoFinish Timed(VideoFinish finish, long frames) => finish.Live is null || finish.Live.Values.All(live => live?.Frames is not null) ? finish
        : finish with { Live = finish.Live.ToDictionary(pair => pair.Key, pair => pair.Value is { Frames: null } live ? live with { Frames = frames } : pair.Value) };

    internal static void Validate(VideoFinish finish, SequenceGeometry geometry)
    {
        if (finish.Live is null) return;
        foreach (var (name, live) in finish.Live)
        {
            if (!Parameters.Contains(name)) throw new ArgumentException($"{name} não se repete nem treme na Edição. Use {string.Join(", ", Parameters)}.");
            if (live is not ({ Repeat: not null } or { Wobble: not null })) throw new ArgumentException($"{name}: diga repeat ou wobble em live.");
            // Its values are computed one by one, like those of a shaped curve.
            if (live.Frames is < 1 or > SequenceCurves.MaxMovingFrames)
                throw new ArgumentException($"{name}: repetição e tremor duram até {SequenceCurves.MaxMovingFrames / 1800} minutos por trecho. Divida o trecho e anime cada parte, ou diga em frames quanto duram.");
            var range = geometry.Video[name];
            var value = Read(finish, name, range.Default);
            var steady = Enumerable.Range(0, (int)value.Last + 1).Select(frame => value.Steady(frame)).ToArray();
            var amount = live.Wobble?.Amount ?? 0;
            var (low, high) = (steady.Min() - amount, steady.Max() + amount);
            if (low < range.Min - 1e-9 || high > range.Max + 1e-9)
                throw new ArgumentException(FormattableString.Invariant($"{name}: com a repetição ou o tremor, o valor vai de {low:0.####} a {high:0.####}, fora de {range.Min} a {range.Max}."));
        }
        RequireCovered(finish, geometry);
    }

    /// <summary>
    /// A picture that fills the screen cannot tremble away from an edge: what is behind would flash there. Only the tremble
    /// is judged, frame by frame against the same picture without it, because a movement of its own is a choice.
    /// </summary>
    private static void RequireCovered(VideoFinish finish, SequenceGeometry geometry)
    {
        if (finish.Fit != "fill" || !finish.Live!.Values.Any(live => live.Wobble is not null)) return;
        var values = geometry.Video.Keys.Where(SequenceFinishing.Geometry.Contains).ToDictionary(name => name, name => Read(finish, name, geometry.Video[name].Default));
        var last = finish.Live.Values.Max(live => live.Frames!.Value) - 1;
        for (var frame = 0L; frame <= last; frame++)
        {
            if (!Covers(name => values[name].Steady(frame)) || Covers(name => values[name].At(frame))) continue;
            double Amount(string name) => finish.Live.GetValueOrDefault(name)?.Wobble?.Amount ?? 0;
            var angle = Amount("rotation") * Math.PI / 180;
            var needed = Math.Cos(angle) + Math.Max((double)geometry.Height / geometry.Width, (double)geometry.Width / geometry.Height) * Math.Sin(angle)
                + Math.Max(2 * Amount("x") / geometry.Width, 2 * Amount("y") / geometry.Height) + Math.Max(Amount("scaleX"), Amount("scaleY"));
            throw new ArgumentException(FormattableString.Invariant(
                $"O tremor mostraria a borda da imagem no quadro {frame}. Dê folga com scaleX e scaleY a partir de {Math.Ceiling(needed * 100) / 100:0.00}, ou diminua amount."));
        }

        // Each corner of the screen, taken back to the picture, has to be inside it.
        bool Covers(Func<string, double> now)
        {
            var (sin, cos) = Math.SinCos(now("rotation") * Math.PI / 180);
            return new[] { (0, 0), (1, 0), (0, 1), (1, 1) }.All(corner =>
            {
                var (x, y) = ((corner.Item1 - .5) * geometry.Width - now("x"), (corner.Item2 - .5) * geometry.Height - now("y"));
                return Inside(now("anchorX") * geometry.Width + (x * cos + y * sin) / now("scaleX"), geometry.Width)
                    && Inside(now("anchorY") * geometry.Height + (y * cos - x * sin) / now("scaleY"), geometry.Height);
            });
        }

        static bool Inside(double place, double size) => place >= -.01 && place <= size + .01;
    }
}
