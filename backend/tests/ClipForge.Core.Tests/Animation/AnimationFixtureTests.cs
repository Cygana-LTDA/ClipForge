using System.Text.Json;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// Runs every fixture of <c>animation/fixtures/</c>. The TypeScript validator runs the same
/// files; a difference between the two is a defect even if one of them "looks right".
/// </summary>
public sealed class AnimationFixtureTests
{
    public static TheoryData<string> DocumentFixtures() => new(AnimationFixtures.ExpectedFiles("documents"));

    public static TheoryData<string> ManifestFixtures() => new(AnimationFixtures.ExpectedFiles("manifest"));

    [Theory]
    [MemberData(nameof(DocumentFixtures))]
    public void Document_fixture_produces_exactly_the_expected_issues(string expectedFile)
    {
        var expectedPath = AnimationFixtures.FullPath(expectedFile);
        using var expected = JsonDocument.Parse(File.ReadAllBytes(expectedPath));
        var root = expected.RootElement;
        var directory = Path.GetDirectoryName(expectedPath)!;
        var documentPath = Path.Combine(directory, root.GetProperty("document").GetString()!);
        var contextPath = Path.GetFullPath(Path.Combine(directory, root.GetProperty("context").GetString()!));
        var context = contextPath == AnimationFixtures.FullPath("context", "default.context.json")
            ? AnimationFixtures.DefaultContext
            : AnimationFixtures.LoadContext(contextPath);

        var result = AnimationDocumentValidator.Validate(AnimationFixtures.ReadText(documentPath), context);

        AssertIssues(root, result.Issues);
        Assert.Equal(root.GetProperty("valid").GetBoolean(), result.Valid);
        Assert.Equal(result.Issues.All(issue => !issue.IsError), result.Valid);

        // The byte entry point must agree with the text entry point.
        var fromBytes = AnimationDocumentValidator.Validate(File.ReadAllBytes(documentPath), context);
        Assert.Equal(Triples(result.Issues), Triples(fromBytes.Issues));

        if (!result.Valid)
        {
            Assert.Null(result.Composition);
            return;
        }

        Assert.NotNull(result.Composition);
        AssertResolved(root.GetProperty("resolved"), result.Composition!);
    }

    [Theory]
    [MemberData(nameof(ManifestFixtures))]
    public void Manifest_fixture_produces_exactly_the_expected_issues(string expectedFile)
    {
        var expectedPath = AnimationFixtures.FullPath(expectedFile);
        using var expected = JsonDocument.Parse(File.ReadAllBytes(expectedPath));
        var root = expected.RootElement;
        var manifestPath = Path.Combine(Path.GetDirectoryName(expectedPath)!, root.GetProperty("manifest").GetString()!);

        var result = AnimationManifestParser.Parse(AnimationFixtures.ReadText(manifestPath));

        AssertIssues(root, result.Issues);
        Assert.Equal(root.GetProperty("valid").GetBoolean(), result.Valid);
        Assert.Equal(result.Valid, result.Manifest is not null);
    }

    [Fact]
    public void Test_manifest_is_valid_without_issues_and_hashes_the_file_bytes()
    {
        var path = AnimationFixtures.FullPath("manifest", "animation.manifest.json");
        var result = AnimationManifestParser.Parse(File.ReadAllBytes(path));

        Assert.True(result.Valid);
        Assert.Empty(result.Issues);
        Assert.Equal("70ca4ddcaee621214e0163975fcf2bdaddacacd9312b36bbdf7a26734f4995df", result.Manifest!.Sha256);
        Assert.Equal(["pixel", "test-missing-font"], result.Manifest.Brands.Select(brand => brand.Id));
        Assert.Equal(5, result.Manifest.Templates.Count);
        Assert.Equal(4, result.Manifest.Elements.Count);
        // Prop order follows the manifest, which is the order agents read in errors and docs.
        Assert.Equal(["title", "background", "textColor", "align"], result.Manifest.Templates[0].Props.Keys);
    }

