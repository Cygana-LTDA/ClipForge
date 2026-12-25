using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// The range rule of the pre-extracted video frames against the fixtures shared with the renderer
/// (<c>animation/fixtures/video-frames/cases.json</c>, also run by <c>animation/render/test/unit/video-frames.test.mjs</c>).
/// FFmpeg is simulated: extracting [s, s + L) of a video of N frames produces clamp(N − s, 0, L) frames.
/// </summary>
public sealed class AnimationVideoFramesTests
{
    private static readonly JsonObject Fixtures = (JsonObject)JsonNode.Parse(File.ReadAllText(AnimationFixtures.FullPath("video-frames", "cases.json")))!;

    public static TheoryData<string> CaseNames()
    {
        var data = new TheoryData<string>();
        foreach (var item in Fixtures["cases"]!.AsArray()) data.Add(item!["name"]!.GetValue<string>());
        return data;
    }

    [Theory]
    [MemberData(nameof(CaseNames))]
    public async Task Shared_fixture(string name)
    {
        var fixture = Fixtures["cases"]!.AsArray().Single(item => item!["name"]!.GetValue<string>() == name)!.AsObject();
        var kinds = fixture["assets"]!.AsArray().ToDictionary(item => item!["assetId"]!.GetValue<string>(), item => item!["kind"]!.GetValue<string>());
        var expected = fixture["expected"]!.AsObject();
        IReadOnlyList<(int, int)>? windows = Windows(fixture["windows"]);
        // A `request` case runs the profile-window rule too (the mount frame [0, 1) is added; P1 frame-0 regression).
        if (fixture["request"] is JsonObject request)
        {
            var overlay = request["overlay"] is JsonObject range
                ? new AnimationRenderOverlay(range["startFrame"]!.GetValue<int>(), range["endFrame"]!.GetValue<int>()) : null;
            windows = AnimationVideoFrames.ProfileWindows(request["profile"]!.GetValue<string>(),
                request["frames"]?.AsArray().Select(item => item!.GetValue<int>()).ToArray(), overlay);
            Assert.Equal(Windows(expected["windows"]), windows);
        }

        var usages = AnimationVideoFrames.Usages(Composition(fixture["composition"]!.AsObject()), kinds, windows);
        Assert.Equal(Sorted(expected["usages"]!.AsArray().Select(item => new AnimationVideoUsage(item!["assetId"]!.GetValue<string>(),
            item["start"]!.GetValue<int>(), item["length"]!.GetValue<int>(), item["loop"]!.GetValue<bool>()) { First = (item["first"] ?? item["start"])!.GetValue<int>() })), Sorted(usages));
        var ranges = AnimationVideoFrames.PrimaryRanges(usages);
        Assert.Equal(expected["primaryRanges"]!.AsObject().Select(pair => (pair.Key,
                pair.Value!.AsArray().Select(range => (range![0]!.GetValue<int>(), range[1]!.GetValue<int>())).ToArray()))
            .OrderBy(pair => pair.Key, StringComparer.Ordinal).Select(pair => pair.Key + "=" + string.Join(",", pair.Item2)),
            ranges.Select(pair => pair.AssetId + "=" + string.Join(",", pair.Ranges)));
        Assert.Equal(expected["plannedFrames"]!.GetValue<int>(), AnimationVideoFrames.PlannedFrames(ranges));

        var frames = fixture["videoFrames"]!.AsObject().ToDictionary(pair => pair.Key, pair => pair.Value!.GetValue<int>());
        var calls = new Dictionary<string, List<(int, int)>>();
        Task<int> Extract(string assetId, int start, int length, CancellationToken ct)
        {
            if (!calls.TryGetValue(assetId, out var list)) calls[assetId] = list = [];
            list.Add((start, length));
            return Task.FromResult(Math.Max(0, Math.Min(frames[assetId] - start, length)));
        }
        var known = fixture["known"]?.AsObject().ToDictionary(pair => pair.Key, pair => (IReadOnlyList<AnimationVideoExtraction>)pair.Value!.AsArray()
            .Select(item => new AnimationVideoExtraction(item!["start"]!.GetValue<int>(), item["length"]!.GetValue<int>(), item["produced"]!.GetValue<int>()))
            .ToArray());
        var limit = Fixtures["limit"]!.GetValue<int>();

        if (expected["error"] is JsonObject error)
        {
            var thrown = await Assert.ThrowsAsync<AnimationVideoFramesException>(() =>
                AnimationVideoFrames.ResolveAsync(usages, Extract, known, CancellationToken.None, limit));
            Assert.Equal(error["code"]!.GetValue<string>(), thrown.Code);
            Assert.Equal(error["assetId"]?.GetValue<string>(), thrown.AssetId);
            return;
        }
        var resolved = await AnimationVideoFrames.ResolveAsync(usages, Extract, known, CancellationToken.None, limit);
        Assert.Equal(expected["count"]!.AsObject().OrderBy(pair => pair.Key, StringComparer.Ordinal).Select(pair => (pair.Key, pair.Value!.GetValue<int>())),
            resolved.Select(pair => (pair.Key, pair.Value.Count)));
        var expectedCalls = expected["extractions"]!.AsObject();
        foreach (var (assetId, list) in expectedCalls)
            Assert.Equal(list!.AsArray().Select(item => (item![0]!.GetValue<int>(), item[1]!.GetValue<int>())), calls.GetValueOrDefault(assetId) ?? []);
        Assert.DoesNotContain(calls.Keys, id => !expectedCalls.ContainsKey(id));
    }

