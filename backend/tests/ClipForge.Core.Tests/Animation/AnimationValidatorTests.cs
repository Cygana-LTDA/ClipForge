using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Animation;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests.Animation;

public sealed class AnimationValidatorTests
{
    private const string Narration = """
        "audio": { "narration": {
          "narrationRevisionId": "c1000000-0000-4000-8000-000000000001",
          "transcriptRevisionId": "d1000000-0000-4000-8000-000000000001",
          "transcriptContentHash": "420774904d3036f160628322d5062ec04abeae33b6aa2c4f77d4d908f8b554b5" } },
        """;

    private static AnimationValidationContext Context => AnimationFixtures.DefaultContext;

    [Theory]
    [InlineData(3.35, 3_350_000)]
    [InlineData(5.0, 5_000_000)]
    [InlineData(8.31, 8_310_000)]
    [InlineData(6.4, 6_400_000)]
    [InlineData(0.0000005, 1)]
    [InlineData(0.0000004999, 0)]
    [InlineData(0.49999999999999994, 500_000)]
    public void Seconds_round_to_microseconds_with_ties_up(double seconds, long microseconds) =>
        Assert.Equal(microseconds, AnimationTiming.SecondsToMicroseconds(seconds));

    [Fact]
    public void Frame_conversion_is_integer_and_matches_the_reference_words()
    {
        // 3.35 s is frame 100.5: floor 100, ceiling 101. 5.00 s is exactly 150 both ways.
        Assert.Equal(100, AnimationTiming.FloorFrame(3_350_000));
        Assert.Equal(101, AnimationTiming.CeilFrame(3_350_000));
        Assert.Equal(150, AnimationTiming.FloorFrame(5_000_000));
        Assert.Equal(150, AnimationTiming.CeilFrame(5_000_000));
        Assert.Equal(250, AnimationTiming.CeilFrame(AnimationTiming.SecondsToMicroseconds(8.31)));
        // In doubles 8.3 × 30 = 249.00000000000003 and 4.1 × 30 = 122.99999999999999.
        Assert.Equal(250, (int)Math.Ceiling(8.3 * 30));
        Assert.Equal(249, AnimationTiming.CeilFrame(AnimationTiming.SecondsToMicroseconds(8.3)));
        Assert.Equal(122, (int)Math.Floor(4.1 * 30));
        Assert.Equal(123, AnimationTiming.FloorFrame(AnimationTiming.SecondsToMicroseconds(4.1)));
        Assert.Equal(192, AnimationTiming.CeilFrame(AnimationTiming.SecondsToMicroseconds(6.4)));
    }

    [Fact]
    public void Zero_length_word_still_occupies_one_frame()
    {
        var word = new TranscriptWordSnapshot(0, 1.0, 1.0, "x", 1);
        Assert.Equal(30, AnimationTiming.WordStartFrame(word));
        Assert.Equal(31, AnimationTiming.WordEndFrame(word));
        Assert.Equal(31, AnimationTiming.SceneEndFrame(word, word));
    }

    [Fact]
    public void Composition_words_use_floor_start_and_ceiling_end()
    {
        var result = Validate(Document($$"""{{Narration}} "scenes": [ {{TitleScene("a0000000-0000-4000-8000-000000000001", "Tudo", """{ "wordStart": 0, "wordEnd": 18 }""")}} ]"""));

        Assert.True(result.Valid, Describe(result));
        var words = result.Composition!.Words!;
        Assert.Equal(19, words.Count);
        Assert.Equal(new AnimationCompositionWord(9, "respirar.", 72, 101), words[9]);
        Assert.Equal(new AnimationCompositionWord(12, "carrega", 136, 150), words[12]);
        Assert.Equal(new AnimationCompositionWord(18, "atentamente.", 225, 250), words[18]);
        Assert.Equal(250, result.Composition.DurationFrames);
    }

