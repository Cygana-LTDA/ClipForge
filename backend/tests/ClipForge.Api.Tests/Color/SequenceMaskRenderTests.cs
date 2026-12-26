using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>A layer that acts on a part of the picture (docs/index.html#cor-mascaras), as it comes out of FFmpeg, against the exact account of the Core.</summary>
public sealed partial class SequenceGradeRenderTests
{
    // The person stands in the two columns on the left and the window covers the four lines at the top: every joint of the two has patches of its own.
    private static bool OnPerson(int patch) => patch % Columns < 2;
    private static bool OnWindow(int patch) => patch / Columns < 4;

    private static GradeMaskPart Person(string combine = GradeMasks.Add, double strength = 1, bool invert = false) => new("pessoa", GradeMasks.Person, combine, invert, strength);
    private static GradeMaskPart Top(string combine = GradeMasks.Add, double strength = 1, bool invert = false, double feather = 0) => new("janela", GradeMasks.Rectangle, combine, invert, strength,
        new Dictionary<string, double> { ["x"] = .5, ["y"] = .25, ["width"] = 1, ["height"] = .5, ["feather"] = feather });
    /// <summary>Cleaned, so that it is a picture and not a part of the table.</summary>
    private static GradeMaskPart Bright(string combine = GradeMasks.Add, double strength = 1, bool invert = false) => new("claros", GradeMasks.Range, combine, invert, strength,
        new Dictionary<string, double> { ["lumaStart"] = .6, ["lumaSoftness"] = .02, ["clean"] = 40 });

    /// <summary>With a softened edge instead: in the middle of a patch it is still the exact number of the range.</summary>
    private static GradeMaskPart Soft => Bright() with { Values = new Dictionary<string, double> { ["lumaStart"] = .6, ["blur"] = .004 } };

    private static GradeLayer Lift(GradeMask? mask, double strength = 1, string? blend = null, string? input = null) => new("levanta", "adjust", Strength: strength, Mask: mask, Blend: blend, Input: input,
        Values: new Dictionary<string, double> { ["exposure"] = .8, ["liftBlue"] = .08 });

    /// <summary>Millions of bytes: comparing them one by one costs more than drawing them.</summary>
    private static void Same(byte[] expected, byte[] actual) => Assert.True(expected.AsSpan().SequenceEqual(actual));

    private async Task CutOutAsync()
    {
        var path = Path.Combine(root, "pessoa.nut");
        await FfmpegAsync(["-f", "lavfi", "-i", "color=c=black:s=540x960:r=30:d=4,format=gray,drawbox=w=270:c=white:t=fill", "-c:v", "ffv1", path], root);
        people = new(Source, (540, 960), new Dictionary<(int, long), string?> { [(0, 0)] = path });
    }

    private async Task<(byte[] Plain, byte[] Video)> PairAsync(GradeDocument grade, int frames = 2, SourceColor? color = null) =>
        (await DrawAsync(Document(Cut(First, 0, frames, 0, null)), frames, color), await DrawAsync(Document(Cut(First, 0, frames, 0, grade)), frames, color));

    /// <summary>The four numbers are counted by hand, with the window at half strength: on both, on the window alone, on the person alone and on neither.</summary>
    [Theory]
    [InlineData(GradeMasks.Add, false, 1, .5, 1, 0)]
    [InlineData(GradeMasks.Subtract, false, .5, 0, 1, 0)]
    [InlineData(GradeMasks.Intersect, false, 1, 0, .5, 0)]
    [InlineData(GradeMasks.Add, true, 0, .5, 0, 1)]
    [InlineData(GradeMasks.Subtract, true, .5, 1, 0, 1)]
    [InlineData(GradeMasks.Intersect, true, 0, 1, .5, 1)]
    public async Task ThePersonAndAWindowJoinAsCountedByHand(string combine, bool invert, double both, double window, double person, double neither)
    {
        await RecordAsync("bt709", "tv");
        await CutOutAsync();
        double Part(int patch) => (OnPerson(patch), OnWindow(patch)) switch { (true, true) => both, (false, true) => window, (true, false) => person, _ => neither };
        foreach (var strength in new[] { 1, .5 })
        {
            var layer = Lift(new([Person(), Top(combine, .5)], invert), strength);
            var (plain, video) = await PairAsync(List(layer));
            // The strength belongs to the layer, as without a mask, and only its result is cut to what a picture holds.
            var whole = Grading.Compile(List(layer with { Mask = null }));
            Assert.InRange(Off(video, 1, patch => Clip(Read(Patch(plain, 1, patch), Hd)) is var colour ? colour.Mix(Clip(whole(colour)), Part(patch)) : default), 0, 2);
        }
    }

    /// <summary>The range is 1 on the bright patches and 0 on the dark ones; the few between them are left out of the count.</summary>
    [Theory]
    [InlineData(GradeMasks.Add, 1, 1, .5, 0)]
    [InlineData(GradeMasks.Subtract, .5, 1, 0, 0)]
    [InlineData(GradeMasks.Intersect, 1, .5, 0, 0)]
    public async Task ARangeAndThePersonJoinAsCountedByHand(string combine, double both, double range, double person, double neither)
    {
        await RecordAsync("bt709", "tv");
        await CutOutAsync();
        var layer = Lift(new([Bright(), Person(combine, .5)]));
        var (plain, video) = await PairAsync(List(layer));
        var (whole, key) = (Grading.Compile(List(layer with { Mask = null })), MaskRange.Key(Bright()));
        var counted = 0;
        for (var patch = 0; patch < Columns * Rows; patch++)
        {
            var colour = Clip(Read(Patch(plain, 1, patch), Hd));
            if (key(colour) is > .001 and < .999) continue;
            counted++;
            var part = (OnPerson(patch), key(colour) > .5) switch { (true, true) => both, (false, true) => range, (true, false) => person, _ => neither };
            Assert.All(Coded(colour.Mix(Clip(whole(colour)), part), Hd).Zip(Patch(video, 1, patch)), pair => Assert.InRange(pair.First - pair.Second, -2, 2));
        }
        Assert.InRange(counted, 24, 32);
    }

    public static TheoryData<string> Joined => new(Together.Keys);
    private static readonly GradeLayer Swing = new("luz", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, -.6), new(4, .6)] });
    /// <summary>A technical table that swaps red and blue: a base from before it would show at once.</summary>
    private static readonly CubeLut Swap = CubeLut.Read("LUT_3D_SIZE 2\n0 0 0\n0 0 1\n0 1 0\n0 1 1\n1 0 0\n1 0 1\n1 1 0\n1 1 1\n"u8.ToArray());
    private static readonly GradeLayer Technical = new("tecnica", "lut", Options: new Dictionary<string, string> { ["table"] = Swap.Sha256, ["role"] = "technical", ["expects"] = "bt709" });
    /// <summary>Every way a mask lives with the rest of a grade.</summary>
    private static readonly Dictionary<string, GradeDocument> Together = new()
    {
        ["between two layers"] = List(Light(.3), Lift(new([Top()])), new GradeLayer("fim", "adjust", Values: new Dictionary<string, double> { ["saturation"] = .6 })),
        ["with a blend"] = List(Lift(new([Top()]), .7, "multiply")),
        ["with the base"] = List(Light(-.5), Lift(new([Person()]), .6, input: "base"), new GradeLayer("fim", "adjust", Input: "base", Strength: .4, Values: new Dictionary<string, double> { ["exposure"] = 1 })),
        ["with a blend of the base"] = List(Light(-.5), Lift(new([Top()]), .6, "screen", "base")),
        ["two masks"] = List(Lift(new([Person()])), new GradeLayer("outra", "adjust", Mask: new([Soft]), Values: new Dictionary<string, double> { ["exposure"] = -1 })),
        ["layer that moves"] = List(Swing with { Mask = new([Person(), Top(GradeMasks.Intersect)]) }),
        ["half of what moves over what passed white"] = List(new GradeLayer("antes", "adjust", Values: new Dictionary<string, double> { ["offset"] = .2 }), Swing with { Mask = new([Top(strength: .5)]) }),
        ["still mask after what moves"] = List(Swing, Lift(new([Top()]))),
        ["strength that moves"] = List(Lift(new([Top()])) with { Keys = new Dictionary<string, FinishKey[]> { ["strength"] = [new(0, 0), new(4, 1)] } }),
        ["narrow curve"] = List(new GradeLayer("matiz", "adjust", Mask: new([Top()]), Values: new Dictionary<string, double> { ["skinHue"] = 80, ["contrast"] = 1.6 }))
    };

    // Every way starts from the same recording, the same person and the same video without colour: they are made once.
    private static (byte[] Recording, byte[] Person, byte[] Plain)? prepared;

    private async Task<byte[]> PrepareAsync()
    {
        var (recorded, person) = (Path.Combine(root, "fonte.mp4"), Path.Combine(root, "pessoa.nut"));
        if (prepared is { } made)
        {
            await File.WriteAllBytesAsync(recorded, made.Recording);
            await File.WriteAllBytesAsync(person, made.Person);
            people = new(Source, (540, 960), new Dictionary<(int, long), string?> { [(0, 0)] = person });
            return made.Plain;
        }
        await RecordAsync("bt709", "tv");
        await CutOutAsync();
        var plain = await DrawAsync(Document(Cut(First, 0, 5, 0, null)), 5);
        prepared = (await File.ReadAllBytesAsync(recorded), await File.ReadAllBytesAsync(person), plain);
        return plain;
    }

    [Theory]
    [MemberData(nameof(Joined))]
    public Task AMaskedLayerLivesWithTheRestOfTheGradeAsTheCoreSays(string name) => AsTheCoreSays(Together[name]);

    /// <summary>The base after a technical table, which is a step of its own before the mask, and one after it.</summary>
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public Task TheBaseOfATechnicalTableIsTheOneOfTheCore(bool before)
    {
        GradeLayer Dim(double stops) => new("meio", "adjust", Values: new Dictionary<string, double> { ["exposure"] = stops });
        return AsTheCoreSays(before
            ? List(Light(-.2), Technical, Dim(-.5), Lift(new([Person()]), .6, input: "base"), new GradeLayer("fim", "adjust", Input: "base", Strength: .4, Values: new Dictionary<string, double> { ["exposure"] = 1 }))
            : List(Lift(new([Top()])), Technical, Dim(-.5), new GradeLayer("fim", "adjust", Mask: new([Person()]), Input: "base", Values: new Dictionary<string, double> { ["saturation"] = .5 })));
    }

    private async Task AsTheCoreSays(GradeDocument grade)
    {
        var plain = await PrepareAsync();
        kept = Path.Combine(root, "tabelas");
        Grading.Validate(grade);
        // Every render is a screen of 1080 by 1920: what stands still does not need many of them.
        var frames = Grading.IsAnimated(grade) ? 5 : 2;
        var document = Document(Cut(First, 0, frames, 0, grade));
        var (video, context) = (await DrawAsync(document, frames, luts: Swap), CubeLut.Context(_ => Swap));
        foreach (var frame in Grading.IsAnimated(grade) ? new[] { 0, 2, 4 } : [1])
            Assert.InRange(Off(video, frame, patch => GradeSteps.Compile(Grading.At(grade, frame), part => part.Type == GradeMasks.Person == OnPerson(patch) && part.Type == GradeMasks.Person ? 1
                : part.Type != GradeMasks.Person && OnWindow(patch) ? 1 : 0, context)(Clip(Read(Patch(plain, frame, patch), Hd)))), 0, 2);
        // The same request gives the same bytes, and a piece that opens in the middle gives the same frames. FFmpeg spends most of a drawing reading the tables,
        // on one processor, so the two are drawn together.
        var (half, end) = (frames / 2, frames / 2 * 2);
        var again = await Task.WhenAll(DrawAsync(document, frames, luts: Swap), DrawAsync(document, end, from: half, luts: Swap));
        Same(video, again[0]);
        Same(video[(half * Frame)..(end * Frame)], again[1]);
    }

    /// <summary>Hard edges of colour, which the way to RGB and back changes by tens of levels.</summary>
    [Theory]
    [InlineData("yuv420p", "tv")]
    [InlineData("yuv420p", "pc")]
    [InlineData("gbrp", "pc")]
    public async Task OutsideOfAHardEdgeNothingChanges(string pixels, string range)
    {
        var rgb = pixels == "gbrp";
        await FfmpegAsync(["-f", "lavfi", "-i", "testsrc2=s=540x960:r=30:d=0.4", "-vf", rgb ? "format=gbrp" : $"scale=out_color_matrix=bt709:out_range={range},format=yuv420p,setparams=colorspace=bt709:range={range}",
            "-c:v", rgb ? "libx264rgb" : "libx264", "-qp", "0", "-preset", "ultrafast", "-video_track_timescale", "30", "fonte.mp4"], root);
        var color = SourceColor.Read((await runner.RunAsync("ffprobe", ["-v", "error", "-show_entries", "stream=color_range,color_space,pix_fmt", "-of", "json", "fonte.mp4"], default, root)).StandardOutput);
        Assert.Equal(rgb, color.Rgb);
        var moving = Top() with { Values = new Dictionary<string, double> { ["x"] = .5, ["width"] = 1, ["height"] = .3, ["feather"] = 0 }, Keys = new Dictionary<string, FinishKey[]> { ["y"] = [new(0, .2), new(9, .35)] } };
        foreach (var part in new[] { Top(), moving })
        {
            var (plain, video) = await PairAsync(List(Lift(new([part]))), 10, color);
            foreach (var frame in new[] { 0, 9 })
            {
                // The enlargement to the screen mixes a few lines at the edge.
                var from = (part == moving && frame == 9 ? 960 : part == moving ? 672 : 960) + 12;
                Assert.True(video.AsSpan(frame * Frame + from * Width, (Height - from) * Width).SequenceEqual(plain.AsSpan(frame * Frame + from * Width, (Height - from) * Width)), $"{part.Id} {frame} luz");
                foreach (var plane in new[] { 1, 1.25 })
                {
                    var start = frame * Frame + (int)(plane * Width * Height) + from / 2 * (Width / 2);
                    Assert.True(video.AsSpan(start, (Height - from) / 2 * (Width / 2)).SequenceEqual(plain.AsSpan(start, (Height - from) / 2 * (Width / 2))), $"{part.Id} {frame} cor");
                }
                var inside = frame * Frame + (from - 100) * Width;
                Assert.False(video.AsSpan(inside, 20 * Width).SequenceEqual(plain.AsSpan(inside, 20 * Width)));
            }
        }
    }

    /// <summary>The places are places of the recording: a zoom takes the window with it, and a soft edge is half way at its line.</summary>
    [Fact]
    public async Task AWindowStaysOnTheRecordingWhenTheFramingChanges()
    {
        await FfmpegAsync(["-f", "lavfi", "-i", "color=c=0x606060:s=540x960:r=30:d=0.4,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:range=tv", "-c:v", "libx264", "-qp", "0", "-video_track_timescale", "30", "fonte.mp4"], root);
        var grade = List(Lift(new([Top(feather: .2)])));
        var level = await PairAsync(grade);
        var (outside, inside) = (level.Video[Frame + 1200 * Width + 500], level.Video[Frame + 300 * Width + 500]);
        Assert.InRange(level.Video[Frame + 960 * Width + 500] - (outside + inside) / 2d, -2, 2);
        // Twice as large around the centre: the line of the window stays at the centre and its passage is twice as long.
        var zoomed = await DrawAsync(Document(Cut(First, 0, 2, 0, grade) with { VideoFinish = new(new VideoFinish("fill", "black", Grade: grade,
            Keys: new Dictionary<string, FinishKey[]> { ["scaleX"] = [new(0, 2)], ["scaleY"] = [new(0, 2)] })) }), 2);
        for (var line = 860; line <= 1060; line += 20)
            Assert.InRange(zoomed[Frame + line * Width + 500] - level.Video[Frame + (960 + (line - 960) / 2) * Width + 500], -2, 2);
    }

    /// <summary>The cut-out has one mask for each frame of the recording, and goes from one file to the next in the middle of a segment.</summary>
    [Fact]
    public async Task ThePersonStaysWithItsFrameThroughBlocksTrimsAndPieces()
    {
        await FfmpegAsync(["-f", "lavfi", "-i", "color=c=0x404040:s=90x160:r=30:d=12,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:range=tv", "-c:v", "libx264", "-qp", "0", "-g", "30", "-video_track_timescale", "30", "fonte.mp4"], root);
        var files = new Dictionary<(int, long), string?>();
        for (var block = 0; block < 2; block++)
        {
            files[(0, block)] = Path.Combine(root, $"bloco{block}.nut");
            // The number of the frame is written in the strength of the mask.
            await FfmpegAsync(["-f", "lavfi", "-i", $"color=c=black:s=90x160:r=30:d=12,format=gray,geq=lum='mod(N*8,250)',trim=start_frame={block * 300}:end_frame={(block + 1) * 300}", "-fps_mode", "passthrough", "-copyts", "-c:v", "ffv1", files[(0, block)]!], root);
        }
        people = new(Source, (90, 160), files);
        recording = (90, 160);
        var long_ = Source with { DurationMicroseconds = 12_000_000, Streams = [Source.Streams[0] with { DurationTicks = 360 }] };
        var grade = List(new GradeLayer("tom", "adjust", Mask: new([Person()]), Values: new Dictionary<string, double> { ["exposure"] = 2 }));
        SequenceDocument Of(GradeDocument? one) => Document(Cut(First, 290, 20, 0, one)) with { Source = long_ };
        var plain = await DrawAsync(Of(null), 1);
        var video = await DrawAsync(Of(grade), 20);
        var whole = Grading.Compile(List(grade.Layers[0] with { Mask = null }));
        var colour = Clip(Read(Patch(plain, 0, 0), Hd));
        for (var frame = 0; frame < 20; frame++)
            Assert.InRange(Patch(video, frame, 9)[0] - Coded(colour.Mix(Clip(whole(colour)), (290 + frame) * 8 % 250 / 255d), Hd)[0], -2, 2);
        Same(video[(8 * Frame)..(13 * Frame)], await DrawAsync(Of(grade), 13, from: 8));
    }

    // It opens the second half of a grade, where the light has already spread, and hardly changes the picture.
    private static readonly GradeLayer Style = new("estilo", "film-emulation", Strength: .01);
    private static readonly GradeMask Everywhere = new([new("tudo", GradeMasks.Rectangle, Values: new Dictionary<string, double> { ["width"] = 3, ["height"] = 3, ["feather"] = 0 })]);
    /// <summary>The glow of the lamp: brighter than the black around it and darker than the lamp.</summary>
    private static readonly GradeMask Glow = new([new("clarao", GradeMasks.Range, Values: new Dictionary<string, double> { ["lumaStart"] = .15, ["lumaEnd"] = .7, ["lumaSoftness"] = .02, ["blur"] = .001 })]);

    /// <summary>The light spreads over what the corrections made, inside their masks too, and the masks after it work on the picture with the glow.</summary>
    [Fact]
    public async Task AMaskOnEitherSideOfTheHaloIsDrawnInItsPlace()
    {
        await LampAsync();
        recording = (Width, Height);
        kept = Path.Combine(root, "tabelas");
        var halo = new GradeEffect(Values: new Dictionary<string, double> { ["strength"] = 60 });
        GradeLayer lift = new("levanta", "adjust", Values: new Dictionary<string, double> { ["exposure"] = -.5 }), blue = new("azul", "adjust", Values: new Dictionary<string, double> { ["gainBlue"] = 1.6 });
        Task<byte[]> Draw(params GradeLayer[] layers)
        {
            GradeDocument grade = new(1, 1, layers, halo);
            Grading.Validate(grade);
            return DrawAsync(Document(Cut(First, 0, 1, 0, grade)), 1);
        }
        static int Apart(byte[] one, byte[] two) => one.Zip(two, (a, b) => Math.Abs(a - b)).Max();

        // A window over everything is the grade without a mask, before the light, after it and on both sides.
        var plain = await Draw(lift, Style, blue);
        Assert.InRange(Apart(plain, await Draw(lift with { Mask = Everywhere }, Style, blue with { Mask = Everywhere })), 0, 2);
        // The base that is read after the light has the glow: put back over everything, it is the picture with the halo alone.
        var lamp = await Draw(Style);
        Assert.InRange(Apart(lamp, await Draw(Style, blue with { Mask = Everywhere }, new GradeLayer("volta", "adjust", Input: "base"))), 0, 2);
        // The same range finds the glow after the light, and finds nothing in the black before it. The rim of the lamp itself is grey on both sides, so it is left out.
        Assert.InRange(Apart(Around(lamp), Around(await Draw(blue with { Mask = Glow }, Style))), 0, 2);
        Assert.True(Apart(Around(lamp), Around(await Draw(Style, blue with { Mask = Glow }))) > 8);

        // The lamp has a radius of 16.5, and the soft edge of the mask is one point wide.
        static byte[] Around(byte[] picture) => [.. picture.Where((_, at) => at < Width * Height
            ? double.Hypot(at % Width - 539.5, at / Width - 959.5) > 22
            : double.Hypot((at - Width * Height) % (Width / 2) - 269.5, (at - Width * Height) / (Width / 2) % (Height / 2) - 479.5) > 11)];
    }

    /// <summary>The conversion comes first, and a mask of the segment comes before the colour of the sequence.</summary>
    [Fact]
    public async Task AMaskComesAfterTheConversionAndBeforeTheColourOfTheSequence()
    {
        var codes = await RecordDeepAsync("arib-std-b67", "tv");
        await CutOutAsync();
        var (own, whole) = (List(Hdr("hlg"), Lift(new([Person(), Top(GradeMasks.Subtract)]))), List(Light(-.4)));
        kept = Path.Combine(root, "tabelas");
        var video = await DrawAsync(Apply(Document(Cut(First, 0, 2, 0, own)), new SetSequenceGrade(whole)), 2, new("bt2020nc", "tv"));
        var last = Grading.Compile(whole);
        Assert.InRange(Off(video, 1, patch => last(Clip(GradeSteps.Compile(own, part => part.Type == GradeMasks.Person ? OnPerson(patch) ? 1 : 0 : OnWindow(patch) ? 1 : 0)(Clip(Deep(codes[patch], false)))))), 0, 2);
    }
}
