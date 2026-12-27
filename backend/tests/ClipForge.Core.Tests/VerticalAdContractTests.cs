using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;
using Xunit.Abstractions;

namespace ClipForge.Core.Tests;

public sealed class VerticalAdEditContractTests(ITestOutputHelper output)
{
    [Fact]
    public void Irisac_v1_edit_is_read_as_a_single_main_source()
    {
        var edit = VerticalAdEditContract.Parse(Read("edit-v1-irisac.json")).Require();

        Assert.Equal(1, edit.Version);
        Assert.Equal("irisac", edit.Brand);
        var source = Assert.Single(edit.Sources);
        Assert.Equal(VerticalAdEditContract.MainSourceId, source.Id);
        Assert.Equal("C:/gravacoes/irisac.mov", source.File);
        Assert.Equal("auto", edit.TonemapOf(source));
        Assert.Equal(["R1", "R2", "R3", "D"], edit.Takes.Select(take => take.Id));
        Assert.All(edit.Takes, take => Assert.Equal(VerticalAdEditContract.MainSourceId, take.Source));
        Assert.All(edit.Takes, take => Assert.Equal(new VerticalAdFrame(1.2, 0, 220, 648, 690), take.Frame));
        Assert.NotNull(edit.Music);
        Assert.Equal("R1:IRISAC", edit.Music!.DropOn!.Raw);
        Assert.True(edit.Music.HasEnding);
        Assert.Empty(edit.Colors);
        Assert.Null(edit.Overlay.Html);
        Assert.Equal("artifacts/vertical-ad/irisac-003/003 - Quem responde no sábado (skill).mp4", edit.Output);
    }

    [Fact]
    public void Pixel_v1_edit_keeps_unknown_provenance_fields_and_has_no_music()
    {
        // takes[].raw is a provenance note ignored by build.py; refusing it would reject a delivered video.
        var edit = VerticalAdEditContract.Parse(Read("edit-v1-pixel.json")).Require();

        Assert.Null(edit.Music);
        Assert.Equal(4, edit.Takes.Count);
        Assert.Equal(new VerticalAdFrame(1.1, 54, 120, 560, 700), edit.Frame);
    }

    [Fact]
    public void V2_edit_resolves_sources_and_overrides_the_frame_field_by_field()
    {
        var edit = VerticalAdEditContract.Parse(Read("edit-v2-pixel.json")).Require();

        Assert.Equal(2, edit.Version);
        Assert.Equal(["A", "B"], edit.Sources.Select(source => source.Id));
        Assert.Equal("auto", edit.TonemapOf(edit.Sources[0]));
        Assert.Equal("off", edit.TonemapOf(edit.Sources[1]));
        var first = edit.Takes[0];
        Assert.Equal("A", first.Source);
        Assert.Equal(new VerticalAdFrame(1.1, 0, 120, 600, 650), first.Frame);
        Assert.Equal(new VerticalAdFrame(1.1, 54, 120, 540, 700), edit.Takes[1].Frame);
        Assert.Equal("B", edit.SourceOf(edit.Takes[1]).Id);
        Assert.Equal("#F2A93B", edit.Colors["problem"]);
        Assert.Equal("scene.html", edit.Overlay.Html);
        Assert.Equal("scene.css", edit.Overlay.Css);
        Assert.Equal(VerticalAdAnchorKind.WordIndex, edit.Music!.DropOn!.Kind);
    }

