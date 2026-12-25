using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

/// <summary>The lint profile of the render input, its sampled frames, the render gate and the validation of lint results.</summary>
public sealed class AnimationLintTests
{
    private static AnimationComposition Composition(string document = "all-prop-types.json")
    {
        var result = AnimationDocumentValidator.Validate(File.ReadAllBytes(AnimationFixtures.FullPath("documents", "valid", document)),
            AnimationFixtures.DefaultContext);
        Assert.True(result.Valid);
        return result.Composition!;
    }

    [Fact]
    public void The_lint_fixture_samples_the_frames_the_core_plans_and_captures_like_the_frame_profile()
    {
        using var fixture = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("render-input", "lint.json")));
        var root = fixture.RootElement;
        var composition = Composition().WithRevisionId(root.GetProperty("revisionId").GetGuid());

        Assert.Equal(root.GetProperty("frames").EnumerateArray().Select(frame => frame.GetInt32()), AnimationLint.SampleFrames(composition));
        var capture = root.GetProperty("capture");
        Assert.Equal(new AnimationRenderCapture(capture.GetProperty("method").GetString()!, capture.GetProperty("fallback").GetString(),
            capture.GetProperty("format").GetString()!, null, capture.GetProperty("deviceScaleFactor").GetDouble(),
            capture.GetProperty("outputWidth").GetInt32(), capture.GetProperty("outputHeight").GetInt32()), AnimationRenderCapture.ForProfile("lint"));
        Assert.Equal(["lintPath", "frameHashesPath"], root.GetProperty("output").EnumerateObject().Select(property => property.Name));
        Assert.True(AnimationRenderProfiles.IsStill("lint"));
        Assert.True(AnimationRenderProfiles.IsStill("frame"));
        Assert.False(AnimationRenderProfiles.IsStill("delivery"));
    }

    [Fact]
    public void Sample_frames_cover_every_tenth_frame_scene_edges_middles_and_layer_edges()
    {
        var composition = Composition("template-and-layers.json");
        Assert.Contains(composition.Scenes, scene => scene.Layers is { Count: > 0 });
        var frames = AnimationLint.SampleFrames(composition);
        Assert.Equal(frames.Order().Distinct(), frames);
        Assert.Equal(0, frames[0]);
        Assert.Equal(composition.DurationFrames - 1, frames[^1]);
        foreach (var scene in composition.Scenes)
        {
            Assert.Contains(scene.StartFrame, frames);
            Assert.Contains(scene.StartFrame + (scene.DurationFrames - 1) / 2, frames);
            Assert.Contains(scene.EndFrame - 1, frames);
            foreach (var layer in scene.Layers ?? [])
            {
                Assert.Contains(scene.StartFrame + layer.StartFrame, frames);
                Assert.Contains(scene.StartFrame + layer.EndFrame - 1, frames);
            }
        }
        Assert.All(Enumerable.Range(0, composition.DurationFrames).Where(frame => frame % AnimationLint.SampleStride == 0),
            frame => Assert.Contains(frame, frames));
    }

    /// <summary>The renderer measures nothing while a scene enters: its first frame alone has to be in the sample.</summary>
    [Fact]
    public void Sample_frames_include_the_first_frame_after_each_transition()
    {
        var composition = Composition("v2-transitions.json");
        var frames = AnimationLint.SampleFrames(composition);
        var entering = composition.Scenes.Where(scene => scene.Transition.DurationFrames is not null).ToArray();
        Assert.Equal(5, entering.Length);
        Assert.All(entering, scene => Assert.Contains(scene.StartFrame + scene.Transition.DurationFrames!.Value, frames));
    }

    /// <summary>
    /// The same frames as «the layout lint measures the points and the turns» in animation/tests/motion-move.test.ts and «the
    /// ends of a link to a clock» in links.test.ts.
    /// </summary>
    // 72, 80 and 101 are measured anyway. The curve turns between 80 and 81.
    [Theory]
    [InlineData("track-word.json", new[] { 9, 28, 51, 55, 81, 117, 213 })]
    [InlineData("links.json", new[] { 17, 18 })]
    public void Sample_frames_include_the_points_and_turns_of_animated_values(string document, int[] expected)
    {
        var context = AnimationFixtures.LoadContext(AnimationFixtures.FullPath("context", "templates.context.json"));
        var composition = AnimationDocumentValidator.Validate(File.ReadAllBytes(AnimationFixtures.FullPath("documents", "valid", document)), context).Composition!;
        var plain = composition with
        {
            Scenes = composition.Scenes.Select(scene => scene with
            {
                Props = scene.Props is null ? null : [],
                Layers = scene.Layers?.Select(layer => layer with { Props = [] }).ToArray(),
            }).ToArray(),
        };
        Assert.Equal(expected, AnimationLint.SampleFrames(composition).Except(AnimationLint.SampleFrames(plain)));
    }

    /// <summary>
    /// The renderer decides whether a text that crosses the edge of the safe area only passes by, from these frames
    /// (animation/tests/lint-passage.test.ts runs the same cases to the end). Every place where the text stops is in them.
    /// </summary>
    [Fact]
    public void Sample_frames_of_the_shared_passages_are_the_ones_the_lint_judges()
    {
        using var fixture = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("lint", "passages.json")));
        var duration = fixture.RootElement.GetProperty("durationFrames").GetInt32();
        var composition = Composition("template-and-layers.json");
        var scene = composition.Scenes.First(item => item.Layers is { Count: > 0 });
        var layer = scene.Layers![0];
        Assert.All(fixture.RootElement.GetProperty("cases").EnumerateArray().Concat(fixture.RootElement.GetProperty("walks").EnumerateArray()), item =>
        {
            var props = item.TryGetProperty("walk", out var walk) ? walk : item.GetProperty("move");
            var move = layer with { StartFrame = 0, EndFrame = duration, Props = JsonNode.Parse(props.GetRawText())!.AsObject() };
            var one = composition with
            {
                DurationFrames = duration,
                Scenes = [scene with { StartFrame = 0, EndFrame = duration, DurationFrames = duration, Transition = composition.Scenes[0].Transition, Layers = [move] }],
            };
            Assert.Equal(item.GetProperty("frames").EnumerateArray().Select(frame => frame.GetInt32()), AnimationLint.SampleFrames(one));
        });
    }

    [Fact]
    public void The_lint_output_path_is_written_before_the_frame_hashes_and_only_when_set()
    {
        var output = new AnimationRenderOutput(null, null, null, "C:/w/frame-hashes.json") { LintPath = "C:/w/lint.json" };
        var input = new AnimationRenderInput(null, Guid.NewGuid(), Guid.NewGuid(), AnimationRenderProfiles.Lint, Composition(),
            new AnimationRenderRuntime(1, "C:/r/index.html", new string('a', 64)),
            new AnimationRenderBrowser("C:/b/chrome.exe", "159.0.8154.59", new string('b', 64), new AnimationRenderGpu("software", null, null)),
            new AnimationRenderFfmpeg("C:/f/ffmpeg.exe"), [], [], ["C:/r"], "C:/w", AnimationRenderCapture.ForProfile("lint"),
            AnimationRenderPlan.ForFrames(), [0, 10], null, null, output);
        var json = JsonNode.Parse(AnimationCanonicalJson.Serialize(input))!.AsObject();
        Assert.Equal(["lintPath", "frameHashesPath"], json["output"]!.AsObject().Select(property => property.Key));
        Assert.Equal("lint", json["profile"]!.GetValue<string>());
        var frame = JsonNode.Parse(AnimationCanonicalJson.Serialize(input with { Output = new AnimationRenderOutput(null, null, "C:/w/frames", "C:/w/h.json") }))!;
        Assert.Equal(["framesDir", "frameHashesPath"], frame["output"]!.AsObject().Select(property => property.Key));
    }

    [Fact]
    public void Only_delivery_is_blocked_and_only_by_errors()
    {
        var error = new AnimationIssue("error", "lint.flash", "/scenes/0", "x", Frame: 3);
        var warning = new AnimationIssue("warning", "lint.static_segment", "/scenes/0", "x", Frame: 3);
        Assert.True(AnimationLint.BlocksProfile("delivery", [warning, error]));
        Assert.False(AnimationLint.BlocksProfile("delivery", [warning]));
        Assert.False(AnimationLint.BlocksProfile("draft", [error]));
        Assert.Equal("warning", AnimationLint.SeverityOf("lint.contrast.near"));
        Assert.Equal("error", AnimationLint.SeverityOf("lint.contrast.low"));
    }

    private static byte[] Result(AnimationComposition composition, string issues, string? sha = null) => Encoding.UTF8.GetBytes($$"""
        {"revisionId":"x","documentSha256":"{{sha ?? composition.DocumentSha256}}","profile":"lint","environment":{},"layoutFrames":[0,10],
         "motion":{"frames":150},"summary":{"errors":1,"warnings":0},"issues":[{{issues}}]}
        """);

    [Fact]
    public void A_lint_result_is_read_with_its_issues_and_frames()
    {
        var composition = Composition();
        var result = AnimationLint.ParseResult(Result(composition, """
            {"severity":"error","code":"lint.safe_area.minimum","path":"/scenes/0/props/layout","message":"Texto fora","frame":149,
             "expected":"topo 120","actual":"base 268","hint":"Altere"},
            {"severity":"warning","code":"lint.static_segment","path":"/scenes/0","message":"Parado","frame":0}
            """), composition);
        Assert.Equal((1, 1, 2), (result.Errors, result.Warnings, result.LayoutFrames));
        var first = result.Issues[0];
        Assert.Equal(("error", "lint.safe_area.minimum", "/scenes/0/props/layout", 149), (first.Severity, first.Code, first.Path, first.Frame));
        Assert.Equal("base 268", first.Actual!.GetValue<string>());
        Assert.Equal("Altere", first.Hint);
        Assert.Null(result.Issues[1].Expected);
    }

    [Fact]
    public void The_static_pen_over_text_check_is_a_warning_that_never_blocks()
    {
        // F5: animation/src/templates/static-checks.ts writes it to the same lint.json (TS LintCodes.devBoardPenOverText).
        var composition = Composition();
        var result = AnimationLint.ParseResult(Result(composition, """
            {"severity":"warning","code":"template.dev_board.pen_over_text","path":"/scenes/0/props/steps/6","message":"Lápis sobre texto","frame":42,"hint":"Afaste"}
            """), composition);
        Assert.Equal((0, 1), (result.Errors, result.Warnings));
        Assert.False(AnimationLint.BlocksProfile("delivery", result.Issues));
        Assert.Throws<InvalidDataException>(() => AnimationLint.ParseResult(Result(composition, """
            {"severity":"error","code":"template.dev_board.pen_over_text","path":"/scenes/0","message":"m","frame":0}
            """), composition));
    }

    [Fact]
    public void The_small_text_check_is_a_warning_that_never_blocks()
    {
        // F6: critical text or caption at 24–32 px (TS LintCodes.textSmall); 24 px stays the blocking lint.text.too_small.
        var composition = Composition();
        var result = AnimationLint.ParseResult(Result(composition, """
            {"severity":"warning","code":"lint.text.small","path":"/scenes/0/props/caption","message":"Texto pequeno","frame":12,"expected":">= 32 px","actual":"28 px"}
            """), composition);
        Assert.Equal((0, 1), (result.Errors, result.Warnings));
        Assert.Equal("warning", AnimationLint.SeverityOf("lint.text.small"));
        Assert.Equal("warning", AnimationLint.SeverityOf("lint.lottie.text_unmeasured"));
        Assert.Equal("error", AnimationLint.SeverityOf("lint.text.too_small"));
        Assert.False(AnimationLint.BlocksProfile("delivery", result.Issues));
        Assert.Throws<InvalidDataException>(() => AnimationLint.ParseResult(Result(composition, """
            {"severity":"error","code":"lint.text.small","path":"/scenes/0","message":"m","frame":0}
            """), composition));
    }

    [Theory]
    [InlineData("lint.caption.object_overlap")]
    [InlineData("lint.caption.tone_mid_sentence")]
    [InlineData("lint.caption.keyword_contrast")]
    [InlineData("lint.picture.cropped")]
    [InlineData("lint.text.touching")]
    [InlineData("lint.pattern.text_covered")]
    [InlineData("lint.pattern.copy_off_screen")]
    public void The_checks_that_only_advise_are_accepted_as_warnings_and_refused_as_errors(string code)
    {
        // TS: LintCodes.captionObjectOverlap, captionToneMidSentence, pictureCropped and textTouching.
        var composition = Composition();
        string Issue(string severity) => $$"""{"severity":"{{severity}}","code":"{{code}}","path":"/scenes/0/layers/1/props/y","message":"m","frame":0,"expected":"a","actual":"b","hint":"c"}""";
        var result = AnimationLint.ParseResult(Result(composition, Issue("warning")), composition);
        Assert.Equal((0, 1), (result.Errors, result.Warnings));
        Assert.False(AnimationLint.BlocksProfile("delivery", result.Issues));
        Assert.Throws<InvalidDataException>(() => AnimationLint.ParseResult(Result(composition, Issue("error")), composition));
    }

    [Theory]
    [InlineData("""{"severity":"error","code":"lint.unknown","path":"/scenes/0","message":"m","frame":0}""")]
    [InlineData("""{"severity":"warning","code":"lint.flash","path":"/scenes/0","message":"m","frame":0}""")]
    [InlineData("""{"severity":"error","code":"lint.flash","path":"/data/0","message":"m","frame":0}""")]
    [InlineData("""{"severity":"error","code":"lint.flash","path":"/scenes/0","message":"m","frame":150}""")]
    [InlineData("""{"severity":"error","code":"lint.flash","path":"/scenes/0","message":"","frame":0}""")]
    [InlineData("""{"severity":"error","code":"lint.flash","path":"/scenes/0","message":"m","frame":0,"extra":1}""")]
    [InlineData("""{"severity":"error","code":"lint.flash","path":"/scenes/0","message":"m","frame":0,"actual":3}""")]
    [InlineData("""{"severity":"error","code":"lint.flash","path":"/scenes/0","message":"m"}""")]
    public void A_lint_result_outside_the_contract_is_refused_whole(string issue)
    {
        var composition = Composition();
        Assert.Throws<InvalidDataException>(() => AnimationLint.ParseResult(Result(composition, issue), composition));
    }

    [Fact]
    public void A_lint_result_of_another_document_or_not_json_is_refused()
    {
        var composition = Composition();
        Assert.Throws<InvalidDataException>(() => AnimationLint.ParseResult(Result(composition, "", new string('0', 64)), composition));
        Assert.Throws<InvalidDataException>(() => AnimationLint.ParseResult("{"u8, composition));
        Assert.Throws<InvalidDataException>(() => AnimationLint.ParseResult("[]"u8, composition));
    }
}
