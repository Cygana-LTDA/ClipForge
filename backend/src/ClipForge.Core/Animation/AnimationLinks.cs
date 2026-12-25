using ClipForge.Core.Motion;

namespace ClipForge.Core.Animation;

/// <param name="Path">Pointer of the value.</param>
/// <param name="Owner">Pointer of the layer it is in.</param>
internal sealed record AnimationLinkUse(string Path, string Owner, MotionLinkSource Source);

/// <summary>
/// The links to another layer (<see cref="MotionLink"/>) of a layers scene: what they name, and circles. Where a layer is depends
/// on the layers that carry it, so links and hosting make one graph (docs/index.html#animacao-vinculo). Twin of
/// <c>animation/src/validate/links.ts</c>, tested by the shared document fixtures.
/// </summary>
internal static class AnimationLinks
{
    /// <summary>What says where each of these puts the layers it carries. Another host draws them in a place the document does not tell.</summary>
    private static readonly Dictionary<string, string[]> Carriers = new(StringComparer.Ordinal)
    {
        ["motion.move"] = ["x", "y", "scale", "rotation"],
        ["motion.path"] = ["progress"],
        ["map.route"] = ["progress"],
    };

    private sealed record Carrier(AnimationHostingLayer Host, AnimationHostingLayer Child)
    {
        /// <summary>What carries both changes nothing between them. In a queue each layer has its own place.</summary>
        public bool IsSame(Carrier other) => ReferenceEquals(Host, other.Host) && (Host.Element == "motion.move" || ReferenceEquals(Child, other.Child));
    }

    /// <param name="siblings">Every layer of the scene, good or not.</param>
    /// <param name="tracksOf">Animated values at the top of the props of an element.</param>
    public static IReadOnlyList<MotionIssue> Wrong(IReadOnlyList<AnimationLinkUse> uses, IReadOnlyList<AnimationHostingLayer> layers,
        IReadOnlySet<string> siblings, Func<AnimationHostingLayer, IReadOnlyList<string>> tracksOf)
    {
        var wrong = new List<MotionIssue>();
        // Values, as pointers, that a link depends on.
        var needs = new Dictionary<string, string[]>(StringComparer.Ordinal);
        foreach (var (path, owner, source) in uses)
        {
            var id = source.Of.ToLowerInvariant();
            var target = layers.FirstOrDefault(layer => layer.Id == id);
            var viewer = layers.FirstOrDefault(layer => layer.Path == owner);
            if (id == viewer?.Id || !siblings.Contains(id))
            {
                wrong.Add(new("track.link", path + "/of", $"\"{source.Of}\" não é o id de outra camada desta cena."));
                continue;
            }

            // The error of that layer explains it.
            if (target is null || viewer is null) continue;
            if (source.Kind == MotionLinkSource.OtherValue)
            {
                var names = tracksOf(target);
                if (names.Contains(source.Prop!)) needs[path] = [$"{target.Path}/props/{source.Prop}"];
                else wrong.Add(new("track.link", path + "/prop", $"\"{source.Prop}\" não é um valor animado de {target.Element}. {(names.Count > 0 ? $"Os que existem: {string.Join(", ", names)}." : "Ele não tem nenhum.")}"));
                continue;
            }

            var own = CarriersOf(layers, target);
            if (target.Element == "motion.move") own.Insert(0, new(target, target));
            var theirs = CarriersOf(layers, viewer);
            var between = own.Where(one => !theirs.Exists(one.IsSame)).Concat(theirs.Where(one => !own.Exists(one.IsSame))).ToArray();
            if (between.FirstOrDefault(carrier => !Carriers.ContainsKey(carrier.Host.Element)) is { } unknown)
            {
                wrong.Add(new("track.link", path + "/of", $"Não dá para saber onde está uma camada desenhada dentro de {unknown.Host.Element}. Siga a camada que o leva, ou tire a camada de lá."));
            }
            else
            {
                needs[path] = [.. between.SelectMany(carrier => Carriers[carrier.Host.Element].Select(prop => $"{carrier.Host.Path}/props/{prop}"))];
            }
        }

        foreach (var use in uses)
        {
            var reached = new HashSet<string>(StringComparer.Ordinal);
            var pending = new Stack<string>(needs.GetValueOrDefault(use.Path, []));
            while (pending.TryPop(out var next))
            {
                if (!reached.Add(next)) continue;
                foreach (var further in needs.GetValueOrDefault(next, [])) pending.Push(further);
            }

            if (reached.Contains(use.Path))
            {
                wrong.Add(new("track.link_circle", use.Path + "/of", "Este valor acaba dependendo dele mesmo: o que ele segue, ou quem leva essa camada, segue ele de volta."));
            }
        }

        return wrong;
    }

    /// <summary>Everything that carries a layer at some time, from the inside out.</summary>
    private static List<Carrier> CarriersOf(IReadOnlyList<AnimationHostingLayer> layers, AnimationHostingLayer layer)
    {
        var found = new List<Carrier>();
        var pending = new Queue<AnimationHostingLayer>([layer]);
        while (pending.TryDequeue(out var child))
        {
            foreach (var host in layers)
            {
                if (!host.Refs.Any(reference => reference.Target == child.Id) ||
                    found.Exists(carrier => ReferenceEquals(carrier.Host, host) && ReferenceEquals(carrier.Child, child)))
                {
                    continue;
                }

                found.Add(new(host, child));
                pending.Enqueue(host);
            }
        }

        return found;
    }
}