    private static (int, int)[]? Windows(JsonNode? node) =>
        node?.AsArray().Select(item => (item![0]!.GetValue<int>(), item[1]!.GetValue<int>())).ToArray();

    [Fact]
    public void The_limit_is_twice_the_document_maximum_and_matches_the_fixtures()
    {
        Assert.Equal(10_800, AnimationVideoFrames.MaxExtractedFrames);
        Assert.Equal(AnimationVideoFrames.MaxExtractedFrames, Fixtures["limit"]!.GetValue<int>());
        Assert.Equal(AnimationVideoFrames.MaxExtractedFrames, AnimationVideoFrames.MaxExtractedFramesOf(FrameFormat.Vertical));
        Assert.Equal(72_000, AnimationVideoFrames.MaxExtractedFramesOf(FrameFormat.Horizontal));
        Assert.Equal(72_000, Fixtures["limitHorizontal"]!.GetValue<int>());
    }

    [Theory]
    [InlineData(0.15, 5)] // 4.5: half away from zero, as JavaScript Math.round (banker's rounding would give 4)
    [InlineData(2.25, 68)]
    [InlineData(0.05, 2)] // 1.5
    [InlineData(1.0 / 60, 1)] // 0.5
    [InlineData(3600, 108_000)]
    public void Start_index_rounds_half_up(double seconds, int index) => Assert.Equal(index, AnimationVideoFrames.StartIndex(seconds));

    [Theory]
    [InlineData(0, 0, 0)]
    [InlineData(59, 0, 59)]
    [InlineData(60, 1, 30)]
    [InlineData(905, 29, 35)]
    public void Extraction_origin_is_a_whole_second_one_to_two_seconds_before(int start, int seconds, int skip) =>
        Assert.Equal((seconds, skip), AnimationVideoFrames.Origin(start));