    [Theory]
    [InlineData("edit-invalid-unknown-version.json", "unsupported_version", "$.version")]
    [InlineData("edit-v2-invalid-missing-source.json", "unknown_source", "$.takes[1].source")]
    [InlineData("edit-v2-invalid-duplicate-take.json", "duplicate_take_id", "$.takes[1].id")]
    [InlineData("edit-v2-invalid-end-before-start.json", "end_before_start", "$.takes[0].end")]
    [InlineData("edit-v2-invalid-top-level-source.json", "top_level_source_forbidden", "$.source")]
    [InlineData("edit-v2-invalid-color.json", "invalid_color", "$.colors.problem")]
    [InlineData("edit-v2-invalid-anchor-word.json", "unresolvable_anchor", "$.sfx[1].at")]
    [InlineData("edit-v2-invalid-anchor-take.json", "unresolvable_anchor", "$.glitch[0].at")]
    [InlineData("edit-v1-invalid-take-frame.json", "take_frame_requires_v2", "$.takes[0].frame")]
    [InlineData("edit-v1-invalid-sources.json", "sources_requires_v2", "$.sources")]
    [InlineData("edit-v1-invalid-fractional-crop.json", "invalid_type", "$.frame.cropX")]
    // v2 mirrors adlib.validate_frame / _load_sources: unknown keys and nulls are errors, never ignored.
    [InlineData("edit-v2-invalid-frame-unknown-key.json", "unknown_property", "$.frame.cropx")]
    [InlineData("edit-v2-invalid-take-frame-unknown-key.json", "unknown_property", "$.takes[0].frame.zoom")]
    [InlineData("edit-v2-invalid-source-unknown-key.json", "unknown_property", "$.sources.A.lut")]
    [InlineData("edit-v2-invalid-frame-null.json", "invalid_type", "$.frame")]
    [InlineData("edit-v2-invalid-take-frame-null.json", "invalid_type", "$.takes[0].frame")]
    [InlineData("edit-v2-invalid-source-tonemap-null.json", "invalid_type", "$.sources.A.tonemap")]
    [InlineData("edit-v2-invalid-frame-field-null.json", "invalid_type", "$.frame.scale")]
    [InlineData("edit-v2-invalid-take-frame-face-null.json", "invalid_face", "$.takes[0].frame.face")]
    // capstyle.validate_style: caption y is the line centre, 60-1860; unknown keys are errors.
    [InlineData("edit-v2-invalid-caption-y.json", "out_of_range", "$.takes[0].caption.y")]
    [InlineData("edit-v2-invalid-caption-unknown-key.json", "unknown_property", "$.captions.style.Y")]
    // adlib.validate_redact: boxes inside the 1080x1920 output, keys in time order and within the take, known modes.
    [InlineData("edit-v2-invalid-redact-box-outside.json", "redact_box_outside_frame", "$.takes[0].redact[0].keys[1].box")]
    [InlineData("edit-v2-invalid-redact-keys-order.json", "redact_keys_out_of_order", "$.takes[0].redact[0].keys[1].at")]
    [InlineData("edit-v2-invalid-redact-after-end.json", "redact_after_take_end", "$.takes[0].redact[0].keys[1].at")]
    [InlineData("edit-v2-invalid-redact-mode.json", "invalid_redact_mode", "$.takes[0].redact[0].mode")]
    // capstyle.validate_face_checked: {by, at, note?} only per take, a real date, never a bare true.
    [InlineData("edit-v2-invalid-face-checked-date.json", "invalid_date", "$.takes[0].caption.faceChecked.at")]
    [InlineData("edit-v2-invalid-face-checked-true.json", "invalid_type", "$.takes[0].caption.faceChecked")]
    [InlineData("edit-v2-invalid-face-checked-global.json", "unknown_property", "$.captions.style.faceChecked")]
    [InlineData("edit-v2-invalid-face-checked-missing-by.json", "missing_property", "$.takes[1].caption.faceChecked.by")]
    // capstyle.split_take_caption: hide is true or false, only per take, and alone when true.
    [InlineData("edit-v2-invalid-caption-hide-with-style.json", "caption_hide_with_style", "$.takes[0].caption.hide")]
    [InlineData("edit-v2-invalid-caption-hide-null.json", "invalid_type", "$.takes[0].caption.hide")]
    [InlineData("edit-v2-invalid-caption-hide-global.json", "unknown_property", "$.captions.style.hide")]
    // adlib.validate_logo: the name of a logo of the kit; onDark is the kit's rule, not a logo.
    [InlineData("edit-v2-invalid-logo.json", "invalid_logo", "$.logo")]
    public void Invalid_edits_are_rejected_with_an_explicit_error(string fixture, string code, string path)
    {
        var result = VerticalAdEditContract.Parse(Read(fixture));

        Assert.False(result.IsValid);
        Assert.Null(result.Value);
        Assert.Contains(result.Errors, error => error.Code == code && error.Path == path);
    }

    [Fact]
    public void Caption_style_is_read_as_a_default_and_per_take()
    {
        var edit = VerticalAdEditContract.Parse(Read("edit-v2-caption-style.json")).Require();

        Assert.Equal(new VerticalAdCaptionStyle(900, 46, new VerticalAdCaptionOutline(false, 1.5, null),
            new VerticalAdCaptionShadow("strong", null, null, null, null)), edit.CaptionStyle);
        Assert.Equal(new VerticalAdCaptionStyle(1205, null, new VerticalAdCaptionOutline(true, 0, null),
            new VerticalAdCaptionShadow(null, 0, 2, 8, "#00000099")), edit.Takes[0].Caption);
        Assert.Null(edit.Takes[1].Caption);
        // without the fields nothing changes
        var plain = VerticalAdEditContract.Parse(Read("edit-v2-pixel.json")).Require();
        Assert.Null(plain.CaptionStyle);
        Assert.All(plain.Takes, take => Assert.Null(take.Caption));
    }

