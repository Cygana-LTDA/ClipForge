using System.Text.Json;
using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>One video usage: indexes <c>[Start, Start + Length)</c> of a video asset, at 30 fps.</summary>
public sealed record AnimationVideoUsage(string AssetId, int Start, int Length, bool Loop)
{
    /// <summary>The index the usage plays from: before <see cref="Start"/> when a window cut its beginning.</summary>
    public int First { get; init; } = Start;
}

/// <summary>One extraction of <c>[Start, Start + Length)</c> that produced <see cref="Produced"/> frames, contiguous from Start.</summary>
public sealed record AnimationVideoExtraction(int Start, int Length, int Produced);

/// <summary>
/// The frames of one video asset once the rule ran: <see cref="Count"/> is what the runtime receives as
/// <c>frames.count</c>, <see cref="Results"/> every extraction known (earlier ones included) and
/// <see cref="Extracted"/> only the ones this run asked for.
/// </summary>
public sealed record AnimationVideoFramesResolution(int Count, IReadOnlyList<AnimationVideoExtraction> Results,
    IReadOnlyList<AnimationVideoExtraction> Extracted);

/// <summary>
/// A failure of the range rule; <see cref="Code"/> is one of the neutral codes of the shared fixtures
/// (<c>frames_limit</c>, <c>start_after_end</c>, <c>frames_missing</c>). The API maps them to its own codes.
/// </summary>
public sealed class AnimationVideoFramesException(string code, string message, string? assetId = null) : Exception(message)
{
    public const string FramesLimit = "frames_limit";
    public const string StartAfterEnd = "start_after_end";
    public const string FramesMissing = "frames_missing";
    public string Code { get; } = code;
    public string? AssetId { get; } = assetId;
}

/// <summary>
/// The range rule of the pre-extracted video frames (<c>media.video</c> and the video B-roll of the templates;
/// <c>docs/index.html#animacao-runtime</c>, "Vídeo como quadros extraídos"). The same rule is implemented in
/// <c>animation/render/lib/video-frames.mjs</c>; both are tested against <c>animation/fixtures/video-frames/</c>, so a
/// change here needs the same change there and in the fixtures.
/// </summary>
/// <remarks>
/// <para>Usages. Layer scenes: every layer of element <c>media.video</c> (any version) with <c>asset</c>,
/// <c>startSeconds</c> and <c>loop</c> from its resolved props, length L = min(layer.endFrame, scene.durationFrames) −
/// layer.startFrame. Template scenes: every object node of the resolved props (recursive, lists included) with a string
/// <c>asset</c> whose kind is <c>video</c>, <c>startSeconds</c> 0 and <c>loop</c> true when absent, L =
/// scene.durationFrames. That is a CONVENTION templates follow (they play such a B-roll from the scene's frame 0 at
/// real speed); a template that does otherwise must change the rule in both implementations. Only assets of kind
/// <c>video</c> count.</para>
/// <para>wanted(k) = round(startSeconds · 30) + k, k ∈ [0, L): the index the runtime's <c>pickVideoFrame</c> asks for.
/// JavaScript's Math.round rounds .5 up; values are ≥ 0, so <see cref="MidpointRounding.AwayFromZero"/> agrees.</para>
/// <para>Frame files keep the absolute source index (frame i = the video at i/30 s). Phase 1 extracts each merged range;
/// a range that comes up short (0 &lt; produced &lt; length) means the video has exactly N = start + produced frames,
/// and phase 2 then extracts the indexes still missing for loop wrap (wanted mod N) and hold (N − 1). The count is N
/// when known, otherwise the largest start + produced (a lower bound no usage reaches). A range that produced nothing
/// while no range of the composition reveals N is <see cref="AnimationVideoFramesException.StartAfterEnd"/>; with a cache
/// that already knows N, a range at or past N without any range crossing N is the same error (the renderer, which
/// starts empty, would find nothing there). A window may show only what comes after the end of a video that began well:
/// <see cref="AnimationVideoUsage.First"/> says where it plays from, and the end is looked for backwards from the range,
/// never before it.</para>
/// <para>Windows (<see cref="ProfileWindows"/>): a profile that draws part of the composition (overlay, frame) counts only
/// the usages visible in its frames plus frame 0, which the runtime mounts and settles in <c>ready</c> before any seek, and
/// the last frame of a scene held by the transition of the next one (<see cref="WithHeldFrames"/>).</para>
/// <para>Pure: the extraction is a callback (FFmpeg in the API, a simulation in the tests); nothing here touches the
/// disk or a process.</para>
/// </remarks>
public static class AnimationVideoFrames
{
    public const int Fps = 30;
    /// <summary>Planned extracted frames per render or request: 2 × <see cref="AnimationComposition.MaxDurationFrames"/>.</summary>
    public const int MaxExtractedFrames = 2 * AnimationComposition.MaxDurationFrames;
    /// <summary>The same bound for a document of <paramref name="format"/>: twice its longest document (the horizontal has 72 000).</summary>
    public static int MaxExtractedFramesOf(FrameFormat format) => 2 * format.MaxFrames;
    public const string VideoElementId = "media.video";
    /// <summary>How far back the first search for the end of a video goes; each next one goes twice as far (twin of END_SEARCH_FRAMES).</summary>
    private const int EndSearchFrames = 60;
    /// <summary>The largest index the six-digit frame file name (<c>f-%06d.jpg</c>) can hold.</summary>
    public const int MaxIndex = 999_999;