    [Fact]
    public void Duplicate_key_reports_the_pointer_of_the_second_occurrence_with_escaping()
    {
        var result = Validate("""{ "contract": "clipforge.animation-document", "scenes": [ { "a/b~": 1, "a/b~": 2 } ] }""");

        var issue = Assert.Single(result.Issues);
        Assert.Equal(AnimationIssueCodes.JsonDuplicateKey, issue.Code);
        Assert.Equal("/scenes/0/a~1b~0", issue.Path);
    }

    [Fact]
    public void Leading_bom_is_ignored_but_hashed_with_the_bytes()
    {
        var text = MinimalDocument();
        var plain = Encoding.UTF8.GetBytes(text);
        var withBom = new byte[] { 0xEF, 0xBB, 0xBF }.Concat(plain).ToArray();

        var fromText = Validate("﻿" + text);
        var fromBytes = AnimationDocumentValidator.Validate(withBom, Context);

        Assert.True(fromText.Valid, Describe(fromText));
        Assert.True(fromBytes.Valid, Describe(fromBytes));
        Assert.Equal(Convert.ToHexStringLower(SHA256.HashData(withBom)), fromBytes.Composition!.DocumentSha256);
        Assert.Equal(Convert.ToHexStringLower(SHA256.HashData(plain)), Validate(text).Composition!.DocumentSha256);
    }

    [Fact]
    public void Document_over_two_mebibytes_is_rejected_before_parsing()
    {
        var text = MinimalDocument();
        var atLimit = text[..^1] + new string(' ', AnimationDocumentValidator.MaxDocumentBytes - Encoding.UTF8.GetByteCount(text)) + "}";
        Assert.Equal(AnimationDocumentValidator.MaxDocumentBytes, Encoding.UTF8.GetByteCount(atLimit));
        Assert.True(Validate(atLimit).Valid);

        var result = Validate(atLimit[..^1] + " }");

        var issue = Assert.Single(result.Issues);
        Assert.Equal((AnimationIssueCodes.JsonInvalid, ""), (issue.Code, issue.Path));
        Assert.Equal(AnimationDocumentValidator.MaxDocumentBytes, issue.Expected!.GetValue<int>());
    }

    [Fact]
    public void Overflowing_numbers_are_not_finite_wherever_a_number_is_expected()
    {
        var result = Validate(Document("""
            "scenes": [ {
              "id": "a0000000-0000-4000-8000-000000000001", "name": "A", "kind": "layers",
              "timing": { "durationFrames": 1e400 },
              "layers": [ { "id": "b0000000-0000-4000-8000-000000000001", "element": { "id": "basic.text", "version": 1 },
                "startFrame": 0, "endFrame": 30, "z": 0, "props": { "text": "Oi", "size": -1e400 } } ] } ]
            """));

        Assert.Equal(
            new[] { "/scenes/0/layers/0/props/size", "/scenes/0/timing/durationFrames" },
            result.Issues.Where(issue => issue.Code == AnimationIssueCodes.NumberNotFinite).Select(issue => issue.Path).Order());
        Assert.Equal(2, result.Issues.Count);
    }

    [Theory]
    [InlineData("90.0", true)]
    [InlineData("9e1", true)]
    [InlineData("90.5", false)]
    public void Integer_fields_accept_integral_values_in_any_form(string frames, bool valid)
    {
        var result = Validate(Document($$""" "scenes": [ {{TitleScene("a0000000-0000-4000-8000-000000000001", "A", $$"""{ "durationFrames": {{frames}} }""")}} ] """));

        Assert.Equal(valid, result.Valid);
        if (valid)
        {
            Assert.Equal(90, result.Composition!.DurationFrames);
        }
        else
        {
            var issue = Assert.Single(result.Issues);
            Assert.Equal((AnimationIssueCodes.SchemaType, "/scenes/0/timing/durationFrames"), (issue.Code, issue.Path));
        }
    }