    [Fact]
    public async Task Cancellation_stops_before_the_next_extraction()
    {
        using var source = new CancellationTokenSource();
        var usages = new[] { new AnimationVideoUsage("a", 0, 10, true), new AnimationVideoUsage("b", 0, 10, true) };
        var calls = 0;
        Task<int> Extract(string assetId, int start, int length, CancellationToken ct)
        {
            calls++;
            source.Cancel();
            return Task.FromResult(length);
        }
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => AnimationVideoFrames.ResolveAsync(usages, Extract, null, source.Token));
        Assert.Equal(1, calls);
    }

    [Fact]
    public void Referenced_assets_are_found_in_template_and_layer_props_lowercase()
    {
        var composition = Composition((JsonObject)JsonNode.Parse("""
            { "scenes": [
              { "kind": "template", "startFrame": 0, "durationFrames": 10, "props": { "broll": { "asset": "E2000000-0000-4000-8000-000000000001" }, "title": "e2000000-0000-4000-8000-000000000009" } },
              { "kind": "layers", "startFrame": 10, "durationFrames": 10, "layers": [
                { "element": { "id": "media.image", "version": 1 }, "startFrame": 0, "endFrame": 10, "props": { "asset": "e2000000-0000-4000-8000-000000000003", "items": ["e2000000-0000-4000-8000-000000000002"] } } ] }
            ] }
            """)!);
        Assert.Equal(["e2000000-0000-4000-8000-000000000001", "e2000000-0000-4000-8000-000000000002", "e2000000-0000-4000-8000-000000000003"],
            AnimationAssetReferences.Find(composition, ["e2000000-0000-4000-8000-000000000001", "E2000000-0000-4000-8000-000000000002",
                "e2000000-0000-4000-8000-000000000003", "e2000000-0000-4000-8000-000000000004"]));
    }

    private static string[] Sorted(IEnumerable<AnimationVideoUsage> usages) =>
        usages.Select(usage => $"{usage.AssetId}|{usage.Start:D8}|{usage.Length:D8}|{usage.Loop}").Order(StringComparer.Ordinal).ToArray();

    /// <summary>An overlay that starts inside a transition also draws the scene before it, stopped: its alpha counts.</summary>
    [Fact]
    public void An_overlay_from_inside_a_transition_checks_the_alpha_of_the_held_scene()
    {
        var composition = AnimationDocumentValidator.Validate(File.ReadAllBytes(AnimationFixtures.FullPath("documents", "valid", "v2-transitions.json")),
            AnimationFixtures.DefaultContext).Composition!;
        var second = composition.Scenes[1];
        string[] Refused(int start) => AnimationOverlay.Check(composition, AnimationFixtures.DefaultContext.Manifest, start, second.EndFrame)
            .Select(issue => issue.Path).ToArray();

        Assert.Equal(["/scenes/0/template", "/scenes/1/template"], Refused(second.StartFrame + second.Transition.DurationFrames!.Value - 1));
        Assert.Equal(["/scenes/1/template"], Refused(second.StartFrame + second.Transition.DurationFrames!.Value));
    }

    /// <summary>The minimal composition of a fixture (only what the rule reads) as the Core's resolved composition.</summary>
    internal static AnimationComposition Composition(JsonObject source)
    {
        var scenes = source["scenes"]!.AsArray().Select((node, index) =>
        {
            var scene = node!.AsObject();
            var start = scene["startFrame"]!.GetValue<int>();
            var duration = scene["durationFrames"]!.GetValue<int>();
            var kind = scene["kind"]!.GetValue<string>();
            var layers = kind == AnimationCompositionScene.LayersKind
                ? scene["layers"]!.AsArray().Select((layer, layerIndex) => new AnimationCompositionLayer($"l{layerIndex}",
                    new AnimationEntryReference(layer!["element"]!["id"]!.GetValue<string>(), layer["element"]!["version"]!.GetValue<int>()),
                    layer["startFrame"]!.GetValue<int>(), layer["endFrame"]!.GetValue<int>(), layerIndex, layer["props"]!.DeepClone().AsObject())).ToArray()
                : null;
            return new AnimationCompositionScene($"s{index}", $"Cena {index}", kind, start, start + duration, duration,
                new AnimationSceneTiming(duration, null, null),
                scene["transition"] is { } entry
                    ? new AnimationTransition(entry["kind"]!.GetValue<string>(), entry["durationFrames"]!.GetValue<int>(), "linear")
                    : new AnimationTransition(AnimationTransition.Cut),
                kind == AnimationCompositionScene.TemplateKind ? new AnimationEntryReference("test.template", 1) : null,
                kind == AnimationCompositionScene.TemplateKind ? scene["props"]!.DeepClone().AsObject() : null, layers);
        }).ToArray();
        var duration = scenes.Length == 0 ? 0 : scenes.Max(scene => scene.EndFrame);
        return new AnimationComposition(AnimationComposition.ContractName, 2, null, new string('0', 64), new string('0', 64), 1080, 1920, 30,
            duration, "pixel", null, null, [], scenes);
    }
}