    [Fact]
    public void Face_check_is_read_per_take_and_leaves_the_style_alone()
    {
        // Shiva Switch parte 2 (09/12): capface.py took the hands for the face on every review; the person who looked
        // at the frames records it in takes[].caption.faceChecked, which is review metadata, not a style.
        var edit = VerticalAdEditContract.Parse(Read("edit-v2-caption-face-checked.json")).Require();

        Assert.Equal(new VerticalAdFaceCheck("Leon", "2026-12-09", "mãos no peito, legenda no peito"), edit.Takes[0].Caption!.FaceChecked);
        Assert.Equal(1205, edit.Takes[0].Caption!.Y);
        Assert.Equal(new VerticalAdCaptionStyle(null, null, null, null, new VerticalAdFaceCheck("Leon", "2026-12-09", null)),
            edit.Takes[1].Caption);
        // the same style without the check reads as before
        var style = VerticalAdEditContract.Parse(Read("edit-v2-caption-style.json")).Require();
        Assert.Equal(style.Takes[0].Caption, edit.Takes[0].Caption! with { FaceChecked = null });
    }

    [Fact]
    public void Caption_hide_is_read_per_take()
    {
        // IRISAC "O desconto das duas" (09/12): the speech was read from a chat bubble on screen, and the caption of those
        // takes was hidden by hand in timeline.js. takes[].caption.hide says it in the edit.
        var edit = VerticalAdEditContract.Parse(Read("edit-v2-caption-hide.json")).Require();

        Assert.Equal(new VerticalAdCaptionStyle(null, null, null, null, null, Hide: true), edit.Takes[0].Caption);
        Assert.Equal(new VerticalAdCaptionStyle(1205, null, null, null), edit.Takes[1].Caption);
        Assert.False(edit.Takes[1].Caption!.Hide);
        // without the field nothing changes
        var style = VerticalAdEditContract.Parse(Read("edit-v2-caption-style.json")).Require();
        Assert.All(style.Takes, take => Assert.False(take.Caption?.Hide ?? false));
    }

    [Theory]
    [InlineData("edit-v1-without-frame.json")]
    [InlineData("edit-v2-without-frame.json")]
    public void Top_level_frame_is_optional_and_defaults_like_the_skill(string fixture)
    {
        // adlib.FRAME_DEFAULTS: scale 1.2, cropX 0, cropY 220, face [648, 690].
        var edit = VerticalAdEditContract.Parse(Read(fixture)).Require();

        Assert.Equal(new VerticalAdFrame(1.2, 0, 220, 648, 690), edit.Frame);
        var expected = edit.Version == 2 ? new VerticalAdFrame(1.2, 0, 100, 648, 690) : edit.Frame;
        Assert.Equal(expected, Assert.Single(edit.Takes).Frame);
    }

    [Fact]
    public void Duplicate_keys_and_non_object_roots_are_rejected()
    {
        Assert.Equal("duplicate_property", VerticalAdEditContract.Parse("""{"schema":"a","schema":"b"}""").Errors.Single().Code);
        Assert.Equal("invalid_root", VerticalAdEditContract.Parse("[]").Errors.Single().Code);
        Assert.Equal("invalid_json", VerticalAdEditContract.Parse("{\"schema\": ").Errors.Single().Code);
    }

    [Fact]
    public void Free_picture_speed_and_logo_are_read_like_the_skill()
    {
        // The same document tests/test_picture_takes.py loads with adlib.load_edit (Shiva 09/12).
        var edit = VerticalAdEditContract.Parse(Read("edit-v2-picture-speed.json")).Require();

        Assert.Equal(new VerticalAdPicture("b0326", 10.55, false, 70.55, 8, 8), edit.Takes[1].Picture);
        Assert.Equal(new VerticalAdPicture("b0326", 72, false, 92, 12, 1), edit.Takes[3].Picture);
        Assert.Equal("red", edit.Logo);
        Assert.Null(VerticalAdEditContract.Parse(Read("edit-v2-pixel.json")).Require().Logo);

        // overlay_folder.overlay_logo_key: the kit decides which names exist (onDark is not a logo)
        Assert.Empty(VerticalAdEditContract.ValidateLogo(edit, ["vertical", "symbol", "red", "color"]));
        var error = Assert.Single(VerticalAdEditContract.ValidateLogo(edit, ["vertical", "symbol"]));
        Assert.Equal("unknown_logo", error.Code);
        Assert.Equal("$.logo", error.Path);
    }

