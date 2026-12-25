using System.Text.Json;
using static System.FormattableString;

namespace ClipForge.Core.Motion;

/// <summary>
/// Repetition of the points of an animated value (docs/index.html#animacao-documento). Twin of animation/src/time/repeat.ts,
/// where the arithmetic is explained: the movement is written once and its CLOCK is repeated, so any frame is computed
/// alone. Everything is whole numbers, held in doubles as there, until the last division and in the same order.
/// </summary>
public sealed class MotionRepeat
{
    public static readonly IReadOnlyList<string> Modes = ["restart", "ping-pong", "add"];
    public static readonly IReadOnlyList<string> Finishes = ["cut", "lap", "brake", "fit"];

    /// <summary>Shortest brake: half a second. Less looks like a stop.</summary>
    private const int MinBrakeFrames = 15;

    /// <summary><c>periodFrames</c> has 4 decimals, so it is a whole number of these in a frame.</summary>
    private const double PeriodUnits = 10000;
    private const string Path = "/repeat";
    private static readonly string[] Keys = ["mode", "passes", "finish", "pauseFrames", "periodFrames"];

    private readonly double written;
    private readonly double unit;
    private readonly double length;
    private readonly double pause;

    /// <summary>Where the clock stops for good; null when it is cut.</summary>
    private readonly double? stop;

    /// <summary><c>fit</c> and <c>brake</c>: frames until the end, and how many of them are the brake (0 in <c>fit</c>).</summary>
    private readonly (double Frames, double Brake)? pace;

    private MotionRepeat(string mode, string? finish, double written, double unit, double length, double pause, double? stop, double passes, bool unfinished, (double, double)? pace)
    {
        (Mode, Finish, this.written, this.unit, this.length, this.pause) = (mode, finish, written, unit, length, pause);
        (this.stop, Passes, Unfinished, this.pace) = (stop, passes, unfinished, pace);
    }

    public string Mode { get; }

    public string? Finish { get; }

    public bool HasPause => pause > 0;

    public bool IsMirrored => Mode == "ping-pong";

    /// <summary>Passes that begin while the owner is on screen.</summary>
    public double Passes { get; }

    /// <summary>The passes asked for do not fit in the time of the owner.</summary>
    public bool Unfinished { get; }

    /// <param name="input">The <c>repeat</c> of the value.</param>
    /// <param name="written">Frames from the first to the last point.</param>
    /// <param name="frames">From the first point to the last frame of the owner; null when it is not known.</param>
    /// <param name="issues">Where the problems go. Null comes back after any of them, and when <paramref name="frames"/> was needed.</param>
    internal static MotionRepeat? Read(JsonElement input, double written, double? frames, List<MotionIssue> issues)
    {
        if (input.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("track.type", Path, "repeat é um objeto: { \"mode\": \"ping-pong\", \"passes\": 5 }."));
            return null;
        }

        var before = issues.Count;
        MotionFields.UnknownKeys(input, Keys, Path, issues);
        var mode = Known(input, "mode", Modes);
        if (mode is null) issues.Add(new("track.repeat", Path + "/mode", $"mode diz como repete: {string.Join(", ", Modes)}."));
        var counted = input.TryGetProperty("passes", out _);
        var finishes = input.TryGetProperty("finish", out _);
        if (counted == finishes)
        {
            issues.Add(new("track.repeat", Path, $"Diga como termina com um só: passes (quantas vezes) ou finish ({string.Join(", ", Finishes)})."));
        }

        var finish = Known(input, "finish", Finishes);
        if (finishes && finish is null) issues.Add(new("track.repeat", Path + "/finish", $"finish aceita {string.Join(", ", Finishes)}."));
        double? asked = counted
            ? MotionFields.Number(input, "passes", Path, value => MotionFields.IsIndex(value) && value >= 1, "track.repeat", "passes é um número inteiro a partir de 1. Em ping-pong, a ida é uma e a volta é outra.", issues)
            : null;
        double? wait = input.TryGetProperty("pauseFrames", out _)
            ? MotionFields.Number(input, "pauseFrames", Path, MotionFields.IsIndex, "track.repeat", "pauseFrames é um número inteiro de quadros, a partir de 0.", issues)
            : 0;
        var units = ReadPeriod(input, finish, issues);
        if (issues.Count > before || mode is null || wait is not { } waited) return null;

