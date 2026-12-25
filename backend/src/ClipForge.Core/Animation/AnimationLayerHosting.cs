using System.Text.Json;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Animation;

/// <summary>One <c>layerRef</c> prop of a layers scene: where it is and the lowercase id of the layer it names.</summary>
internal sealed record AnimationLayerRefUse(string Path, string Target);

internal sealed record AnimationHostingLayer(string Id, string Element, int Version, int StartFrame, int EndFrame, IReadOnlyList<AnimationLayerRefUse> Refs, string Path, JsonElement Props);

/// <summary>
/// The refs that close a circle of layers on screen at the same frame, where each one would be drawn inside the other and
/// none on the frame (docs/index.html#animacao-validacao). The same circle at different times is a valid document: a
/// layer is hosted only while its host is on screen. Each circle is reported at its first layer. Twin of
/// <c>animation/src/validate/layer-hosting.ts</c>, tested by the shared document fixtures.
/// </summary>
internal static class AnimationLayerHosting
{
    /// <summary>Elements that give the scene its inks; hosted, they stop doing it and the other texts change color.</summary>
    internal static readonly string[] GroundElements = ["texture.brand-ground"];

    /// <summary>Hosts that refuse a ground. The older ones accept it, and a saved document may do it.</summary>
    private static readonly string[] GroundRefusingHosts = ["motion.move", "motion.path", "map.route"];

    /// <summary>The refs of those hosts that name a ground. Twin of <c>hostedGrounds</c>.</summary>
    public static IEnumerable<AnimationLayerRefUse> Grounds(IReadOnlyList<AnimationHostingLayer> layers)
    {
        var grounds = layers.Where(layer => GroundElements.Contains(layer.Element)).Select(layer => layer.Id).ToHashSet();
        return layers.Where(layer => GroundRefusingHosts.Contains(layer.Element))
            .SelectMany(layer => layer.Refs.Where(reference => grounds.Contains(reference.Target)));
    }

    /// <summary>What <c>motion.move</c> may squash on the beats of a bounce: icons, drawn as one thing.</summary>
    internal static readonly string[] SquashElements = ["diagram.icon-draw", "data.ghost-icon"];

    /// <summary>Every <c>squash</c> that cannot be done, with what it lacks. Twin of <c>wrongSquashes</c>.</summary>
    public static IEnumerable<(string Path, string[] Lacks)> Squashes(IReadOnlyList<AnimationHostingLayer> layers) =>
        from layer in layers
        where layer.Element == "motion.move" && Number(layer.Props, "squash") > 0
        let content = layers.FirstOrDefault(other => other.Id == layer.Refs.FirstOrDefault()?.Target)?.Element
        let lacks = new[]
        {
            layer.Refs.Count > 1 ? "content tenha uma camada só" : null,
            content is null || SquashElements.Contains(content) ? null : $"content seja um ícone ({string.Join(" ou ", SquashElements)})",
            Bounces(layer.Props) ? null : "y tenha um trecho com a curva bounce, sem repetição",
            Number(layer.Props, "pivotY") is null ? "pivotY fique na base do ícone" : null,
        }.OfType<string>().ToArray()
        where lacks.Length > 0
        select ($"{layer.Path}/props/squash", lacks);

    private static double? Number(JsonElement props, string name) =>
        props.ValueKind == JsonValueKind.Object && props.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.Number ? value.GetDouble() : null;

    private static bool Bounces(JsonElement props) =>
        props.TryGetProperty("y", out var y) && y.ValueKind == JsonValueKind.Object && !y.TryGetProperty("repeat", out _)
        && y.TryGetProperty("points", out var points) && points.ValueKind == JsonValueKind.Array
        && points.EnumerateArray().SkipLast(1).Any(point => point.ValueKind == JsonValueKind.Object && point.TryGetProperty("curve", out var curve)
            && curve.ValueKind == JsonValueKind.String && curve.GetString()!.StartsWith("bounce(", StringComparison.Ordinal));

    /// <summary>What <c>motion.pattern</c> may repeat, at any depth; the reasons are beside its twin in TypeScript.</summary>
    internal static readonly string[] RepeatableElements =
    [
        "basic.block", "basic.text", "data.ghost-icon", "data.pagination-dots", "data.progress-ring", "data.stat-card", "diagram.arrow",
        "diagram.bit-boxes", "diagram.curved-arrow", "diagram.icon-draw", "diagram.line-draw", "label.chip", "label.speed-badge",
        "media.image", "motion.move", "text.number-badge", "text.pill",
    ];

