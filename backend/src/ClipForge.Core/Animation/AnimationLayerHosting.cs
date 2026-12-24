namespace ClipForge.Core.Animation;

/// <summary>One <c>layerRef</c> prop of a layers scene: where it is and the lowercase id of the layer it names.</summary>
internal sealed record AnimationLayerRefUse(string Path, string Target);

internal sealed record AnimationHostingLayer(string Id, string Element, int StartFrame, int EndFrame, IReadOnlyList<AnimationLayerRefUse> Refs);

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
    private static readonly string[] GroundRefusingHosts = ["motion.move"];

    /// <summary>The refs of those hosts that name a ground. Twin of <c>hostedGrounds</c>.</summary>
    public static IEnumerable<AnimationLayerRefUse> Grounds(IReadOnlyList<AnimationHostingLayer> layers)
    {
        var grounds = layers.Where(layer => GroundElements.Contains(layer.Element)).Select(layer => layer.Id).ToHashSet();
        return layers.Where(layer => GroundRefusingHosts.Contains(layer.Element))
            .SelectMany(layer => layer.Refs.Where(reference => grounds.Contains(reference.Target)));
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
