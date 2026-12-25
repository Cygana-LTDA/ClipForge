using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

/// <summary>Captions and titles on the lying screen (docs/index.html#texto-deitado).</summary>
public sealed class SequenceHorizontalTextTests
{
    private const string Lying = "horizontal";
    private static readonly Guid Piece = Guid.NewGuid();
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "aula.mp4", new string('a', 64), 0, 10_000_000,
        [new(0, "video", new(1, 30), 0, 300, null), new(1, "audio", new(1, 48_000), 0, 480_000, 48_000)]);
    private static readonly AssemblyTranscript Transcript = new(Guid.NewGuid(), new string('b', 64),
        [new(0, 0, .5m, "Esta"), new(1, .5m, 1, "tela"), new(2, 1, 1.5m, "é"), new(3, 1.5m, 2, "deitada.")]);
    private static readonly WordCaptions Spoken = new(Piece, Transcript.RevisionId, Transcript.ContentHash, 4);

    [Fact]
    public void EveryTextOperationWorksAndItsPlacesAreTheOnesOfTheScreen()
    {
        var title = new PutTitle(Guid.NewGuid(), "Título", 0, 60, new(Size: 76, X: 1700, Y: 200));
        var style = new FinishType(Size: 56, X: 960, Y: 928);
        var document = Edit(Spoken, new PutCaption(Piece, "solta", 90, 150, "Outra legenda"), new LayoutCaption(Piece, "solta", "Outra\nlegenda", new(1500, 900)),
            new SetTextFinish(Piece, new("Aula", style with { Y = 120 }, style, new Dictionary<string, FinishKey[]> { ["x"] = [new(0, 1900)] },
                new("#FFD400", 1.2, new("#101010", 10, 12, 4, 4, .1)))), title, new SetCaptions(Piece, true));
        Assert.Equal((6, Lying), (document.Version, document.Format));
        Assert.Equal(["Esta tela é deitada.", "Outra\nlegenda"], document.Tracks.Single(track => track.Kind == "captions").Items.Select(item => item.Text));

        // A place of the vertical that does not exist here is refused, and never pulled inside.
        Refused("1920 × 1080", new PutCaption(Piece, "a", 0, 10, "Oi"), new LayoutCaption(Piece, "a", null, new(960, 1500)));
        Refused("1920 × 1080", Spoken with { Position = new(960, 1081) });
        Refused("entre 0 e 1080", new SetTextFinish(Piece, new(CaptionStyle: new())));
        Refused("entre 0 e 1080", title with { Style = new(X: 960) });
        Refused("entre 0 e 1920", title with { Style = new(X: 1921, Y: 200) });

        static void Refused(string expected, params AssemblyOperation[] operations) =>
            Assert.Contains(expected, Assert.Throws<AssemblyOperationException>(() => Edit(operations)).Message);
    }

    [Fact]
    public void AMontageBringsCaptionsAndTitlesInOneRequest()
    {
        var montage = new ClipMontage(SequenceMontage.Contract, 1, Guid.NewGuid(), null, "Aula", null, new(Transcript.RevisionId, Transcript.ContentHash),
            [new(null, 0, 4, null, null, null, null)], new(4, new(Size: 60, X: 960, Y: 900), new("#FFD400", 1.2), null),
            [new("Título", 0, 2, new(Size: 80, X: 960, Y: 200), null, null, null)], null);
        var document = SequenceMontage.Compile(montage, new(Guid.NewGuid(), Source, 1920, 1080, Transcript, Format: Lying)).Document;
        Assert.Equal((960d, 900d), (document.Assembly!.Segments[0].TextFinish!.Settings.CaptionStyle!.X, document.Assembly.Segments[0].TextFinish!.Settings.CaptionStyle!.Y));
        Assert.Equal("Título", Assert.Single(document.Assembly.Titles!).Text);

        var standing = montage with { Captions = montage.Captions! with { Style = new() }, Segments = [montage.Segments![0]! with { Captions = new(null, null, null, null, new(960, 1500)) }] };
        var fields = Assert.Throws<MontageException>(() => SequenceMontage.Compile(standing, new(Guid.NewGuid(), Source, 1920, 1080, Transcript, Format: Lying))).Problems
            .Select(problem => problem.Field);
        Assert.Equal(["captions.style", "segments[0].captions.position"], fields);
    }

    /// <summary>The safe area here is the text area of the format: 96 to 1824 and 56 to 1024.</summary>
    [Theory]
    [InlineData(-400, 960, 200, null)]
    [InlineData(2300, 1500, 200, null)]
    [InlineData(-400, 300, 200, "passa 46 px da margem da esquerda")]
    [InlineData(2300, 1700, 200, "passa 126 px da margem da direita")]
    [InlineData(-400, 960, 1000, "passa 26 px da margem de baixo")]
    public void AMovingTitleComesFromOutsideAndRestsInTheAreaOfThisScreen(double from, double to, double y, string? expected)
    {
        var title = new TimedTitle(Guid.NewGuid(), "Título", 0, 90, new(Size: 100, X: 960, Y: y),
            Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(0, from, "ease-out"), new(20, to)] });
        var problem = SequenceTitlePassage.Problem(title, 500, 100, SequenceGeometry.Horizontal);
        if (expected is null) Assert.Null(problem);
        else Assert.Contains(expected, problem);
    }

    [Fact]
    public void ALineOfTextHasItsOwnWidthOnEachScreen()
    {
        Assert.Equal((940, 940), (SequenceGeometry.Vertical.CaptionWidth, SequenceGeometry.Vertical.TitleWidth));
        Assert.Equal((1248, 1728), (SequenceGeometry.Horizontal.CaptionWidth, SequenceGeometry.Horizontal.TitleWidth));
    }

    private static SequenceDocument Edit(params AssemblyOperation[] operations)
    {
        var input = new SequenceSegmentInput(Piece, null, null, "Aula", 0, 10, null, []);
        var basis = SequenceProjection.Build(Guid.NewGuid(), "Original", Source, [input], Lying);
        return SequenceAssembler.Project(basis, "Deitado", SequenceAssembler.Apply(new(basis.DurationFrames, SequenceAssembler.DefaultTracks,
            [SequenceAssembler.FromCut(input, 0, true, true)], Format: Lying), operations, true, new Dictionary<int, AssemblySegment>(),
            Enumerable.Range(0, operations.Length).ToDictionary(index => index, _ => Transcript)));
    }
}