    [Fact]
    public void Defaults_fill_only_the_composition_and_recurse_into_list_items()
    {
        var text = Document("""
            "data": [ { "id": "s", "label": "S", "points": [[0, 1], [1, 2]],
              "source": { "publisher": "P", "url": "https://example.org/s", "accessedAt": "2026-12-10" } } ],
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "M", "kind": "template",
              "template": { "id": "test.per-item", "version": 1 }, "timing": { "durationFrames": 60 },
              "props": { "metrics": [ { "title": "T", "series": "s" } ] } } ]
            """);
        var result = Validate(text);

        Assert.True(result.Valid, Describe(result));
        var props = result.Composition!.Scenes[0].Props!;
        Assert.Equal("accent", props["metrics"]![0]!["color"]!.GetValue<string>());
        Assert.Equal("linear", result.Composition.Data[0].Curve);
        // The authored text is never touched: no default appears in it.
        Assert.DoesNotContain("accent", text);
    }

    [Fact]
    public void Present_invalid_value_is_an_error_even_with_a_default()
    {
        var result = Validate(Document($$""" "scenes": [ {{TitleScene("a0000000-0000-4000-8000-000000000001", "A", """{ "durationFrames": 90 }""", """, "align": "justify" """)}} ] """));

        var issue = Assert.Single(result.Issues);
        Assert.Equal((AnimationIssueCodes.PropsEnumInvalid, "/scenes/0/props/align"), (issue.Code, issue.Path));
        Assert.NotNull(issue.Expected);
        Assert.NotNull(issue.Hint);
    }

    [Fact]
    public void Scene_after_a_timing_error_has_no_duration_and_produces_no_cascade()
    {
        // Scene 0 has no duration, so scene 1 (words) cannot be placed: no starts_after_first_word,
        // no layer bound check, no duration rule, no total and no narration-end error.
        var result = Validate(Document($$"""
            {{Narration}}
            "scenes": [
              {{TitleScene("a0000000-0000-4000-8000-000000000001", "A", """{ "durationFrames": 0 }""")}},
              {{TitleScene("a0000000-0000-4000-8000-000000000002", "B", """{ "wordStart": 0, "wordEnd": 1 }""")}} ]
            """));

        var issue = Assert.Single(result.Issues);
        Assert.Equal((AnimationIssueCodes.SchemaRange, "/scenes/0/timing/durationFrames"), (issue.Code, issue.Path));
    }

    [Fact]
    public void Word_order_is_checked_against_the_immediately_previous_word_scene()
    {
        var result = Validate(Document($$"""
            {{Narration}}
            "scenes": [
              {{TitleScene("a0000000-0000-4000-8000-000000000001", "A", """{ "wordStart": 0, "wordEnd": 9 }""")}},
              {{TitleScene("a0000000-0000-4000-8000-000000000002", "B", """{ "wordStart": 2, "wordEnd": 3 }""")}},
              {{TitleScene("a0000000-0000-4000-8000-000000000003", "C", """{ "wordStart": 5, "wordEnd": 18 }""")}} ]
            """));

        var issue = Assert.Single(result.Issues);
        Assert.Equal((AnimationIssueCodes.TimingWordsOutOfOrder, "/scenes/1/timing/wordStart"), (issue.Code, issue.Path));
    }

    [Fact]
    public void Starts_after_first_word_reports_the_latest_allowed_frame()
    {
        var result = Validate(Document($$"""
            {{Narration}}
            "scenes": [
              {{TitleScene("a0000000-0000-4000-8000-000000000001", "A", """{ "durationFrames": 60 }""")}},
              {{TitleScene("a0000000-0000-4000-8000-000000000002", "B", """{ "wordStart": 0, "wordEnd": 4 }""")}} ]
            """));

        var issue = Assert.Single(result.Issues);
        Assert.Equal(AnimationIssueCodes.TimingStartsAfterFirstWord, issue.Code);
        Assert.Equal(0, issue.Expected!.GetValue<int>());
        Assert.Equal(60, issue.Actual!.GetValue<int>());
    }

