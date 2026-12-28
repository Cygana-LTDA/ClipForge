using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The colour that comes out of FFmpeg is the one of the table (docs/index.html#cor-render). The original has 32 flat patches, and each
/// one is compared, in the numbers of the video, with <see cref="GradeTable.Sample"/> of what was recorded there.
/// </summary>
[Trait("Category", "Render")]
public sealed partial class SequenceGradeRenderTests : IDisposable
{
    private const int Columns = 4, Rows = 8, Width = 1080, Height = 1920;
    private static readonly Guid First = new(1, 0, 0, new byte[8]), Second = new(2, 0, 0, new byte[8]), Third = new(3, 0, 0, new byte[8]);
    private static readonly SourceColor Hd = new("bt709", "tv");
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "fonte.mp4", new string('a', 64), 0, 4_000_000, [new(0, "video", new(1, 30), 0, 120, null)]);

    private static readonly GradeDocument Still = Grade(new() { ["exposure"] = .4, ["temperature"] = 25, ["contrast"] = 1.2, ["liftBlue"] = .03 });
    /// <summary>Moves, stands still and moves again: the file has fewer tables than the segment has frames.</summary>
    private static readonly GradeDocument Moving = Grade(new() { ["saturation"] = 1.2 }, new()
    {
        ["exposure"] = [new(2, -.8, "ease-in-out"), new(9, .5), new(15, .5), new(20, -.3)], ["temperature"] = [new(0, -40), new(9, 60)]
    });
    private static readonly GradeDocument Other = Grade(null, new() { ["gammaRed"] = [new(0, .7), new(14, 1.5)], ["tint"] = [new(4, 50, "hold"), new(8, -50)] });

    private readonly string root = Directory.CreateTempSubdirectory("clipforge-cor-").FullName;
    private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);

    public void Dispose() => Directory.Delete(root, true);

    [Theory]
    [InlineData("bt709", "tv")]
    [InlineData("bt709", "pc")]
    [InlineData(null, null)]
    public async Task AStillGradeIsTheTableAndOneThatChangesNothingGivesTheSameColours(string? matrix, string? range)
    {
        await RecordAsync(matrix, range);
        var color = SourceColor.Read((await runner.RunAsync("ffprobe", ["-v", "error", "-show_entries", "stream=color_range,color_space,pix_fmt", "-of", "json", "fonte.mp4"], default, root)).StandardOutput);
        Assert.Equal((matrix, range), (color.Matrix, color.Range));
        var plain = await DrawAsync(Document(Cut(First, 0, 3, 0, null)), 3, color);
        Compare(plain, await DrawAsync(Document(Cut(First, 0, 3, 0, Still)), 3, color), _ => GradeTable.Bake(Still), color);
        // Small enough to change nothing, and still drawn through the table.
        var nothing = Grade(new() { ["exposure"] = 1e-9 });
        Assert.True(SequenceGrades.Acts(nothing));
        var same = await DrawAsync(Document(Cut(First, 0, 3, 0, nothing)), 3, color);
        for (var patch = 0; patch < Columns * Rows; patch++)
            foreach (var (before, after) in Patch(plain, 1, patch).Zip(Patch(same, 1, patch))) Assert.InRange(after - before, -1, 1);
    }

    /// <summary>A hue turned with the formulas of before and with the ones of today, each by the table that the screen also shows. The two in one grade are the
    /// style of before that entered a new adjustment.</summary>
    [Fact]
    public async Task ATurnedHueIsDrawnByTheFormulasItWasMadeWith()
    {
        await RecordAsync("bt709", "tv");
        GradeDocument Turned(int document, int? layer = null) => new(1, document, [new("giro", "adjust", Curves: new Dictionary<string, GradePoint[]> { ["hueHue"] = [new(0, 60)] }, MathVersion: layer)]);
        var plain = await DrawAsync(Document(Cut(First, 0, 2, 0, null)), 2);
        var (before, today) = (await DrawAsync(Document(Cut(First, 0, 2, 0, Turned(1))), 2), await DrawAsync(Document(Cut(First, 0, 2, 0, Turned(2))), 2));
        Compare(plain, before, _ => GradeTable.Bake(Turned(1)), Hd);
        Compare(plain, today, _ => GradeTable.Bake(Turned(2)), Hd);
        Assert.NotEqual(before, today);
        Assert.Equal(before, await DrawAsync(Document(Cut(First, 0, 2, 0, Turned(2, 1))), 2));
    }

    /// <summary>Two animated segments in one command, the second one entering over the last frame of the first.</summary>
    [Fact]
    public async Task EachFrameOfTwoAnimatedSegmentsHasItsOwnTable()
    {
        await RecordAsync("bt709", "tv");
        SequenceDocument Both(GradeDocument? first, GradeDocument? second) => Document(Cut(First, 0, 24, 0, first), Cut(Second, 60, 16, 24, second, new("slide-left", 4, "linear")));
        var plain = await DrawAsync(Both(null, null), 40);
        var graded = await DrawAsync(Both(Moving, Other), 40);
        Compare(plain, graded, frame => Baked(Moving, frame), Hd, 0, 24);
        // The first frame of the transition is the one that is held, with the colour it had there.
        Compare(plain, graded, _ => Baked(Moving, 23), Hd, 24, 25);
        Compare(plain, graded, frame => Baked(Other, frame - 24), Hd, 27, 40);
        Assert.Equal(graded, await DrawAsync(Both(Moving, Other), 40));

        // Whoever changes the numbers of haldclut to integers has to see this test fail.
        var integers = await DrawAsync(Both(Moving, null), 12, change: graph => graph.Replace("gbrpf32le[plain", "gbrp16le[plain", StringComparison.Ordinal)
            .Replace("setpts='N", "format=gbrp16le,setpts='N", StringComparison.Ordinal).Replace("setpts='if", "format=gbrp16le,setpts='if", StringComparison.Ordinal));
        Assert.True(Worst(plain, integers, frame => Baked(Moving, frame), Hd, 0, 12) > 8);
    }

    /// <summary>A cut in the middle of the animation, and a trim of its start, only move the clock.</summary>
    [Fact]
    public async Task ASegmentThatIsSplitAndTrimmedKeepsTheAnimation()
    {
        await RecordAsync("bt709", "tv");
        var whole = Document(Cut(First, 0, 24, 0, Moving));
        var plain = await DrawAsync(Document(Cut(First, 0, 24, 0, null)), 24);
        var parts = Apply(whole, new SplitSegment(First, Second, 7), new SplitSegment(Second, Third, 13));
        Compare(plain, await DrawAsync(parts, 24), frame => Baked(Moving, frame), Hd);
        var trimmed = Apply(whole, new TrimSegment(First, 5, 22, null, "close"));
        Assert.Equal(17, trimmed.DurationFrames);
        Compare(plain.AsMemory(5 * Frame), await DrawAsync(trimmed, 17), frame => Baked(Moving, frame + 5), Hd);
        // A piece of a long export, or a still image, opens in the middle: the same picture.
        var all = await DrawAsync(whole, 24);
        Assert.Equal(all[(11 * Frame)..(14 * Frame)], await DrawAsync(whole, 14, from: 11));
        Assert.Equal(all[(9 * Frame)..(10 * Frame)], await DrawAsync(whole, 10, from: 9));
    }

    private const int Frame = Width * Height * 3 / 2;

    private static GradeTable Baked(GradeDocument grade, long clock) => GradeTable.Bake(Grading.At(grade, clock), SequenceGrades.Size(grade));

    private static GradeDocument Grade(Dictionary<string, double>? values, Dictionary<string, FinishKey[]>? keys = null) =>
        new(1, 1, [new("base", "adjust", Values: values, Keys: keys)]);

    private static AssemblySegment Cut(Guid id, int from, int frames, long at, GradeDocument? grade, FinishTransition? transition = null) =>
        SequenceAssembler.FromCut(new(id, null, null, "Corte", from / 30m, (from + frames) / 30m, null, []), at, false, false) with
        { VideoFinish = new(new VideoFinish("fill", "black", Grade: grade, Transition: transition)) };

    private static SequenceDocument Document(params AssemblySegment[] cuts) => SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Cor", Source, []), "Cor",
        new(cuts.Max(cut => cut.StartFrame + (long)Math.Round((cut.Input.EndSeconds - cut.Input.StartSeconds) * 30)), SequenceAssembler.DefaultTracks, cuts));

    private static SequenceDocument Apply(SequenceDocument document, params AssemblyOperation[] operations) => SequenceAssembler.Project(document, "Cor",
        SequenceAssembler.Apply(document.Assembly!, operations, false, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>()));

    /// <summary>120 frames of the patches, without loss.</summary>
    private async Task RecordAsync(string? matrix, string? range)
    {
        var picture = new byte[Columns * Rows * 3];
        for (var patch = 0; patch < Columns * Rows; patch++)
            for (var channel = 0; channel < 3; channel++) picture[3 * patch + channel] = (byte)(12 + patch * (channel switch { 0 => 53, 1 => 89, _ => 151 }) % 232);
        await File.WriteAllBytesAsync(Path.Combine(root, "cores.rgb"), picture);
        await FfmpegAsync(["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", $"{Columns}x{Rows}", "-i", "cores.rgb", "-vf",
            $"loop=119:1,scale=540:960:flags=neighbor:out_color_matrix={matrix ?? "bt601"}:out_range={range ?? "tv"},format=yuv420p,setparams=colorspace={matrix ?? "unknown"}:range={range ?? "unknown"},settb=1/30,setpts=N",
            "-r", "30", "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", "-video_track_timescale", "30", "fonte.mp4"], root);
    }

    /// <summary>The frames of a window as the encoder receives them.</summary>
    // Where the still tables stay between two drawings, as in a project. Null computes them each time.
    private string? kept;
    private (int Width, int Height) recording = (540, 960);
    private PersonCut? people;

    private async Task<byte[]> DrawAsync(SequenceDocument document, long to, SourceColor? color = null, long from = 0, Func<string, string>? change = null, params CubeLut[] luts) =>
        await DrawAsync(await PrepareAsync(document, to, color, from, change, luts), to - from);

    /// <summary>All that FFmpeg receives: the arguments, and a folder with the graph and its tables.</summary>
    private async Task<(string Folder, IReadOnlyList<string> Arguments)> PrepareAsync(SequenceDocument document, long to, SourceColor? color = null, long from = 0, Func<string, string>? change = null, params CubeLut[] luts)
    {
        var folder = Directory.CreateDirectory(Path.Combine(root, Guid.NewGuid().ToString("N"))).FullName;
        var grades = new List<GradeFile>();
        var (arguments, graph) = new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>()) { Color = color ?? Hd, Luts = luts.ToDictionary(lut => lut.Sha256), Recording = recording, People = people }.Compile(Path.Combine(root, "fonte.mp4"),
            new("segment", from, to, [], null, null, null), "", video: true, audio: false, measure: false, image: false, wave: false,
            ["-map", "[video]", "-fps_mode", "passthrough", "-f", "rawvideo", "quadros.yuv"], grades: grades);
        await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), change?.Invoke(graph) ?? graph);
        await SequenceGrades.WriteAsync(grades, folder, kept, default);
        return (folder, [.. arguments]);
    }

    private async Task<byte[]> DrawAsync((string Folder, IReadOnlyList<string> Arguments) prepared, long count)
    {
        var (folder, arguments) = prepared;
        var command = arguments.ToList();
        if (workers is { } threads) command[command.IndexOf("-filter_complex_threads") + 1] = $"{threads}";
        await FfmpegAsync(command, folder);
        var frames = await File.ReadAllBytesAsync(Path.Combine(folder, "quadros.yuv"));
        Assert.Equal(count * Frame, frames.Length);
        Directory.Delete(folder, true);
        return frames;
    }

    private async Task FfmpegAsync(IEnumerable<string> arguments, string folder) =>
        await runner.RunAsync("ffmpeg", ["-v", "error", "-nostdin", .. arguments], default, folder);

    private static void Compare(ReadOnlyMemory<byte> plain, byte[] graded, Func<long, GradeTable> table, SourceColor color, int from = 0, int? to = null) =>
        Assert.InRange(Worst(plain, graded, table, color, from, to ?? graded.Length / Frame), 0, 2);

    private static double Worst(ReadOnlyMemory<byte> plain, byte[] graded, Func<long, GradeTable> table, SourceColor color, int from, int to)
    {
        var worst = 0d;
        for (var frame = from; frame < to; frame++)
        {
            var baked = table(frame);
            for (var patch = 0; patch < Columns * Rows; patch++)
            {
                var right = Coded(baked.Sample(Read(Patch(plain, frame, patch), color)), color);
                foreach (var (expected, given) in right.Zip(Patch(graded, frame, patch))) worst = Math.Max(worst, Math.Abs(expected - given));
            }
        }
        return worst;
    }

    private static double[] Patch(ReadOnlyMemory<byte> video, int frame, int patch)
    {
        var (x, y) = ((patch % Columns * 2 + 1) * Width / Columns / 2, (patch / Columns * 2 + 1) * Height / Rows / 2);
        var picture = video.Span.Slice(frame * Frame, Frame);
        var chroma = y / 2 * (Width / 2) + x / 2;
        return [picture[y * Width + x], picture[Width * Height + chroma], picture[Width * Height * 5 / 4 + chroma]];
    }

    private static (double R, double B) Weights(SourceColor color) => color.Matrix == "bt709" ? (.2126, .0722) : (.299, .114);

    private static Rgb Read(double[] levels, SourceColor color)
    {
        var (r, b) = Weights(color);
        var full = color.Range == "pc";
        var y = full ? levels[0] / 255 : (levels[0] - 16) / 219;
        var (u, v) = ((levels[1] - 128) / (full ? 255 : 224), (levels[2] - 128) / (full ? 255 : 224));
        var (red, blue) = (y + 2 * (1 - r) * v, y + 2 * (1 - b) * u);
        return new(red, (y - r * red - b * blue) / (1 - r - b), blue);
    }

    private static double[] Coded(Rgb graded, SourceColor color)
    {
        var (r, b) = Weights(color);
        var full = color.Range == "pc";
        var (red, green, blue) = (Math.Clamp(graded.R, 0, 1), Math.Clamp(graded.G, 0, 1), Math.Clamp(graded.B, 0, 1));
        var y = r * red + (1 - r - b) * green + b * blue;
        var (u, v) = ((blue - y) / (2 * (1 - b)), (red - y) / (2 * (1 - r)));
        return full ? [y * 255, 128 + u * 255, 128 + v * 255] : [16 + y * 219, 128 + u * 224, 128 + v * 224];
    }
}