        var unit = units is null ? 1 : PeriodUnits;
        var length = units ?? written;
        var pause = waited * unit;
        var half = length + pause;
        var lap = mode == "ping-pong" ? 2 * half : half;
        if (asked is { } count)
        {
            var end = count * half - pause;
            var begun = frames is { } left ? Math.Min(count, Math.Floor(left * unit / half) + 1) : count;
            return new(mode, null, written, unit, length, pause, end, begun, frames is { } room && end > room * unit, null);
        }

        if (frames is not { } rest) return null;
        var last = rest * unit;
        if (finish == "cut") return new(mode, finish, written, unit, length, pause, null, Math.Floor(last / half) + 1, false, null);

        var brakeRoom = finish == "brake" ? MinBrakeFrames * unit : 0;
        var laps = finish == "fit"
            ? Math.Max(1, Math.Floor((2 * (last + pause) + lap) / (2 * lap)))
            : Math.Floor((2 * (last + pause) - brakeRoom) / (2 * lap));
        var stop = laps * lap - pause;
        // Twice the way still to go, because a steady brake travels at half the speed.
        var brake = finish == "brake" ? 2 * (last - stop) : 0;
        if (laps < 1 || brake > last)
        {
            issues.Add(new("track.repeat", Path + "/finish",
                Invariant($"Não cabe uma volta inteira{(finish == "brake" ? " e o freio" : "")} nos {rest} quadros que sobram. Alongue a camada, encurte os pontos ou use cut.")));
            return null;
        }

        var passes = laps * (mode == "ping-pong" ? 2 : 1);
        return new(mode, finish, written, unit, length, pause, stop, passes, false, finish == "lap" ? null : (rest, brake));
    }

    /// <summary><paramref name="k"/>: frames since the first point, never negative. <c>Frame</c> is a place between the points, counted from the first.</summary>
    internal (double Frame, double Pass) At(double k)
    {
        // The clock is time / scale, in units.
        var time = k * unit;
        double scale = 1;
        if (pace is { Brake: 0 } fit)
        {
            time = k * stop!.Value;
            scale = fit.Frames;
        }
        else if (pace is var (frames, brake))
        {
            var from = frames - brake;
            var slow = Math.Min(k, frames) - from;
            scale = 2 * brake;
            time = slow <= 0 ? scale * k : scale * from + scale * slow - slow * slow;
        }

        if (stop is { } end && time >= end * scale)
        {
            return (IsMirrored && Math.Floor((end + pause) / (length + pause)) % 2 == 0 ? 0 : written, Passes - 1);
        }

        var half = (length + pause) * scale;
        var pass = Math.Floor(time / half);
        var whole = length * scale;
        var gone = Math.Min(time - pass * half, whole);
        if (IsMirrored && pass % 2 == 1) gone = whole - gone;
        return (gone * written / whole, pass);
    }

    private static string? Known(JsonElement input, string key, IReadOnlyList<string> names) =>
        input.TryGetProperty(key, out var element) && element.ValueKind == JsonValueKind.String && names.Contains(element.GetString()!, StringComparer.Ordinal) ? element.GetString() : null;

    /// <summary>In units. Absent: the pass lasts what the points say.</summary>
    private static double? ReadPeriod(JsonElement input, string? finish, List<MotionIssue> issues)
    {
        const string at = Path + "/periodFrames";
        if (!input.TryGetProperty("periodFrames", out var element)) return null;
        var number = MotionFields.TryFinite(element, out var period);
        if (!number && element.ValueKind == JsonValueKind.Number)
        {
            MotionFields.NotFinite(at, issues);
            return null;
        }

        var units = number && period is >= 1 and <= int.MaxValue ? Math.Floor(period * PeriodUnits + 0.5) : 0;
        if (units == 0 || units / PeriodUnits != period)
        {
            issues.Add(new("track.repeat", at, "periodFrames é quantos quadros dura cada passada, de 1 em diante e com até 4 casas. Para acompanhar música: 1800 dividido pelas batidas por minuto."));
            return null;
        }

        if (finish is "fit" or "brake")
        {
            issues.Add(new("track.repeat", at, $"periodFrames segura o ritmo e finish {finish} o muda. Use um dos dois."));
            return null;
        }

        return units;
    }
}