    [Theory]
    [InlineData("mint", null)]          // not in the kit: a colour of this video (overlay_folder.apply_color_overrides)
    [InlineData("font", "invalid_color_key")]
    [InlineData("accentRgb", "invalid_color_key")]
    [InlineData("a b", "invalid_color_key")]
    public void A_colour_key_only_has_to_be_a_name_brand_css_can_write(string key, string? code)
    {
        var doc = JsonNode.Parse(Read("edit-v2-pixel.json"))!.AsObject();
        doc["colors"] = new JsonObject { [key] = "#9FE8C7" };
        var result = VerticalAdEditContract.Parse(doc.ToJsonString());
        if (code is null) Assert.Equal("#9FE8C7", result.Require().Colors[key]);
        else Assert.Contains(result.Errors, error => error.Code == code && error.Path == $"$.colors.{key}");
    }

    [Fact]
    public void Timeline_is_frame_exact_like_the_skill()
    {
        var edit = VerticalAdEditContract.Parse(Read("edit-v1-irisac.json")).Require();
        var timeline = VerticalAdEditContract.ComputeTimeline(edit);

        Assert.Equal(120, (int)Math.Round(timeline.Intro * 30));
        Assert.Equal([124, 99, 75, 69], timeline.Takes.Select(take => take.Frames));
        Assert.Equal(4.0, timeline.Takes[0].Out, 6);
        Assert.Equal(timeline.Takes[^1].OutEnd, timeline.EndCard, 6);
        Assert.Equal(120 + 124 + 99 + 75 + 69 + 105, timeline.TotalFrames);
    }

    [Theory]
    [InlineData("D:AtomX", 15.607)]
    [InlineData("D:atomx-0.1", 15.507)]
    [InlineData("M1@2", 6.74)]
    [InlineData("M2", 10.7)]
    [InlineData("end+0.5", 19.3667)]
    [InlineData("total", 22.3667)]
    public void Timing_resolves_anchors_like_the_skill(string text, double expected)
    {
        var timing = VerticalAdTimingContract.Parse(Read("timing-atomx.js")).Require();
        Assert.True(VerticalAdAnchor.TryParse(text, out var anchor, out _));

        Assert.Equal(expected, VerticalAdTimingContract.Resolve(anchor!, timing, out var error)!.Value, 3);
        Assert.Null(error);
    }

    [Fact]
    public void Timing_reports_anchors_missing_from_the_last_build()
    {
        var timing = VerticalAdTimingContract.Parse(Read("timing-atomx.js")).Require();
        Assert.True(VerticalAdAnchor.TryParse("D:AtomX#2", out var anchor, out _));

        Assert.Null(VerticalAdTimingContract.Resolve(anchor!, timing, out var error));
        Assert.NotNull(error);
        Assert.False(VerticalAdTimingContract.Parse("window.TIMING = {};").IsValid);
    }

    [Theory]
    [InlineData("R2", 8.1333)]
    [InlineData("R2:fila-0.2", 7.9333)]
    [InlineData("end+1.69", 17.9233)]
    [InlineData("total", 19.7333)]
    public void Earliest_anchor_time_is_a_lower_bound_from_take_starts(string text, double expected)
    {
        var edit = VerticalAdEditContract.Parse(Read("edit-v1-irisac.json")).Require();
        var timeline = VerticalAdEditContract.ComputeTimeline(edit);
        Assert.True(VerticalAdAnchor.TryParse(text, out var anchor, out _));

        Assert.Equal(expected, VerticalAdEditContract.EarliestTime(anchor!, timeline), 3);
    }

    [Theory]
    [InlineData("R1", VerticalAdAnchorKind.TakeStart, "R1", 0.0)]
    [InlineData("R1:recado-0.39", VerticalAdAnchorKind.Word, "R1", -0.39)]
    [InlineData("R1:o#2", VerticalAdAnchorKind.Word, "R1", 0.0)]
    [InlineData("R2@2+0.1", VerticalAdAnchorKind.WordIndex, "R2", 0.1)]
    [InlineData("end+1.69", VerticalAdAnchorKind.EndCard, null, 1.69)]
    [InlineData("total", VerticalAdAnchorKind.Total, null, 0.0)]
    [InlineData("R1: IRISAC - 0.1", VerticalAdAnchorKind.Word, "R1", -0.1)]
    public void Anchor_grammar_matches_the_python_resolver(string text, VerticalAdAnchorKind kind, string? take, double offset)
    {
        Assert.True(VerticalAdAnchor.TryParse(text, out var anchor, out var error), error);
        Assert.Equal(kind, anchor!.Kind);
        Assert.Equal(take, anchor.TakeId);
        Assert.Equal(offset, anchor.Offset, 6);
    }