    /// <summary>
    /// The frame the runtime mounts and settles in <c>ready</c> before any seek (<c>animation/src/runtime/lifecycle.ts</c>,
    /// step 3). Settling decodes every image that frame shows, video frames included.
    /// </summary>
    public const int MountFrame = 0;

    /// <summary>
    /// The absolute frame windows of a render profile, for <see cref="Usages"/>: the overlay range, or the frames of a
    /// <c>frame</c> request, always with the mount frame [0, 1) added and merged (sorted, overlapping or touching windows
    /// joined); null (the whole composition) for draft, delivery and lint. Twin of <c>profileWindows</c> in
    /// <c>animation/render/lib/video-frames.mjs</c>, tested by the shared fixtures with a <c>request</c>.
    /// </summary>
    /// <remarks>
    /// Without the mount frame, a request that skips frame 0 (frames 10, 40, 70; an overlay from frame 100) failed in the
    /// runtime's <c>ready</c> with <c>runtime.asset_load_failed</c> on the video frame of frame 0. It is added here rather
    /// than changing the runtime so the runtime contract (mount at 0) and its bundle stay as they are; the cost is at most
    /// one extracted frame per video shown at frame 0.
    /// </remarks>
    public static IReadOnlyList<(int Start, int End)>? ProfileWindows(string profile, IReadOnlyList<int>? frames,
        AnimationRenderOverlay? overlay)
    {
        IEnumerable<(int Start, int End)>? windows =
            profile == AnimationRenderProfiles.Overlay && overlay is not null ? [(overlay.StartFrame, overlay.EndFrame)]
            : profile == AnimationRenderProfiles.Frame && frames is not null ? frames.Select(frame => (frame, frame + 1))
            : null;
        return windows is null ? null : Merge(windows.Prepend((MountFrame, MountFrame + 1)));
    }

    /// <summary>
    /// <paramref name="windows"/> plus the frames they draw without containing them: while a scene enters with a
    /// transition, the previous one is on screen, stopped on its last frame. Sorted and merged.
    /// </summary>
    public static IReadOnlyList<(int Start, int End)> WithHeldFrames(AnimationComposition composition, IReadOnlyList<(int Start, int End)> windows) =>
        Merge(windows.Concat(composition.Scenes
            .Where(scene => scene.Transition.DurationFrames is { } entering &&
                windows.Any(window => window.Start < scene.StartFrame + entering && window.End > scene.StartFrame))
            .Select(scene => (scene.StartFrame - 1, scene.StartFrame))));