    [Theory]
    [InlineData("delivery.json", "word-timed-narration.json")]
    [InlineData("draft.json", "over-90s-warning.json")]
    [InlineData("frame.json", "all-prop-types.json")]
    [InlineData("overlay.json", "all-prop-types.json")]
    public void Render_input_examples_carry_the_composition_the_validator_resolves(string renderInputFile, string documentFile)
    {
        using var renderInput = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("render-input", renderInputFile)));
        var root = renderInput.RootElement;
        var documentBytes = File.ReadAllBytes(AnimationFixtures.FullPath("documents", "valid", documentFile));
        var result = AnimationDocumentValidator.Validate(documentBytes, AnimationFixtures.DefaultContext);
        Assert.True(result.Valid);

        var composition = result.Composition!.WithRevisionId(root.GetProperty("revisionId").GetGuid());
        using var serialized = JsonDocument.Parse(AnimationCanonicalJson.Serialize(composition));
        Assert.True(
            AnimationFixtures.JsonEquals(serialized.RootElement, root.GetProperty("composition"), ordered: true, out var difference),
            difference);

        // The full render input written by the API must have the fixture's exact shape and order.
        var input = RenderInputFrom(root, composition);
        using var written = JsonDocument.Parse(AnimationCanonicalJson.SerializeToUtf8(input));
        Assert.True(AnimationFixtures.JsonEquals(written.RootElement, root, ordered: true, out difference), difference);
    }

    [Theory]
    [InlineData("delivery.json")]
    [InlineData("draft.json")]
    [InlineData("overlay.json")]
    public void Render_plan_matches_the_examples(string renderInputFile)
    {
        using var renderInput = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("render-input", renderInputFile)));
        var root = renderInput.RootElement;
        // overlay (v3): the plan of the frame range; the other video profiles plan the whole document.
        var plan = root.TryGetProperty("overlay", out var range)
            ? AnimationRenderPlan.ForRange(range.GetProperty("startFrame").GetInt32(), range.GetProperty("endFrame").GetInt32())
            : AnimationRenderPlan.ForVideo(root.GetProperty("composition").GetProperty("durationFrames").GetInt32());

        Assert.Equal(PlanFrom(root.GetProperty("plan")), plan, new PlanComparer());
        Assert.Equal(CaptureFrom(root.GetProperty("capture")), AnimationRenderCapture.ForProfile(root.GetProperty("profile").GetString()!));
    }

    /// <summary>Plans cut by scenes in perspective, shared with animation/render/test/unit/plan.test.mjs.</summary>
    [Fact]
    public void Render_plan_matches_the_shared_cases()
    {
        using var fixture = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("render-plan", "cases.json")));
        foreach (var item in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var start = item.GetProperty("startFrame").GetInt32();
            var end = item.GetProperty("endFrame").GetInt32();
            var cuts = AnimationRenderPlan.PerspectiveCuts(item.GetProperty("scenes").EnumerateArray().Select(scene => (
                scene.GetProperty("startFrame").GetInt32(), scene.GetProperty("endFrame").GetInt32(), scene.GetProperty("perspective").GetBoolean())), start, end);
            var plan = start == 0 ? AnimationRenderPlan.ForVideo(end, cuts) : AnimationRenderPlan.ForRange(start, end, cuts);
            Assert.True(new PlanComparer().Equals(PlanFrom(item.GetProperty("expected")), plan), item.GetProperty("name").GetString());
        }

        Assert.Throws<ArgumentException>(() => AnimationRenderPlan.ForVideo(300, [100, 100]));
        Assert.Throws<ArgumentException>(() => AnimationRenderPlan.ForVideo(300, [300]));
    }

    /// <summary>
    /// The declaration reaches the input: a scene whose entry has <c>constraints.perspective</c> cuts the plan, and the
    /// field comes between <c>chunkFrames</c> and <c>chunks</c>. Without it the bytes are the ones of the fixture.
    /// </summary>
    [Fact]
    public void Perspective_declared_in_the_manifest_cuts_the_plan()
    {
        using var draft = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("render-input", "draft.json")));
        var root = draft.RootElement;
        var first = new AnimationEntryReference("basic.first", 1);
        var second = new AnimationEntryReference("basic.second", 1);
        AnimationCompositionScene Scene(int start, AnimationEntryReference entry, bool layer) => new("s" + start, "", "", start, start + 100, 100, new(100, null, null),
            new(AnimationTransition.Cut), layer ? null : entry, null, layer ? [new("l", entry, 0, 100, 0, [])] : null);
        AnimationComposition composition = new("", 2, null, "", "", 1080, 1920, 30, 300, "pixel", null, null, [],
            [Scene(0, first, false), Scene(100, second, true), Scene(200, first, false)]);
        AnimationCatalogEntry Entry(AnimationEntryReference reference, bool perspective) =>
            new(reference.Id, 1, "", "", "", new(AnimationDurationRule.Range), new([], false, false, perspective), null!);
        IReadOnlyList<int> Cuts(bool template, bool element) => AnimationRenderPlan.PerspectiveCuts(composition,
            new("", 1, null!, 1, [], [Entry(first, template)], [Entry(second, element)], ""), 0, 300);
        Assert.Empty(Cuts(false, false));
        Assert.Empty(Cuts(false, true));
        Assert.Equal([200], Cuts(true, false));
        Assert.Equal([100, 200], Cuts(true, true));

        var input = RenderInputFrom(root, composition);
        string Plan(AnimationRenderPlan plan) => JsonDocument.Parse(AnimationCanonicalJson.SerializeToUtf8(input with { Plan = plan })).RootElement.GetProperty("plan").GetRawText();
        Assert.Equal("""{"workers":3,"chunkFrames":300,"cuts":[100,200],"chunks":[{"index":0,"startFrame":0,"endFrame":100,"worker":0},{"index":1,"startFrame":100,"endFrame":200,"worker":1},{"index":2,"startFrame":200,"endFrame":300,"worker":2}]}""",
            Plan(AnimationRenderPlan.ForVideo(300, Cuts(true, true))));
        Assert.Equal("""{"workers":1,"chunkFrames":300,"chunks":[{"index":0,"startFrame":0,"endFrame":300,"worker":0}]}""",
            Plan(AnimationRenderPlan.ForVideo(300, Cuts(false, false))));
    }

    /// <summary>The overlay is of the format of its document. The sequence is who compares sizes (SequenceGraphicsTests).</summary>
    [Theory]
    [InlineData("horizontal-own-measures", 1920)]
    [InlineData("vertical-base-measures", 1080)]
    public void The_size_of_the_document_never_refuses_an_overlay(string document, int width)
    {
        var context = AnimationFixtures.LoadContext(AnimationFixtures.FullPath("context", "formats.context.json"));
        var composition = AnimationDocumentValidator.Validate(
            AnimationFixtures.ReadText(AnimationFixtures.FullPath("documents", "valid", document + ".json")), context).Composition!;
        Assert.Equal(width, composition.Width);
        Assert.DoesNotContain(AnimationOverlay.Check(composition, context.Manifest, 0, 30), issue => issue.Path is "/width" or "/height");
    }

    private static void AssertIssues(JsonElement expectedRoot, IReadOnlyList<AnimationIssue> actual)
    {
        var expected = expectedRoot.GetProperty("issues").EnumerateArray()
            .Select(issue => (issue.GetProperty("severity").GetString()!, issue.GetProperty("code").GetString()!, issue.GetProperty("path").GetString()!))
            .ToHashSet();
        var actualSet = Triples(actual);
        var missing = expected.Except(actualSet).ToArray();
        var extra = actualSet.Except(expected).ToArray();
        Assert.True(missing.Length == 0 && extra.Length == 0,
            "Faltando: " + string.Join("; ", missing) + " | A mais: " +
            string.Join("; ", actual.Where(issue => extra.Contains((issue.Severity, issue.Code, issue.Path)))
                .Select(issue => $"{issue.Severity} {issue.Code} {issue.Path}: {issue.Message}")));

        // Only the fixtures of withdrawn entries carry it: the text is what tells the author what to use instead.
        foreach (var issue in expectedRoot.GetProperty("issues").EnumerateArray())
        {
            if (issue.TryGetProperty("message", out var message))
                Assert.Equal(message.GetString(), actual.Single(item => item.Path == issue.GetProperty("path").GetString()).Message);
        }

        foreach (var issue in actual)
        {
            Assert.False(string.IsNullOrWhiteSpace(issue.Message), $"{issue.Code} {issue.Path} sem mensagem.");
        }
    }

    private static HashSet<(string, string, string)> Triples(IEnumerable<AnimationIssue> issues) =>
        issues.Select(issue => (issue.Severity, issue.Code, issue.Path)).ToHashSet();

    private static void AssertResolved(JsonElement resolved, AnimationComposition composition)
    {
        Assert.Equal(resolved.GetProperty("durationFrames").GetInt32(), composition.DurationFrames);
        using var serialized = JsonDocument.Parse(AnimationCanonicalJson.Serialize(composition));
        // v2 fixtures pin the version and the resolved audio; a v1 composition must not carry the v2 keys.
        if (resolved.TryGetProperty("version", out var version))
        {
            Assert.Equal(version.GetInt32(), composition.Version);
        }

        if (resolved.TryGetProperty("width", out var width))
        {
            Assert.Equal((width.GetInt32(), resolved.GetProperty("height").GetInt32()), (composition.Width, composition.Height));
        }

        // Only when the document has it, so a composition from before the field keeps its bytes.
        Assert.Equal(resolved.TryGetProperty("destination", out var expectedDestination) ? expectedDestination.GetString() : null,
            serialized.RootElement.TryGetProperty("destination", out var destination) ? destination.GetString() : null);

        if (resolved.TryGetProperty("words", out var words))
        {
            var actualWords = serialized.RootElement.GetProperty("words");
            foreach (var word in words.EnumerateArray())
            {
                Assert.True(AnimationFixtures.JsonEquals(actualWords[word.GetProperty("index").GetInt32()], word, ordered: true, out var difference), difference);
            }
        }

        foreach (var key in new[] { "music", "sonify" })
        {
            if (resolved.TryGetProperty(key, out var expectedAudio))
            {
                Assert.True(AnimationFixtures.JsonEquals(serialized.RootElement.GetProperty(key), expectedAudio, ordered: false, out var difference), difference);
            }

            if (composition.Version == 1)
            {
                Assert.False(serialized.RootElement.TryGetProperty(key, out _), $"composição v1 com {key}");
            }
        }

        var scenes = serialized.RootElement.GetProperty("scenes").EnumerateArray().ToArray();
        var expectedScenes = resolved.GetProperty("scenes").EnumerateArray().ToArray();
        Assert.Equal(expectedScenes.Length, scenes.Length);
        for (var i = 0; i < scenes.Length; i++)
        {
            var expected = expectedScenes[i];
            var actual = scenes[i];
            Assert.Equal(expected.GetProperty("id").GetString(), actual.GetProperty("id").GetString());
            Assert.Equal(expected.GetProperty("startFrame").GetInt32(), actual.GetProperty("startFrame").GetInt32());
            Assert.Equal(expected.GetProperty("endFrame").GetInt32(), actual.GetProperty("endFrame").GetInt32());
            if (expected.TryGetProperty("transition", out var transition))
            {
                Assert.True(AnimationFixtures.JsonEquals(actual.GetProperty("transition"), transition, ordered: true, out var difference), difference);
            }
            else
            {
                // Byte for byte what it was before transitions existed: a saved document keeps resolving to the same composition.
                Assert.Equal("""{"kind":"cut"}""", actual.GetProperty("transition").GetRawText());
            }

            if (expected.TryGetProperty("props", out var props))
            {
                Assert.True(AnimationFixtures.JsonEquals(actual.GetProperty("props"), props, ordered: false, out var difference), difference);
            }

            if (expected.TryGetProperty("layers", out var layers))
            {
                var actualLayers = actual.GetProperty("layers").EnumerateArray().ToArray();
                var expectedLayers = layers.EnumerateArray().ToArray();
                Assert.Equal(expectedLayers.Length, actualLayers.Length);
                for (var j = 0; j < actualLayers.Length; j++)
                {
                    Assert.Equal(expectedLayers[j].GetProperty("id").GetString(), actualLayers[j].GetProperty("id").GetString());
                    Assert.True(AnimationFixtures.JsonEquals(actualLayers[j].GetProperty("props"), expectedLayers[j].GetProperty("props"),
                        ordered: false, out var difference), difference);
                }
            }
            else if (actual.GetProperty("kind").GetString() == "template")
            {
                Assert.False(actual.TryGetProperty("layers", out _), "a template scene without layers keeps the shape it had");
            }
        }
    }

    private static AnimationRenderInput RenderInputFrom(JsonElement root, AnimationComposition composition)
    {
        var runtime = root.GetProperty("runtime");
        var browser = root.GetProperty("browser");
        var gpu = browser.GetProperty("gpu");
        var output = root.GetProperty("output");
        var encoder = root.GetProperty("encoder");
        var audio = root.GetProperty("audio");
        var jobId = root.GetProperty("jobId");
        return new AnimationRenderInput(
            jobId.ValueKind == JsonValueKind.Null ? null : jobId.GetGuid(),
            root.GetProperty("projectId").GetGuid(),
            root.GetProperty("revisionId").GetGuid(),
            root.GetProperty("profile").GetString()!,
            composition,
            new(runtime.GetProperty("contractVersion").GetInt32(), runtime.GetProperty("entry").GetString()!, runtime.GetProperty("bundleSha256").GetString()!),
            new(browser.GetProperty("executablePath").GetString()!, browser.GetProperty("version").GetString()!, browser.GetProperty("sha256").GetString()!,
                new(gpu.GetProperty("mode").GetString()!, NullableString(gpu.GetProperty("adapterLuid")), NullableString(gpu.GetProperty("expectedAdapter")))),
            new(root.GetProperty("ffmpeg").GetProperty("executablePath").GetString()!),
            root.GetProperty("fonts").EnumerateArray().Select(font => new AnimationRenderFont(
                font.GetProperty("token").GetString()!, font.GetProperty("family").GetString()!, font.GetProperty("path").GetString()!,
                font.GetProperty("sha256").GetString()!,
                new AnimationFontWeight(font.GetProperty("weight").GetProperty("min").GetInt32(), font.GetProperty("weight").GetProperty("max").GetInt32()),
                font.GetProperty("style").GetString()!)).ToArray(),
            root.GetProperty("assets").EnumerateArray().Select(asset => new AnimationRenderAsset(
                asset.GetProperty("assetId").GetString()!, asset.GetProperty("kind").GetString()!, asset.GetProperty("path").GetString()!,
                asset.GetProperty("sha256").GetString()!)).ToArray(),
            root.GetProperty("allowedRoots").EnumerateArray().Select(item => item.GetString()!).ToArray(),
            root.GetProperty("workDir").GetString()!,
            CaptureFrom(root.GetProperty("capture")),
            PlanFrom(root.GetProperty("plan")),
            root.TryGetProperty("frames", out var frames) ? frames.EnumerateArray().Select(frame => frame.GetInt32()).ToArray() : null,
            encoder.ValueKind == JsonValueKind.Null
                ? null
                : new AnimationRenderEncoder(encoder.GetProperty("preference").EnumerateArray().Select(item => item.GetString()!).ToArray()),
            audio.ValueKind == JsonValueKind.Null
                ? null
                : new AnimationRenderAudio(new(
                    audio.GetProperty("mix").GetProperty("path").GetString()!,
                    audio.GetProperty("mix").GetProperty("sha256").GetString()!,
                    audio.GetProperty("mix").GetProperty("durationSeconds").GetDouble())),
            new AnimationRenderOutput(
                OptionalString(output, "partialPath"), OptionalString(output, "finalPath"), OptionalString(output, "framesDir"),
                output.GetProperty("frameHashesPath").GetString()!))
        {
            // v3 only: the overlay frame range (the writer then emits version 3).
            Overlay = root.TryGetProperty("overlay", out var overlay)
                ? new AnimationRenderOverlay(overlay.GetProperty("startFrame").GetInt32(), overlay.GetProperty("endFrame").GetInt32())
                : null,
        };
    }

    private static AnimationRenderCapture CaptureFrom(JsonElement capture)
    {
        var quality = capture.GetProperty("quality");
        return new(capture.GetProperty("method").GetString()!, NullableString(capture.GetProperty("fallback")),
            capture.GetProperty("format").GetString()!, quality.ValueKind == JsonValueKind.Null ? null : quality.GetInt32(),
            capture.GetProperty("deviceScaleFactor").GetDouble(), capture.GetProperty("outputWidth").GetInt32(),
            capture.GetProperty("outputHeight").GetInt32());
    }

    private static AnimationRenderPlan PlanFrom(JsonElement plan)
    {
        var chunkFrames = plan.GetProperty("chunkFrames");
        return new(plan.GetProperty("workers").GetInt32(), chunkFrames.ValueKind == JsonValueKind.Null ? null : chunkFrames.GetInt32(),
            plan.GetProperty("chunks").EnumerateArray().Select(chunk => new AnimationRenderChunk(
                chunk.GetProperty("index").GetInt32(), chunk.GetProperty("startFrame").GetInt32(),
                chunk.GetProperty("endFrame").GetInt32(), chunk.GetProperty("worker").GetInt32())).ToArray())
        {
            Cuts = plan.TryGetProperty("cuts", out var cuts) ? cuts.EnumerateArray().Select(cut => cut.GetInt32()).ToArray() : null,
        };
    }

    private static string? NullableString(JsonElement element) => element.ValueKind == JsonValueKind.Null ? null : element.GetString();

    private static string? OptionalString(JsonElement obj, string name) => obj.TryGetProperty(name, out var value) ? value.GetString() : null;

    private sealed class PlanComparer : IEqualityComparer<AnimationRenderPlan>
    {
        public bool Equals(AnimationRenderPlan? x, AnimationRenderPlan? y) =>
            x is not null && y is not null && x.Workers == y.Workers && x.ChunkFrames == y.ChunkFrames && (x.Cuts ?? []).SequenceEqual(y.Cuts ?? []) && x.Chunks.SequenceEqual(y.Chunks);

        public int GetHashCode(AnimationRenderPlan obj) => obj.Workers;
    }
}