    [Theory]
    [InlineData("")]
    [InlineData("4.2")]
    [InlineData("+0.5")]
    [InlineData("R1@x")]
    [InlineData("R1:o#0")]
    [InlineData("R1:a#2#3")]
    [InlineData("../R1")]
    public void Malformed_anchors_are_refused(string text) =>
        Assert.False(VerticalAdAnchor.TryParse(text, out _, out _));

    [Theory]
    [InlineData("001 - Com trilha.mp4", true)]
    [InlineData("012 - Antes de automatizar, desenhe a exceção.mp4", true)]
    [InlineData("1 - Curto.mp4", false)]
    [InlineData("001 - .mp4", false)]
    [InlineData("001 - a/b.mp4", false)]
    [InlineData("..\\001 - fora.mp4", false)]
    [InlineData("001 - Sem extensão", false)]
    [InlineData("001 - Pergunta?.mp4", false)]
    [InlineData("001 - Final .mp4", false)]
    public void Output_names_are_plain_numbered_mp4_files(string name, bool valid) =>
        Assert.Equal(valid, VerticalAdNames.ValidateOutputName(name) is null);

    /// <summary>
    /// Local workspaces (artifacts/vertical-ad/, outside Git) that are known not to satisfy the Core mirror,
    /// with the reason. They are user data and must not be edited to make this test pass, so they are
    /// reported as warnings instead of failures. Rule for adding an entry: only an edit written before the
    /// rule it breaks was enforced (or by a tool that did not validate against Core), whose delivery was
    /// already accepted; never an edit that is still being worked on. Remove the entry when the workspace is
    /// deleted or fixed by its owner; an entry that parses again is reported so it can be removed.
    /// </summary>
    internal static readonly IReadOnlyDictionary<string, string> LegacyWorkspaceEdits = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
    {
        ["shiva-labs-0212-v3"] = "music.license missing: written on 2026-12-02 with a catalog id in music.file (build.py takes the " +
                                 "licence from the catalog note), before agents validated edits against the Core mirror; delivered as 013.",
    };

    [Fact]
    public void Real_workspace_edits_remain_valid_when_present()
    {
        // Regression base: the delivered batch must keep parsing. Skipped outside the developer checkout.
        // Deterministic rule: every non-legacy edit.json must be valid; edits listed in LegacyWorkspaceEdits are
        // parsed and their errors written to the test output as warnings with the recorded reason, never failing
        // the suite. Folders starting with '_' (batches, regression, raw files) are not workspaces.
        var root = FindRepositoryRoot();
        if (root is null) return;
        var folder = Path.Combine(root, "artifacts", "vertical-ad");
        if (!Directory.Exists(folder)) return;
        var failures = new List<string>();
        foreach (var directory in Directory.EnumerateDirectories(folder)
                     .Where(path => !Path.GetFileName(path).StartsWith('_'))
                     .OrderBy(path => path, StringComparer.Ordinal))
        {
            var edit = Path.Combine(directory, "edit.json");
            if (!File.Exists(edit)) continue;
            var result = VerticalAdEditContract.Parse(File.ReadAllText(edit));
            var errors = string.Join("; ", result.Errors.Select(error => $"{error.Path} {error.Message}"));
            if (LegacyWorkspaceEdits.TryGetValue(Path.GetFileName(directory), out var reason))
            {
                output.WriteLine(result.IsValid
                    ? $"aviso: {edit} está na lista de legados mas é válido; remova a entrada."
                    : $"aviso (legado): {edit}: {errors} — motivo: {reason}");
                continue;
            }
            if (!result.IsValid) failures.Add($"{edit}: {errors}");
        }
        Assert.True(failures.Count == 0, string.Join(Environment.NewLine, failures));
    }

    [Fact]
    public void Legacy_workspace_list_only_names_workspaces_with_a_reason()
    {
        Assert.All(LegacyWorkspaceEdits, entry =>
        {
            Assert.True(entry.Key.IndexOfAny(['/', '\\']) < 0, entry.Key);
            Assert.False(string.IsNullOrWhiteSpace(entry.Value));
        });
    }

    internal static string Read(string name) =>
        File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Fixtures", "vertical-ad", name), Encoding.UTF8);

    internal static string? FindRepositoryRoot() => RepositoryRoot.Find();
}

