using System.Text.Json;

namespace ClipForge.Core.Animation;

/// <summary>
/// A shot of a room that does not say when it starts, told before the render (docs/index.html#animacao-validacao): from the
/// version that takes <c>at</c> or <c>atWord</c> on, the schema asks for neither, and only the first shot may go without
/// both (it starts at frame 0). The render refuses the others in its first frame. TypeScript twin:
/// animation/src/validate/shots.ts.
/// </summary>
internal static class AnimationShotCheck
{
    /// <summary>Indexes of the shots without a start; what the schema refuses is skipped here, it has its own error.</summary>
    internal static IEnumerable<int> WithoutStart(AnimationCatalogEntry entry, JsonElement props)
    {
        if (!entry.Props.TryGetValue("shots", out var schema) || schema.Of?.Fields is not { } fields ||
            !fields.TryGetValue("at", out var at) || at.Required || !fields.ContainsKey("atWord") ||
            props.ValueKind != JsonValueKind.Object || !props.TryGetProperty("shots", out var shots) || shots.ValueKind != JsonValueKind.Array)
        {
            yield break;
        }

        var index = 0;
        foreach (var shot in shots.EnumerateArray())
        {
            if (index > 0 && shot.ValueKind == JsonValueKind.Object && !shot.TryGetProperty("at", out _) && !shot.TryGetProperty("atWord", out _))
            {
                yield return index;
            }

            index++;
        }
    }
}