    /// <summary>round(startSeconds · 30), half away from zero (= JavaScript Math.round for values ≥ 0).</summary>
    public static int StartIndex(double startSeconds) =>
        (int)Math.Round(startSeconds * Fps, MidpointRounding.AwayFromZero);

    /// <summary>
    /// The video usages of a resolved composition. <paramref name="kinds"/> maps asset ids (any case) to their kind;
    /// <paramref name="windows"/>, when given, are absolute frame ranges [start, end) and only the visible part of each
    /// usage counts (<see cref="ProfileWindows"/>), with <see cref="WithHeldFrames"/> added. Asset ids come back lowercase, in document order.
    /// </summary>
    public static IReadOnlyList<AnimationVideoUsage> Usages(AnimationComposition composition, IReadOnlyDictionary<string, string> kinds,
        IReadOnlyList<(int Start, int End)>? windows = null)
    {
        var lowerKinds = kinds.ToDictionary(pair => pair.Key.ToLowerInvariant(), pair => pair.Value);
        if (windows is not null) windows = WithHeldFrames(composition, windows);
        var usages = new List<AnimationVideoUsage>();
        void Push(string assetId, JsonObject props, int firstFrame, int length)
        {
            if (length <= 0) return;
            var start = StartIndex(TryNumber(props["startSeconds"], out var seconds) ? seconds : 0);
            var loop = props["loop"] is not JsonValue flag || flag.GetValueKind() is not (JsonValueKind.True or JsonValueKind.False) ||
                flag.GetValueKind() == JsonValueKind.True;
            var id = assetId.ToLowerInvariant();
            if (windows is null)
            {
                usages.Add(new(id, start, length, loop));
                return;
            }
            foreach (var (from, to) in windows)
            {
                var k0 = Math.Max(0, from - firstFrame);
                var k1 = Math.Min(length, to - firstFrame);
                if (k1 > k0) usages.Add(new(id, start + k0, k1 - k0, loop) { First = start });
            }
        }
        bool IsVideo(string assetId) => lowerKinds.TryGetValue(assetId.ToLowerInvariant(), out var kind) && kind == "video";

        foreach (var scene in composition.Scenes)
        {
            if (scene.Kind == AnimationCompositionScene.LayersKind)
            {
                foreach (var layer in scene.Layers ?? [])
                {
                    if (layer.Element.Id != VideoElementId || !TryString(layer.Props["asset"], out var asset) || !IsVideo(asset)) continue;
                    Push(asset, layer.Props, scene.StartFrame + layer.StartFrame, Math.Min(layer.EndFrame, scene.DurationFrames) - layer.StartFrame);
                }
                continue;
            }
            void Visit(JsonNode? node)
            {
                switch (node)
                {
                    case JsonArray array:
                        foreach (var item in array) Visit(item);
                        break;
                    case JsonObject obj:
                        if (TryString(obj["asset"], out var asset) && IsVideo(asset)) Push(asset, obj, scene.StartFrame, scene.DurationFrames);
                        foreach (var (_, value) in obj) Visit(value);
                        break;
                }
            }
            Visit(scene.Props);
        }
        return usages;
    }

    /// <summary>A JSON number of any backing type (the validator writes doubles, manifest defaults are JsonElements).</summary>
    private static bool TryNumber(JsonNode? node, out double value)
    {
        value = 0;
        if (node is not JsonValue json || json.GetValueKind() != JsonValueKind.Number) return false;
        value = double.Parse(json.ToJsonString(), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture);
        return true;
    }

    private static bool TryString(JsonNode? node, out string value)
    {
        value = "";
        if (node is not JsonValue json || !json.TryGetValue<string>(out var text)) return false;
        value = text;
        return true;
    }

