using System.Text.Json;
using static System.FormattableString;

namespace ClipForge.Core.Motion;

/// <summary>What a link follows in another layer: a value of it (<c>Prop</c>) or where a point of it is on the screen.</summary>
public sealed record MotionLinkSource(string Kind, string Of, string? Prop)
{
    public const string OtherValue = "other.value";
}

/// <summary>
/// A link: the value follows a source, through a range of it (docs/index.html#animacao-vinculo). Twin of animation/src/time/link.ts,
/// with the same shared fixture. Here only the clocks have values, which the lint needs to choose the frames it looks at: what
/// another layer does is followed by the renderer alone.
/// </summary>
/// <param name="Clock">Null when it follows another layer.</param>
internal sealed record MotionLink(string? Clock, MotionLinkSource? Source, double[] From, double[] To, int Offset, MotionCurve Curve)
{
    public static readonly string[] Clocks = ["layer.progress", "scene.progress", "video.progress"];
    private static readonly string[] Others = [MotionLinkSource.OtherValue, "other.x", "other.y"];
    public static readonly string[] Keys = ["of", "prop", "at", "from", "to", "offsetFrames", "curve"];
    private static readonly double[] Whole = [0, 1];

    /// <summary>The longest video: a source farther than this is never on screen with its link.</summary>
    private const int MaxOffset = 36_000;

    /// <summary>Null after reporting.</summary>
    public static MotionLink? Read(JsonElement input, List<MotionIssue> issues)
    {
        var before = issues.Count;
        var kind = Text("link");
        if (kind is null || !Clocks.Contains(kind) && !Others.Contains(kind))
        {
            Wrong("link", $"link é a fonte do valor: {string.Join(", ", Clocks.Concat(Others))}.");
            return null;
        }

        var clock = Clocks.Contains(kind);
        var place = kind is "other.x" or "other.y";
        foreach (var (key, needed) in new[] { ("of", !clock), ("prop", kind == MotionLinkSource.OtherValue), ("at", place) })
        {
            if (!needed && input.TryGetProperty(key, out _)) Wrong(key, $"{key} não existe em {kind}.");
        }

        if (!clock && Text("of") is null) Wrong("of", "of é o id de outra camada da mesma cena.");
        if (kind == MotionLinkSource.OtherValue && Text("prop") is null) Wrong("prop", "prop é o nome de um valor animado da outra camada, como \"rotation\".");
        if (place) Pair("at", "at é o ponto da outra camada, em pixels da tela, onde ela o desenha sozinha: [x, y].", null);
        var from = Pair("from", "from é o trecho da fonte que conta: [começo, fim].", clock ? Whole : null);
        if (from is not null && from[0] >= from[1])
        {
            Wrong("from", "O fim de from é maior que o começo. Num trecho sem largura o valor não teria por onde andar; para inverter, troque a ordem em to.");
        }
        else if (from is not null && clock && (from[0] < 0 || from[1] > 1))
        {
            Wrong("from", "O andamento vai de 0 a 1.");
        }

        var to = Pair("to", "to são os valores no começo e no fim de from: [começo, fim].", clock ? Whole : null);
        var offset = 0;
        if (input.TryGetProperty("offsetFrames", out var written))
        {
            if (written.ValueKind == JsonValueKind.Number && !MotionFields.TryFinite(written, out _)) MotionFields.NotFinite("/offsetFrames", issues);
            else if (MotionFields.TryFinite(written, out var frames) && Math.Floor(frames) == frames && Math.Abs(frames) <= MaxOffset) offset = (int)frames;
            else Wrong("offsetFrames", Invariant($"offsetFrames é o atraso em quadros, um número inteiro de -{MaxOffset} a {MaxOffset}; negativo adianta."));
        }

        var curve = MotionTrack.ReadCurve(input, "", issues);
        if (curve?.Kind is MotionCurve.Hold or MotionCurve.Elastic or MotionCurve.Bounce)
        {
            Wrong("curve", $"{curve.Text} se conta em quadros, e um vínculo se conta pela fonte. Use outra curva, ou points.");
        }

        if (issues.Count > before) return null;
        return new(clock ? kind : null, clock ? null : new(kind, Text("of")!, Text("prop")), from!, to!, offset, curve!);

        void Wrong(string key, string message) => issues.Add(new("track.link", "/" + key, message));

        string? Text(string key) => input.TryGetProperty(key, out var element) && element.ValueKind == JsonValueKind.String ? element.GetString() : null;

        // Two numbers; null after reporting.
        double[]? Pair(string key, string message, double[]? fallback)
        {
            var present = input.TryGetProperty(key, out var element);
            if (!present && fallback is not null) return fallback;
            var numbers = new double[2];
            var finite = true;
            if (present && element.ValueKind == JsonValueKind.Array && element.GetArrayLength() == 2)
            {
                for (var i = 0; i < 2; i++)
                {
                    if (element[i].ValueKind == JsonValueKind.Number && !MotionFields.TryFinite(element[i], out _))
                    {
                        MotionFields.NotFinite(Invariant($"/{key}/{i}"), issues);
                        finite = false;
                    }
                    else if (!MotionFields.TryFinite(element[i], out numbers[i]) || Math.Abs(numbers[i]) > MotionTrack.MaxValue)
                    {
                        Wrong(key, message);
                        return null;
                    }
                }

                return finite ? numbers : null;
            }

            Wrong(key, message);
            return null;
        }
    }

    /// <summary>The two ends as points on the source, or on the frames of the owner when the clock is known.</summary>
    public MotionPoint[] Points((int Start, int Frames)? clock) =>
        [.. Enumerable.Range(0, 2).Select(i => new MotionPoint(clock is { } known ? ClockFrame(known, From[i]) + Offset : From[i], To[i], Curve))];

    /// <summary>The frame of the owner, whole or not, in which a clock shows <paramref name="share"/>: 1 is its last frame, not the one after it.</summary>
    private static double ClockFrame((int Start, int Frames) clock, double share) =>
        clock.Start + (clock.Frames - 1) - (1 - share) * Math.Max(1, clock.Frames - 1);
}
