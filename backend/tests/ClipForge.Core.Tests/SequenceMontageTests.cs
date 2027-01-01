using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceMontageTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "live.mkv", new string('a', 64), 0, 20_000_000,
        [new(0, "video", new(1, 90_000), 0, 1_800_000, null), new(1, "audio", new(1, 48_000), 0, 960_000, 48_000)]);
    private static readonly AssemblyTranscript Transcript = new(Guid.NewGuid(), new string('b', 64),
        [new(0, 1m, 1.4m, "Olha"), new(1, 1.4m, 2m, "isso"), new(2, 5m, 5.5m, "speede"), new(3, 5.5m, 6m, "chegou")]);
    private static readonly MontageView Centre = new([new(null, .5, .5, null)], null);

    private static MontageContext Context => new(Guid.NewGuid(), Source, 1920, 1080, Transcript);

    private static ClipMontage Montage(params MontageSegment[] segments) => new(SequenceMontage.Contract, 1,
        Guid.Parse("4ac2a75c-6c65-44d2-9a4c-0a5f4be6a111"), null, "Clipe", null, new(Transcript.RevisionId, Transcript.ContentHash),
        segments, null, null, null);

    private static MontageSegment Seconds(decimal start, decimal end, MontageLayout? layout = null) => new(null, start, end, null, layout, null, null);

    private static MontageLayout Layout(string kind) => new(kind, null, null, null, null, null, null, null, null, null, null, null);

    private static AssemblySegment On(SequenceDocument document, string track) =>
        document.Assembly!.Segments.Single(segment => segment.Video?.TrackId == track);

    private static MontageProblem Only(ClipMontage montage) =>
        Assert.Single(Assert.Throws<MontageException>(() => SequenceMontage.Compile(montage, Context)).Problems);

    [Fact]
    public void ASegmentWithoutALayoutKeepsTheBehaviourAnInsertedOriginalAlwaysHad()
    {
        var result = SequenceMontage.Compile(Montage(Seconds(0, 2), Seconds(4, 5)), Context);
        Assert.All(result.Document.Assembly!.Segments, segment => Assert.Null(segment.VideoFinish));
        Assert.Equal([(0L, 60L), (60L, 90L)], result.Segments.Select(piece => (piece.StartFrame, piece.EndFrame)));
        Assert.DoesNotContain(result.Document.Tracks, track => track.Kind == "captions" && track.Items.Count > 0);
        Assert.Null(result.Document.Assembly.Loudness);
        Assert.Empty(result.Notes);
    }

    [Fact]
    public void WordsAreTheClockAndTheSameRequestAlwaysCompilesToTheSameDocument()
    {
        var montage = Montage(new MontageSegment("Fala", null, null, new(0, 1, null, null), null, null, null),
            new MontageSegment(null, null, null, new(2, 3, .5m, .25m), null, null, null));
        var context = Context;
        var first = SequenceMontage.Compile(montage, context);
        Assert.Equal([(1m, 2m), (4.5m, 6.25m)], first.Segments.Select(piece => (piece.StartSeconds, piece.EndSeconds)));
        Assert.Equal(0, first.Document.Assembly!.Segments[0].WordSelection!.StartWordIndex);
        Assert.Null(first.Document.Assembly.Segments[1].WordSelection);
        Assert.Equal(JsonSerializer.Serialize(first.Document, Json), JsonSerializer.Serialize(SequenceMontage.Compile(montage, context).Document, Json));
    }

    [Fact]
    public void ACutThroughAWordSaysWhichOneLeavesTheCaption()
    {
        var montage = Montage(Seconds(1, 1.8m), Seconds(5.45m, 6)) with { Captions = new(3, null, null, null) };
        var notes = SequenceMontage.Compile(montage, Context).Notes;
        // The second cut only grazes «speede» by a twentieth of a second.
        var note = Assert.Single(notes);
        Assert.Equal(("word-cut", "segments[0]"), (note.Code, note.Field));
        Assert.Contains("«isso» (palavra 1, de 1.4 a 2)", note.Message);
    }

    [Fact]
    public void ASplitIsTwoLayersOfTheSameMomentWithOneSound()
    {
        var layout = Layout("split") with { Top = Centre, Bottom = new([new(4m, .2, .5, null), new(6m, .8, .5, "ease-out")], .5), DividerY = 960, Gap = 8 };
        var document = SequenceMontage.Compile(Montage(Seconds(4, 6, layout)), Context).Document;
        var (top, bottom) = (On(document, "video"), On(document, SequenceMontage.SecondTrackId));
        Assert.Equal(2, document.Assembly!.Segments.Count);
        Assert.Equal((top.StartFrame, top.Input.StartSeconds, top.Input.EndSeconds), (bottom.StartFrame, bottom.Input.StartSeconds, bottom.Input.EndSeconds));
        Assert.NotNull(top.Audio);
        Assert.Null(bottom.Audio);
        Assert.Equal(SequenceMontage.SecondTrackId, bottom.Video!.TrackId);
        // 956 pixels each, touching the outer edges of the canvas: the eight in the middle stay black.
        Assert.Equal(478 - 960, top.VideoFinish!.Settings.Keys!["y"][0].Value);
        Assert.Equal(1920 - 478 - 960, bottom.VideoFinish!.Settings.Keys!["y"][0].Value);
        Assert.Equal("transparent", bottom.VideoFinish.Settings.Background);
        // The point written at the end of the segment is its last visible frame.
        Assert.Equal([0L, 59L], bottom.VideoFinish.Settings.Framing!.Points.Select(point => point.Frame));
    }

    [Fact]
    public void TheCameraIsEnlargedInsideItsBoxAndNeverRepeatsInTheGame()
    {
        var layout = Layout("camera-game") with { Camera = new(0, .43, .2, .22), CameraHeight = 860, FaceX = .1,
            Game = new([new(null, .6, .5, null)], .7) };
        var camera = On(SequenceMontage.Compile(Montage(Seconds(0, 2, layout)), Context).Document, "video").VideoFinish!.Settings.Framing!;
        var window = SequenceFraming.Window(camera, 0, 1920, 1080);
        Assert.InRange(window.Left, -1, 384);
        Assert.InRange(window.Left + window.Width, 0, 385);
        Assert.InRange(window.Top, .43 * 1080 - 1, .65 * 1080);
        Assert.InRange(window.Top + window.Height, .43 * 1080, .65 * 1080 + 1);

        var repeated = layout with { Game = new([new(0m, .6, .5, null), new(1m, .2, .5, null)], .7) };
        Assert.Equal("segments[0].layout.game", Only(Montage(Seconds(0, 2, repeated))).Field);
        SequenceMontage.Compile(Montage(Seconds(0, 2, repeated with { AllowCameraInGame = true })), Context);
    }

    [Fact]
    public void CaptionsTakeTheTextOfThePersonAndTheTimeOfTheTranscript()
    {
        var montage = Montage(Seconds(4, 7), Seconds(8, 10)) with
        {
            Captions = new(2, new(Size: 90), new("#FFD400", 1), [new(2, "Speed"), new(0, "Veja")]),
            Titles = [new("GANCHO", 0, 2.5m, new(Size: 100), null, null, null)], Volume = new(-3, new(-14, 1, -1.5m, true))
        };
        var result = SequenceMontage.Compile(montage, Context);
        var cue = Assert.Single(result.Document.Tracks.Where(track => track.Kind == "captions").SelectMany(track => track.Items), item => item.Text == "Speed chegou");
        Assert.Equal(30, cue.Start);
        Assert.Equal(["no-speech", "replacement-unused"], result.Notes.Select(note => note.Code).Order());
        Assert.Equal(75, Assert.Single(result.Document.Assembly!.Titles!).EndFrame);
        Assert.Equal(-14, result.Document.Assembly.Loudness!.TargetLufs);
        // Later operations keep the loudness that was chosen with the clip.
        var moved = SequenceAssembler.Apply(result.Document.Assembly, [new MoveSegment(result.Segments[1].SegmentIds[0], 200)], true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
        Assert.Equal(result.Document.Assembly.Loudness, moved.Loudness);
    }

    [Fact]
    public void EveryProblemComesAtOnceWithTheFieldThatCausedIt()
    {
        var error = Assert.Throws<MontageException>(() => SequenceMontage.Compile(Montage(
            Seconds(2, 1), Seconds(0, 25), Seconds(0, 1, Layout("zoom")),
            Seconds(0, 1, Layout("full-screen") with { DividerY = 900, View = new([new(5m, .5, .5, null), new(.5m, .5, .5, null)], null) }),
            Seconds(0, 1, Layout("split") with { Top = Centre, DividerY = 960 }),
            new MontageSegment(null, null, null, new(3, 9, null, null), null, null, null)) with { Name = " " }, Context));
        Assert.Equal(["name", "segments[0]", "segments[1].endSeconds", "segments[2].layout.kind", "segments[3].layout.dividerY",
            "segments[3].layout.view.points[0].seconds", "segments[4].layout.bottom", "segments[5].words"], error.Problems.Select(problem => problem.Field));
    }

    [Fact]
    public void AnOperationRefusedByTheEditorPointsToTheFieldOfTheDocument()
    {
        var title = new MontageTitle("Olá", 0, 1, new(), ["azul"], null, null);
        Assert.Equal("titles[0]", Only(Montage(Seconds(0, 2)) with { Titles = [title] }).Field);
        Assert.Equal("titles[0]", Only(Montage(Seconds(0, 2)) with { Titles = [title with { LineColors = null, EndSeconds = 3 }] }).Field);
        Assert.Equal("transcript", Only(Montage(Seconds(0, 2)) with { Transcript = new(Guid.NewGuid(), "x") } is var other
            ? other with { Transcript = new(null, null) } : other).Field);
        Assert.Equal("source.sha256", Only(Montage(Seconds(0, 2)) with { Source = new("ff") }).Field);
    }

    [Fact]
    public void AbsentOptionalFieldsDoNotChangeWhatOldRequestsAndRevisionsSerialize()
    {
        var request = JsonSerializer.Serialize<AssemblyOperation>(new WordCaptions(Guid.NewGuid(), Guid.NewGuid(), "h", 3), Json);
        Assert.DoesNotContain("texts", request);
        Assert.DoesNotContain("endAtSentence", request);
        Assert.DoesNotContain("breakBefore", request);
        var montage = Montage(Seconds(0, 2), Seconds(2, 3)) with { Captions = new(3, null, null, null) };
        Assert.EndsWith("\"replace\":null}", JsonSerializer.Serialize(montage.Captions, Json));
        // A seam that is already on the frame grid leaves nothing in the document.
        Assert.DoesNotContain("seams", JsonSerializer.Serialize(SequenceMontage.Compile(montage, Context).Document, Json));
        Assert.DoesNotContain("loudness", JsonSerializer.Serialize(new SequenceAssembly(0, SequenceAssembler.DefaultTracks, []), Json));
    }
}