    /// <summary>Sorted, merged (overlapping or touching) intervals [start, end).</summary>
    public static IReadOnlyList<(int Start, int End)> Merge(IEnumerable<(int Start, int End)> intervals)
    {
        var merged = new List<(int Start, int End)>();
        foreach (var (start, end) in intervals.Where(item => item.End > item.Start).OrderBy(item => item.Start).ThenBy(item => item.End))
        {
            if (merged.Count > 0 && start <= merged[^1].End)
                merged[^1] = (merged[^1].Start, Math.Max(merged[^1].End, end));
            else merged.Add((start, end));
        }
        return merged;
    }

    /// <summary>Phase-1 ranges per asset (asset ids in ordinal order): the merged [start, start + length) of its usages.</summary>
    public static IReadOnlyList<(string AssetId, IReadOnlyList<(int Start, int End)> Ranges)> PrimaryRanges(IEnumerable<AnimationVideoUsage> usages) =>
        usages.GroupBy(usage => usage.AssetId, StringComparer.Ordinal)
            .OrderBy(group => group.Key, StringComparer.Ordinal)
            .Select(group => (group.Key, Merge(group.Select(usage => (usage.Start, usage.Start + usage.Length)))))
            .ToArray();

    /// <summary>Frames phase 1 would extract at most; the bound is checked on this number before any extraction.</summary>
    public static int PlannedFrames(IEnumerable<(string AssetId, IReadOnlyList<(int Start, int End)> Ranges)> ranges) =>
        ranges.Sum(item => item.Ranges.Sum(range => range.End - range.Start));

    /// <summary>
    /// Throws <see cref="AnimationVideoFramesException.FramesLimit"/> when the usages plan more than
    /// <paramref name="limit"/> frames; returns the planned count otherwise.
    /// </summary>
    public static int CheckLimit(IEnumerable<AnimationVideoUsage> usages, int limit = MaxExtractedFrames)
    {
        var planned = PlannedFrames(PrimaryRanges(usages));
        if (planned > limit)
            throw new AnimationVideoFramesException(AnimationVideoFramesException.FramesLimit,
                $"Os vídeos da composição pedem {planned} quadros extraídos; o limite é {limit} por render. Encurte as camadas de vídeo ou use menos vídeos ao mesmo tempo.");
        return planned;
    }

    /// <summary>N (frame count at 30 fps) when some extraction came up short, else null; and the largest start + produced.</summary>
    public static (int? Exact, int Extent) Extent(IEnumerable<AnimationVideoExtraction> results)
    {
        int? exact = null;
        var extent = 0;
        foreach (var result in results)
        {
            if (result.Produced > 0) extent = Math.Max(extent, result.Start + result.Produced);
            // Two short ranges should agree; the smallest end is kept should a decoder ever disagree.
            if (result.Produced > 0 && result.Produced < result.Length)
                exact = exact is { } known ? Math.Min(known, result.Start + result.Produced) : result.Start + result.Produced;
        }
        return (exact, extent);
    }

    /// <summary>The indexes present after the extractions, as merged intervals.</summary>
    public static IReadOnlyList<(int Start, int End)> Present(IEnumerable<AnimationVideoExtraction> results) =>
        Merge(results.Where(result => result.Produced > 0).Select(result => (result.Start, result.Start + result.Produced)));

    /// <summary><paramref name="intervals"/> minus the present ones and, when N is known, minus [N, ∞).</summary>
    public static IReadOnlyList<(int Start, int End)> Missing(IEnumerable<(int Start, int End)> intervals, IReadOnlyList<(int Start, int End)> present,
        int? exact)
    {
        var missing = new List<(int Start, int End)>();
        foreach (var (s0, e0) in intervals)
        {
            var s = s0;
            var e = exact is { } n ? Math.Min(e0, n) : e0;
            foreach (var (ps, pe) in present)
            {
                if (s >= e) break;
                if (pe <= s || ps >= e) continue;
                if (ps > s) missing.Add((s, ps));
                s = Math.Max(s, pe);
            }
            if (s < e) missing.Add((s, e));
        }
        return missing;
    }

