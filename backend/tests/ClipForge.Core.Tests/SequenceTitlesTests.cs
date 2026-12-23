using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceTitlesTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "source.mp4", "hash", 0, 4_000_000,
        [new(0, "video", new(1, 15_360), 0, 61_440, null)]);
    private static readonly PutTitle Hook = new(Guid.NewGuid(), "Linha um\nLinha dois", 10, 100, new(Size: 80, X: 540, Y: 330),
        ["#FFFFFF", "#FFE500"], FadeOutFrames: 6);

    [Fact]
    public void OneTitleCrossesTheCutWithoutSplittingOrRepeating()
    {
        var first = Entry(0, 2, 0);
        var second = Entry(2, 4, 60);
        var before = State(first, second);
        var after = Apply(before, Hook);
        Assert.Equal(before.Segments, after.Segments);
        var document = Project(after);
        Assert.Equal(3, document.Version);
        var item = Assert.Single(document.Tracks.Single(track => track.Id == SequenceTitles.TrackId).Items);
        Assert.Equal((10L, 100L, Hook.Text), (item.Start, item.End, item.Text));

        // The title stays on its sequence frames while the segments under it change.
        var edited = Apply(after, new SplitSegment(first.Input.Id, Guid.NewGuid(), 30), new TrimSegment(second.Input.Id, 0, 50, null, "keep"));
        Assert.Equal(after.Titles!.Single(), edited.Titles!.Single());

        var removed = Project(Apply(after, new DeleteTitle(Hook.Id)));
        Assert.DoesNotContain(removed.Tracks, track => track.Id == SequenceTitles.TrackId);
        Assert.Null(removed.Assembly!.Titles);
    }

    [Fact]
    public void TheRampsAreOptionalAndADocumentWithoutTitlesKeepsItsBytes()
    {
        var title = Apply(State(Entry(0, 4, 0)), Hook).Titles!.Single();
        Assert.Equal([1d, 1, 1, .5, 1d / 6], new long[] { 10, 50, 94, 97, 99 }.Select(title.OpacityAt));
        Assert.Equal(0, (title with { FadeInFrames = 4 }).OpacityAt(10));
        Assert.DoesNotContain("titles", JsonSerializer.Serialize(State(Entry(0, 4, 0)), Json));
        Assert.DoesNotContain("fadeInFrames", JsonSerializer.Serialize(title, Json));
    }

    [Fact]
    public void RejectsATitleOutsideTheSequenceOrWithTheWrongColours()
    {
        var entry = Entry(0, 4, 0);
        PutTitle[] invalid =
        [
            Hook with { Id = Guid.Empty }, Hook with { Text = " " }, Hook with { EndFrame = 10 }, Hook with { EndFrame = 121 },
            Hook with { StartFrame = -1 }, Hook with { LineColors = ["#FFFFFF"] }, Hook with { LineColors = ["#FFFFFF", "yellow"] },
            Hook with { FadeOutFrames = 61 }, Hook with { FadeInFrames = 50, FadeOutFrames = 41 }, Hook with { Style = new(Font: "Arial,Injected") }
        ];
        foreach (var operation in invalid)
            Assert.Throws<AssemblyOperationException>(() => Apply(State(entry), operation));
        // Shortening the sequence below a title is refused instead of cutting the title in silence.
        Assert.Throws<AssemblyOperationException>(() => Apply(Apply(State(entry), Hook), new TrimSegment(entry.Input.Id, 0, 60, null, "close")));
        Assert.Throws<AssemblyOperationException>(() => Apply(State(entry), new DeleteTitle(Hook.Id)));
    }

    private static AssemblySegment Entry(decimal from, decimal to, long frame) =>
        SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "Fonte", from, to, null, []), frame, false, true);

    private static SequenceAssembly State(params AssemblySegment[] segments) =>
        new(segments.Max(segment => segment.EndFrame), SequenceAssembler.DefaultTracks, segments);

    private static SequenceAssembly Apply(SequenceAssembly basis, params AssemblyOperation[] commands) =>
        SequenceAssembler.Apply(basis, commands, false, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());

    private static SequenceDocument Project(SequenceAssembly assembly) =>
        SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", Source, []), "Teste", assembly);
}