    [Fact]
    public void Valid_layer_passes_and_layer_reading_speed_points_at_the_layer_props()
    {
        var result = Validate(Document("""
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "A", "kind": "layers",
              "timing": { "durationFrames": 90 },
              "layers": [ { "id": "b0000000-0000-4000-8000-000000000001", "element": { "id": "basic.solid", "version": 1 },
                "startFrame": 0, "endFrame": 90, "z": 0, "props": { "color": "data.cyan" } } ] } ]
            """));
        Assert.True(result.Valid, Describe(result));

        var reading = Validate(Document("""
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "A", "kind": "layers",
              "timing": { "durationFrames": 90 },
              "layers": [ { "id": "b0000000-0000-4000-8000-000000000001", "element": { "id": "basic.text", "version": 1 },
                "startFrame": 0, "endFrame": 3, "z": 0, "props": { "text": "um dois" } } ] } ]
            """));
        var warning = Assert.Single(reading.Issues);
        Assert.Equal((AnimationIssue.WarningSeverity, AnimationIssueCodes.TextReadingSpeed, "/scenes/0/layers/0/props"),
            (warning.Severity, warning.Code, warning.Path));
    }

    [Fact]
    public void Reading_speed_counts_only_text_not_already_on_screen()
    {
        // Decision of 17/12/2026: a value of the previous scene, or one repeated in the same props, is not new
        // reading. Whole values, ordinal comparison (the shared fixture reading-speed-persistent-text covers the
        // document path; this pins the helper the TS countNewWords mirrors).
        var previous = new HashSet<string>(StringComparer.Ordinal) { "Caixa", "Internet" };
        Assert.Equal(2, AnimationPropValidator.CountNewWords(["Caixa", "Internet", "Fila cresce"], previous));
        Assert.Equal(2, AnimationPropValidator.CountNewWords(["BR", "PT", "BR", "PT", "BR"], new HashSet<string>()));
        Assert.Equal(6, AnimationPropValidator.CountNewWords(["Caixa Internet Sistema e o Técnico"],
            new HashSet<string> { "Caixa Internet Sistema" }));
        Assert.Equal(2, AnimationPropValidator.CountNewWords(["caixa", "Caixa "], previous));
    }

    [Fact]
    public void Warnings_are_not_computed_when_there_is_an_error()
    {
        // Same as the reading-speed fixture plus an unknown root property.
        var result = Validate(Document($$""" "extra": 1, "scenes": [ {{TitleScene("a0000000-0000-4000-8000-000000000001", "A", """{ "durationFrames": 30 }""").Replace("Se o oceano tivesse som", "um dois três quatro cinco seis sete oito nove dez onze doze")}} ] """));

        var issue = Assert.Single(result.Issues);
        Assert.Equal(AnimationIssueCodes.SchemaUnknownProperty, issue.Code);
    }

    [Theory]
    [InlineData("[[a]] e [[b]]", null)]
    [InlineData("[a] e ]b[", null)]
    [InlineData("[[ ]] e [[b]]", null)]
    [InlineData("[[a [[b]] ]]", AnimationIssueCodes.PropsRichTextMarkup)]
    [InlineData("a]] b", AnimationIssueCodes.PropsRichTextMarkup)]
    [InlineData("[[]]", AnimationIssueCodes.PropsRichTextMarkup)]
    [InlineData("[[a\\nb]]", AnimationIssueCodes.PropsRichTextMarkup)]
    [InlineData("[[a]] [[b]] [[c]]", AnimationIssueCodes.PropsRichTextTooManyKeywords)]
    public void Rich_text_markup_rules(string body, string? code)
    {
        var result = Validate(Document($$"""
            "data": [ { "id": "s", "label": "S", "points": [[0, 1], [1, 2]],
              "source": { "publisher": "P", "url": "https://example.org/s", "accessedAt": "2026-12-10" } } ],
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "R", "kind": "template",
              "template": { "id": "test.all-props", "version": 1 }, "timing": { "durationFrames": 90 },
              "props": { "heading": "H", "series": "s", "body": "{{body}}" } } ]
            """));

        if (code is null)
        {
            Assert.True(result.Valid, Describe(result));
        }
        else
        {
            var issue = Assert.Single(result.Issues);
            Assert.Equal((code, "/scenes/0/props/body"), (issue.Code, issue.Path));
        }
    }

