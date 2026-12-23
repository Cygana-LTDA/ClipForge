using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceFramingTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    private sealed record Expected(double Frame, double Left, double Top, double Width, double Height);
    private sealed record Case(string Name, int[] Source, SourceFraming Framing, Expected[] Windows);

    // The browser preview reads the same file (frontend/tests/sequenceFraming.test.ts).
    [Fact]
    public void WindowFollowsThePointsInsideTheSource()
    {
        var cases = JsonSerializer.Deserialize<Case[]>(File.ReadAllText(
            Path.Combine(AppContext.BaseDirectory, "Fixtures", "source-framing.json")), Json)!;
        Assert.NotEmpty(cases);
        foreach (var item in cases)
        {
            SequenceFraming.Validate(item.Framing, 1000);
            foreach (var expected in item.Windows)
            {
                var actual = SequenceFraming.Window(item.Framing, expected.Frame, item.Source[0], item.Source[1]);
                Assert.Equal(expected.Left, actual.Left, 5);
                Assert.Equal(expected.Top, actual.Top, 5);
                Assert.Equal((expected.Width, expected.Height), (actual.Width, actual.Height));
            }
        }
    }

    [Fact]
    public void TrimAndSplitKeepTheMovementOnTheSameSourceFrame()
    {
        var entry = Entry();
        var id = entry.Input.Id;
        var framing = new SourceFraming([new(0, .2, .5), new(12, .8, .5, "ease-in-out"), new(29, .4, .5)]);
        var finish = new VideoFinish(Fit: "fill", Background: "black", Framing: framing);
        var whole = Apply(entry, new SetVideoFinish(id, finish));
        var pieces = Apply(entry, new SetVideoFinish(id, finish), new TrimSegment(id, 4, 26, null, "close"),
            new SplitSegment(id, Guid.NewGuid(), 9));
        Assert.Equal(2, pieces.Segments.Count);
        Assert.Equal([4L, 13L], pieces.Segments.Select(piece => piece.VideoFinish!.Offset));
        foreach (var piece in pieces.Segments)
        {
            var sourceFrame = (long)decimal.Round(piece.Input.StartSeconds * 30);
            for (var frame = 0; frame < piece.Length; frame++)
                Assert.Equal(At(whole.Segments[0], sourceFrame + frame), At(piece, frame));
        }

        // The knots outside the piece are still editable, but only on the clock they were recorded in.
        var last = pieces.Segments[1];
        Assert.Equal(13, Apply(last, new SetVideoFinish(last.Input.Id, finish, PreserveClock: true)).Segments[0].VideoFinish!.Offset);
        Assert.Throws<AssemblyOperationException>(() => Apply(last, new SetVideoFinish(last.Input.Id, finish)));

        static FramingWindow At(AssemblySegment piece, long frame) =>
            SequenceFraming.Window(piece.VideoFinish!.Settings.Framing!, frame + piece.VideoFinish.Offset, 1920, 1080);
    }

    [Fact]
    public void RejectsAnInvalidFramingAndAcceptsSixtyFourPoints()
    {
        var entry = Entry(seconds: 3);
        var id = entry.Input.Id;
        FramingPoint centre = new(0, .5, .5);
        VideoFinish[] invalid =
        [
            new(Framing: new([])),
            new(Framing: new(null!)),
            new(Framing: new([centre], Size: .05)),
            new(Framing: new([centre], Aspect: 5)),
            new(Framing: new([centre with { X = 1.01 }])),
            new(Framing: new([centre with { Y = double.NaN }])),
            new(Framing: new([centre with { Curve = "bounce" }])),
            new(Framing: new([centre, centre])),
            new(Framing: new([centre with { Frame = 90 }])),
            new(Framing: new(Points(65))),
            new(Crop: new(Left: .1), Framing: new([centre]))
        ];
        foreach (var finish in invalid)
            Assert.Throws<AssemblyOperationException>(() => Apply(entry, new SetVideoFinish(id, finish)));
        Apply(entry, new SetVideoFinish(id, new(Crop: new(), Framing: new(Points(64)))));

        static FramingPoint[] Points(int count) =>
            Enumerable.Range(0, count).Select(frame => new FramingPoint(frame, .5, .5)).ToArray();
    }

    [Fact]
    public void AFinishWithoutFramingKeepsItsStoredBytes() =>
        Assert.Equal("""{"fit":"fit","background":"blur","crop":null,"blur":0,"transition":null,"keys":null}""",
            JsonSerializer.Serialize(new VideoFinish(), Json));

    private static AssemblySegment Entry(decimal seconds = 1) =>
        SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "Fonte", 0, seconds, null, []), 0, true, true);

    private static SequenceAssembly Apply(AssemblySegment entry, params AssemblyOperation[] commands) =>
        SequenceAssembler.Apply(new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]), commands, true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
}