    /// <summary>Every index the usages show once the video has N frames: w, w mod N (loop) or N − 1 (hold). Sorted, unique.</summary>
    public static IReadOnlyList<int> Needed(IEnumerable<AnimationVideoUsage> usages, int exact)
    {
        var needed = new SortedSet<int>();
        foreach (var usage in usages)
            for (var wanted = usage.Start; wanted < usage.Start + usage.Length; wanted++)
                needed.Add(wanted < exact ? wanted : usage.Loop ? wanted % exact : exact - 1);
        return needed.ToArray();
    }

    /// <summary>Contiguous runs [a, b) of sorted unique indexes.</summary>
    public static IReadOnlyList<(int Start, int End)> Runs(IEnumerable<int> indexes)
    {
        var runs = new List<(int Start, int End)>();
        foreach (var index in indexes)
        {
            if (runs.Count > 0 && index == runs[^1].End) runs[^1] = (runs[^1].Start, index + 1);
            else runs.Add((index, index + 1));
        }
        return runs;
    }

    private static bool Covers(IReadOnlyList<(int Start, int End)> present, int index) =>
        present.Any(range => index >= range.Start && index < range.End);

    /// <summary>
    /// Runs the rule for every video usage. <paramref name="extract"/> extracts [start, start + length) of an asset and
    /// returns the number of frames produced, contiguous from start. <paramref name="known"/> holds earlier extractions per
    /// asset (the API's frame cache). Throws <see cref="AnimationVideoFramesException"/>.
    /// </summary>
    public static async Task<IReadOnlyDictionary<string, AnimationVideoFramesResolution>> ResolveAsync(
        IReadOnlyList<AnimationVideoUsage> usages,
        Func<string, int, int, CancellationToken, Task<int>> extract,
        IReadOnlyDictionary<string, IReadOnlyList<AnimationVideoExtraction>>? known,
        CancellationToken ct,
        int limit = MaxExtractedFrames)
    {
        CheckLimit(usages, limit);
        var resolved = new SortedDictionary<string, AnimationVideoFramesResolution>(StringComparer.Ordinal);
        foreach (var (assetId, ranges) in PrimaryRanges(usages))
        {
            var results = new List<AnimationVideoExtraction>(known?.GetValueOrDefault(assetId) ?? []);
            var extracted = new List<AnimationVideoExtraction>();
            async Task RunAsync(int start, int length)
            {
                ct.ThrowIfCancellationRequested();
                if (start + length - 1 > MaxIndex)
                    throw new AnimationVideoFramesException(AnimationVideoFramesException.FramesLimit,
                        $"O vídeo {assetId} pediria o quadro {start + length - 1}; o nome do arquivo comporta até {MaxIndex}.", assetId);
                var produced = await extract(assetId, start, length, ct);
                var result = new AnimationVideoExtraction(start, length, produced);
                results.Add(result);
                extracted.Add(result);
            }

            // Phase 1, range by range: a short range fixes N and the next ranges are clipped to it.
            foreach (var range in ranges)
                foreach (var (s, e) in Missing([range], Present(results), Extent(results).Exact))
                    await RunAsync(s, e - s);
            var own = usages.Where(usage => usage.AssetId == assetId).ToArray();
            var (exact, extent) = Extent(results);
            // No range came up short, so every range must be complete; a hole means a range produced nothing.
            var holes = exact is null ? Missing(ranges, Present(results), null) : [];
            if (holes.Count > 0)
            {
                // Look for the end behind the hole. Each search ends on a frame known not to exist, so one that finds the video
                // comes up short and fixes N. Without a window the usage plays from the hole itself, and there is nothing to look for.
                var floor = Math.Max(own.Where(usage => holes.Any(hole => usage.Start < hole.End && hole.Start < usage.Start + usage.Length)).Min(usage => usage.First), extent - 1);
                for (var (end, step) = (holes[0].Start, EndSearchFrames); exact is null && end > floor; step *= 2)
                {
                    var start = Math.Max(floor, end - step);
                    await RunAsync(start, end - start + 1);
                    (exact, extent) = Extent(results);
                    end = start;
                }
            }
            if (exact is not { } n)
            {
                if (holes.Count > 0)
                    throw new AnimationVideoFramesException(AnimationVideoFramesException.StartAfterEnd,
                        $"startSeconds depois do fim do vídeo {assetId}: o FFmpeg não extraiu nenhum quadro a partir do início pedido.", assetId);
                resolved[assetId] = new(extent, results, extracted);
                continue;
            }
            // N may come from the cache (API) without any range of THIS composition crossing it. Then a range at or past N is
            // what a fresh extraction (the renderer) would see produce nothing: the same error, so Player and render agree.
            var crossed = ranges.Any(range => range.Start < n && n < range.End) || own.Any(usage => usage.First < n && n < usage.Start + usage.Length);
            if (!crossed && own.Any(usage => usage.First >= n))
                throw new AnimationVideoFramesException(AnimationVideoFramesException.StartAfterEnd,
                    $"startSeconds depois do fim do vídeo {assetId} ({n} quadros a 30 fps).", assetId);
            // Phase 2: wrap (loop) and hold (loop off) indexes not extracted yet.
            var needed = Needed(own, n);
            var before = Present(results);
            foreach (var (s, e) in Runs(needed.Where(index => !Covers(before, index)))) await RunAsync(s, e - s);
            var after = Present(results);
            if (needed.Any(index => !Covers(after, index)))
                throw new AnimationVideoFramesException(AnimationVideoFramesException.FramesMissing,
                    $"O FFmpeg não produziu todos os quadros do vídeo {assetId} que a composição mostra.", assetId);
            resolved[assetId] = new(n, results, extracted);
        }
        return resolved;
    }