    /// <summary>What only the scene tells about a pattern. Twin of <c>wrongPatterns</c>.</summary>
    public static IEnumerable<(string Code, string Path, string Message)> WrongPatterns(IReadOnlyList<AnimationHostingLayer> layers)
    {
        var copies = 0;
        foreach (var layer in layers.Where(layer => layer.Element == "motion.pattern"))
        {
            var target = layer.Refs.FirstOrDefault();
            var inside = new HashSet<AnimationHostingLayer>(ReferenceEqualityComparer.Instance);
            var pending = new Stack<AnimationHostingLayer>(layers.Where(other => other.Id == target?.Target));
            while (pending.TryPop(out var next))
            {
                if (!inside.Add(next)) continue;
                foreach (var inner in layers.Where(other => next.Refs.Any(reference => reference.Target == other.Id))) pending.Push(inner);
            }

            // In the order of the scene, whatever the way to each one.
            if (layers.FirstOrDefault(other => inside.Contains(other) && !RepeatableElements.Contains(other.Element)) is { } refused)
            {
                yield return ("pattern.content", target!.Path, $"{refused.Element} não pode ser repetido. O que pode: {string.Join(", ", RepeatableElements)}.");
            }

            var rule = layer.Props.ValueKind == JsonValueKind.Object && layer.Props.TryGetProperty("rule", out var written) ? written : default;
            if (MotionPattern.Resolve(rule).Pattern is not { } pattern) continue;
            copies += pattern.Copies.Count;
            if (copies > MotionPattern.MaxCopies)
            {
                yield return ("pattern.count", $"{layer.Path}/props/rule/count", $"A cena passa de {MotionPattern.MaxCopies} cópias, somando os padrões dela ({copies}).");
            }

            if (layers.FirstOrDefault(other => other.Id == target?.Target) is not { } content) continue;
            var frames = content.EndFrame - content.StartFrame;
            var latest = pattern.Copies.Max(copy => copy.Hidden ? 0 : copy.Delay);
            var end = pattern.From + pattern.Cycle;
            if (end > frames)
            {
                yield return ("pattern.time", $"{layer.Path}/props/rule/time/cycle", $"A volta usa a camada que se repete até o quadro {end}, e ela dura só {frames}.");
            }
            else if (end is null && latest >= frames)
            {
                yield return ("pattern.time", $"{layer.Path}/props/rule",
                    $"A última cópia atrasa {latest} quadros, e a camada que se repete dura {frames}: diminua o atraso ou aumente a duração dela.");
            }
        }
    }

    /// <summary>Hosts that draw several layers as one. By version: the ones that hold a single layer keep accepting what they did.</summary>
    private static bool IsGroup(AnimationHostingLayer layer) => layer.Element == "motion.pattern" || (layer.Element == "motion.move" && layer.Version >= 3);

    /// <summary>
    /// What a layer inside a group cannot do, at any depth: play outside the time of its host, where it would jump to its own
    /// place, or have a second host. <c>Owner</c> is the first host when that is the problem. Twin of <c>wrongMembers</c>.
    /// </summary>
    public static IEnumerable<(AnimationLayerRefUse Ref, AnimationHostingLayer Child, AnimationHostingLayer Host, AnimationHostingLayer? Owner)> WrongMembers(
        IReadOnlyList<AnimationHostingLayer> layers)
    {
        var byId = new Dictionary<string, AnimationHostingLayer>();
        foreach (var layer in layers) byId[layer.Id] = layer;
        var inGroup = new HashSet<AnimationHostingLayer>(ReferenceEqualityComparer.Instance);
        var pending = new Stack<AnimationHostingLayer>(layers.Where(IsGroup));
        while (pending.TryPop(out var host))
        {
            if (!inGroup.Add(host)) continue;
            foreach (var reference in host.Refs)
            {
                if (byId.TryGetValue(reference.Target, out var inner)) pending.Push(inner);
            }
        }

        var members = inGroup.SelectMany(host => host.Refs).Select(reference => reference.Target).ToHashSet();
        var owners = new Dictionary<string, AnimationHostingLayer>();
        foreach (var host in layers)
        {
            foreach (var reference in host.Refs)
            {
                if (!members.Contains(reference.Target) || !byId.TryGetValue(reference.Target, out var child)) continue;
                // The queue of a motion.path may name a layer again: it walks twice.
                if (!owners.TryAdd(reference.Target, host) && (!ReferenceEquals(owners[reference.Target], host) || IsGroup(host)))
                {
                    yield return (reference, child, host, owners[reference.Target]);
                }
                else if (child.StartFrame < host.StartFrame || child.EndFrame > host.EndFrame)
                {
                    yield return (reference, child, host, null);
                }
            }
        }
    }

    public static IReadOnlyCollection<AnimationLayerRefUse> Cycles(IReadOnlyList<AnimationHostingLayer> layers)
    {
        var cycles = new HashSet<AnimationLayerRefUse>(ReferenceEqualityComparer.Instance);
        // The set of layers on screen only grows at the start of one of them.
        foreach (var frame in layers.Select(layer => layer.StartFrame).Distinct())
        {
            bool Visible(int index) => layers[index].StartFrame <= frame && frame < layers[index].EndFrame;
            int IndexOf(string id) => Enumerable.Range(0, layers.Count).Where(index => Visible(index) && layers[index].Id == id).FirstOrDefault(-1);
            for (var first = 0; first < layers.Count; first++)
            {
                if (!Visible(first)) continue;
                foreach (var reference in layers[first].Refs)
                {
                    var reached = new HashSet<int>();
                    var pending = new Stack<int>([IndexOf(reference.Target)]);
                    while (pending.TryPop(out var next))
                    {
                        // A lower index means the circle has an earlier layer, which reports it.
                        if (next < first || !reached.Add(next) || next == first) continue;
                        foreach (var inner in layers[next].Refs) pending.Push(IndexOf(inner.Target));
                    }

                    if (reached.Contains(first)) cycles.Add(reference);
                }
            }
        }

        return cycles;
    }
}
