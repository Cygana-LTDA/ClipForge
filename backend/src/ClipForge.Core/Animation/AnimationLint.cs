using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Animation;

/// <summary>
/// Layout lint of a composition (docs/index.html#animacao-lint): the frames the renderer's <c>lint</c> profile
/// measures, the codes it may report and the policy that turns its errors into a render gate. The measuring itself
/// happens in the browser (<c>animation/src/lint</c>); the Core only decides what is sampled and validates what comes
/// back, because the result is untrusted process output.
/// </summary>
public static partial class AnimationLint
{
    /// <summary>
    /// Every 10th frame (1/3 s): text that moves or changes (counters, axis labels, entrances) is caught within a
    /// third of a second, and a 25 s piece costs ~80 full-size captures. Flashes and stills do not depend on this:
    /// the motion pass visits every frame at quarter size.
    /// </summary>
    public const int SampleStride = 10;

    /// <summary>Bound of the issue list accepted from the renderer; the analyzer emits one issue per code, path and text.</summary>
    public const int MaxIssues = 2000;

    public static readonly IReadOnlyList<string> Codes =
    [
        "lint.safe_area.minimum", "lint.safe_area.conservative", "lint.safe_area.ad", "lint.text.too_small", "lint.stroke.too_thin", "lint.flash",
        "lint.contrast.low", "lint.contrast.near", "lint.text.overflow", "lint.static_segment", "lint.hook.empty_first_frame",
        // Static template check (F5, animation/src/templates/static-checks.ts): computed by the renderer from the props,
        // written to the same lint.json; a warning, so it never blocks the delivery.
        "template.dev_board.pen_over_text",
        // F6 (15/12/2026): critical text or caption drawn at 24–32 px; a warning (below 24 px is lint.text.too_small).
        "lint.text.small",
        // Text inside a Lottie is glyph shapes: the layout pass cannot measure it (animation/src/lint/lottie-text.ts).
        "lint.lottie.text_unmeasured",
        // What a scene transition hides (animation/src/lint/transition.ts), computed from the composition.
        "lint.transition.event_covered", "lint.transition.reading_time",
        // Two texts a dissolve adds over each other (animation/src/lint/transition-texts.ts).
        "lint.transition.texts_mixed",
        // A dark gradient the video turns into bands (animation/src/lint/dark-gradient.ts).
        "lint.gradient.banding",
        // Caption over a face, a text or something that moves, and its change of tone inside a sentence
        // (animation/src/lint/caption-objects.ts and caption-tone.ts).
        "lint.caption.object_overlap", "lint.caption.tone_mid_sentence", "lint.caption.keyword_contrast",
        // What goes wrong only on the horizontal screen (animation/src/lint/wide-screen.ts).
        "lint.picture.cropped", "lint.text.touching",
        // Text that a motion.move makes wobble more than a phone lets one read (animation/src/lint/text-wobble.ts).
        "lint.text.wobble",
        // One copy of a motion.pattern: other copies over its text, or never on the screen (animation/src/lint/pattern.ts).
        "lint.pattern.text_covered",
        "lint.pattern.copy_off_screen",
        // Within the flash limit and still bad for people sensitive to light (animation/src/lint/light.ts).
        "lint.flash.red", "lint.flash.sustained", "lint.flash.stripes",
    ];

    /// <summary>
    /// Sampled frames of the layout pass, ascending and unique: frame 0 (the hook rule needs it) and every
    /// <see cref="SampleStride"/>-th frame, the last frame, the start, middle and last frame of each scene, the first after its transition, and the
    /// first and last frame of each layer (entrances and exits are where text moves the most), and every point and turn of an
    /// animated value: where what it moves reaches farthest. Of one that repeats or wobbles, its lowest and highest frame.
    /// </summary>
    public static IReadOnlyList<int> SampleFrames(AnimationComposition composition)
    {
        ArgumentNullException.ThrowIfNull(composition);
        var last = composition.DurationFrames - 1;
        var frames = new SortedSet<int>();
        for (var frame = 0; frame <= last; frame += SampleStride) frames.Add(frame);
        frames.Add(last);
        foreach (var scene in composition.Scenes)
        {
            frames.Add(scene.StartFrame);
            frames.Add(scene.StartFrame + (scene.DurationFrames - 1) / 2);
            frames.Add(scene.EndFrame - 1);
            // First frame of the scene alone: the renderer measures nothing while it enters.
            if (scene.Transition.DurationFrames is { } entering) frames.Add(scene.StartFrame + entering);
            frames.UnionWith(TrackFrames(scene.Props, scene.StartFrame, scene.DurationFrames, composition, scene));
            foreach (var layer in scene.Layers ?? [])
            {
                frames.Add(scene.StartFrame + layer.StartFrame);
                frames.Add(scene.StartFrame + Math.Min(layer.EndFrame, scene.DurationFrames) - 1);
                frames.UnionWith(TrackFrames(layer.Props, scene.StartFrame + layer.StartFrame, layer.EndFrame - layer.StartFrame, composition, scene));
            }
        }
        return frames.Where(frame => frame >= 0 && frame <= last).ToArray();
    }

