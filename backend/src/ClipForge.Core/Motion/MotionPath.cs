using System.Text.Json;
using System.Text.RegularExpressions;
using static System.FormattableString;

namespace ClipForge.Core.Motion;

/// <summary><c>Path</c> is null when there is an issue.</summary>
public sealed record MotionPathResult(MotionPath? Path, IReadOnlyList<MotionIssue> Issues);

/// <summary>
/// Path: a line drawn by nodes, walked by LENGTH. Twin of animation/src/time/path.ts, with the same shared fixture, codes,
/// paths and arithmetic: only + - * / and square root, because hypot and the trigonometry differ from one engine to another.
/// Each stretch becomes 128 straight pieces with the distance added up. The handles of a node are relative to it; a missing
/// one comes from the neighbours (centripetal Catmull-Rom); a corner has none.
/// The Core only needs it to check the document: the drawing is made by the animation package.
/// </summary>
public sealed partial class MotionPath
{
    public const int MaxNodes = 32;
    public const int Samples = 128;
    public const double MaxCoordinate = 10_000;

    private static readonly string[] PathKeys = ["closed", "nodes"];
    private static readonly string[] NodeKeys = ["id", "x", "y", "in", "out", "corner"];

    private readonly List<Place> points;
    private readonly List<double> lengths = [0];
    private readonly List<(string? Id, double Length)> starts = [];

    private MotionPath(IReadOnlyList<Node> nodes, bool closed)
    {
        Closed = closed;
        points = [nodes[0].At];
        starts.Add((nodes[0].Id, 0));
        var stretches = closed ? nodes.Count : nodes.Count - 1;
        for (var i = 0; i < stretches; i++)
        {
            var (c1, c2) = Controls(nodes, i, closed);
            var (a, b) = (nodes[i].At, nodes[(i + 1) % nodes.Count].At);
            for (var k = 1; k <= Samples; k++)
            {
                var t = (double)k / Samples;
                Push(new(Along(a.X, c1.X, c2.X, b.X, t), Along(a.Y, c1.Y, c2.Y, b.Y, t)));
            }

            if (i + 1 < nodes.Count) starts.Add((nodes[i + 1].Id, lengths[^1]));
        }
    }

    public bool Closed { get; }

    public double Total => lengths[^1];

    /// <summary>Distance from the start to each node, in the order written.</summary>
    public IReadOnlyList<(string? Id, double Length)> Nodes => starts;

    /// <summary>Reads a path. Reports every problem at once; nothing is repaired.</summary>
    public static MotionPathResult Resolve(JsonElement input)
    {
        var issues = new List<MotionIssue>();
        if (input.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("path.type", "", "O caminho é um objeto: { \"nodes\": [{ \"x\": 120, \"y\": 900 }, … ] }."));
            return new(null, issues);
        }

        UnknownKeys(input, PathKeys, "", issues);
        var closed = input.TryGetProperty("closed", out var closedElement) && closedElement.ValueKind == JsonValueKind.True;
        if (closedElement.ValueKind is not (JsonValueKind.Undefined or JsonValueKind.True or JsonValueKind.False))
        {
            issues.Add(new("path.type", "/closed", "closed é true (volta ao começo) ou false."));
        }

