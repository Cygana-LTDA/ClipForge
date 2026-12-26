using System.Globalization;
using System.Text;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The recordings that need a conversion, the imported tables and the colour of the whole sequence, against the exact account of the Core.</summary>
public sealed partial class SequenceGradeRenderTests
{
    private static GradeLayer Hdr(string transfer) => new("hdr", "hdr", Options: new Dictionary<string, string> { ["transfer"] = transfer });
    private static GradeLayer Lut(CubeLut lut, string role = "creative") => new("lut", "lut", Options: new Dictionary<string, string> { ["table"] = lut.Sha256, ["role"] = role });
    private static GradeLayer Light(double from, double? to = null) => new("luz", "adjust",
        Values: to is null ? new Dictionary<string, double> { ["exposure"] = from } : null,
        Keys: to is { } last ? new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, from), new(11, last)] } : null);
    private static GradeDocument List(params GradeLayer[] layers) => new(1, 1, layers);

    /// <summary>A table with corners at its own points, as the ones that convert a recording have.</summary>
    private static CubeLut Hard(int size)
    {
        var text = new StringBuilder($"LUT_3D_SIZE {size}\n");
        double Bend(double value) => Math.Clamp(value, 0, 1);
        for (var b = 0; b < size; b++) for (var g = 0; g < size; g++) for (var r = 0; r < size; r++)
        {
            var (red, green, blue) = (r / (size - 1d), g / (size - 1d), b / (size - 1d));
            text.Append(CultureInfo.InvariantCulture, $"{Bend(2.4 * red - .5 * green - .3):F6} {Bend(2.2 * green - .4 * blue - .2):F6} {Bend(2.4 * blue - .5 * red - .3):F6}\n");
        }
        return CubeLut.Read(Encoding.ASCII.GetBytes(text.ToString()));
    }

    /// <summary>The patches as a camera codes them in 10 bits of BT.2020: colours in the first ones, and light above the white of the signal in the last.</summary>
    private async Task<double[][]> RecordDeepAsync(string transfer, string range)
    {
        var full = range == "pc";
        var codes = new double[Columns * Rows][];
        for (var patch = 0; patch < codes.Length; patch++)
        {
            if (patch >= 26 && !full)
            {
                codes[patch] = [new[] { 941, 960, 985, 1000, 1010, 1019 }[patch - 26], 512 + (patch % 3 - 1) * 30, 512 + (patch % 2) * 24];
                continue;
            }
            double Channel(int step) => .03 + patch * step % 97 / 100d;
            var (red, green, blue) = (Channel(53), Channel(89), Channel(31));
            var y = .2627 * red + .678 * green + .0593 * blue;
            var (u, v) = ((blue - y) / 1.8814, (red - y) / 1.4746);
            codes[patch] = [.. (full ? new[] { y * 1023, 512 + u * 1023, 512 + v * 1023 } : [64 + y * 876, 512 + u * 896, 512 + v * 896]).Select(code => Math.Round(code))];
        }
        // One sample of colour for each patch, enlarged without mixing.
        var planes = Enumerable.Range(0, 3).SelectMany(plane => codes.SelectMany(code => BitConverter.GetBytes((ushort)code[plane]))).ToArray();
        await File.WriteAllBytesAsync(Path.Combine(root, "cores.yuv"), planes);
        await FfmpegAsync(["-f", "rawvideo", "-pix_fmt", "yuv444p10le", "-s", $"{Columns}x{Rows}", "-i", "cores.yuv", "-vf",
            $"loop=11:1,setparams=colorspace=bt2020nc:range={range}:color_primaries=bt2020:color_trc={transfer},scale=540:960:flags=neighbor,format=yuv420p10le,settb=1/30,setpts=N",
            "-r", "30", "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", "-video_track_timescale", "30", "fonte.mp4"], root);
        return codes;
    }

    private static Rgb Deep(double[] code, bool full)
    {
        var (y, u, v) = full ? (code[0] / 1023, (code[1] - 512) / 1023, (code[2] - 512) / 1023) : ((code[0] - 64) / 876, (code[1] - 512) / 896, (code[2] - 512) / 896);
        var (red, blue) = (y + 1.4746 * v, y + 1.8814 * u);
        return new(red, (y - .2627 * red - .0593 * blue) / .678, blue);
    }

    private static Rgb Clip(Rgb colour) => new(Math.Clamp(colour.R, 0, 1), Math.Clamp(colour.G, 0, 1), Math.Clamp(colour.B, 0, 1));

    /// <summary>The worst patch of a frame, in the levels of the video.</summary>
    private static double Off(byte[] video, int frame, Func<int, Rgb> expected) => Enumerable.Range(0, Columns * Rows)
        .Max(patch => Coded(expected(patch), Hd).Zip(Patch(video, frame, patch), (right, given) => Math.Abs(right - given)).Max());

    [Theory]
    [InlineData("hlg", "arib-std-b67", "tv")]
    [InlineData("pq", "smpte2084", "pc")]
    public async Task AnHdrRecordingLeavesInOrdinaryColourAsTheCoreCalculatesIt(string name, string transfer, string range)
    {
        var codes = await RecordDeepAsync(transfer, range);
        var read = await new SequenceReviewRenderer(runner).ReadColorAsync(Path.Combine(root, "fonte.mp4"), default);
        Assert.Equal((transfer, "bt2020", "bt2020nc", range, 10), (read.Transfer, read.Primaries, read.Matrix, read.Range, read.BitDepth));
        var grade = List(GradeSources.HdrLayer("hdr", read), Light(.2));
        Assert.Equal(name, grade.Layers[0].Options!["transfer"]);

        // The table takes two seconds to make in a test build, and FFmpeg takes two more to read it. So it is made once, kept and read back as in a
        // project, and the picture is drawn once, from the one read back: FFmpeg would receive the same bytes for the first.
        kept = Path.Combine(root, "tabelas");
        var marks = new SourceColor("bt2020nc", range);
        var document = Document(Cut(First, 0, 3, 0, grade));
        var made = await PrepareAsync(document, 3, marks);
        Assert.Single(Directory.GetFiles(kept, "*.cube"));
        var readBack = await PrepareAsync(document, 3, marks);
        Assert.Equal(made.Arguments, readBack.Arguments);
        string[] Files(string folder) => [.. Directory.GetFiles(folder).Select(Path.GetFileName).Order(StringComparer.Ordinal)!];
        Assert.Equal(2, Files(made.Folder).Length);
        Assert.Equal(Files(made.Folder), Files(readBack.Folder));
        foreach (var file in Files(made.Folder))
            Assert.True(File.ReadAllBytes(Path.Combine(made.Folder, file)).AsSpan().SequenceEqual(File.ReadAllBytes(Path.Combine(readBack.Folder, file))), file);
        var exact = Grading.Compile(grade);
        var video = await DrawAsync(readBack, 3);
        // What is above the white of the signal enters as white, here and in the preview.
        Assert.InRange(Off(video, 1, patch => exact(Clip(Deep(codes[patch], range == "pc")))), 0, 2);
    }

    [Fact]
    public async Task AConversionStandsStillInATableOfItsOwnWhileTheLightMoves()
    {
        var codes = await RecordDeepAsync("arib-std-b67", "tv");
        var moving = List(Hdr("hlg"), Light(-.5, .5));
        Assert.Equal([129, 36], SequenceGrades.Stages(moving, null).Select(stage => stage.Size));
        var moved = await DrawAsync(Document(Cut(First, 0, 12, 0, moving)), 12, new("bt2020nc", "tv"));
        foreach (var frame in new[] { 0, 6, 11 })
        {
            var now = Grading.Compile(Grading.At(moving, frame));
            Assert.InRange(Off(moved, frame, patch => now(Clip(Deep(codes[patch], false)))), 0, 2);
        }
    }

    [Theory]
    [InlineData(33)]
    [InlineData(32)]
    public async Task AnImportedTableComesOutExactStillAndWithTheRestMoving(int size)
    {
        await RecordAsync("bt709", "tv");
        var lut = Hard(size);
        var tables = new Dictionary<string, CubeLut> { [lut.Sha256] = lut };
        var plain = await DrawAsync(Document(Cut(First, 0, 12, 0, null)), 12);
        foreach (var grade in new[] { List(Lut(lut), Light(.2)), List(Light(-.4, .4), Lut(lut)) })
        {
            var stages = SequenceGrades.Stages(grade, tables);
            Assert.Equal(size == 33 && !Grading.IsAnimated(grade) ? 1 : 2, stages.Count);
            var video = await DrawAsync(Document(Cut(First, 0, 12, 0, grade)), 12, luts: lut);
            foreach (var frame in new[] { 0, 5, 11 })
            {
                var exact = Grading.Compile(Grading.At(grade, frame), CubeLut.Context(tables.GetValueOrDefault));
                Assert.InRange(Off(video, frame, patch => exact(Clip(Read(Patch(plain, frame, patch), Hd)))), 0, 2);
                // The screen applies the same tables, in the same order.
                var (sizes, values) = SequenceColorPreview.Tables(grade, frame, tables, default);
                Assert.Equal(stages.Select(stage => stage.Size), sizes);
                Assert.Equal(sizes.Sum(points => 12L * points * points * points), values.Length);
                var baked = stages.Select(stage => GradeTable.Bake(Grading.At(stage.Part, frame), stage.Size, CubeLut.Context(tables.GetValueOrDefault))).ToArray();
                Assert.InRange(Off(video, frame, patch => baked.Aggregate(Read(Patch(plain, frame, patch), Hd), (colour, table) => Clip(table.Sample(Clip(colour))))), 0, 2);
            }
        }
        var missing = Assert.Throws<ArgumentException>(() => SequenceGrades.Stages(List(Lut(lut), Light(.2)), null));
        Assert.Contains("não está neste computador", missing.Message);
    }

    /// <summary>Two segments, one of them with a colour of its own and smaller than the screen: what is not the recording keeps its colour.</summary>
    [Fact]
    public async Task TheColourOfTheSequenceComesAfterTheOneOfTheSegmentAndLeavesTheBackgroundAlone()
    {
        await RecordAsync("bt709", "tv");
        var whole = List(new GradeLayer("tom", "adjust", Values: new Dictionary<string, double> { ["liftBlue"] = .1 }, Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(11, 1)] }));
        SequenceDocument Both(GradeDocument? sequence, GradeDocument? own) => Document(Cut(First, 0, 6, 0, own), Cut(Second, 6, 6, 6, null)) is var made && sequence is null ? made
            : Apply(made, new SetSequenceGrade(sequence));
        var plain = await DrawAsync(Both(null, null), 12);
        var video = await DrawAsync(Both(whole, Still), 12);
        var own = Grading.Compile(Still);
        foreach (var frame in new[] { 0, 5, 6, 11 })
        {
            // The clock is the one of the sequence, also in the second segment.
            var last = Grading.Compile(Grading.At(whole, frame));
            Assert.InRange(Off(video, frame, patch => Clip(Read(Patch(plain, frame, patch), Hd)) is var colour && frame < 6 ? last(Clip(own(colour))) : last(colour)), 0, 2);
        }
        Assert.Contains("vai até o quadro 11, e a sequência tem 2 quadros", Assert.Throws<AssemblyOperationException>(() =>
            Apply(Document(Cut(First, 0, 2, 0, null)), new SetSequenceGrade(whole))).Message);
        var small = Cut(First, 0, 2, 0, null) with { VideoFinish = new(new VideoFinish("fit", "black", new(Top: .3, Bottom: .3))) };
        var framed = await DrawAsync(Apply(Document(small), new SetSequenceGrade(List(whole.Layers[0] with { Keys = null }))), 2);
        Assert.Equal([16d, 128, 128], new[] { 0, Width * Height, Width * Height * 5 / 4 }.Select(place => (double)framed[place]));
    }
}
