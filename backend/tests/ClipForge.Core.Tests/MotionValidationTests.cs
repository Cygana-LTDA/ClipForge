using ClipForge.Core;

namespace ClipForge.Core.Tests;

public sealed class MotionValidationTests
{
    private static MotionDocument Example() => new(MotionDocument.ContractName, 1, 180, "#14204c",
        [new MotionLayer(Guid.NewGuid(), "Cartão", "shape", 30, 180, 640, 360, "#123456", 28, 48,
            null, null, 0, [new(0, 80, 920, 1, 0, "linear"), new(12, 80, 780, 1, 1, "ease-out")])]);

    [Fact]
    public void Accepts_an_entrance_with_relative_keyframes()
    {
        MotionValidation.Validate(Example());
    }

    [Theory]
    [InlineData(0)]
    [InlineData(150)]
    public void Rejects_duplicate_or_out_of_range_keyframes(int secondFrame)
    {
        var example = Example();
        var layer = example.Layers[0];
        layer.Keys[1] = layer.Keys[1] with { Frame = secondFrame };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(example));
    }

    [Fact]
    public void Rejects_keyframe_values_outside_a_finite_range()
    {
        var example = Example();
        example.Layers[0].Keys[0] = example.Layers[0].Keys[0] with { Opacity = double.NaN };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(example));
    }

    [Fact]
    public void Rejects_missing_media_reference()
    {
        var example = Example();
        example.Layers[0] = example.Layers[0] with { Kind = "image" };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(example));
    }

    private static MotionDocument Carousel() => new(MotionDocument.ContractName, 2, 90, "#111111", [],
        [new(Guid.NewGuid(), "Abertura", 30, "#222222", [], "cut", 0),
         new(Guid.NewGuid(), "Destaque", 60, "#333333", [], "slide", 12)],
        new(Guid.NewGuid(), 15, 60, 6, 0.8, 3, 6));

    [Fact]
    public void Color_is_bt709_or_absent_and_absence_is_not_written()
    {
        var web = new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web);
        foreach (var document in new[] { Example() with { Layers = [] }, Carousel() })
        {
            Assert.DoesNotContain("color", System.Text.Json.JsonSerializer.Serialize(document, web));
            var faithful = document with { Color = "bt709" };
            MotionValidation.Validate(document);
            MotionValidation.Validate(faithful);
            Assert.Contains("\"color\":\"bt709\"", System.Text.Json.JsonSerializer.Serialize(faithful, web));
            foreach (var unknown in new[] { "", "BT709", "bt601" })
                Assert.Contains("bt709", Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document with { Color = unknown })).Message);
        }
    }

    [Fact]
    public void Accepts_scoped_scenes_and_a_trimmed_audio_track()
    {
        MotionValidation.Validate(Carousel());
        var old = Example();
        var json = System.Text.Json.JsonSerializer.Serialize(old, new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web));
        Assert.DoesNotContain("scenes", json);
        Assert.DoesNotContain("audio", json);
        MotionValidation.Validate(System.Text.Json.JsonSerializer.Deserialize<MotionDocument>(json,
            new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web))!);
    }

    [Fact]
    public void Rejects_mixed_versions_and_inconsistent_scene_lengths()
    {
        var document = Carousel();
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document with { Version = 1 }));
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document with { DurationFrames = 91 }));
        document.Scenes![0] = document.Scenes[0] with { Transition = "fade", TransitionFrames = 31 };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document));
    }

    [Fact]
    public void Rejects_audio_outside_the_video_or_overlapping_fades()
    {
        var document = Carousel();
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document with { Audio = document.Audio! with { EndFrame = 91 } }));
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document with { Audio = document.Audio! with { FadeInFrames = 40, FadeOutFrames = 6 } }));
    }

    private static readonly System.Text.Json.JsonSerializerOptions Web = new(System.Text.Json.JsonSerializerDefaults.Web);

    [Theory]
    [InlineData(1080, 1350)]
    [InlineData(1080, 1080)]
    [InlineData(1080, 1920)]
    public void Accepts_the_feed_square_and_vertical_frames(int width, int height)
    {
        var document = Carousel() with { Width = width, Height = height };
        MotionValidation.Validate(document);
        Assert.Equal((width, height), (document.FrameWidth, document.FrameHeight));
    }

    [Theory]
    [InlineData(1080, null)]
    [InlineData(1350, 1080)]
    [InlineData(720, 1280)]
    public void Rejects_partial_or_unsupported_frames(int? width, int? height)
    {
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(Carousel() with { Width = width, Height = height }));
    }

    [Fact]
    public void Older_revisions_keep_the_vertical_frame_and_serialize_without_new_fields()
    {
        var old = Example();
        Assert.Equal((1080, 1920), (old.FrameWidth, old.FrameHeight));
        var json = System.Text.Json.JsonSerializer.Serialize(old, Web);
        foreach (var name in new[] { "\"height\":1920", "frameWidth", "anchorX", "fontFamily", "fontWeight", "align", "padding", "\"color\"",
                     "strokeColor", "strokeWidth", "letterSpacing" })
            Assert.DoesNotContain(name, json);
        var read = System.Text.Json.JsonSerializer.Deserialize<MotionDocument>(json, Web)!;
        Assert.Null(read.Width);
        Assert.Null(read.Layers[0].AnchorX);
        Assert.Equal((null, null, null), (read.Layers[0].StrokeColor, read.Layers[0].StrokeWidth, read.Layers[0].LetterSpacing));
    }

    private static MotionLayer Pill() => new(Guid.NewGuid(), "Pílula", "pill", 0, 30, 900, 200, "#be1622", 540, 72,
        "PEÇA C", null, 0, [new(0, 90, 575, 0.2, 0, "linear"), new(12, 90, 575, 1, 1, "ease-out")],
        AnchorX: 0.5, AnchorY: 0.5, FontFamily: "Exo 2", FontWeight: 800, Align: "center", Color: "#ffffff", Padding: 40);

    [Fact]
    public void Accepts_a_centered_brand_font_pill()
    {
        var document = Carousel();
        document.Scenes![0] = document.Scenes[0] with { Layers = [Pill()] };
        MotionValidation.Validate(document with { Width = 1080, Height = 1350 });
        var json = System.Text.Json.JsonSerializer.Serialize(Pill(), Web);
        Assert.Contains("\"fontFamily\":\"Exo 2\"", json);
        Assert.Equal(Pill() with { Id = Guid.Empty, Keys = [] },
            System.Text.Json.JsonSerializer.Deserialize<MotionLayer>(json, Web)! with { Id = Guid.Empty, Keys = [] });
    }

    [Theory]
    [MemberData(nameof(InvalidStyles))]
    public void Rejects_invalid_or_misplaced_styles(MotionLayer layer)
    {
        var document = Carousel();
        document.Scenes![0] = document.Scenes[0] with { Layers = [layer] };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document));
    }

    public static TheoryData<MotionLayer> InvalidStyles()
    {
        // Starts at 0 so the 30-frame scene holds it and only the style under test is wrong.
        var shape = Example().Layers[0] with { StartFrame = 0, EndFrame = 30 };
        var pill = Pill();
        return
        [
            pill with { AnchorX = 1.5 },
            pill with { AnchorY = -0.1 },
            pill with { FontFamily = "Comic Sans MS" },
            pill with { FontWeight = 750 },
            pill with { FontWeight = 1000 },
            pill with { Align = "justify" },
            pill with { Color = "white" },
            pill with { Padding = 401 },
            pill with { Kind = "text" }, // text color is the fill; pill-only fields would be ignored
            shape with { FontFamily = "Exo 2" },
            shape with { Align = "center" },
            shape with { FontWeight = 400 },
            pill with { Fill = "#be162" },
            pill with { Fill = "#be1622f" },
            pill with { Color = "#ffffff8" },
            pill with { StrokeColor = "#000000" }, // the width is required with the color
            pill with { StrokeWidth = 4 },
            pill with { StrokeColor = "#00000080", StrokeWidth = 41 },
            pill with { StrokeColor = "#00000080", StrokeWidth = -1 },
            pill with { StrokeColor = "black", StrokeWidth = 4 },
            pill with { Kind = "text", Color = null, Padding = null, StrokeColor = "#000000", StrokeWidth = 4 },
            shape with { Kind = "image", AssetId = Guid.NewGuid(), StrokeColor = "#000000", StrokeWidth = 4 },
            pill with { LetterSpacing = 100.5 },
            pill with { LetterSpacing = -21 },
            pill with { LetterSpacing = double.NaN },
            shape with { LetterSpacing = 4 },
        ];
    }

    [Fact]
    public void Accepts_alpha_colors_outlines_and_letter_spacing_where_they_apply()
    {
        var card = Example().Layers[0] with { StartFrame = 0, EndFrame = 30, Fill = "#FFFFFF1A", StrokeColor = "#ffffff66", StrokeWidth = 3 };
        var title = Pill() with { Fill = "#be162280", Color = "#FFFFFFCC", StrokeColor = "#000000", StrokeWidth = 40, LetterSpacing = -20 };
        var kicker = Pill() with { Kind = "text", Color = null, Padding = null, Fill = "#ffffffb3", LetterSpacing = 100 };
        var bare = Example().Layers[0] with { StartFrame = 0, EndFrame = 30, StrokeColor = "#123456", StrokeWidth = 0 };
        var document = Carousel();
        document.Scenes![0] = document.Scenes[0] with { Layers = [card with { Id = Guid.NewGuid() }, title, kicker, bare with { Id = Guid.NewGuid() }] };
        MotionValidation.Validate(document);

        var json = System.Text.Json.JsonSerializer.Serialize(title, Web);
        Assert.Contains("\"strokeColor\":\"#000000\"", json);
        Assert.Contains("\"strokeWidth\":40", json);
        Assert.Contains("\"letterSpacing\":-20", json);
        Assert.Equal(title with { Keys = [] }, System.Text.Json.JsonSerializer.Deserialize<MotionLayer>(json, Web)! with { Keys = [] });
    }

    [Fact]
    public void Backgrounds_stay_opaque()
    {
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(Example() with { Background = "#14204c80" }));
        var document = Carousel();
        document.Scenes![0] = document.Scenes[0] with { Background = "#22222280" };
        Assert.Throws<ArgumentException>(() => MotionValidation.Validate(document));
    }

    [Fact]
    public void Accepts_an_anchor_on_any_layer_kind()
    {
        var example = Example();
        example.Layers[0] = example.Layers[0] with { AnchorX = 0.5, AnchorY = 1 };
        MotionValidation.Validate(example);
    }
}
