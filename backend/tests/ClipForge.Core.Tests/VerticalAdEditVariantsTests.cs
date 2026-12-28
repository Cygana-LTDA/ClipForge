using System.Text.Json.Nodes;
using ClipForge.Core.Color;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// Contract fields added on 2026-12-02 (variant, endCard "none", destinations, grade object, hooks), mirrored from
/// adlib.load_edit. Every case starts from the approved IRISAC 003 edit and changes only the field under test.
/// </summary>
public sealed class VerticalAdEditVariantsTests
{
    private static JsonObject Irisac() =>
        JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v1-irisac.json"))!.AsObject();

    private static VerticalAdParseResult<VerticalAdEdit> Parse(JsonObject edit) => VerticalAdEditContract.Parse(edit.ToJsonString());

    private static void AssertError(JsonObject edit, string code, string path)
    {
        var result = Parse(edit);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == code && error.Path == path);
    }

    [Fact]
    public void Approved_edit_defaults_to_an_ad_with_all_destinations_and_a_preset_grade()
    {
        var edit = Parse(Irisac()).Require();

        Assert.Equal("ad", edit.Variant);
        Assert.Equal("card", edit.EndCardMode);
        Assert.Equal(3.5, edit.EndCardSeconds);
        Assert.Equal(["reels", "meta-ads", "tiktok", "shorts"], edit.Destinations);
        Assert.Equal("lotus-dark", edit.Grade);
        Assert.Equal(new VerticalAdGrade("lotus-dark", null, null, null, null, null, null), edit.GradeSettings);
        Assert.Empty(edit.Hooks);
    }

    [Fact]
    public void Organic_variant_defaults_to_a_two_second_end_card_and_accepts_none()
    {
        var doc = Irisac();
        doc["variant"] = "organic";
        doc.Remove("endCard");
        var edit = Parse(doc).Require();
        Assert.Equal(2.0, edit.EndCardSeconds);

        doc["endCard"] = "none";
        edit = Parse(doc).Require();
        Assert.Equal("none", edit.EndCardMode);
        Assert.Equal(0, edit.EndCardSeconds);
        var timeline = VerticalAdEditContract.ComputeTimeline(edit);
        Assert.Equal(timeline.EndCard, timeline.Total, 6);
    }

    [Theory]
    [InlineData("organic", 0.0, "organic_end_card_range", "$.endCard.seconds")]
    [InlineData("story", 3.5, "invalid_value", "$.variant")]
    public void End_card_rules_follow_the_variant(string variant, double seconds, string code, string path)
    {
        var doc = Irisac();
        doc["variant"] = variant;
        doc["endCard"] = new JsonObject { ["seconds"] = seconds };
        AssertError(doc, code, path);
    }

    [Fact]
    public void Ads_still_require_the_end_card()
    {
        var doc = Irisac();
        doc.Remove("endCard");
        AssertError(doc, "missing_property", "$.endCard");

        // unless the edit says that it has none
        doc["endCard"] = "none";
        var edit = Parse(doc).Require();
        Assert.Equal(("ad", "none", 0.0), (edit.Variant, edit.EndCardMode, edit.EndCardSeconds));
    }

    [Fact]
    public void Destinations_are_validated()
    {
        var doc = Irisac();
        doc["destinations"] = new JsonArray("reels", "tiktok");
        Assert.Equal(["reels", "tiktok"], Parse(doc).Require().Destinations);
        doc["destinations"] = new JsonArray("reels", "kwai");
        AssertError(doc, "invalid_value", "$.destinations[1]");
        doc["destinations"] = new JsonArray("reels", "reels");
        AssertError(doc, "duplicate_destination", "$.destinations[1]");
        doc["destinations"] = new JsonArray();
        AssertError(doc, "missing_destinations", "$.destinations");
    }

    [Fact]
    public void Grade_object_keeps_the_preset_and_the_adjustments()
    {
        var doc = Irisac();
        doc["grade"] = new JsonObject { ["preset"] = "neutral", ["exposure"] = 0.3, ["temperature"] = 20, ["vignette"] = 0.5 };
        var edit = Parse(doc).Require();
        Assert.Equal("neutral", edit.Grade);
        Assert.Equal(new VerticalAdGrade("neutral", 0.3, 20, null, null, null, 0.5), edit.GradeSettings);
    }

    [Theory]
    [InlineData("{\"exposure\": 3}", "out_of_range", "$.grade.exposure")]
    [InlineData("{\"preset\": \"teal\"}", "invalid_value", "$.grade.preset")]
    [InlineData("{\"lut\": \"x.cube\"}", "unknown_property", "$.grade.lut")]
    public void Invalid_grade_objects_are_rejected(string grade, string code, string path)
    {
        var doc = Irisac();
        doc["grade"] = JsonNode.Parse(grade);
        var result = Parse(doc);
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Path == path && error.Code == code);
    }

    [Fact]
    public void Grade_can_be_a_whole_clipforge_grade_with_the_vignette_of_the_ad_beside_it()
    {
        var edit = VerticalAdEditContract.Parse(VerticalAdEditContractTests.Read("edit-v2-color-document.json")).Require();
        Assert.Equal((Grading.Contract, 0.5, null), (edit.Grade, edit.GradeSettings.Vignette, edit.GradeSettings.Exposure));
        Assert.Equal("adjust", Assert.Single(edit.GradeSettings.Document!.Layers).Type);

        // `defaults` fills what is absent, and nothing is absent in a clipforge.grade.
        var doc = Irisac();
        doc["defaults"] = "neutral";
        doc["grade"] = JsonNode.Parse("""{"version":1,"mathVersion":1,"layers":[]}""");
        Assert.Equal(Grading.Contract, Parse(doc).Require().Grade);
    }

    [Theory]
    [InlineData("edit-v2-invalid-color-document-mixed.json", "mixed_grade", "$.grade")]
    [InlineData("edit-v2-invalid-color-document-unknown-key.json", "unknown_property", "$.grade.brilho")]
    [InlineData("edit-v2-invalid-color-document-without-layers.json", "invalid_grade", "$.grade")]
    [InlineData("edit-v2-invalid-color-document-film.json", "invalid_grade", "$.grade")]
    [InlineData("edit-v2-invalid-color-document-mask.json", "invalid_grade", "$.grade")]
    public void A_clipforge_grade_mixed_or_incomplete_is_rejected(string fixture, string code, string path) =>
        Assert.Contains(VerticalAdEditContract.Parse(VerticalAdEditContractTests.Read(fixture)).Errors, error => error.Path == path && error.Code == code);

    [Fact]
    public void The_halo_and_the_grain_of_a_clipforge_grade_pass_only_switched_off()
    {
        var doc = Irisac();
        doc["grade"] = JsonNode.Parse("""{"version":1,"mathVersion":1,"layers":[],"halation":{"enabled":false},"grain":{"enabled":false}}""");
        Assert.True(Parse(doc).IsValid);
        doc["grade"]!["grain"]!["enabled"] = true;
        Assert.Contains(Parse(doc).Errors, error => error.Code == "invalid_grade" && error.Message.Contains("anúncio vertical ainda não desenha grão de filme"));
    }

    [Fact]
    public void A_mask_of_a_clipforge_grade_passes_only_on_a_layer_that_is_off()
    {
        var doc = Irisac();
        doc["grade"] = JsonNode.Parse("""{"version":1,"mathVersion":1,"layers":[{"id":"rosto","type":"adjust","enabled":false,"mask":{"parts":[{"id":"j","type":"ellipse"}]}}]}""");
        Assert.True(Parse(doc).IsValid);
        doc["grade"]!["layers"]![0]!["enabled"] = true;
        Assert.Contains(Parse(doc).Errors, error => error.Code == "invalid_grade" && error.Message.Contains("ainda não desenha máscara (mask), e a camada rosto"));
    }

    [Fact]
    public void The_layers_of_a_clipforge_grade_are_validated_by_the_core()
    {
        var doc = Irisac();
        doc["grade"] = JsonNode.Parse("""{"version":1,"mathVersion":1,"layers":[{"id":"luz","type":"adjust","values":{"exposure":99}}]}""");
        Assert.Contains(Parse(doc).Errors, error => error.Code == "invalid_grade" && error.Message.Contains("luz") && error.Message.Contains("exposure"));
    }

    private static JsonObject WithHook(JsonObject hook)
    {
        var doc = Irisac();
        doc["hooks"] = new JsonArray(hook);
        return doc;
    }

    [Fact]
    public void Hooks_replace_the_opening_takes_and_suffix_the_delivery()
    {
        var doc = WithHook(new JsonObject
        {
            ["id"] = "resultado",
            ["title"] = new JsonArray(new JsonArray("Zero", "*recados"), new JsonArray("perdidos")),
            ["takes"] = new JsonArray(new JsonObject { ["id"] = "R1", ["start"] = 10.0, ["end"] = 13.0, ["text"] = "Outro gancho" }),
        });
        var hook = Assert.Single(Parse(doc).Require().Hooks);

        Assert.Equal("resultado", hook.Id);
        Assert.Equal(["Zero", "*recados"], hook.Title![0]);
        Assert.Equal("R1", Assert.Single(hook.Takes).Id);
        Assert.Equal("artifacts/vertical-ad/irisac-003/003 - Quem responde no sábado (skill) - resultado.mp4", hook.Output);
        Assert.Equal("artifacts/vertical-ad/irisac-003/capa - resultado.png", hook.Cover!.Output);
    }

    [Theory]
    [InlineData("{\"id\": \"main\", \"title\": [[\"a\"]]}", "invalid_hook_id", "$.hooks[0].id")]
    [InlineData("{\"id\": \"B\"}", "empty_hook", "$.hooks[0]")]
    [InlineData("{\"id\": \"B\", \"title\": [\"a\"]}", "invalid_title", "$.hooks[0].title")]
    [InlineData("{\"id\": \"B\", \"music\": {}}", "unknown_property", "$.hooks[0].music")]
    [InlineData("{\"id\": \"B\", \"takes\": [{\"id\": \"R2\", \"start\": 1, \"end\": 2}]}", "hook_takes_not_opening", "$.hooks[0].takes")]
    [InlineData("{\"id\": \"B\", \"takes\": [{\"id\": \"R1\", \"start\": 3, \"end\": 2}]}", "end_before_start", "$.hooks[0].takes[0].end")]
    [InlineData("{\"id\": \"B\", \"title\": [[\"a\"]], \"cover\": {\"at\": \"R9\", \"output\": \"c.png\"}}", "unresolvable_anchor", "$.hooks[0].cover.at")]
    public void Invalid_hooks_are_rejected(string hook, string code, string path) =>
        AssertError(WithHook(JsonNode.Parse(hook)!.AsObject()), code, path);

    [Fact]
    public void Hook_takes_must_leave_a_body()
    {
        var takes = new JsonArray();
        foreach (var id in new[] { "R1", "R2", "R3", "D" })
            takes.Add(new JsonObject { ["id"] = id, ["start"] = 1.0, ["end"] = 2.0 });
        AssertError(WithHook(new JsonObject { ["id"] = "B", ["takes"] = takes }), "hook_takes_not_opening", "$.hooks[0].takes");
    }

    [Fact]
    public void Music_accepts_a_catalog_id_and_the_generated_outro_ending()
    {
        var doc = Irisac();
        doc["music"] = new JsonObject { ["file"] = "musicgen-punchy-122bpm-A-s1-20s", ["license"] = "gerada por código",
            ["dropOn"] = "R1:IRISAC", ["ending"] = "outro", ["outroAt"] = 18.2 };
        var music = Parse(doc).Require().Music!;
        Assert.Equal(("outro", (double?)18.2, true), (music.EndingMode, music.OutroAt, music.HasEnding));
        Assert.Equal("splice", Parse(Irisac()).Require().Music!.EndingMode);

        doc["music"]!["ending"] = "fade";
        AssertError(doc, "invalid_value", "$.music.ending");
    }

    [Theory]
    [InlineData("Clips/X/003 - T.mp4", "B", "Clips/X/003 - T - B.mp4")]
    [InlineData("C:\\Clips\\003.mp4", "pergunta", "C:\\Clips\\003 - pergunta.mp4")]
    public void Suffixed_matches_the_skill(string path, string id, string expected) =>
        Assert.Equal(expected, VerticalAdEditContract.Suffixed(path, id));
    [Fact]
    public void Broll_takes_declare_their_audio_and_carry_no_text()
    {
        var doc = Irisac();
        var takes = doc["takes"]!.AsArray();
        var broll = takes[1]!.AsObject();
        broll.Remove("text");
        broll.Remove("keywords");
        broll["audio"] = "ambient";
        var edit = Parse(doc).Require();
        Assert.Equal("voice", edit.Takes[0].Audio);
        Assert.Equal("ambient", edit.Takes[1].Audio);

        broll["audio"] = "silent";
        AssertError(doc, "invalid_value", "$.takes[1].audio");

        broll["audio"] = "mute";
        broll["text"] = "Chamado bom";
        AssertError(doc, "broll_take_has_text", "$.takes[1].text");
    }

    [Fact]
    public void Caption_fit_is_an_opt_in_boolean()
    {
        var doc = Irisac();
        Assert.False(Parse(doc).Require().CaptionsFitSafe);
        var captions = doc["captions"] as JsonObject ?? new JsonObject();
        doc["captions"] = captions;
        captions["fitSafe"] = true;
        Assert.True(Parse(doc).Require().CaptionsFitSafe);
        captions["fitSafe"] = false;
        Assert.False(Parse(doc).Require().CaptionsFitSafe);
        captions["fitSafe"] = "yes";
        AssertError(doc, "invalid_type", "$.captions.fitSafe");
        captions["fitSafe"] = null;
        AssertError(doc, "invalid_type", "$.captions.fitSafe");
    }

    [Fact]
    public void Cutaway_takes_cut_their_picture_from_another_source()
    {
        var doc = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();
        var take = doc["takes"]!.AsArray()[0]!.AsObject();
        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = 0.6167 };
        var edit = Parse(doc).Require();
        Assert.Equal(new VerticalAdPicture("B", 0.6167), edit.Takes[0].Picture);
        Assert.Null(edit.Takes[1].Picture);

        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = 0.45, ["freeze"] = true };
        Assert.Equal(new VerticalAdPicture("B", 0.45, true), Parse(doc).Require().Takes[0].Picture);
        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = 0.45, ["freeze"] = "sim" };
        AssertError(doc, "invalid_type", "$.takes[0].picture.freeze");

        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = 0, ["end"] = 0.5, ["speed"] = new JsonObject { ["from"] = 0.08 } };
        Assert.Equal(new VerticalAdPicture("B", 0, false, 0.5, 0.08, 1.0), Parse(doc).Require().Takes[0].Picture);
        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = 0, ["speed"] = new JsonObject { ["from"] = 0.08 } };
        AssertError(doc, "picture_ramp_incomplete", "$.takes[0].picture");
        // from > to: the fast hook slowing down to 1x on the cut (Cygana 08/12)
        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = 0, ["end"] = 5, ["speed"] = new JsonObject { ["from"] = 2 } };
        Assert.Equal(new VerticalAdPicture("B", 0, false, 5, 2.0, 1.0), Parse(doc).Require().Takes[0].Picture);
        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = 0, ["end"] = 0.5, ["speed"] = new JsonObject { ["from"] = 1 } };
        AssertError(doc, "invalid_value", "$.takes[0].picture.speed");
        // past 4x only when the ramp never goes below 1x (2026-12-09): 4.5 -> 1 is valid now, 4.5 -> 0.5 is not
        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = 0, ["end"] = 0.5, ["speed"] = new JsonObject { ["from"] = 4.5, ["to"] = 0.5 } };
        AssertError(doc, "out_of_range", "$.takes[0].picture.speed.from");

        take["picture"] = new JsonObject { ["source"] = "Z", ["start"] = 0 };
        AssertError(doc, "unknown_source", "$.takes[0].picture.source");
        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = -1 };
        Assert.False(Parse(doc).IsValid);
        take["picture"] = new JsonObject { ["source"] = "B", ["start"] = 0, ["frame"] = 1 };
        AssertError(doc, "unknown_field", "$.takes[0].picture.frame");

        var v1 = Irisac();
        v1["takes"]!.AsArray()[0]!.AsObject()["picture"] = new JsonObject { ["source"] = "main", ["start"] = 0 };
        AssertError(v1, "take_picture_requires_v2", "$.takes[0].picture");
    }

    [Fact]
    public void Picture_speed_accepts_a_constant_and_fast_native_ramps()
    {
        // Shiva 09/12: a ~60 s boot on a black screen. A ramp that never goes below 1x picks native frames
        // (speed_ramp.ramp_is_native), so it may reach RampMaxNativeSpeed; a number is a constant speed (from == to).
        var doc = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();
        var take = doc["takes"]!.AsArray()[0]!.AsObject();
        // The take has 3.2 s: at a constant speed the stretch is that speed times 3.2.
        JsonObject Picture(JsonNode speed, double end = 60) => new() { ["source"] = "B", ["start"] = 10, ["end"] = end, ["speed"] = speed };

        take["picture"] = Picture(8, 35.6);
        Assert.Equal(new VerticalAdPicture("B", 10, false, 35.6, 8.0, 8.0), Parse(doc).Require().Takes[0].Picture);
        take["picture"] = Picture(30, 106);
        Assert.Equal(30.0, Parse(doc).Require().Takes[0].Picture!.SpeedTo);
        take["picture"] = Picture(0.5, 11.6);                                   // constant slow motion, interpolated
        Assert.Equal(0.5, Parse(doc).Require().Takes[0].Picture!.SpeedFrom);
        take["picture"] = Picture(30.5);
        AssertError(doc, "out_of_range", "$.takes[0].picture.speed");
        take["picture"] = Picture(0);
        AssertError(doc, "out_of_range", "$.takes[0].picture.speed");
        take["picture"] = Picture("8");
        AssertError(doc, "invalid_type", "$.takes[0].picture.speed");

        take["picture"] = Picture(new JsonObject { ["from"] = 12 }, 40); // 12x easing down to 1x
        Assert.Equal(new VerticalAdPicture("B", 10, false, 40, 12.0, 1.0), Parse(doc).Require().Takes[0].Picture);
        take["picture"] = Picture(new JsonObject { ["from"] = 1, ["to"] = 30 }, 50);
        Assert.True(Parse(doc).IsValid);
        take["picture"] = Picture(new JsonObject { ["from"] = 31 });
        AssertError(doc, "out_of_range", "$.takes[0].picture.speed.from");
        take["picture"] = Picture(new JsonObject { ["from"] = 0.5, ["to"] = 6 }); // slow part: 4x ceiling
        AssertError(doc, "out_of_range", "$.takes[0].picture.speed.to");
        take["picture"] = Picture(new JsonObject { ["from"] = 8, ["to"] = 8 });  // constant is the number form
        AssertError(doc, "invalid_value", "$.takes[0].picture.speed");
    }

    [Fact]
    public void Logo_is_a_kit_logo_name_in_v1_and_v2()
    {
        var doc = Irisac();
        doc["logo"] = "red";
        Assert.Equal("red", Parse(doc).Require().Logo);
        foreach (var bad in new JsonNode?[] { "", "logo red", "1red", "onDark", 3, null })
        {
            doc["logo"] = bad;
            Assert.False(Parse(doc).IsValid);
        }
        doc["logo"] = "-x";
        AssertError(doc, "invalid_logo", "$.logo");
    }

    [Fact]
    public void Caption_style_is_accepted_in_v1()
    {
        var doc = Irisac();
        doc["captions"] = new JsonObject { ["style"] = new JsonObject { ["y"] = 900, ["shadow"] = "soft" } };
        doc["takes"]!.AsArray()[0]!.AsObject()["caption"] = new JsonObject { ["y"] = 1205, ["size"] = 50 };
        var edit = Parse(doc).Require();

        Assert.Equal(900, edit.CaptionStyle!.Y);
        Assert.Equal("soft", edit.CaptionStyle.Shadow!.Preset);
        Assert.Equal(new VerticalAdCaptionStyle(1205, 50, null, null), edit.Takes[0].Caption);
    }

    [Theory]
    [InlineData("y", "59", "out_of_range", "$.takes[0].caption.y")]
    [InlineData("size", "1921", "out_of_range", "$.takes[0].caption.size")]
    [InlineData("size", "null", "invalid_type", "$.takes[0].caption.size")]
    [InlineData("outline", "{\"width\": 0}", "out_of_range", "$.takes[0].caption.outline.width")]
    [InlineData("outline", "{\"color\": \"#000000\"}", "invalid_caption_outline", "$.takes[0].caption.outline")]
    [InlineData("outline", "{\"width\": 2, \"color\": \"black\"}", "invalid_color", "$.takes[0].caption.outline.color")]
    [InlineData("shadow", "\"heavy\"", "invalid_value", "$.takes[0].caption.shadow")]
    [InlineData("shadow", "{\"blur\": 1081}", "out_of_range", "$.takes[0].caption.shadow.blur")]
    [InlineData("shadow", "{\"x\": 1, \"spread\": 2}", "unknown_property", "$.takes[0].caption.shadow.spread")]
    public void Caption_style_fields_are_validated_like_capstyle(string field, string json, string code, string path)
    {
        var doc = Irisac();
        doc["takes"]!.AsArray()[0]!.AsObject()["caption"] = new JsonObject { [field] = JsonNode.Parse(json) };
        AssertError(doc, code, path);
    }

    [Fact]
    public void Caption_must_be_an_object_and_only_on_takes_with_speech()
    {
        var doc = Irisac();
        doc["takes"]!.AsArray()[0]!.AsObject()["caption"] = null;
        AssertError(doc, "invalid_type", "$.takes[0].caption");

        doc = Irisac();
        doc["captions"] = new JsonObject { ["style"] = 900 };
        AssertError(doc, "invalid_type", "$.captions.style");

        doc = Irisac();
        var take = doc["takes"]!.AsArray()[0]!.AsObject();
        take["audio"] = "ambient";
        take.Remove("text");
        take.Remove("keywords");
        take["caption"] = new JsonObject { ["y"] = 900 };
        AssertError(doc, "broll_take_has_caption", "$.takes[0].caption");
    }
}
