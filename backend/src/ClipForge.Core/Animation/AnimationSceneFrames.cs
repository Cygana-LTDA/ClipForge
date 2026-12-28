using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>
/// Intra-scene frame props (F5): integer template props that name a frame counted from the start of the scene (an
/// entrance, a reveal, a stamp). A value at or past the scene's last frame means the thing never appears, which the
/// prop schema cannot see because it does not know the scene length; the validator reports
/// <see cref="AnimationIssueCodes.FrameBeyondScene"/> instead of letting the scene silently drop its payoff.
/// </summary>
/// <remarks>
/// Twin of <c>animation/src/validate/scene-frames.ts</c>: same list per template version, same walk order, same
/// rule (only values that passed their own schema are checked; defaults count). The shared fixtures under
/// <c>animation/fixtures/documents/</c> with context <c>templates.context.json</c> keep both in step. A pattern is a
/// JSON pointer relative to the scene props where <c>*</c> matches every list item.
/// </remarks>
public static class AnimationSceneFrames
{
    public static readonly IReadOnlyDictionary<string, IReadOnlyList<string>> Props = new Dictionary<string, IReadOnlyList<string>>
    {
        ["story.hook-reveal@1"] = ["revealAt"],
        ["story.hook-reveal@2"] = ["revealAt"],
        ["story.hook-reveal@3"] = ["revealAt"],
        ["story.hook-reveal@4"] = ["revealAt"],
        ["story.myth-truth@1"] = ["stampAt"],
        ["story.myth-truth@2"] = ["stampAt"],
        ["story.myth-truth@3"] = ["stampAt"],
        ["story.myth-truth@4"] = ["stampAt"],
        ["curiosity.scene@1"] = ["titleBand/at", "labels/*/at", "arrows/*/at", "speedBadge/at", "cta/at"],
        ["curiosity.scene@2"] = ["titleBand/at", "labels/*/at", "arrows/*/at", "speedBadge/at", "cta/at"],
        ["curiosity.scene@3"] = ["titleBand/at", "labels/*/at", "arrows/*/at", "speedBadge/at", "cta/at"],
        ["curiosity.scene@4"] = ["titleBand/at", "labels/*/at", "arrows/*/at", "speedBadge/at", "cta/at"],
        ["dev-board.scene@1"] = ["steps/*/from"],
        ["dev-board.scene@2"] = ["steps/*/from"],
        ["dev-board.scene@3"] = ["steps/*/from"],
        ["dev-board.scene@4"] = ["steps/*/from"],
    };

    /// <summary>Values of the entry's scene-frame props that are at or after <paramref name="durationFrames"/>, with their pointer relative to the props.</summary>
    public static IReadOnlyList<(string Pointer, long Value)> BeyondScene(AnimationCatalogEntry entry, JsonObject props, int durationFrames)
    {
        ArgumentNullException.ThrowIfNull(entry);
        ArgumentNullException.ThrowIfNull(props);
        var hits = new List<(string, long)>();
        if (!Props.TryGetValue(entry.Id + "@" + entry.Version, out var patterns)) return hits;
        foreach (var pattern in patterns)
        {
            var segments = pattern.Split('/');
            var first = segments[0];
            if (!props.TryGetPropertyValue(first, out var value) || !entry.Props.TryGetValue(first, out var schema)) continue;
            Walk(value, schema, segments, 1, "/" + first, durationFrames, hits);
        }
        return hits;
    }

    private static void Walk(JsonNode? value, AnimationPropSchema? schema, string[] segments, int depth, string pointer, int durationFrames,
        List<(string, long)> hits)
    {
        if (schema is null) return;
        if (depth == segments.Length)
        {
            if (schema.Type != AnimationPropSchema.Integer || value is not JsonValue leaf || !TryInteger(leaf, out var number)) return;
            if (number < schema.Min || number > schema.Max) return;
            if (number >= durationFrames) hits.Add((pointer, number));
            return;
        }

        var segment = segments[depth];
        if (segment == "*")
        {
            if (schema.Type != AnimationPropSchema.List || value is not JsonArray items) return;
            for (var i = 0; i < items.Count; i++) Walk(items[i], schema.Of, segments, depth + 1, pointer + "/" + i, durationFrames, hits);
            return;
        }

        if (schema.Type != AnimationPropSchema.Object || value is not JsonObject record || schema.Fields is null) return;
        if (!record.TryGetPropertyValue(segment, out var next) || !schema.Fields.TryGetValue(segment, out var nextSchema)) return;
        Walk(next, nextSchema, segments, depth + 1, pointer + "/" + segment, durationFrames, hits);
    }

    private static bool TryInteger(JsonValue leaf, out long number)
    {
        if (leaf.TryGetValue(out long whole)) { number = whole; return true; }
        if (leaf.TryGetValue(out int small)) { number = small; return true; }
        if (leaf.TryGetValue(out double real) && Math.Floor(real) == real && Math.Abs(real) < 9e15) { number = (long)real; return true; }
        number = 0;
        return false;
    }
}
