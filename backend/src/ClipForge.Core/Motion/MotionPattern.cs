using System.Text.Json;
using static System.FormattableString;

namespace ClipForge.Core.Motion;

/// <summary><c>Pattern</c> is null when there is an issue.</summary>
public sealed record MotionPatternResult(MotionPattern? Pattern, IReadOnlyList<MotionIssue> Issues);

/// <summary>Where a copy is put, in pixels of the document, and how many frames it is behind the drawing.</summary>
public sealed record MotionPatternCopy(double X, double Y, int Delay, bool Hidden);

/// <summary>
/// Pattern: one drawing repeated by a rule. Twin of animation/src/time/pattern.ts, with the same shared fixture, codes, paths
/// and arithmetic; what each field means is there. The Core only needs it to check the document, so the size and the turn of
/// a copy are read and not computed. The sine and the cosine of a circle may differ in the last bit from one engine to
/// another: nothing is decided by them.
/// </summary>
public sealed class MotionPattern
{
    /// <summary>Copies of one rule, and of all the rules of a scene. A technical limit, measured (docs/index.html#animacao-padrao).</summary>
    public const int MaxCopies = 120;
    private const int MaxFrames = 5400;
    private const double Far = MotionPath.MaxCoordinate;
    private const double MinScale = 0.05;
    private const double MaxScale = 4;
    private const double MaxJitter = 0.25;
    private const double ScatterX = 0.7548776662466927;
    private const double ScatterY = 0.5698402909980532;
    private const double SameDistance = 0.000001;

    private static readonly string[] Keys = ["count", "seed", "place", "time", "vary", "except"];
    private static readonly string[] VaryKeys = ["x", "y", "scale", "rotation", "delay"];
    private static readonly string[] ExceptKeys = ["index", "x", "y", "scale", "rotation", "delay", "hidden"];
    private static readonly string[] Orders = ["forward", "reverse", "center", "edges", "random"];
    private static readonly Dictionary<string, string[]> PlaceKeys = new(StringComparer.Ordinal)
    {
        ["line"] = ["kind", "from", "to"],
        ["grid"] = ["kind", "columns", "gapX", "gapY", "center"],
        ["circle"] = ["kind", "center", "radius", "start", "arc", "turn"],
        ["scatter"] = ["kind", "area", "jitter"],
        ["path"] = ["kind", "path", "turn"],
    };
    private static readonly Dictionary<string, string[]> TimeKeys = new(StringComparer.Ordinal)
    {
        ["together"] = ["kind"],
        ["delay"] = ["kind", "frames", "order"],
        ["phase"] = ["kind", "cycle", "from", "frames", "order"],
    };

    private MotionPattern(IReadOnlyList<MotionPatternCopy> copies, int? cycle, int from) => (Copies, Cycle, From) = (copies, cycle, from);

    public IReadOnlyList<MotionPatternCopy> Copies { get; }

    /// <summary>Frames of the cycle that <c>phase</c> repeats.</summary>
    public int? Cycle { get; }

    /// <summary>The frame of the drawing where that cycle starts.</summary>
    public int From { get; }

    /// <summary>Reads a rule. Reports every problem at once; nothing is repaired.</summary>
    public static MotionPatternResult Resolve(JsonElement input)
    {
        var issues = new List<MotionIssue>();
        if (input.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("pattern.type", "", "A regra é um objeto: { \"count\": 12, \"seed\": 7, \"place\": { … }, \"time\": { … } }."));
            return new(null, issues);
        }

