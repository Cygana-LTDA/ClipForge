using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

/// <summary>The warnings of the automatic colour (docs/index.html#cor-automatico): when each is said, when it is not, and that no number changes because of them.</summary>
public sealed class ProposalWarningsTests
{
    private const int Width = 100, Height = 50;
    private static readonly ShotRectangle left = new(0, 0, .3, 1);

    /// <summary>Columns of flat colours, each with its part of the width.</summary>
    private static ShotFrame Columns(params (int Part, byte R, byte G, byte B)[] columns)
    {
        var row = columns.SelectMany(column => Enumerable.Repeat(new[] { column.R, column.G, column.B }, column.Part)).SelectMany(colour => colour).ToArray();
        Assert.Equal(3 * Width, row.Length);
        return new(Width, Height, Enumerable.Range(0, Height).SelectMany(_ => row).ToArray());
    }

    // The black never touches the side: there it would be a bar, which the measure leaves out.
    private static ShotFrame Ends(int dark, int bright) => Columns((50 - dark, 70, 70, 70), (dark, 0, 0, 0), (bright, 255, 255, 255), (50 - bright, 200, 200, 200));
    private static ShotMeasure Measure(params ShotFrame[] frames) => ShotMeasure.Of(frames);

    [Theory]
    [InlineData(20, 5, true)]
    // At the limits, and with one end alone: a night, a silhouette, a white background.
    [InlineData(15, 5, false)]
    [InlineData(20, 2, false)]
    [InlineData(45, 0, false)]
    [InlineData(0, 30, false)]
    public void ContrastIsExcessiveOnlyWhenBothEndsAreLost(int dark, int bright, bool said)
    {
        var proposal = AutoColor.Propose(Measure(Ends(dark, bright)));
        Assert.True(said == proposal.Notes.Any(note => note.Contains("contraste demais")), string.Join("\n", proposal.Notes));
        // It is only said: no control takes contrast out.
        Assert.DoesNotContain(proposal.Controls, control => control is { Name: "contrast", Value: < 1 });
    }

    [Fact]
    public void AStrongColourWithAChannelAtZeroIsNoClosedShadow() =>
        Assert.DoesNotContain(AutoColor.Propose(Measure(Columns((30, 0, 90, 200), (10, 255, 255, 255), (60, 120, 120, 120)))).Notes, note => note.Contains("contraste demais"));

    [Fact]
    public void AColourCutByTheProposalIsSaidWithTheChannelAndTheNumbers()
    {
        ShotMeasure One(int cut) => Measure(Columns((cut, 255, 90, 60), (100 - cut, 120, 110, 100)));
        var note = ProposalWarnings.Cut(One(1), One(8), One(3));
        Assert.Contains("o vermelho estoura em 8% da imagem; antes eram 1%, e na referência são 3%", note);
        Assert.Contains("antes eram 1%. ", ProposalWarnings.Cut(One(1), One(8)));
        // What the reference has, or the shot already had, is not of the proposal; and one in a hundred is not worth a word.
        Assert.Null(ProposalWarnings.Cut(One(1), One(8), One(7)));
        Assert.Null(ProposalWarnings.Cut(One(7), One(8), One(0)));
        Assert.Null(ProposalWarnings.Cut(One(1), One(2), One(0)));
    }

    [Fact]
    public void AMarkThatSomeoneCrossesIsToldFromOneThatStaysStill()
    {
        // Someone in red enters the left side in the last frames; the right side is a wall.
        ShotFrame[] still = [.. Enumerable.Range(0, 9).Select(_ => Columns((50, 150, 145, 140), (50, 90, 120, 90)))];
        ShotFrame[] crossed = [.. still.Take(7), .. Enumerable.Range(0, 2).Select(_ => Columns((20, 160, 40, 40), (30, 150, 145, 140), (50, 90, 120, 90)))];
        Assert.Equal(0, ProposalWarnings.Change(still, left));
        Assert.Equal(0, ProposalWarnings.Change(crossed, new(.6, 0, .3, 1)));
        var moved = ProposalWarnings.Change(crossed, left);
        Assert.InRange(moved, 3, 40);
        // A mark drawn where nobody is counts too, and one with too few pixels in the small frames says nothing.
        Assert.InRange(ProposalWarnings.Change(still, left, ShotMeasure.Of([crossed[8].Within(left)])), 3, 40);
        Assert.Equal(0, ProposalWarnings.Change(crossed, new(0, 0, .05, .1)));

        Assert.Null(ProposalWarnings.Moving("parede", 0, 2.9));
        Assert.Contains("«parede» muda bastante nesta tomada", ProposalWarnings.Moving("parede", 0, moved));
        Assert.Contains("muda bastante na referência", ProposalWarnings.Moving("parede", moved, 0));
        Assert.Contains("muda bastante nas duas tomadas", ProposalWarnings.Moving("parede", moved, moved));
    }
}
