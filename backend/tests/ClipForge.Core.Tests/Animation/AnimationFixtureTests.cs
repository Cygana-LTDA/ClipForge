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
                chunk.GetProperty("endFrame").GetInt32(), chunk.GetProperty("worker").GetInt32())).ToArray());
    }

    private static string? NullableString(JsonElement element) => element.ValueKind == JsonValueKind.Null ? null : element.GetString();

    private static string? OptionalString(JsonElement obj, string name) => obj.TryGetProperty(name, out var value) ? value.GetString() : null;

    private sealed class PlanComparer : IEqualityComparer<AnimationRenderPlan>
    {
        public bool Equals(AnimationRenderPlan? x, AnimationRenderPlan? y) =>
            x is not null && y is not null && x.Workers == y.Workers && x.ChunkFrames == y.ChunkFrames && x.Chunks.SequenceEqual(y.Chunks);

        public int GetHashCode(AnimationRenderPlan obj) => obj.Workers;
    }
}