        UnknownKeys(input, Keys, "", issues);
        var count = (int?)Number(input, "count", "", value => MotionFields.IsIndex(value) && value is >= 1 and <= MaxCopies,
            Invariant($"count é quantas cópias: um número inteiro de 1 a {MaxCopies}."), issues, "pattern.count");
        var seed = (long?)Number(input, "seed", "", MotionFields.IsIndex, "seed é um número inteiro a partir de 0. O mesmo número dá sempre o mesmo desenho.", issues);
        var place = ReadPlace(Get(input, "place"), count, issues);
        var time = ReadTime(Get(input, "time"), place, issues);
        var vary = ReadVary(input, issues);
        var except = ReadExcept(input, count, issues);
        return issues.Count > 0 || count is not { } n || seed is not { } goodSeed || place is null || time is null
            ? new(null, issues)
            : new(new(CopiesOf(n, goodSeed, place, time, vary, except), time.Cycle, time.From), issues);
    }

    private static MotionPatternCopy[] CopiesOf(int count, long seed, Place place, Time time, IReadOnlyDictionary<string, double> vary, IReadOnlyDictionary<int, Change> except)
    {
        double Draw(int i, string what) => MotionWobble.Random(Invariant($"pattern:v1:{seed}:{i}:{what}"));
        double Off(int i, string what) => vary.GetValueOrDefault(what) * (2 * Draw(i, what) - 1);
        var places = Enumerable.Range(0, count).Select(i => PlaceAt(place, i, count, seed)).ToArray();
        var ranks = time.Order is { } order ? RanksOf(order, place, places, i => Draw(i, "order")) : new double[count];
        // In a phase the last copy stops one step before the first one, or both would show the same frame of the cycle.
        var reach = time.Cycle is null ? time.Frames : (double)time.Frames * (count - 1) / count;
        return places.Select((at, i) =>
        {
            var late = (int)Math.Max(0, Round(reach * ranks[i]) + Round(Off(i, "delay")));
            var change = except.GetValueOrDefault(i);
            return new MotionPatternCopy(change?.X ?? at.X + Off(i, "x"), change?.Y ?? at.Y + Off(i, "y"), change?.Delay ?? late, change?.Hidden ?? false);
        }).ToArray();
    }

    /// <summary>Whole frames: half always goes up, in every language.</summary>
    private static double Round(double value) => Math.Floor(value + 0.5);

    private static Point PlaceAt(Place place, int i, int count, long seed)
    {
        // The first at 0 and the last at 1; one alone in the middle.
        var along = count == 1 ? 0.5 : (double)i / (count - 1);
        switch (place)
        {
            case Line(var from, var to):
                return new(from.X + (to.X - from.X) * along, from.Y + (to.Y - from.Y) * along);
            case Grid(var columns, var gapX, var gapY, var center):
                var row = i / columns;
                var rows = (count - 1) / columns + 1;
                return new(center.X + (i - row * columns - (columns - 1) / 2.0) * gapX, center.Y + (row - (rows - 1) / 2.0) * gapY);
            case Circle(var center, var radius, var start, var arc):
                // In a whole turn the last copy would fall on the first one.
                var share = Math.Abs(arc) == 360 ? (double)i / count : count == 1 ? 0 : along;
                var angle = (start + arc * share) * Math.PI / 180;
                return new(center.X + radius * Math.Cos(angle), center.Y + radius * Math.Sin(angle));
            case Scatter(var corner, var width, var height, var jitter):
                double At(string what, double step)
                {
                    var value = MotionWobble.Random(Invariant($"pattern:v1:{seed}:{what}")) + i * step
                        + jitter * (MotionWobble.Random(Invariant($"pattern:v1:{seed}:{i}:scatter-{what}")) - 0.5);
                    return value - Math.Floor(value);
                }

                return new(corner.X + width * At("x", ScatterX), corner.Y + height * At("y", ScatterY));
            case Walk(var path):
                var (x, y) = path.At(path.Total * (path.Closed ? (double)i / count : along));
                return new(x, y);
            default:
                throw new InvalidOperationException("Unknown place of a pattern.");
        }
    }

    /// <summary>When each copy comes, from 0 (first) to 1 (last).</summary>
    private static double[] RanksOf(string order, Place place, Point[] places, Func<int, double> draw)
    {
        var last = places.Length - 1;
        var ranks = new double[places.Length];
        if (last == 0) return ranks;
        if (order == "random")
        {
            var k = 0;
            foreach (var i in Enumerable.Range(0, places.Length).OrderBy(draw).ThenBy(i => i)) ranks[i] = (double)k++ / last;
            return ranks;
        }

        if (order is "forward" or "reverse") return ranks.Select((_, i) => (double)(order == "forward" ? i : last - i) / last).ToArray();
        Point? middle = place switch
        {
            Grid grid => grid.Center,
            Scatter area => new Point(area.Corner.X + area.Width / 2, area.Corner.Y + area.Height / 2),
            _ => null,
        };
        var away = places.Select((at, i) => middle is { } from ? Distance(at, from) : Math.Abs(i - last / 2.0)).ToArray();
        var (near, far) = (away.Min(), away.Max());
        if (far - near < SameDistance) return ranks;
        return away.Select(value => order == "center" ? (value - near) / (far - near) : 1 - (value - near) / (far - near)).ToArray();
    }

    private static double Distance(Point a, Point b)
    {
        var (dx, dy) = (b.X - a.X, b.Y - a.Y);
        return Math.Sqrt(dx * dx + dy * dy);
    }

    private static Place? ReadPlace(JsonElement place, int? count, List<MotionIssue> issues)
    {
        const string path = "/place";
        var kind = KindOf(place, PlaceKeys, path, "pattern.place", "place diz onde ficam as cópias", issues);
        if (kind is null) return null;
        switch (kind)
        {
            case "line":
                var from = ReadPoint(Get(place, "from"), path + "/from", issues);
                var to = ReadPoint(Get(place, "to"), path + "/to", issues);
                return from is { } a && to is { } b ? new Line(a, b) : null;
            case "grid":
                var columns = Number(place, "columns", path, value => MotionFields.IsIndex(value) && value >= 1 && value <= (count ?? MaxCopies),
                    "columns é quantas cópias por linha: um número inteiro de 1 até count.", issues, "pattern.place");
                var gapX = Pixels(place, "gapX", "a distância entre duas colunas", path, issues);
                var gapY = Pixels(place, "gapY", "a distância entre duas linhas", path, issues);
                var middle = ReadPoint(Get(place, "center"), path + "/center", issues);
                return columns is { } c && gapX is { } gx && gapY is { } gy && middle is { } m ? new Grid((int)c, gx, gy, m) : null;
            case "circle":
                var center = ReadPoint(Get(place, "center"), path + "/center", issues);
                var radius = Number(place, "radius", path, value => value is > 0 and <= Far, Invariant($"radius é o raio, em pixels: um número acima de 0 e até {Far}."), issues);
                var start = Degrees(place, "start", "onde fica a primeira cópia (0 à direita, 90 embaixo, -90 no alto)", path, issues);
                var arc = place.TryGetProperty("arc", out _) ? Degrees(place, "arc", "quanto do círculo as cópias ocupam", path, issues) : 360;
                if (arc == 0) issues.Add(new("pattern.place", path + "/arc", "Com arc 0 todas as cópias ficam no mesmo lugar."));
                Flag(place, "turn", path, "turn é true (cada cópia vira junto com o círculo) ou false.", issues);
                return center is { } o && radius is { } r && start is { } s && arc is { } turn ? new Circle(o, r, s, turn) : null;
            case "scatter":
                return ReadScatter(place, path, issues);
            default:
                var (line, found) = MotionPath.Resolve(Get(place, "path"));
                foreach (var issue in found) issues.Add(issue with { Path = $"{path}/path{issue.Path}" });
                Flag(place, "turn", path, "turn é true (cada cópia aponta para onde a linha vai) ou false.", issues);
                return line is null ? null : new Walk(line);
        }
    }

    private static Scatter? ReadScatter(JsonElement place, string path, List<MotionIssue> issues)
    {
        var at = path + "/area";
        var area = Get(place, "area");
        Point? corner = null;
        double? width = null;
        double? height = null;
        if (area.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("pattern.type", at, "area é a parte da tela onde elas se espalham: { \"x\": 90, \"y\": 300, \"width\": 900, \"height\": 1200 }."));
        }
        else
        {
            UnknownKeys(area, ["x", "y", "width", "height"], at, issues);
            corner = ReadCoordinates(area, at, issues);
            double? Side(string key) => Number(area, key, at, value => value is > 0 and <= Far, Invariant($"{key} é uma medida em pixels, acima de 0 e até {Far}."), issues);
            (width, height) = (Side("width"), Side("height"));
        }

        var jitter = Number(place, "jitter", path, value => value is >= 0 and <= MaxJitter,
            Invariant($"jitter é quanto cada cópia foge do lugar certo, em partes da área: de 0 a {MaxJitter}. Comum: 0.05."), issues);
        return corner is { } c && width is { } w && height is { } h && jitter is { } j ? new Scatter(c, w, h, j) : null;
    }

    private static Time? ReadTime(JsonElement time, Place? place, List<MotionIssue> issues)
    {
        const string path = "/time";
        var kind = KindOf(time, TimeKeys, path, "pattern.time", "time diz quando cada cópia se mexe", issues);
        if (kind is null) return null;
        if (kind == "together") return new(0, null, null, 0);
        var order = Get(time, "order") is { ValueKind: JsonValueKind.String } text && Orders.Contains(text.GetString(), StringComparer.Ordinal) ? text.GetString() : null;
        if (order is null) issues.Add(new("pattern.time", path + "/order", $"order diz quem vem primeiro: {string.Join(", ", Orders)}."));
        if (place is Circle { Arc: 360 or -360 } && order is "center" or "edges")
        {
            issues.Add(new("pattern.time", path + "/order",
                $"No círculo inteiro todas as cópias estão à mesma distância do centro: {order} não diz quem vem primeiro. Use forward, reverse ou random."));
        }

        var frames = (int?)Number(time, "frames", path, value => MotionFields.IsIndex(value) && value <= MaxFrames,
            Invariant($"frames é quantos quadros vão da primeira à última cópia: um número inteiro de 0 a {MaxFrames}."), issues, "pattern.time");
        if (kind == "delay") return order is not null && frames is { } late ? new(late, order, null, 0) : null;
        var cycle = (int?)Number(time, "cycle", path, value => MotionFields.IsIndex(value) && value is >= 2 and <= MaxFrames,
            Invariant($"cycle é quantos quadros dura uma volta do movimento da camada: um número inteiro de 2 a {MaxFrames}."), issues, "pattern.time");
        // So that a cycle may leave out the entrance of the drawing.
        var from = time.TryGetProperty("from", out _)
            ? (int?)Number(time, "from", path, value => MotionFields.IsIndex(value) && value <= MaxFrames,
                Invariant($"from é o quadro da camada onde a volta começa: um número inteiro de 0 a {MaxFrames}."), issues, "pattern.time")
            : 0;
        return order is not null && frames is { } spread && cycle is not null && from is { } first ? new(spread, order, cycle, first) : null;
    }

    private static Dictionary<string, double> ReadVary(JsonElement input, List<MotionIssue> issues)
    {
        var read = new Dictionary<string, double>(StringComparer.Ordinal);
        if (!input.TryGetProperty("vary", out var vary)) return read;
        if (vary.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("pattern.type", "/vary", "vary é quanto cada cópia foge da regra, para cada lado: { \"x\": 10, \"scale\": 0.1 }."));
            return read;
        }

        UnknownKeys(vary, VaryKeys, "/vary", issues);
        foreach (var key in VaryKeys.Where(key => vary.TryGetProperty(key, out _)))
        {
            var most = key switch { "scale" => 0.9, "rotation" => 180, "delay" => MaxFrames, _ => Far };
            var whole = key == "delay";
            if (Number(vary, key, "/vary", value => value >= 0 && value <= most && (!whole || MotionFields.IsIndex(value)),
                Invariant($"{key} é o máximo que a cópia foge, para cada lado: {(whole ? "um número inteiro " : "")}de 0 a {most}."), issues) is { } value) read[key] = value;
        }

        return read;
    }

    /// <summary>By index; what the document writes wins over the rule.</summary>
    private static Dictionary<int, Change> ReadExcept(JsonElement input, int? count, List<MotionIssue> issues)
    {
        var found = new Dictionary<int, Change>();
        if (!input.TryGetProperty("except", out var except)) return found;
        if (except.ValueKind != JsonValueKind.Array)
        {
            issues.Add(new("pattern.type", "/except", "except é uma lista de cópias diferentes: [{ \"index\": 4, \"hidden\": true }]."));
            return found;
        }

        var k = 0;
        foreach (var item in except.EnumerateArray())
        {
            var path = Invariant($"/except/{k++}");
            if (item.ValueKind != JsonValueKind.Object)
            {
                issues.Add(new("pattern.type", path, "Cada exceção é um objeto: { \"index\": 4, \"hidden\": true }."));
                continue;
            }

            UnknownKeys(item, ExceptKeys, path, issues);
            var index = (int?)Number(item, "index", path, value => MotionFields.IsIndex(value) && value < (count ?? MaxCopies),
                "index é a cópia que muda: um número inteiro, de 0 até count menos 1.", issues, "pattern.except");
            if (index is { } again && found.ContainsKey(again)) issues.Add(new("pattern.except", path + "/index", Invariant($"A cópia {again} já tem uma exceção: junte as duas.")));
            if (item.EnumerateObject().Count() < 2) issues.Add(new("pattern.except", path, "Esta exceção não muda nada: diga o que a cópia tem de diferente."));
            double? Take(string key, Func<double, bool> good, string message) => item.TryGetProperty(key, out _) ? Number(item, key, path, good, message, issues) : null;
            var x = Take("x", Reachable, Invariant($"x é o lugar da cópia na tela, em pixels: de -{Far} a {Far}."));
            var y = Take("y", Reachable, Invariant($"y é o lugar da cópia na tela, em pixels: de -{Far} a {Far}."));
            Take("scale", value => value is >= MinScale and <= MaxScale, Invariant($"scale é o tamanho da cópia: de {MinScale} a {MaxScale}."));
            Take("rotation", value => value is >= -3600 and <= 3600, "rotation é o giro da cópia, em graus: de -3600 a 3600.");
            var delay = Take("delay", value => MotionFields.IsIndex(value) && value <= MaxFrames, Invariant($"delay é o atraso da cópia: um número inteiro de quadros, de 0 a {MaxFrames}."));
            var hidden = Flag(item, "hidden", path, "hidden é true (a cópia não aparece) ou false.", issues);
            if (index is { } at) found[at] = new(x, y, (int?)delay, hidden);
        }

        return found;
    }

    private static string? KindOf(JsonElement input, Dictionary<string, string[]> kinds, string path, string code, string what, List<MotionIssue> issues)
    {
        if (input.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("pattern.type", path, $"{what}: um objeto com kind ({string.Join(", ", kinds.Keys)})."));
            return null;
        }

        if (Get(input, "kind") is { ValueKind: JsonValueKind.String } written && kinds.TryGetValue(written.GetString()!, out var allowed))
        {
            UnknownKeys(input, allowed, path, issues);
            return written.GetString();
        }

        issues.Add(new(code, path + "/kind", $"{what}: {string.Join(", ", kinds.Keys)}."));
        return null;
    }

    private static Point? ReadPoint(JsonElement input, string path, List<MotionIssue> issues)
    {
        if (input.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("pattern.type", path, "Falta um lugar da tela: { \"x\": 540, \"y\": 960 }."));
            return null;
        }

        UnknownKeys(input, ["x", "y"], path, issues);
        return ReadCoordinates(input, path, issues);
    }

    private static Point? ReadCoordinates(JsonElement input, string path, List<MotionIssue> issues)
    {
        double? Read(string key) => Number(input, key, path, Reachable, Invariant($"Falta {key}, em pixels: um número de -{Far} a {Far}."), issues);
        var (x, y) = (Read("x"), Read("y"));
        return x is { } goodX && y is { } goodY ? new(goodX, goodY) : null;
    }

    private static bool Reachable(double value) => value is >= -Far and <= Far;

    private static double? Pixels(JsonElement obj, string key, string what, string path, List<MotionIssue> issues) =>
        Number(obj, key, path, Reachable, Invariant($"{key} é {what}, em pixels: um número de -{Far} a {Far}."), issues);

    private static double? Degrees(JsonElement obj, string key, string what, string path, List<MotionIssue> issues) =>
        Number(obj, key, path, value => value is >= -360 and <= 360, $"{key} é {what}, em graus: de -360 a 360.", issues);

    private static bool Flag(JsonElement obj, string key, string path, string message, List<MotionIssue> issues)
    {
        var value = Get(obj, key);
        if (value.ValueKind is not (JsonValueKind.Undefined or JsonValueKind.True or JsonValueKind.False)) issues.Add(new("pattern.type", $"{path}/{key}", message));
        return value.ValueKind == JsonValueKind.True;
    }

    private static double? Number(JsonElement obj, string key, string path, Func<double, bool> good, string message, List<MotionIssue> issues, string code = "pattern.value") =>
        MotionFields.Number(obj, key, path, good, code, message, issues);

    private static JsonElement Get(JsonElement obj, string key) => obj.TryGetProperty(key, out var value) ? value : default;

    private static void UnknownKeys(JsonElement obj, string[] allowed, string path, List<MotionIssue> issues) =>
        MotionFields.UnknownKeys(obj, allowed, path, issues, "pattern.unknown_key");

    private readonly record struct Point(double X, double Y);

    private sealed record Change(double? X, double? Y, int? Delay, bool Hidden);

    /// <summary><c>Order</c> is null when all of them play together.</summary>
    private sealed record Time(int Frames, string? Order, int? Cycle, int From);

    private abstract record Place;

    private sealed record Line(Point From, Point To) : Place;

    private sealed record Grid(int Columns, double GapX, double GapY, Point Center) : Place;

    private sealed record Circle(Point Center, double Radius, double Start, double Arc) : Place;

    private sealed record Scatter(Point Corner, double Width, double Height, double Jitter) : Place;

    private sealed record Walk(MotionPath Path) : Place;
}