    [Fact]
    public void Manifest_rejects_context_dependent_defaults_and_item_required()
    {
        var manifest = AnimationFixtures.ReadText(AnimationFixtures.FullPath("manifest", "animation.manifest.json"));
        var withDataRefDefault = manifest.Replace(
            "\"series\": {\n          \"type\": \"dataRef\",\n          \"required\": false\n        }",
            "\"series\": {\n          \"type\": \"dataRef\",\n          \"required\": false,\n          \"default\": \"ocean-heat\"\n        }");
        Assert.NotEqual(manifest, withDataRefDefault);
        var result = AnimationManifestParser.Parse(withDataRefDefault);
        var issue = Assert.Single(result.Issues);
        Assert.Equal((AnimationIssueCodes.ManifestDefaultInvalid, "/templates/1/props/series/default"), (issue.Code, issue.Path));

        var layerRef = AnimationFixtures.ReadText(AnimationFixtures.FullPath("manifest", "templates.manifest.json")).ReplaceLineEndings("\n");
        var withLayerRefDefault = layerRef.Replace("\"type\": \"layerRef\",\n          \"required\": false", "\"type\": \"layerRef\",\n          \"required\": false,\n          \"default\": \"x\"");
        Assert.NotEqual(layerRef, withLayerRefDefault);
        issue = Assert.Single(AnimationManifestParser.Parse(withLayerRefDefault).Issues);
        Assert.Equal((AnimationIssueCodes.ManifestDefaultInvalid, "/elements/2/props/second/default"), (issue.Code, issue.Path));

        var withItemRequired = manifest.Replace(
            "\"of\": {\n            \"type\": \"text\",",
            "\"of\": {\n            \"type\": \"text\",\n            \"required\": true,");
        Assert.NotEqual(manifest, withItemRequired);
        issue = Assert.Single(AnimationManifestParser.Parse(withItemRequired).Issues);
        Assert.Equal((AnimationIssueCodes.ManifestPropSchemaInvalid, "/templates/1/props/tags/of/required"), (issue.Code, issue.Path));
    }

    [Theory]
    [InlineData("https://example.org/a b", false)]
    [InlineData("https://example.org/a?b=1#c", true)]
    [InlineData("HTTP://EXAMPLE.ORG", true)]
    [InlineData("https://", false)]
    [InlineData("example.org", false)]
    public void Source_urls_must_be_absolute_http(string url, bool valid) =>
        Assert.Equal(valid, AnimationFormats.IsHttpUrl(url));

    [Fact]
    public void Validation_issues_serialize_with_camel_case_and_without_nulls()
    {
        var issue = new AnimationIssue("error", "schema.range", "/x", "m", Expected: JsonValue.Create(1));
        var json = JsonSerializer.Serialize(issue, new JsonSerializerOptions(JsonSerializerDefaults.Web));

        Assert.Equal("""{"severity":"error","code":"schema.range","path":"/x","message":"m","expected":1}""", json);
    }

    // ---- Behaviors aligned with the TypeScript validator where the spec left a gap ----

    [Fact]
    public void Composition_identity_comes_from_the_context_when_given()
    {
        var revisionId = Guid.Parse("f2000000-0000-4000-8000-000000000042");
        var context = Context with { RevisionId = revisionId, DocumentSha256 = new string('a', 64), ManifestSha256 = new string('b', 64) };

        var composition = AnimationDocumentValidator.Validate(MinimalDocument(), context).Composition!;

        Assert.Equal(revisionId, composition.RevisionId);
        Assert.Equal(new string('a', 64), composition.DocumentSha256);
        Assert.Equal(new string('b', 64), composition.ManifestSha256);
        Assert.Null(Validate(MinimalDocument()).Composition!.RevisionId);
    }

