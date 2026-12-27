using System.Runtime.InteropServices;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>How a grade enters the command of the render, without FFmpeg (docs/index.html#cor-render).</summary>
public sealed class SequenceGradeTests : IDisposable
{
    private readonly string root = Directory.CreateTempSubdirectory("clipforge-tabela-").FullName;

    public void Dispose() => Directory.Delete(root, true);

    /// <summary>What the screen receives in <c>X-Color-Steps</c>: the base is the picture that the technical table made, wherever the table is.</summary>
    [Fact]
    public void TheStepsForTheScreenStartTheBaseAfterATechnicalTable()
    {
        var swap = CubeLut.Read("LUT_3D_SIZE 2\n0 0 0\n0 0 1\n0 1 0\n0 1 1\n1 0 0\n1 0 1\n1 1 0\n1 1 1\n"u8.ToArray());
        GradeLayer Light(string id, string? input = null, bool masked = false) => new(id, "adjust", Input: input, Mask: masked ? new([new("janela", "ellipse")]) : null, Values: new Dictionary<string, double> { ["exposure"] = .2 });
        var table = new GradeLayer("tecnica", "lut", Options: new Dictionary<string, string> { ["table"] = swap.Sha256, ["role"] = "technical" });
        string Steps(params GradeLayer[] layers)
        {
            Grading.Validate(new(1, 1, layers));
            var steps = SequenceColorPreview.Steps(new(1, 1, layers), new Dictionary<string, CubeLut> { [swap.Sha256] = swap }, default)!;
            return $"{steps.Base}: {string.Join(' ', steps.Steps.Select(step => $"{step.Layer ?? "-"}{(step.FromBase ? "*" : "")}"))}";
        }
        Assert.Equal("1: - - m -*", Steps(Light("a"), table, Light("c"), Light("m", masked: true), Light("b", "base")));
        Assert.Equal("2: m - - n*", Steps(Light("m", masked: true), table, Light("c"), Light("n", "base", true)));
    }

    /// <summary>A grade that changes nothing leaves the command of the segment without a grade, and needs nothing read from the file.</summary>
    [Fact]
    public void WithoutAnythingToChangeTheCommandIsTheOneWithoutAGrade()
    {
        var layer = new GradeLayer("base", "adjust", Values: new Dictionary<string, double> { ["exposure"] = 1 });
        var (arguments, graph) = Compile(Document(null), null, null);
        foreach (var idle in new GradeDocument[] { new(1, 1, []), new(1, 1, [layer with { Enabled = false }]), new(1, 1, [layer with { Strength = 0 }]),
            new(1, 1, [layer with { Values = new Dictionary<string, double> { ["exposure"] = 0, ["contrast"] = 1 } }]) })
        {
            Assert.False(SequenceGrades.Acts(idle));
            var same = Compile(Document(idle), null, null);
            Assert.Equal(graph, same.Graph);
            Assert.Equal(arguments, same.Arguments);
        }
        Assert.DoesNotContain("lut3d", graph);
    }

    /// <summary>The table comes right after the picture of the original: before the blur, the background and the fit.</summary>
    [Fact]
    public void TheGradeIsTheFirstThingDoneToThePicture()
    {
        var files = new List<GradeFile>();
        var graph = Compile(Document(Still(.5)), new("bt709", "tv"), files).Graph.Split(";\n");
        var table = Array.FindIndex(graph, line => line.Contains("lut3d=", StringComparison.Ordinal));
        Assert.StartsWith("[raw0]scale=flags=bicubic,format=gbrp16le,lut3d=file=cor-", graph[table]);
        Assert.EndsWith(":interp=tetrahedral,scale=flags=bicubic:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:range=tv[graded0]", graph[table]);
        Assert.StartsWith("[graded0]", graph[table + 1]);
        Assert.Contains("blur", string.Join('\n', graph[(table + 1)..]));
        Assert.Equal(65, Assert.Single(files).Size);
        // Whoever did not prepare the tables hears about it, instead of a picture without colour.
        Assert.Throws<InvalidOperationException>(() => Compile(Document(Still(.5)), null, files));
        Assert.Throws<InvalidOperationException>(() => Compile(Document(Still(.5)), new("bt709", "tv"), null));
    }

    [Fact]
    public void AnAnimatedGradeWritesOnlyTheTablesThatChange()
    {
        var moving = SequenceGrades.Moving(Moving([new(3, 0), new(6, .6), new(20, .6), new(22, 0)]), 0, 30);
        Assert.Equal([0, 4, 5, 6, 21, 22], moving.Clocks);
        Assert.Equal("if(lt(N,1),N+0,if(lt(N,4),N+3,N+17))", GradeMotion.Times(moving.Clocks));
        Assert.Equal(6 * 12 * 36 * 36 * 36, moving.Bytes);
        // The window of a preview has its own first table, whatever the animation is doing there.
        Assert.Equal([12], SequenceGrades.Moving(moving.Grade, 12, 5).Clocks);

        // Two hundred pauses: FFmpeg refuses an expression a hundred levels deep.
        var steps = Enumerable.Range(0, 200).Select(index => new FinishKey(index * 5, index % 2 * .5 + .1, "hold")).ToArray();
        var times = GradeMotion.Times(SequenceGrades.Moving(Moving(steps), 0, 1000).Clocks);
        var (deep, deepest) = (0, 0);
        foreach (var letter in times) deepest = Math.Max(deepest, deep += letter switch { '(' => 1, ')' => -1, _ => 0 });
        Assert.InRange(deepest, 1, 18);
    }

    /// <summary>The vertical ad writes the same filters in Python, and test_ad_color.py reads the same example: whoever changes one of the two changes the example, and the other side fails.</summary>
    [Fact]
    public void TheFiltersOfFfmpegAreTheOnesOfTheVerticalAd()
    {
        var example = JsonDocument.Parse(File.ReadAllText(RepositoryRoot.PathOf("backend", "tests", "ClipForge.Api.Tests", "Fixtures", "color-filter.json"))).RootElement;
        string Text(params string[] path) => path.Aggregate(example, (now, name) => now.GetProperty(name)).GetString()!;
        (string[] Lines, GradeFile File, IReadOnlyList<string> Arguments) Made(GradeDocument grade, SourceColor color)
        {
            var files = new List<GradeFile>();
            var (arguments, graph) = Compile(Document(grade), color, files);
            return (graph.Split(";\n"), Assert.Single(files), arguments);
        }

        foreach (var back in example.GetProperty("back").EnumerateObject())
        {
            var made = Made(Still(.5), new(back.Name == "" ? null : back.Name, "tv"));
            Assert.Contains(made.Lines, line => line.StartsWith($"[raw0]{Text("still").Replace("{table}", made.File.Name)},{back.Value.GetString()},setparams=", StringComparison.Ordinal));
        }
        var log = Made(new(1, 1, [new("log", "log", Options: new Dictionary<string, string> { ["profile"] = "s-log3-cine" })]), new(null, null) { Silent = true, Converted = true });
        Assert.Contains(log.Lines, line => line.StartsWith($"[raw0]{Text("stillFromLog").Replace("{table}", log.File.Name)},{Text("back", "bt709")},setparams=", StringComparison.Ordinal));

        var moving = Made(Moving([new(0, 0), new(5, .6)]), new("bt709", "tv"));
        Assert.Contains($"[raw0]{Text("moving", "picture")}[plain0]", moving.Lines);
        Assert.Contains(moving.Lines, line => line.EndsWith($"{Text("moving", "tablesClock").Replace("{times}", GradeMotion.Times(moving.File.Clocks))}[tables0]", StringComparison.Ordinal));
        Assert.Contains(moving.Lines, line => line.StartsWith($"[plain0][tables0]{Text("moving", "apply")},", StringComparison.Ordinal) && line.Contains(Text("back", "bt709"), StringComparison.Ordinal));
        Assert.Equal(Text("moving", "tablesFormat"), moving.Arguments[moving.Arguments.ToList().IndexOf("-pixel_format") + 1]);
    }

    /// <summary>The small table where it is enough, and the same one in every window of the segment.</summary>
    [Fact]
    public void TheSizeOfTheTableFollowsWhatTheGradeAsksFor()
    {
        Assert.Equal(65, SequenceGrades.Size(Still(.5)));
        Assert.Equal(36, SequenceGrades.Size(Moving([new(0, 0), new(10, .6)])));
        var hue = new Dictionary<string, GradePoint[]> { ["hueSaturation"] = [new(110, 1), new(145, 1.8), new(180, 1)] };
        Assert.Equal(64, SequenceGrades.Size(new(1, 1, [new("base", "adjust", Curves: hue, Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(10, .3)] })])));
    }

    /// <summary>The screen writes one key when the first is put. It moves nothing, so the table is still, and is the one of the same number without keys.</summary>
    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task AKeyThatMovesNothingIsDrawnAsItsValue(int keys)
    {
        var files = new List<GradeFile>();
        Compile(Document(Moving([.. Enumerable.Range(0, keys).Select(index => new FinishKey(10 * index, .5))])), new("bt709", "tv"), files);
        await SequenceGrades.WriteAsync(files, root, null, default);
        Assert.Equal(GradeTable.Bake(Still(.5)).ToCube(), await File.ReadAllTextAsync(Assert.Single(Directory.GetFiles(root))));
    }

    [Fact]
    public async Task ATableIsKeptByItsContentAndMadeAgainWhenTheFileIsNotTheOne()
    {
        var cache = Path.Combine(root, "cores");
        var file = SequenceGrades.Still(Still(.5));
        var written = await WriteAsync();
        var kept = Assert.Single(Directory.GetFiles(cache));
        Assert.StartsWith(Path.GetFileNameWithoutExtension(file.Name), Path.GetFileName(kept));
        Assert.Equal(GradeTable.Bake(file.Grade).ToCube(), written);

        File.SetLastWriteTimeUtc(kept, DateTime.UtcNow.AddDays(-3));
        Assert.Equal(written, await WriteAsync());
        Assert.InRange(File.GetLastWriteTimeUtc(kept), DateTime.UtcNow.AddMinutes(-1), DateTime.UtcNow.AddMinutes(1));

        await File.WriteAllTextAsync(kept, written[..100]);
        Assert.Equal(written, await WriteAsync());
        Assert.Equal(written, await File.ReadAllTextAsync(Assert.Single(Directory.GetFiles(cache))));

        async Task<string> WriteAsync()
        {
            var work = Directory.CreateDirectory(Path.Combine(root, Guid.NewGuid().ToString("N"))).FullName;
            await SequenceGrades.WriteAsync([file], work, cache, default);
            return await File.ReadAllTextAsync(Assert.Single(Directory.GetFiles(work)));
        }
    }

    [Fact]
    public async Task TheOldestFilesGoAwayAboveTheLimitAndNothingElseDoes()
    {
        var kept = new DerivedFiles(root, ".cube", 25);
        foreach (var (name, age) in new[] { ("a", 3), ("b", 2), ("c", 1) })
        {
            await kept.KeepAsync(name, new byte[10], root, default);
            File.SetLastWriteTimeUtc(Assert.Single(Directory.GetFiles(root, $"{name}-*")), DateTime.UtcNow.AddHours(-age));
        }
        var other = Path.Combine(root, "outro.wav");
        await File.WriteAllBytesAsync(other, new byte[100]);
        kept.ForgetOldest();
        Assert.Null(await kept.ReadAsync("a", default));
        Assert.NotNull(await kept.ReadAsync("b", default));
        Assert.True(File.Exists(other));
    }

    /// <summary>They take up to 95 MB for each second, so not even a run that fails or is cancelled may leave them.</summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task TheTablesOfAnAnimationGoAwayWithTheRun(bool cancelled)
    {
        var runner = new Failing(cancelled ? new OperationCanceledException() : new ProcessFailedException("ffmpeg", new(1, "", "falhou")));
        var plan = new SequenceRenderPlan(Document(Moving([new(0, 0), new(5, .6)])), new Dictionary<Guid, EditDocument>()) { Color = new("bt709", "tv") };
        await Assert.ThrowsAnyAsync<Exception>(() => new SequenceReviewRenderer(runner).RenderAsync(plan, null, new("segment", 0, 10, [], null, null, null),
            "fonte.mp4", root, _ => Task.CompletedTask, default));
        Assert.Equal(6 * GradeMotion.Bytes(36), runner.Tables);
        Assert.Empty(Directory.GetFiles(root, "*.f32"));
    }

    [Fact]
    public void TheTablesThatDoNotFitAreRefusedBeforeTheyAreWritten()
    {
        SequencePiecesDisk.RequireTables(0, 0);
        SequencePiecesDisk.RequireTables(3L << 30, 5L << 30);
        var error = Assert.Throws<SequenceDiskException>(() => SequencePiecesDisk.RequireTables(3L << 30, 3L << 30));
        Assert.StartsWith("Não há espaço em disco para a cor animada deste vídeo", error.Message);
    }

    [Theory]
    [InlineData("""{"streams":[{"pix_fmt":"yuv420p","color_range":"tv","color_space":"bt709"}]}""", "bt709", "tv", false, false)]
    [InlineData("""{"streams":[{"pix_fmt":"yuvj420p"}]}""", null, "pc", false, true)]
    [InlineData("""{"streams":[{"pix_fmt":"yuv420p","color_space":"reserved"}]}""", null, null, false, false)]
    [InlineData("""{"streams":[{"pix_fmt":"gbrp","color_range":"pc","color_space":"gbr"}]}""", null, "pc", true, false)]
    [InlineData("""{"streams":[]}""", null, null, false, true)]
    public void TheMarksOfTheOriginalAreTheOnesItDeclares(string probe, string? matrix, string? range, bool rgb, bool silent) =>
        Assert.Equal(new SourceColor(matrix, range, rgb) { Silent = silent }, SourceColor.Read(probe));

    /// <summary>What the screen receives is what the render reads, number by number.</summary>
    [Fact]
    public void TheTableOfTheScreenIsTheOneOfTheRender()
    {
        var moving = Moving([new(0, 0), new(10, .6)]);
        var (sizes, bytes) = SequenceColorPreview.Tables(moving, 4, null, default);
        Assert.Equal((36, 12 * 36 * 36 * 36), (Assert.Single(sizes), bytes.Length));
        Assert.Equal(GradeTable.Bake(Grading.At(moving, 4), 36).Values.ToArray(), MemoryMarshal.Cast<byte, float>(bytes).ToArray());
        Assert.Equal(12 * 65 * 65 * 65, SequenceColorPreview.Tables(Still(.5), 0, null, default).Values.Length);
        Assert.Throws<ArgumentException>(() => SequenceColorPreview.Tables(moving, -1, null, default));
        Assert.ThrowsAny<OperationCanceledException>(() => SequenceColorPreview.Tables(moving, 4, null, new(true)));
    }

    /// <summary>The video of the colour preview belongs to one item of the original, and takes its place in the sequence when none is asked.</summary>
    [Fact]
    public void TheVideoOfThePreviewIsOfOneItemOfTheOriginal()
    {
        var document = Document(Still(.5));
        var item = document.Tracks.Single(track => track.Id == "video").Items.Single();
        SequenceReviewSpec Resolve(string? track, string? id, long? from = null, long? to = null) =>
            new SequenceReviewRequest(SequenceReviewRequest.Contract, 1, Guid.NewGuid(), "color-source", from, to, null, track, id, null).Resolve(document, null);
        Assert.Equal((0, 30), (Resolve("video", item.Id).StartFrame, Resolve("video", item.Id).EndFrame));
        Assert.Equal((5, 9), (Resolve("video", item.Id, 5, 9).StartFrame, Resolve("video", item.Id, 5, 9).EndFrame));
        foreach (var refused in new Action[] { () => Resolve(null, null), () => Resolve("video", null), () => Resolve("video", item.Id, 5, 31) })
            Assert.Throws<ArgumentException>(refused);
        Assert.Throws<KeyNotFoundException>(() => SequenceColorPreview.Find(document, Guid.NewGuid(), 0));
        Assert.Equal("frame: escolha um quadro de 0 a 29, onde este trecho tem imagem.",
            Assert.Throws<ArgumentException>(() => SequenceColorPreview.Find(document, document.Segments[0].Id, 30)).Message);
    }

    [Fact]
    public void TheCapabilitiesDescribeTheGradeAndTheLimitOfItsAnimation()
    {
        var grade = JsonSerializer.SerializeToElement(SequenceAssemblyContract.Capabilities(null, false, null), SequenceReviewRequest.RequestJson).GetProperty("finishing");
        Assert.Equal(JsonSerializer.Serialize(Grading.Capabilities(), SequenceReviewRequest.RequestJson), grade.GetProperty("grade").GetRawText());
        Assert.Equal(1800, grade.GetProperty("gradeMotion").GetProperty("maxFrames").GetInt32());
    }

    /// <summary>A mask ends where the colour of the segment ends: the fit, the text and the graphics are the lines of a video without one. And what is only for masks
    /// changes nothing of who has none.</summary>
    [Fact]
    public void AMaskStaysInsideTheColourOfItsSegment()
    {
        (IReadOnlyList<string> Arguments, string Graph) Ready(GradeDocument? grade) => new SequenceRenderPlan(Document(grade), new Dictionary<Guid, EditDocument>())
            { Color = new("bt709", "tv"), Recording = (1920, 1080), People = new(new(Guid.NewGuid(), "fonte.mp4", new string('a', 64), 0, 1, []), (1920, 1080), new Dictionary<(int, long), string?>()) }
            .Compile("fonte.mp4", new("segment", 0, 10, [], null, null, null), "saida.mp4", video: true, audio: false, measure: false, image: false, wave: false, grades: new List<GradeFile>());
        foreach (var grade in new[] { null, Still(.5) })
        {
            var plain = Compile(Document(grade), new("bt709", "tv"), new List<GradeFile>());
            Assert.Equal(plain.Graph, Ready(grade).Graph);
            Assert.Equal(plain.Arguments, Ready(grade).Arguments);
        }
        // The splits of the pictures of the mask are written after its last line.
        static string[] After(string graph) => [.. graph.Split(";\n").SkipWhile(line => !line.StartsWith("[graded0]", StringComparison.Ordinal))];
        var whole = Still(.5);
        var masked = Ready(whole with { Layers = [whole.Layers[0] with { Mask = new([new("janela", "ellipse")]) }] }).Graph;
        Assert.Contains("maskedmerge", masked);
        Assert.NotEmpty(After(masked));
        Assert.Equal(After(Ready(whole).Graph), After(masked));
    }

    /// <summary>Measuring a grade with an imported table takes tenths of a second: the pieces of an export and the two sides of a comparison, which are copies of a plan, do it once.</summary>
    [Fact]
    public void TheCopiesOfAPlanMeasureAGradeOnce()
    {
        var plan = new SequenceRenderPlan(Document(Still(.5)), new Dictionary<Guid, EditDocument>()) { Color = new("bt709", "tv") };
        var copy = plan with { Document = Document(Still(.2)), Recording = (1920, 1080), GradeCache = root };
        Assert.Same(plan.Measured, copy.Measured);
        Assert.Same(plan.Measured.Stages(Still(.5), null), copy.Measured.Stages(Still(.5), null));
    }

    private static GradeDocument Still(double exposure) => new(1, 1, [new("base", "adjust", Values: new Dictionary<string, double> { ["exposure"] = exposure })]);

    private static GradeDocument Moving(FinishKey[] exposure) =>
        new(1, 1, [new("base", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = exposure })]);

    private static SequenceDocument Document(GradeDocument? grade)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", new string('a', 64), 0, 4_000_000, [new(0, "video", new(1, 30), 0, 120, null)]);
        var cut = SequenceAssembler.FromCut(new(new(1, 0, 0, new byte[8]), null, null, "Corte", 0, 1, null, []), 0, false, false) with { VideoFinish = new(new VideoFinish(Grade: grade)) };
        return SequenceAssembler.Project(SequenceProjection.Build(new(9, 0, 0, new byte[8]), "Cor", source, []), "Cor", new(30, SequenceAssembler.DefaultTracks, [cut]));
    }

    private static (IReadOnlyList<string> Arguments, string Graph) Compile(SequenceDocument document, SourceColor? color, ICollection<GradeFile>? grades) =>
        new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>()) { Color = color }.Compile("fonte.mp4", new("segment", 0, 10, [], null, null, null), "saida.mp4",
            video: true, audio: false, measure: false, image: false, wave: false, grades: grades);

    private sealed class Failing(Exception error) : IExternalProcessRunner
    {
        public long Tables { get; private set; }

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            RunStreamingAsync(executable, arguments, null, null, ct, workingDirectory, timeout);

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            Tables = Directory.GetFiles(workingDirectory!, "*.f32").Sum(path => new FileInfo(path).Length);
            return Task.FromException<ProcessResult>(error);
        }
    }
}