    /// <summary>
    /// Document frames of every animated value in the props, at any depth. The composition does not say which props are
    /// tracks, so what counts is an object that reads as one that moves; no other prop has that shape.
    /// </summary>
    private static IEnumerable<int> TrackFrames(JsonNode? node, int start, int duration, AnimationComposition composition, AnimationCompositionScene scene, string prop = "", MotionPath? path = null)
    {
        if (node is JsonArray list) return list.SelectMany(item => TrackFrames(item, start, duration, composition, scene));
        if (node is not JsonObject props) return [];
        if (props["points"] is JsonArray || props["wobble"] is JsonObject || props["link"] is JsonValue)
        {
            var words = composition.Words;
            var timing = new MotionTiming(duration, words is null ? null : word => word < words.Count ? words[word].StartFrame - start : null, Prop: prop,
                NodeAt: path is null ? null : path.NodeShare, Links: true, Clock: clock => clock switch
                {
                    "layer.progress" => (0, duration),
                    "scene.progress" => (scene.StartFrame - start, scene.DurationFrames),
                    _ => (-start, composition.DurationFrames),
                });
            if (MotionTrack.Resolve(JsonSerializer.SerializeToElement(props), timing).Track is { } track) return track.Frames(duration).Select(frame => start + frame);
        }
        // A point by node is of the path beside it.
        var walked = props.Select(property => property.Value).FirstOrDefault(value => value is JsonObject && value["nodes"] is JsonArray);
        var nodes = walked is null ? null : MotionPath.Resolve(JsonSerializer.SerializeToElement(walked)).Path;
        return props.SelectMany(property => TrackFrames(property.Value, start, duration, composition, scene, property.Key, nodes));
    }

    /// <summary>
    /// Render gate: a <c>delivery</c> render needs a lint without errors; a <c>draft</c> is a preview and is allowed
    /// with errors (the API shows the last lint next to it). Warnings never block.
    /// </summary>
    public static bool BlocksProfile(string profile, IReadOnlyList<AnimationIssue> issues) =>
        profile == AnimationRenderProfiles.Delivery && issues.Any(issue => issue.IsError);