public sealed class SpeakerMapContractTests
{
    [Fact]
    public void Legacy_v0_map_is_normalized_with_null_v1_fields()
    {
        var map = SpeakerMapContract.Parse(VerticalAdEditContractTests.Read("speakers-v0-legacy.json")).Require();

        Assert.Equal(0, map.SourceVersion);
        Assert.Equal(-32.9, map.Threshold);
        Assert.Null(map.FloorDb);
        Assert.Null(map.Split);
        Assert.Null(map.Face);
        Assert.Null(map.Language);
        Assert.Equal(12, map.Words.Count);
        Assert.All(map.Words, word => Assert.Null(word.Gaze));
        Assert.All(map.Phrases, phrase => Assert.Null(phrase.GazeStrip));
        Assert.Equal("offscreen", map.Words[0].Speaker);
        Assert.Contains(map.Phrases, phrase => phrase.Speaker == "presenter");
    }

    [Fact]
    public void V1_map_keeps_gaze_face_and_split()
    {
        var map = SpeakerMapContract.Parse(VerticalAdEditContractTests.Read("speakers-v1.json")).Require();

        Assert.Equal(1, map.SourceVersion);
        Assert.True(map.Split);
        Assert.Equal(-30.0, map.FloorDb);
        Assert.Equal(new SpeakerFace(640, 700, "edit"), map.Face);
        Assert.Equal("camera", map.Words[0].Gaze);
        Assert.Equal("gaze/p_0003.png", map.Phrases[0].GazeStrip);
        Assert.Null(map.Phrases[1].GazeStrip);
    }

    [Fact]
    public void Pitch_map_fields_are_additive()
    {
        // speakers.py --by pitch (2026-12-07) adds `by`, `pitch`, `clusters.levelSplit` and words[].f0;
        // the v1 shape (threshold, floorDb, split, speakers, gaze) is unchanged.
        var doc = JsonNode.Parse(VerticalAdEditContractTests.Read("speakers-v1.json"))!.AsObject();
        doc["by"] = "pitch";
        doc["pitch"] = new JsonObject { ["split"] = true, ["threshold"] = 163, ["low"] = 121, ["high"] = 219, ["presenter"] = "low" };
        foreach (var word in doc["words"]!.AsArray())
            word!["f0"] = null;
        doc["words"]![0]!["f0"] = 121;

        var map = SpeakerMapContract.Parse(doc.ToJsonString()).Require();

        Assert.Equal(1, map.SourceVersion);
        Assert.True(map.Split);
        Assert.Equal("camera", map.Words[0].Gaze);
    }

    [Theory]
    [InlineData("speakers-v1-invalid-offscreen-without-split.json", "offscreen_without_split")]
    [InlineData("speakers-v1-invalid-speaker.json", "invalid_speaker")]
    [InlineData("speakers-invalid-version.json", "unsupported_version")]
    [InlineData("speakers-v0-invalid-reversed-word.json", "end_before_start")]
    [InlineData("speakers-v1-invalid-gaze-strip.json", "invalid_gaze_strip")]
    public void Invalid_maps_are_rejected(string fixture, string code) =>
        Assert.Contains(SpeakerMapContract.Parse(VerticalAdEditContractTests.Read(fixture)).Errors, error => error.Code == code);

    [Fact]
    public void Real_legacy_maps_remain_readable_when_present()
    {
        var root = VerticalAdEditContractTests.FindRepositoryRoot();
        var folder = root is null ? null : Path.Combine(root, "artifacts", "vertical-ad");
        if (folder is null || !Directory.Exists(folder)) return;
        foreach (var file in Directory.EnumerateFiles(folder, "speakers.json", SearchOption.AllDirectories)
                     .Where(path => !path.Contains("_venv", StringComparison.OrdinalIgnoreCase)))
        {
            var result = SpeakerMapContract.Parse(File.ReadAllText(file));
            Assert.True(result.IsValid, $"{file}: {string.Join("; ", result.Errors.Take(3).Select(error => $"{error.Path} {error.Message}"))}");
        }
    }
}

public sealed class ListeningContractTests
{
    private static readonly DateTimeOffset Now = new(2026, 12, 1, 13, 0, 0, TimeSpan.Zero);

