using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SourceRangesTests
{
    [Fact]
    public void TheMarginStaysInsideTheVideoAndNeighboursBecomeOne()
    {
        var merged = SourceRanges.Merge([new(50, 52), new(1, 4), new(10, 12), new(98, 99), new(5, 5)], 3, 100);
        Assert.Equal([new(0, 15), new(47, 55), new(95, 100)], merged);
    }

    [Fact]
    public void ACutNeedsOneStretchThatHoldsAllOfIt()
    {
        SourceRange[] kept = [new(0, 15), new(47, 55)];
        Assert.True(SourceRanges.Covers(kept, 0, 15.01m));
        Assert.True(SourceRanges.Covers(kept, 48, 54));
        Assert.False(SourceRanges.Covers(kept, 14, 48));
        Assert.False(SourceRanges.Covers(kept, 54, 56));
    }
}