    /// <summary>
    /// Reads the lint file the renderer wrote (<c>output.lintPath</c>) and keeps only what the contract allows:
    /// known codes, severities that match the code, pointers into <c>/scenes</c>, frames inside the composition and
    /// bounded strings. Anything else makes the whole file invalid: lint results are never repaired.
    /// </summary>
    /// <exception cref="InvalidDataException">The file does not follow the lint result shape.</exception>
    public static AnimationLintResult ParseResult(ReadOnlySpan<byte> utf8, AnimationComposition composition)
    {
        ArgumentNullException.ThrowIfNull(composition);
        JsonNode? root;
        try { root = JsonNode.Parse(utf8, documentOptions: new JsonDocumentOptions { MaxDepth = 16 }); }
        catch (JsonException error) { throw new InvalidDataException("lint.json não é JSON válido: " + error.Message); }
        if (root is not JsonObject document) throw new InvalidDataException("lint.json precisa ser um objeto.");
        if (Text(document, "profile") != AnimationRenderProfiles.Lint) throw new InvalidDataException("lint.json sem profile \"lint\".");
        if (!string.Equals(Text(document, "documentSha256"), composition.DocumentSha256, StringComparison.Ordinal))
            throw new InvalidDataException("lint.json é de outro documento (documentSha256 diferente).");
        if (document["issues"] is not JsonArray list || list.Count > MaxIssues)
            throw new InvalidDataException($"lint.json precisa de issues com até {MaxIssues} itens.");
        if (document["layoutFrames"] is not JsonArray layout || layout.Any(item => item is not JsonValue value || !value.TryGetValue<int>(out _)))
            throw new InvalidDataException("lint.json precisa de layoutFrames com os quadros medidos.");

        var issues = new List<AnimationIssue>(list.Count);
        for (var index = 0; index < list.Count; index++)
        {
            if (list[index] is not JsonObject item) throw new InvalidDataException($"issues[{index}] precisa ser objeto.");
            foreach (var property in item)
            {
                if (property.Key is not ("severity" or "code" or "path" or "message" or "frame" or "expected" or "actual" or "hint"))
                    throw new InvalidDataException($"issues[{index}].{property.Key} não faz parte do formato.");
            }
            var code = Text(item, "code");
            if (code is null || !Codes.Contains(code)) throw new InvalidDataException($"issues[{index}].code desconhecido.");
            var severity = Text(item, "severity");
            if (severity != SeverityOf(code)) throw new InvalidDataException($"issues[{index}].severity não corresponde a {code}.");
            var path = Text(item, "path");
            if (path is null || path.Length > 512 || !ScenePointer().IsMatch(path))
                throw new InvalidDataException($"issues[{index}].path precisa apontar para /scenes/… .");
            var message = Text(item, "message");
            if (string.IsNullOrWhiteSpace(message) || message.Length > 1000) throw new InvalidDataException($"issues[{index}].message inválida.");
            if (item["frame"] is not JsonValue frameValue || !frameValue.TryGetValue<int>(out var frame) || frame < 0 || frame >= composition.DurationFrames)
                throw new InvalidDataException($"issues[{index}].frame fora da composição.");
            issues.Add(new AnimationIssue(severity, code, path, message, Optional(item, "expected", index), Optional(item, "actual", index),
                Optional(item, "hint", index)?.GetValue<string>(), frame));
        }
        return new AnimationLintResult(issues, layout.Count);
    }

    /// <summary>Errors block (minimum safe area, size, stroke, flash, low contrast, overflow); the rest only warn.</summary>
    public static string SeverityOf(string code) => code switch
    {
        "lint.safe_area.conservative" or "lint.safe_area.ad" or "lint.contrast.near" or "lint.static_segment" or "lint.hook.empty_first_frame"
            or "template.dev_board.pen_over_text" or "lint.text.small" or "lint.lottie.text_unmeasured"
            or "lint.transition.event_covered" or "lint.transition.reading_time" or "lint.transition.texts_mixed" or "lint.gradient.banding"
            or "lint.picture.cropped" or "lint.text.touching"
            or "lint.caption.object_overlap" or "lint.caption.tone_mid_sentence" or "lint.caption.keyword_contrast"
            or "lint.text.wobble" or "lint.pattern.text_covered" or "lint.pattern.copy_off_screen" or "lint.flash.red" or "lint.flash.sustained" or "lint.flash.stripes" => AnimationIssue.WarningSeverity,
        _ => AnimationIssue.ErrorSeverity,
    };

    private static string? Text(JsonObject item, string name) =>
        item[name] is JsonValue value && value.TryGetValue<string>(out var text) ? text : null;

    private static JsonValue? Optional(JsonObject item, string name, int index)
    {
        if (!item.ContainsKey(name)) return null;
        if (item[name] is JsonValue value && value.TryGetValue<string>(out var text) && text.Length <= 500)
            return JsonValue.Create(text);
        throw new InvalidDataException($"issues[{index}].{name} precisa ser texto de até 500 caracteres.");
    }

    [GeneratedRegex(@"^/scenes/(0|[1-9][0-9]{0,2})(/([^/~]|~[01])*)*$")]
    private static partial Regex ScenePointer();
}

/// <summary>A validated lint result: issues in the renderer's order (errors first) and how many frames were measured.</summary>
public sealed record AnimationLintResult(IReadOnlyList<AnimationIssue> Issues, int LayoutFrames)
{
    public int Errors => Issues.Count(issue => issue.IsError);
    public int Warnings => Issues.Count(issue => !issue.IsError);
}