    [Fact]
    public void Layer_duration_rule_points_at_end_frame_and_runs_without_scene_duration()
    {
        var result = Validate(Document("""
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "A", "kind": "layers",
              "timing": { "durationFrames": 0 },
              "layers": [ { "id": "b0000000-0000-4000-8000-000000000001", "element": { "id": "basic.solid", "version": 1 },
                "startFrame": 0, "endFrame": 5401, "z": 0, "props": { "color": "bg" } } ] } ]
            """));

        Assert.Equal(
            new[] { (AnimationIssueCodes.DurationRuleViolation, "/scenes/0/layers/0/endFrame"), (AnimationIssueCodes.SchemaRange, "/scenes/0/timing/durationFrames") },
            result.Issues.Select(issue => (issue.Code, issue.Path)).Order());
    }

    [Fact]
    public void From_words_element_without_narration_points_at_the_layer()
    {
        var manifest = Context.Manifest with
        {
            Elements = Context.Manifest.Elements
                .Select(entry => entry.Id == "basic.solid" ? entry with { DurationRule = new(AnimationDurationRule.FromWords) } : entry)
                .ToArray(),
        };
        var result = AnimationDocumentValidator.Validate(Document("""
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "A", "kind": "layers",
              "timing": { "durationFrames": 30 },
              "layers": [ { "id": "b0000000-0000-4000-8000-000000000001", "element": { "id": "basic.solid", "version": 1 },
                "startFrame": 0, "endFrame": 30, "z": 0, "props": { "color": "bg" } } ] } ]
            """), Context with { Manifest = manifest });

        var issue = Assert.Single(result.Issues);
        Assert.Equal((AnimationIssueCodes.DurationRuleViolation, "/scenes/0/layers/0"), (issue.Code, issue.Path));
    }

    [Fact]
    public void Fixed_rule_with_word_timing_points_at_timing()
    {
        var result = Validate(Document($$"""
            {{Narration}}
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "A", "kind": "template",
              "template": { "id": "test.fixed", "version": 1 }, "timing": { "wordStart": 0, "wordEnd": 18 }, "props": {} } ]
            """));

        var issue = Assert.Single(result.Issues);
        Assert.Equal((AnimationIssueCodes.DurationRuleViolation, "/scenes/0/timing"), (issue.Code, issue.Path));
    }

    [Fact]
    public void Text_limits_count_code_points_not_utf16_units()
    {
        var emojis = string.Concat(Enumerable.Repeat("🔊", 81));
        var result = Validate(Document($$""" "scenes": [ {{TitleScene("a0000000-0000-4000-8000-000000000001", "A", """{ "durationFrames": 90 }""").Replace("Se o oceano tivesse som", emojis)}} ] """));

        var issue = Assert.Single(result.Issues);
        Assert.Equal(AnimationIssueCodes.PropsTextTooLong, issue.Code);
        Assert.Equal(81, issue.Actual!.GetValue<int>());
    }

    [Fact]
    public void Blank_scene_name_is_a_format_error()
    {
        var result = Validate(Document($$""" "scenes": [ {{TitleScene("a0000000-0000-4000-8000-000000000001", "   ", """{ "durationFrames": 90 }""")}} ] """));

        var issue = Assert.Single(result.Issues);
        Assert.Equal((AnimationIssueCodes.SchemaFormat, "/scenes/0/name"), (issue.Code, issue.Path));
    }

    [Fact]
    public void Every_layer_field_is_required()
    {
        var result = Validate(Document("""
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "A", "kind": "layers",
              "timing": { "durationFrames": 30 }, "layers": [ { } ] } ]
            """));

        Assert.Equal(
            new[] { "element", "endFrame", "id", "props", "startFrame", "z" }.Select(name => (AnimationIssueCodes.SchemaRequired, "/scenes/0/layers/0/" + name)),
            result.Issues.Select(issue => (issue.Code, issue.Path)).Order());
    }