    [Fact]
    public void Queue_v1_is_parsed_with_nullable_take_and_text()
    {
        var queue = ListeningContracts.ParseQueue(VerticalAdEditContractTests.Read("listen-v1.json")).Require();

        Assert.Equal(4, queue.Items.Count);
        var cover = queue.Items.Single(item => item.Kind == "cover");
        Assert.Null(cover.Take);
        Assert.Equal("_:cover:0", cover.Id);
        Assert.Null(queue.Items.Single(item => item.Kind == "cut-edge").Expected);
        Assert.Equal(new DateTimeOffset(2026, 12, 1, 12, 0, 0, TimeSpan.Zero), queue.CreatedAt);
    }

    [Theory]
    [InlineData("listen-invalid-duplicate-id.json", "duplicate_item_id")]
    [InlineData("listen-invalid-kind.json", "invalid_kind")]
    [InlineData("listen-invalid-item-id.json", "invalid_item_id")]
    [InlineData("listen-invalid-created-at.json", "invalid_timestamp")]
    public void Invalid_queues_are_rejected(string fixture, string code) =>
        Assert.Contains(ListeningContracts.ParseQueue(VerticalAdEditContractTests.Read(fixture)).Errors, error => error.Code == code);

    [Fact]
    public void Last_decision_per_item_wins_and_pending_follows_the_current_text()
    {
        var queue = ListeningContracts.ParseQueue(VerticalAdEditContractTests.Read("listen-v1.json")).Require();
        var decisions = ListeningContracts.ParseDecisions(VerticalAdEditContractTests.Read("listen-decisions-v1.json")).Require();
        var latest = ListeningContracts.LatestByItem(decisions);

        Assert.Equal(2, latest.Count);
        Assert.Equal("confirmed", latest["R6:caption:0"].Decision);
        Assert.Equal("req-3", latest["R6:caption:0"].RequestId);
        var pending = queue.Items.Where(item => ListeningContracts.IsPending(item, latest.GetValueOrDefault(item.Id))).Select(item => item.Id);
        // R6 is covered by its last decision, R4 was resolved by review.py, R2's decision matches its text; the cover is open.
        Assert.Equal(["_:cover:0"], pending);

        var changed = queue.Items[0] with { Heard = "É essa decisão aí" };
        Assert.True(ListeningContracts.IsPending(changed, latest[changed.Id]));
    }

    [Fact]
    public void Replace_caption_inherited_by_a_renumbered_item_does_not_resolve_it()
    {
        // Ids <take>:<kind>:<n> are renumbered on every review: R1:caption:1 may now be another divergence of R1.
        // review.py before the fix marked it resolved because the caption was already in edit.json.
        var item = new ListeningItem("R1:caption:1", "caption", "R1", 2.0, 3.0, "tudo bem", "tudo bom", null, Resolved: true);
        var decision = new ListeningDecision("R1:caption:1", ListeningContracts.ReplaceCaption, "Olá, mundo!", "Olá mundo", "Olá, mundo",
            Now, "req-renumbered");

        Assert.True(ListeningContracts.IsPending(item, decision));
        Assert.True(ListeningContracts.IsPending(item, decision with { Expected = item.Expected }));
        Assert.True(ListeningContracts.IsPending(item, decision with { Heard = item.Heard }));
        Assert.False(ListeningContracts.IsPending(item, decision with { Expected = item.Expected, Heard = item.Heard }));
        Assert.False(ListeningContracts.IsPending(item with { Resolved = false }, decision with { Expected = item.Expected, Heard = item.Heard }));
        // Without any decision the review's own resolution still stands.
        Assert.False(ListeningContracts.IsPending(item, null));
    }

    [Theory]
    [InlineData("listen-decisions-invalid-duplicate-request.json", "duplicate_request_id")]
    [InlineData("listen-decisions-invalid-replace-without-caption.json", "caption_required")]
    [InlineData("listen-decisions-invalid-caption-too-long.json", "caption_too_long")]
    [InlineData("listen-decisions-invalid-decision.json", "invalid_decision")]
    public void Invalid_decision_files_are_rejected(string fixture, string code) =>
        Assert.Contains(ListeningContracts.ParseDecisions(VerticalAdEditContractTests.Read(fixture)).Errors, error => error.Code == code);