    /// <summary>
    /// Whole-second grid origin of an extraction starting at <paramref name="start"/> (0 below 60, otherwise 1–2 s before)
    /// and the frames to skip after it. Twin of <c>extractionOrigin</c> in video-frames.mjs; why it exists is explained
    /// there (<c>videoFrameArgs</c>): the index → image mapping must not depend on where a range begins.
    /// </summary>
    public static (int Seconds, int Skip) Origin(int start)
    {
        var baseFrame = start >= 60 ? (start / Fps - 1) * Fps : 0;
        return (baseFrame / Fps, start - baseFrame);
    }
}

/// <summary>Assets a resolved composition references, found without the manifest.</summary>
public static class AnimationAssetReferences
{
    /// <summary>
    /// The ids of <paramref name="projectAssets"/> that appear as a string value anywhere in the resolved props of the
    /// composition (template props and layer props, recursive), lowercase, ordinal order. Validation already checked
    /// that every <c>asset</c>-typed prop names a project asset of an accepted kind; a text prop that happens to equal an
    /// asset id would only add that asset's file to the render input, which is harmless.
    /// </summary>
    public static IReadOnlyList<string> Find(AnimationComposition composition, IEnumerable<string> projectAssets)
    {
        var ids = projectAssets.Select(id => id.ToLowerInvariant()).ToHashSet(StringComparer.Ordinal);
        var found = new SortedSet<string>(StringComparer.Ordinal);
        void Visit(JsonNode? node)
        {
            switch (node)
            {
                case JsonArray array:
                    foreach (var item in array) Visit(item);
                    break;
                case JsonObject obj:
                    foreach (var (_, value) in obj) Visit(value);
                    break;
                case JsonValue value when value.TryGetValue<string>(out var text) && ids.Contains(text.ToLowerInvariant()):
                    found.Add(text.ToLowerInvariant());
                    break;
            }
        }
        foreach (var scene in composition.Scenes)
        {
            Visit(scene.Props);
            foreach (var layer in scene.Layers ?? []) Visit(layer.Props);
        }
        return found.ToArray();
    }
}
