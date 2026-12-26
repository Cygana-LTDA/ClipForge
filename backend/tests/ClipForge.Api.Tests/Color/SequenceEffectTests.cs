using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>Where the halation and the grain enter the command, without FFmpeg (docs/index.html#cor-halo-grao).</summary>
public sealed class SequenceEffectTests
{
    private static readonly Guid First = new(1, 0, 0, new byte[8]), Second = new(2, 0, 0, new byte[8]), Third = new(3, 0, 0, new byte[8]);
    private static readonly GradeLayer Light = new("base", "adjust", Values: new Dictionary<string, double> { ["exposure"] = .5 }), Style = new("filme", "film-emulation");

    [Fact]
    public void WithoutAnEffectThatActsNothingChanges()
    {
        GradeEffect none(string control) => new(Values: new Dictionary<string, double> { [control] = 0 });
        foreach (var colours in new GradeDocument[] { new(1, 1, []), new(1, 1, [Light, Style]) })
        {
            var plain = Compile(Document(colours));
            foreach (var idle in new[] { colours with { Halation = new(false), Grain = new(false) }, colours with { Halation = none("strength"), Grain = none("amount") } })
            {
                Assert.Equal(Grading.Signature(colours), Grading.Signature(idle));
                Assert.False(SequenceEffects.Act(Document(idle)));
                var same = Compile(Document(idle));
                Assert.Equal(plain.Graph, same.Graph);
                Assert.Equal(plain.Arguments, same.Arguments);
                Assert.Equal(plain.Files, same.Files);
            }
        }
    }

    [Fact]
    public void TheHaloIsBetweenTheCorrectionAndTheStyle()
    {
        var (_, graph, files) = Compile(Document(new(1, 1, [Light, Style], new())));
        var (correction, spread, style) = (Table([Light]), graph.IndexOf("convolution=", StringComparison.Ordinal), Table([Style]));
        Assert.True(correction >= 0 && correction < spread && spread < style, graph);
        Assert.Contains(files, name => name.StartsWith("brilho-", StringComparison.Ordinal));
        // The table of the light does not depend on the strength, and the ones of the colours not on the halo.
        Assert.Equal(files, Compile(Document(new(1, 1, [Light, Style], new(Values: new Dictionary<string, double> { ["strength"] = 80 })))).Files);
        // Alone, without any table of colour.
        Assert.StartsWith("brilho-", Assert.Single(Compile(Document(new(1, 1, [], new()))).Files));

        int Table(GradeLayer[] layers) => graph.IndexOf(SequenceGrades.Still(new(1, 1, layers)).Name, StringComparison.Ordinal);
    }

    /// <summary>One drawing over the composed picture, and what is laid over it afterwards has no grain.</summary>
    [Fact]
    public void TheGrainIsUnderTheTextsAndOverEverythingFilmed()
    {
        var document = Titled(new(1, 1, [], Grain: new()));
        var (_, graph, files) = Compile(document);
        var last = graph.LastIndexOf("overlay=", StringComparison.Ordinal);
        var grain = graph.IndexOf("lut2=", StringComparison.Ordinal);
        Assert.True(last < grain && grain < graph.IndexOf("subtitles=", StringComparison.Ordinal), graph);
        Assert.DoesNotContain("enable=", graph[grain..]);
        Assert.StartsWith("grao-", Assert.Single(files));
        Assert.Throws<InvalidOperationException>(() => Compile(document, color: null));
    }

    /// <summary>The grain of the sequence covers the segments that say nothing, and the ones that say something have theirs, or none.</summary>
    [Fact]
    public void TheGrainOfASegmentTakesThePlaceOfTheOneOfTheSequence()
    {
        var strong = new GradeEffect(Values: new Dictionary<string, double> { ["amount"] = 80 });
        var document = Document(new(1, 1, [Light]), new(1, 1, [], Grain: strong), new(1, 1, [], Grain: new(false)));
        document = document with { Assembly = document.Assembly! with { Grade = new(1, 1, [], Grain: new()) } };
        Assert.Equal([GradeGrain.Level(new()), GradeGrain.Level(strong), 0], document.Assembly.Segments.Select(segment => SequenceEffects.Grain(document, segment) is { } grain ? GradeGrain.Level(grain) : 0));
        var (arguments, graph, files) = Compile(document, 90);
        Assert.Equal(["between(t,(0-0.5)/30,(30-0.5)/30)", "between(t,(30-0.5)/30,(60-0.5)/30)"],
            graph.Split(";\n").Where(line => line.Contains("lut2=", StringComparison.Ordinal)).Select(line => line.Split("enable='")[1].Split('\'')[0]));
        // Two strengths, the same plate.
        Assert.Single(files.Distinct(), name => name.StartsWith("grao-", StringComparison.Ordinal));
        Assert.Equal(2, arguments.Count(argument => argument.StartsWith("grao-", StringComparison.Ordinal)));
    }

    /// <summary>One grain over everything filmed, whatever the video track: the segment on top says which, also when it says none.</summary>
    [Fact]
    public void TheGrainCoversEveryVideoTrack()
    {
        GradeDocument plain = new(1, 1, []), grain = plain with { Grain = new() };
        var whole = Compile(Second([plain, plain, plain]), 90);
        Assert.DoesNotContain("enable=", Assert.Single(whole.Graph.Split(";\n"), line => line.Contains("lut2=", StringComparison.Ordinal)));
        // The second track has only the middle segment, and then a grain of its own switched off.
        Assert.Equal(whole.Graph.Split("lut2=").Length, Compile(Second([plain, plain, plain], routed: true), 90).Graph.Split("lut2=").Length);
        var off = Compile(Second([plain, plain with { Grain = new(false) }, plain], routed: true), 90).Graph;
        Assert.Equal("between(t,(0-0.5)/30,(30-0.5)/30)+between(t,(60-0.5)/30,(90-0.5)/30)", off.Split("lut2=")[1].Split("enable='")[1].Split('\'')[0]);

        SequenceDocument Second(GradeDocument[] grades, bool routed = false)
        {
            var document = Build(grades, false);
            var assembly = document.Assembly! with { Grade = grain };
            AssemblyOperation[] operations = [new AddTrack("video-2", "video", "Vídeo 2"), .. routed ? [new RouteSegment(SequenceEffectTests.Second, "video", "video-2")] : Array.Empty<AssemblyOperation>()];
            assembly = SequenceAssembler.Apply(assembly, operations, false, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
            return SequenceAssembler.Project(document, "Cor", assembly);
        }
    }

    [Fact]
    public void TheLiveTablesHaveTheColoursAndSayWhatIsMissing()
    {
        var colours = new GradeDocument(1, 1, [Light, Style]);
        var film = colours with { Halation = new(), Grain = new() };
        Assert.Equal(SequenceColorPreview.Tables(colours, 0, null, default).Values, SequenceColorPreview.Tables(film, 0, null, default).Values);
        Assert.Equal(("", "halation,grain"), (SequenceEffects.Missing(colours), SequenceEffects.Missing(film)));
    }

    /// <summary>What five recordings took, 26/12/2026: bytes added to a frame by the grain, from the least to the most.</summary>
    [Theory]
    [InlineData(12, 0, 8_917)]
    [InlineData(25, 13_512, 47_831)]
    [InlineData(50, 49_776, 117_823)]
    [InlineData(100, 114_238, 212_961)]
    public void TheEstimateHasTheSizeThatTheGrainAdds(double amount, double least, double most)
    {
        var grain = new GradeEffect(Values: new Dictionary<string, double> { ["amount"] = amount });
        var growth = SequenceEffects.FrameGrowth(grain);
        Assert.InRange(growth.Usual, least, most);
        Assert.InRange(growth.Most, most, most * 1.05);
        // The segment without grain adds nothing, and the disk asks for the most.
        var document = Document(new(1, 1, [], Grain: grain), new GradeDocument(1, 1, []));
        Assert.Equal(((long)(30 * growth.Usual), (long)(30 * growth.Most)), SequenceEffects.Grown(document));
        Assert.Equal(2 * 60 * (30 * (long)growth.Most / 60), SequencePiecesDisk.Needed(60, 0, 0, false, SequenceEffects.Grown(document).Most) - SequencePiecesDisk.Needed(60, 0, 0, false));
        Assert.Contains("MB por minuto", SequenceEffects.SizeNotice(new(1, 1, [], Grain: grain))!.Message);
        Assert.Null(SequenceEffects.SizeNotice(new(1, 1, [], Grain: grain with { Enabled = false })));
    }

    private static SequenceDocument Document(GradeDocument grade, params GradeDocument[] others) => Build([grade, .. others], false);
    private static SequenceDocument Titled(GradeDocument grade) => Build([grade], true);

    private static SequenceDocument Build(GradeDocument[] grades, bool text)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", new string('a', 64), 0, 4_000_000, [new(0, "video", new(1, 30), 0, 120, null)]);
        var cuts = grades.Select((grade, index) => SequenceAssembler.FromCut(new(new[] { First, Second, Third }[index], null, null, "Corte", index, index + 1, null, []), index * 30, false, false) with
        { VideoFinish = new(new VideoFinish("fill", "black", Grade: grade)) }).ToArray();
        var assembly = new SequenceAssembly(30 * cuts.Length, SequenceAssembler.DefaultTracks, cuts);
        if (text) assembly = SequenceAssembler.Apply(assembly, [new SetTextFinish(First, new("Título"))], false, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
        return SequenceAssembler.Project(SequenceProjection.Build(new(9, 0, 0, new byte[8]), "Cor", source, []), "Cor", assembly);
    }

    private static (IReadOnlyList<string> Arguments, string Graph, string[] Files) Compile(SequenceDocument document, long frames = 30) => Compile(document, new("bt709", "tv"), frames);

    private static (IReadOnlyList<string> Arguments, string Graph, string[] Files) Compile(SequenceDocument document, SourceColor? color, long frames = 30)
    {
        var files = new List<GradeFile>();
        var (arguments, graph) = new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>()) { Color = color }.Compile("fonte.mp4", new("segment", 0, frames, [], null, null, null), "saida.mp4",
            video: true, audio: false, measure: false, image: false, wave: false, grades: files);
        return (arguments, graph, [.. files.Select(file => file.Name)]);
    }
}