        var nodes = ReadNodes(input.TryGetProperty("nodes", out var nodesElement) ? nodesElement : default, closed, issues);
        return new(nodes is not null && issues.Count == 0 ? new MotionPath(nodes, closed) : null, issues);
    }

    /// <summary>Where a node is, from 0 to 1 of the length: what <c>node</c> means in a point of <c>progress</c>.</summary>
    public double? NodeShare(string id)
    {
        foreach (var node in starts)
        {
            if (node.Id == id) return node.Length / Total;
        }

        return null;
    }

    /// <summary>The place at a distance from the start. A closed path goes round; an open one goes straight on beyond its ends.</summary>
    public (double X, double Y) At(double length)
    {
        var s = Closed ? length - Total * Math.Floor(length / Total) : length;
        // The first and the last piece also serve what is beyond them.
        var i = 0;
        var above = points.Count - 1;
        while (above - i > 1)
        {
            var middle = (i + above) / 2;
            if (lengths[middle] <= s) i = middle;
            else above = middle;
        }

        var f = (s - lengths[i]) / (lengths[i + 1] - lengths[i]);
        return (points[i].X + f * (points[i + 1].X - points[i].X), points[i].Y + f * (points[i + 1].Y - points[i].Y));
    }

    private static List<Node>? ReadNodes(JsonElement input, bool closed, List<MotionIssue> issues)
    {
        if (input.ValueKind != JsonValueKind.Array)
        {
            issues.Add(new("path.type", "/nodes", "nodes é uma lista de nós: [{ \"x\": 120, \"y\": 900 }, … ]."));
            return null;
        }

        var least = closed ? 3 : 2;
        var count = input.GetArrayLength();
        if (count < least || count > MaxNodes)
        {
            issues.Add(new("path.count", "/nodes", Invariant($"O caminho {(closed ? "fechado" : "aberto")} tem {count} nós; o aceito é de {least} a {MaxNodes}.")));
            return null;
        }

        var nodes = input.EnumerateArray().Select((node, i) => ReadNode(node, Invariant($"/nodes/{i}"), issues)).ToArray();
        var ids = new HashSet<string>(StringComparer.Ordinal);
        for (var i = 0; i < count; i++)
        {
            if (nodes[i]?.Id is { } id && !ids.Add(id))
            {
                issues.Add(new("path.id", Invariant($"/nodes/{i}/id"), $"O id \"{id}\" já é de outro nó deste caminho."));
            }

            var before = i > 0 ? nodes[i - 1] : closed ? nodes[^1] : null;
            if (nodes[i] is { } node && before is not null && node.At == before.At)
            {
                issues.Add(new("path.same_point", Invariant($"/nodes/{i}"), i > 0
                    ? "Este nó está no mesmo lugar do anterior: tire um dos dois."
                    : "O primeiro nó está no mesmo lugar do último: um caminho fechado já volta ao começo. Tire o último."));
            }
        }

        return nodes.Any(node => node is null) ? null : nodes.Select(node => node!).ToList();
    }

    /// <summary>Null when it has no place.</summary>
    private static Node? ReadNode(JsonElement input, string path, List<MotionIssue> issues)
    {
        if (input.ValueKind != JsonValueKind.Object)
        {
            issues.Add(new("path.type", path, "Cada nó é um objeto: { \"x\": 120, \"y\": 900 }."));
            return null;
        }

        UnknownKeys(input, NodeKeys, path, issues);
        string? id = null;
        if (input.TryGetProperty("id", out var idElement))
        {
            id = idElement.ValueKind == JsonValueKind.String ? idElement.GetString() : null;
            if (id is null || !NodeId().IsMatch(id))
            {
                issues.Add(new("path.id", path + "/id", "O id de um nó tem de 1 a 48 letras minúsculas, números e hífens, e começa por letra."));
            }
        }

        var x = Coordinate(input.TryGetProperty("x", out var xElement) ? xElement : default, path + "/x", issues);
        var y = Coordinate(input.TryGetProperty("y", out var yElement) ? yElement : default, path + "/y", issues);
        var corner = input.TryGetProperty("corner", out var cornerElement) && cornerElement.ValueKind == JsonValueKind.True;
        if (cornerElement.ValueKind is not (JsonValueKind.Undefined or JsonValueKind.True or JsonValueKind.False))
        {
            issues.Add(new("path.type", path + "/corner", "corner é true (canto) ou false."));
        }

        var into = ReadHandle(input, "in", corner, path, issues);
        var outOf = ReadHandle(input, "out", corner, path, issues);
        return x is { } goodX && y is { } goodY ? new(id, new(goodX, goodY), into, outOf) : null;
    }

    private static Place? ReadHandle(JsonElement node, string key, bool corner, string path, List<MotionIssue> issues)
    {
        if (!node.TryGetProperty(key, out var pair)) return corner ? new Place(0, 0) : null;
        path = $"{path}/{key}";
        if (corner) issues.Add(new("path.handle", path, $"Um canto não tem puxador: tire {key} ou corner."));
        if (pair.ValueKind != JsonValueKind.Array || pair.GetArrayLength() != 2)
        {
            issues.Add(new("path.handle", path, $"{key} é um par [x, y] em pixels, contado do nó."));
            return null;
        }

        var dx = Coordinate(pair[0], path + "/0", issues);
        var dy = Coordinate(pair[1], path + "/1", issues);
        return dx is { } goodX && dy is { } goodY ? new Place(goodX, goodY) : null;
    }

    private static double? Coordinate(JsonElement element, string path, List<MotionIssue> issues)
    {
        if (MotionFields.TryFinite(element, out var value) && value is >= -MaxCoordinate and <= MaxCoordinate) return value;
        if (element.ValueKind == JsonValueKind.Number && !MotionFields.TryFinite(element, out _)) MotionFields.NotFinite(path, issues);
        else issues.Add(new("path.value", path, "Falta um número em pixels, entre -10000 e 10000."));
        return null;
    }

    private static void UnknownKeys(JsonElement obj, string[] allowed, string path, List<MotionIssue> issues)
    {
        foreach (var property in obj.EnumerateObject())
        {
            if (allowed.Contains(property.Name, StringComparer.Ordinal)) continue;
            var pointer = property.Name.Replace("~", "~0", StringComparison.Ordinal).Replace("/", "~1", StringComparison.Ordinal);
            issues.Add(new("path.unknown_key", $"{path}/{pointer}", $"A propriedade «{property.Name}» não existe aqui. Use {string.Join(", ", allowed)}."));
        }
    }

    /// <summary>The two points that pull a stretch, in pixels.</summary>
    private static (Place, Place) Controls(IReadOnlyList<Node> nodes, int i, bool closed)
    {
        var n = nodes.Count;
        var (from, to) = (nodes[i], nodes[(i + 1) % n]);
        var (p1, p2) = (from.At, to.At);
        // An open end has no neighbour: the mirror of the other side of its stretch.
        var p0 = i > 0 ? nodes[i - 1].At : closed ? nodes[n - 1].At : new Place(2 * p1.X - p2.X, 2 * p1.Y - p2.Y);
        var p3 = i + 2 < n ? nodes[i + 2].At : closed ? nodes[(i + 2) % n].At : new Place(2 * p2.X - p1.X, 2 * p2.Y - p1.Y);
        var d1 = Math.Sqrt(Distance(p0, p1));
        var d2 = Math.Sqrt(Distance(p1, p2));
        var d3 = Math.Sqrt(Distance(p2, p3));
        return (
            from.Out is { } outOf ? new(p1.X + outOf.X, p1.Y + outOf.Y) : new(Mix(d1, d2, p2.X, p0.X, p1.X), Mix(d1, d2, p2.Y, p0.Y, p1.Y)),
            to.In is { } into ? new(p2.X + into.X, p2.Y + into.Y) : new(Mix(d3, d2, p1.X, p3.X, p2.X), Mix(d3, d2, p1.Y, p3.Y, p2.Y)));
    }

    private static double Mix(double near, double d2, double a, double b, double c) =>
        (near * near * a - d2 * d2 * b + (2 * near * near + 3 * near * d2 + d2 * d2) * c) / (3 * near * (near + d2));

    private static double Along(double p0, double p1, double p2, double p3, double t)
    {
        var u = 1 - t;
        return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3;
    }

    private static double Distance(Place a, Place b)
    {
        var dx = b.X - a.X;
        var dy = b.Y - a.Y;
        return Math.Sqrt(dx * dx + dy * dy);
    }

    /// <summary>A repeated point has no direction: it stays out.</summary>
    private void Push(Place point)
    {
        var step = Distance(points[^1], point);
        if (!(step > 0)) return;
        points.Add(point);
        lengths.Add(lengths[^1] + step);
    }

    [GeneratedRegex("^[a-z][a-z0-9-]{0,47}\\z", RegexOptions.CultureInvariant)]
    private static partial Regex NodeId();

    private readonly record struct Place(double X, double Y);

    /// <summary>The handles are relative to the node; null comes from the neighbours.</summary>
    private sealed record Node(string? Id, Place At, Place? In, Place? Out);
}