    [Fact]
    public void Reading_speed_counts_words_inside_lists()
    {
        static string Scene(string extra) => Document($$"""
            "data": [ { "id": "s", "label": "S", "points": [[0, 1], [1, 2]],
              "source": { "publisher": "P", "url": "https://example.org/s", "accessedAt": "2026-12-10" } } ],
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "R", "kind": "template",
              "template": { "id": "test.all-props", "version": 1 }, "timing": { "durationFrames": 3 },
              "props": { "heading": "H", "series": "s" {{extra}} } } ]
            """);

        Assert.Empty(Validate(Scene("")).Issues);
        var warning = Assert.Single(Validate(Scene(""", "tags": ["a b c", "d e f"] """)).Issues);
        Assert.Equal((AnimationIssueCodes.TextReadingSpeed, "/scenes/0/props"), (warning.Code, warning.Path));
    }

    [Fact]
    public void Manifest_rejects_an_asset_default()
    {
        var manifest = AnimationFixtures.ReadText(AnimationFixtures.FullPath("manifest", "animation.manifest.json"));
        var withAssetDefault = manifest.Replace(
            "\"image\": {\n          \"type\": \"asset\",\n          \"required\": false,",
            "\"image\": {\n          \"type\": \"asset\",\n          \"required\": false,\n          \"default\": \"e1000000-0000-4000-8000-000000000001\",");
        Assert.NotEqual(manifest, withAssetDefault);

        var issue = Assert.Single(AnimationManifestParser.Parse(withAssetDefault).Issues);
        Assert.Equal((AnimationIssueCodes.ManifestDefaultInvalid, "/templates/1/props/image/default"), (issue.Code, issue.Path));
    }

    [Theory]
    [InlineData("pixel", 1)]
    [InlineData("test-missing-font", 2)]
    public void Font_missing_is_reported_once_per_missing_file(string brand, int issues)
    {
        var result = AnimationDocumentValidator.Validate(MinimalDocument().Replace("\"pixel\"", $"\"{brand}\""), Context with { Fonts = [] });

        Assert.Equal(issues, result.Issues.Count);
        Assert.All(result.Issues, issue => Assert.Equal((AnimationIssueCodes.BrandFontMissing, "/brand"), (issue.Code, issue.Path)));
        Assert.Equal(issues, result.Issues.Select(issue => issue.Actual!.GetValue<string>()).Distinct().Count());
    }

    [Fact]
    public void Data_unit_accepts_an_empty_string()
    {
        var result = Validate(Document("""
            "data": [ { "id": "s", "label": "S", "unit": "", "points": [[0, 1], [1, 2]],
              "source": { "publisher": "P", "url": "https://example.org/s", "accessedAt": "2026-12-10" } } ],
            "scenes": [ { "id": "a0000000-0000-4000-8000-000000000001", "name": "R", "kind": "template",
              "template": { "id": "test.all-props", "version": 1 }, "timing": { "durationFrames": 90 },
              "props": { "heading": "H", "series": "s" } } ]
            """));

        Assert.True(result.Valid, Describe(result));
        Assert.Equal("", result.Composition!.Data[0].Unit);
    }

    private static AnimationValidationResult Validate(string text) => AnimationDocumentValidator.Validate(text, Context);

    private static string Describe(AnimationValidationResult result) =>
        string.Join("; ", result.Issues.Select(issue => $"{issue.Severity} {issue.Code} {issue.Path}: {issue.Message}"));

    private static string Document(string body) => $$"""
        { "contract": "clipforge.animation-document", "version": 1, "width": 1080, "height": 1920, "fps": 30, "brand": "pixel",
        {{body}} }
        """;

    private static string MinimalDocument() =>
        Document($$""" "scenes": [ {{TitleScene("a0000000-0000-4000-8000-000000000001", "A", """{ "durationFrames": 90 }""")}} ] """);

    private static string TitleScene(string id, string name, string timing, string extraProps = "") => $$"""
        { "id": "{{id}}", "name": "{{name}}", "kind": "template", "template": { "id": "basic.title-card", "version": 1 },
          "timing": {{timing}}, "props": { "title": "Se o oceano tivesse som" {{extraProps}} } }
        """;
}