    [Fact]
    public void Same_request_id_is_idempotent_and_a_different_payload_conflicts()
    {
        var item = ListeningContracts.ParseQueue(VerticalAdEditContractTests.Read("listen-v1.json")).Require().Items[0];
        var first = ListeningContracts.Apply(null, item, new(item.Id, "replace-caption", "É essa a decisão", "key-1", Now));

        Assert.Equal(ListeningDecisionOutcome.Appended, first.Outcome);
        Assert.Equal(item.Expected, first.Decision!.Expected);
        Assert.Equal(item.Heard, first.Decision.Heard);

        var replay = ListeningContracts.Apply(first.Document, item, new(item.Id, "replace-caption", "É essa a decisão", "key-1", Now.AddMinutes(5)));
        Assert.Equal(ListeningDecisionOutcome.AlreadyApplied, replay.Outcome);
        Assert.Single(replay.Document!.Decisions);
        Assert.Equal(Now, replay.Decision!.DecidedAt);

        var conflict = ListeningContracts.Apply(first.Document, item, new(item.Id, "confirmed", null, "key-1", Now));
        Assert.Equal(ListeningDecisionOutcome.Conflict, conflict.Outcome);
        Assert.Equal("idempotency_conflict", conflict.ErrorCode);

        var second = ListeningContracts.Apply(first.Document, item, new(item.Id, "confirmed", null, "key-2", Now.AddMinutes(1)));
        Assert.Equal(2, second.Document!.Decisions.Count);
        Assert.Equal("confirmed", ListeningContracts.LatestByItem(second.Document)[item.Id].Decision);
    }

    [Theory]
    [InlineData("replace-caption", null, "caption_required")]
    [InlineData("replace-caption", "   ", "caption_required")]
    [InlineData("confirmed", "texto", "caption_not_allowed")]
    [InlineData("approved", null, "invalid_decision")]
    [InlineData(null, null, "invalid_decision")]
    [InlineData("replace-caption", "linha\nquebrada", "invalid_caption")]
    public void Invalid_commands_are_rejected_without_changes(string? decision, string? caption, string code)
    {
        var item = ListeningContracts.ParseQueue(VerticalAdEditContractTests.Read("listen-v1.json")).Require().Items[0];
        var result = ListeningContracts.Apply(null, item, new(item.Id, decision, caption, "key", Now));

        Assert.Equal(ListeningDecisionOutcome.Rejected, result.Outcome);
        Assert.Equal(code, result.ErrorCode);
        Assert.Null(result.Document);
    }

    [Fact]
    public void Serialized_decisions_round_trip_without_bom()
    {
        var decisions = ListeningContracts.ParseDecisions(VerticalAdEditContractTests.Read("listen-decisions-v1.json")).Require();
        var bytes = ListeningContracts.Serialize(decisions);

        Assert.NotEqual(0xEF, bytes[0]);
        var text = Encoding.UTF8.GetString(bytes);
        Assert.Contains("É essa a decisão", text);
        var again = ListeningContracts.ParseDecisions(text).Require();
        Assert.Equal(decisions.Decisions, again.Decisions);
    }
}

public sealed class StemsAndCatalogContractTests
{
    [Fact]
    public void Stems_v1_is_parsed()
    {
        var stems = VerticalAdStemsContract.Parse(VerticalAdEditContractTests.Read("stems-v1.json")).Require();

        Assert.Equal("stems/video.mp4", stems.Video);
        Assert.Equal(671, stems.Frames);
        Assert.Equal(-14, stems.Mix.Lufs);
        Assert.Equal(4.5, stems.Mix.DuckRatio);
    }

    [Theory]
    [InlineData("stems-invalid-video-path.json", "invalid_relative_path")]
    [InlineData("stems-invalid-total.json", "inconsistent_duration")]
    [InlineData("stems-invalid-mix.json", "missing_property")]
    public void Invalid_stems_are_rejected(string fixture, string code) =>
        Assert.Contains(VerticalAdStemsContract.Parse(VerticalAdEditContractTests.Read(fixture)).Errors, error => error.Code == code);

    [Fact]
    public void Track_catalog_v1_marks_tracks_without_licence()
    {
        var catalog = TrackCatalogContract.Parse(VerticalAdEditContractTests.Read("catalogo-v1.json")).Require();

        Assert.True(catalog.Find("kulakovka-party-pop-624646")!.HasLicense);
        Assert.False(catalog.Find("sem-licenca")!.HasLicense);
        Assert.Null(catalog.Find("sem-licenca")!.Title);
        Assert.Null(catalog.Find("inexistente"));
    }

    [Theory]
    [InlineData("catalogo-invalid-id-mismatch.json", "track_id_mismatch")]
    [InlineData("catalogo-invalid-duplicate.json", "duplicate_track_id")]
    [InlineData("catalogo-invalid-file-path.json", "invalid_track_file")]
    [InlineData("catalogo-invalid-drop-after-end.json", "drop_after_end")]
    public void Invalid_catalogs_are_rejected(string fixture, string code) =>
        Assert.Contains(TrackCatalogContract.Parse(VerticalAdEditContractTests.Read(fixture)).Errors, error => error.Code == code);
}
