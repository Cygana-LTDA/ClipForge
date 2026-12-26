using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The halation and the grain that come out of FFmpeg (docs/index.html#cor-halo-grao).</summary>
public sealed partial class SequenceGradeRenderTests
{
    // Between the correction and the style, with colour in the grain: everything the two effects can write.
    private static readonly GradeDocument Film = new(1, 1, [new("base", "adjust", Values: new Dictionary<string, double> { ["contrast"] = 1.2 }),
        new("filme", "film-emulation")], new(Values: new Dictionary<string, double> { ["strength"] = 60 }), new(Values: new Dictionary<string, double> { ["amount"] = 60, ["color"] = 100 }));

    /// <summary>A small lamp on black gives a round glow, that ends without a step.</summary>
    [Fact]
    public async Task APointOfLightBecomesARoundGlow()
    {
        await LampAsync();
        var halo = new GradeDocument(1, 1, [], new());
        var picture = await DrawAsync(Document(Cut(First, 0, 1, 0, halo)), 1);
        double Light(double x, double y)
        {
            var (left, top) = ((int)x, (int)y);
            var (right, down) = (x - left, y - top);
            double At(int column, int row) => picture[row * Width + column];
            return (At(left, top) * (1 - right) + At(left + 1, top) * right) * (1 - down) + (At(left, top + 1) * (1 - right) + At(left + 1, top + 1) * right) * down;
        }
        var before = double.MaxValue;
        for (var radius = 24; radius <= 120; radius += 4)
        {
            // Sixteen directions around the lamp, the four axes and the four diagonals among them.
            var around = Enumerable.Range(0, 16).Select(step => step * Math.PI / 8).Select(angle => Light(539.5 + radius * Math.Cos(angle), 959.5 + radius * Math.Sin(angle))).ToArray();
            Assert.InRange(around.Max() - around.Min(), 0, 2);
            Assert.InRange(Math.Abs((around[0] + around[4] + around[8] + around[12] - around[2] - around[6] - around[10] - around[14]) / 4), 0, 1);
            Assert.True(around.Average() <= before + .1);
            before = around.Average();
            if (radius == 24) Assert.True(before > 30, $"Fraco: {before}");
        }
        Assert.InRange(before, 16, 22);
        // Red: more of the third plane, less of the second.
        var chroma = 959 / 2 * (Width / 2) + (540 + 40) / 2;
        Assert.True(picture[Width * Height * 5 / 4 + chroma] > 140 && picture[Width * Height + chroma] < 128);
    }

    /// <summary>The grain of the graph is the plate of the Core at the corner of the Core, keeps the brightness and is another one on every frame.</summary>
    [Theory]
    [InlineData("tv")]
    [InlineData("pc")]
    public async Task TheGrainIsTheOneOfThePlateAndKeepsTheBrightness(string range)
    {
        await RecordAsync("bt709", range);
        var color = new SourceColor("bt709", range);
        var grain = new GradeEffect(Values: new Dictionary<string, double> { ["amount"] = 100, ["color"] = 100 });
        var plain = await DrawAsync(Document(Cut(First, 0, 3, 0, null)), 3, color);
        var drawn = await DrawAsync(Document(Cut(First, 0, 3, 0, new(1, 1, [], Grain: grain))), 3, color);
        var plate = GradeGrain.Plate(grain, Width, Height);
        var (black, luma, chroma) = range == "pc" ? (0, 255, 255) : (16, 219, 224);
        var (sum, count) = (0d, 0);
        for (var frame = 0; frame < 3; frame++)
        {
            var (left, top) = GradeGrain.Offset(frame);
            for (var patch = 0; patch < Columns * Rows; patch++)
                for (var step = -20; step < 20; step++)
                {
                    var (x, y) = ((patch % Columns * 2 + 1) * Width / Columns / 2 + 2 * step, (patch / Columns * 2 + 1) * Height / Rows / 2 + 2 * (step * 7 % 20));
                    var (at, small) = (frame * Frame + y * Width + x, Width * Height + y / 2 * (Width / 2) + x / 2);
                    var weight = GradeGrain.Weight(grain, (plain[at] - black) / (double)luma);
                    var across = Width + GradeGrain.Margin;
                    var whole = across * (Height + GradeGrain.Margin);
                    double Noise(int place) => weight * (plate[place] - GradeGrain.Middle) / GradeGrain.Deviation;
                    Assert.InRange(drawn[at] - plain[at] - luma * GradeGrain.Level(grain) * Noise((y + top) * across + x + left), -1, 1);
                    var place = whole + (y + top) / 2 * (across / 2) + (x + left) / 2;
                    Assert.InRange(drawn[frame * Frame + small] - plain[frame * Frame + small] - chroma * GradeGrain.ChromaLevel(grain) * Noise(place), -1.6, 1.6);
                }
            for (var at = frame * Frame; at < frame * Frame + Width * Height; at++, count++) sum += drawn[at] - plain[at];
        }
        Assert.InRange(sum / count, -.02, .02);
        Assert.NotEqual(drawn[..(Width * Height)], drawn[Frame..(Frame + Width * Height)]);
    }

    /// <summary>With both, over an animated grade and a transition: two runs, one of them with a single thread.</summary>
    [Fact]
    public async Task TheFilmIsTheSameInEveryRun()
    {
        var document = await MovingFilmAsync();
        var whole = await DrawAsync(document, 12);
        workers = 1;
        Assert.Equal(whole, await DrawAsync(document, 12));
    }

    /// <summary>One stretch crosses the cut, and the other begins inside the transition.</summary>
    [Fact]
    public async Task TheFilmIsTheSameInEveryPiece()
    {
        var document = await MovingFilmAsync();
        var whole = await DrawAsync(document, 12);
        Assert.Equal(whole[(4 * Frame)..(8 * Frame)], await DrawAsync(document, 8, from: 4));
        Assert.Equal(whole[(8 * Frame)..], await DrawAsync(document, 12, from: 8));
    }

    private async Task<SequenceDocument> MovingFilmAsync()
    {
        await RecordAsync("bt709", "tv");
        var moving = Film with { Layers = [Moving.Layers[0], Film.Layers[1]] };
        var document = Document(Cut(First, 0, 6, 0, moving), Cut(Second, 60, 6, 6, Film with { Grain = new(false) }, new("dissolve", 4)));
        return document with { Assembly = document.Assembly! with { Grade = new(1, 1, [], Grain: new()) } };
    }

    /// <summary>A segment that took its grain away has none, also under the one of the sequence.</summary>
    [Fact]
    public async Task ASegmentWithoutGrainHasNoneAndTheOneBesideItDoes()
    {
        await RecordAsync("bt709", "tv");
        var document = Document(Cut(First, 0, 2, 0, Film), Cut(Second, 60, 2, 2, Film with { Grain = new(false) }));
        document = document with { Assembly = document.Assembly! with { Grade = new(1, 1, [], Grain: new()) } };
        var whole = await DrawAsync(document, 4);
        var bare = await DrawAsync(document with { Assembly = Without(document.Assembly!) }, 4);
        Assert.Equal(bare[(2 * Frame)..], whole[(2 * Frame)..]);
        Assert.NotEqual(bare[..Frame], whole[..Frame]);

        static SequenceAssembly Without(SequenceAssembly assembly) => assembly with
        {
            Segments = [.. assembly.Segments.Select(segment => segment with { VideoFinish = segment.VideoFinish! with { Settings = segment.VideoFinish.Settings with
                { Grade = segment.VideoFinish.Settings.Grade! with { Grain = new(false) } } } })]
        };
    }

    /// <summary>The same picture on one video track, with an empty one over it and spread over two gets the same grain, in every frame.</summary>
    [Fact]
    public async Task TheGrainOfTwoVideoTracksIsTheOneOfASingleTrack()
    {
        await RecordAsync("bt709", "tv");
        var second = new AddTrack("video-2", "video", "Vídeo 2");
        var grained = Three(null);
        var one = await DrawAsync(grained, 3);
        Assert.Equal(one, await DrawAsync(Apply(grained, second), 3));
        Assert.Equal(one, await DrawAsync(Apply(grained, second, new RouteSegment(Second, "video", "video-2")), 3));
        // The one on the second track took its grain away: only its own frame loses it.
        var bare = await DrawAsync(Bare(grained), 3);
        var off = await DrawAsync(Apply(Three(new(false)), second, new RouteSegment(Second, "video", "video-2")), 3);
        for (var frame = 0; frame < 3; frame++)
        {
            Range place = (frame * Frame)..((frame + 1) * Frame);
            Assert.NotEqual(bare[place], one[place]);
            Assert.Equal((frame == 1 ? bare : one)[place], off[place]);
        }

        static SequenceDocument Three(GradeEffect? middle) => Document(Cut(First, 0, 1, 0, null), Cut(Second, 60, 1, 1, middle is null ? null : new(1, 1, [], Grain: middle)), Cut(Third, 30, 1, 2, null)) is var made
            ? made with { Assembly = made.Assembly! with { Grade = new(1, 1, [], Grain: new()) } } : throw new InvalidOperationException();
        static SequenceDocument Bare(SequenceDocument document) => document with { Assembly = document.Assembly! with { Grade = null } };
    }

    /// <summary>The image of the colour route against the frame that goes to the encoder: up to two levels of 255 (docs/index.html#cor-previa).</summary>
    [Theory]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(true, true)]
    public async Task ThePreviewHasTheHaloOfTheVideo(bool segment, bool sequence)
    {
        await LampAsync();
        var grade = Film with { Grain = null, Halation = segment ? Film.Halation : null };
        GradeDocument whole = new(1, 1, [new("tudo", "adjust", Values: new Dictionary<string, double> { ["temperature"] = -20 })],
            sequence ? new(Values: new Dictionary<string, double> { ["strength"] = 30, ["hue"] = 200 }) : null);
        var both = Document(Cut(First, 0, 1, 0, grade));
        var video = await DrawAsync(both with { Assembly = both.Assembly! with { Grade = whole } }, 1);
        var renderer = new SequenceReviewRenderer(runner);
        SequenceColorLook Look(GradeDocument chosen)
        {
            if (chosen.Halation is null) return new(Table(chosen), null, []);
            var (before, after) = GradeEffects.Split(chosen);
            return new(Table(before), chosen.Halation, Table(after));
        }
        IReadOnlyList<GradeFile> Table(GradeDocument part) => !Grading.Acts(part) ? [] : [.. SequenceGrades.Stages(part, null).Select(stage => SequenceGrades.Still(stage.Part, stage.Size))];
        var document = Document(Cut(First, 0, 1, 0, null));
        var item = document.Tracks.Single(track => track.Id == "video").Items.Single();
        var work = Directory.CreateDirectory(Path.Combine(root, "previa")).FullName;
        var picture = await new ColorFrames(renderer).ColorFrameAsync(new(document, new Dictionary<Guid, EditDocument>()), new("frame", 0, 1, [0], "video", item.Id, null),
            [Look(grade), Look(whole)], Path.Combine(root, "fonte.mp4"), work, default);
        await File.WriteAllBytesAsync(Path.Combine(work, "previa.png"), picture);
        // The frame of the video, at the size of the image and seen as a player shows it.
        await FfmpegAsync(["-i", "previa.png", "-f", "rawvideo", "-pix_fmt", "rgb24", "previa.rgb"], work);
        await File.WriteAllBytesAsync(Path.Combine(work, "video.yuv"), video);
        await FfmpegAsync(["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", $"{Width}x{Height}", "-i", "video.yuv", "-vf",
            $"setparams=colorspace=bt709:range=tv,{SequenceColorPreview.Fit},{GradeGraph.Rgb},{SequenceColorPreview.Unmarked}", "-f", "rawvideo", "video.rgb"], work);
        var (shown, final) = (await File.ReadAllBytesAsync(Path.Combine(work, "previa.rgb")), await File.ReadAllBytesAsync(Path.Combine(work, "video.rgb")));
        Assert.Equal((720 * 1280 * 3, 720 * 1280 * 3), (shown.Length, final.Length));
        Assert.InRange(shown.Zip(final).Max(pair => Math.Abs(pair.First - pair.Second)), 0, 2);
        // The glow is there, and not only the lamp.
        Assert.True(shown.Max() > 200 && shown.Count(value => value is > 24 and < 120) > 1000);
    }

    // The threads of the graph, when a test sets them.
    private int? workers;

    /// <summary>One disc of white light, with a soft edge, on black, at the size of the screen.</summary>
    private Task LampAsync() => FfmpegAsync(["-f", "lavfi", "-i", $"color=black:s={Width}x{Height}:r=30:d=0.2,format=gray,geq=lum='255*clip(16.5-hypot(X-539.5,Y-959.5),0,1)',scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:range=tv,settb=1/30,setpts=N",
        "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", "-video_track_timescale", "30", "fonte.mp4"], root);
}
