using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceFastFadeTests
{
    private static readonly Guid First = Guid.NewGuid(), Second = Guid.NewGuid();
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    [Fact]
    public void WithoutAChoiceNothingIsWrittenAndTakingItBackLeavesNoTrace()
    {
        var plain = Edit(null, new SetFade(First, "video", 10, 0));
        Assert.DoesNotContain("fastFade", Text(plain));
        Assert.Equal(2, plain.Version);
        Assert.Equal(Text(plain), Text(Edit(null, new SetFade(First, "video", 10, 0), new SetFastFade(null, true), new SetFastFade(First, false),
            new SetFastFade(null, null), new SetFastFade(First, null))));

        static string Text(SequenceDocument document) => JsonSerializer.Serialize(document.Assembly, Json);
    }

    [Theory]
    [InlineData(null, null, false)]
    [InlineData(true, null, true)]
    [InlineData(true, false, false)]
    [InlineData(null, true, true)]
    [InlineData(false, true, true)]
    [InlineData(false, null, false)]
    public void TheSegmentWinsOverTheProject(bool? project, bool? segment, bool fast)
    {
        var document = Edit(null, new SetFastFade(null, project), new SetFastFade(First, segment));
        var read = JsonSerializer.Deserialize<SequenceDocument>(JsonSerializer.Serialize(document, Json), Json)!.Assembly!;
        Assert.Equal(fast, read.FadesFast(read.Segments.Single(entry => entry.Input.Id == First)));
        Assert.Equal(project ?? false, read.FadesFast(read.Segments.Single(entry => entry.Input.Id == Second)));
        Assert.Equal(project is null && segment is null ? 2 : 3, document.Version);
    }

    [Fact]
    public void TheChoiceFollowsThePiecesAndWorksWithoutFinishingAndInTheHorizontal()
    {
        var piece = Guid.NewGuid();
        var document = Edit("horizontal", new SetFastFade(null, false), new SetFastFade(First, true), new SplitSegment(First, piece, 30), new TrimSegment(piece, 0, 10, null, "close"));
        Assert.Equal((6, false), (document.Version, document.Assembly!.FastFade));
        Assert.All(document.Assembly.Segments, entry => Assert.Equal(entry.Input.Id == Second ? null : true, entry.FastFade));
        Assert.All(document.Assembly.Segments, entry => Assert.Null(entry.VideoFinish));
        Assert.Equal(1, Assert.Throws<AssemblyOperationException>(() => Edit(null, new SetFastFade(null, true), new SetFastFade(Guid.NewGuid(), true))).Index);
    }

    private static SequenceDocument Edit(string? format, params AssemblyOperation[] operations)
    {
        var source = new SequenceSource(Guid.NewGuid(), "aula.mp4", new string('a', 64), 0, 4_000_000, [new(0, "video", new(1, 30), 0, 120, null)]);
        SequenceSegmentInput[] inputs = [new(First, null, null, "Um", 0, 2, null, []), new(Second, null, null, "Dois", 2, 4, null, [])];
        var basis = SequenceProjection.Build(Guid.NewGuid(), "Original", source, inputs, format);
        var assembly = new SequenceAssembly(120, SequenceAssembler.DefaultTracks,
            [SequenceAssembler.FromCut(inputs[0], 0, false, false), SequenceAssembler.FromCut(inputs[1], 60, false, false)], Format: format);
        return SequenceAssembler.Project(basis, "Teste", SequenceAssembler.Apply(assembly, operations, false,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>()));
    }
}
