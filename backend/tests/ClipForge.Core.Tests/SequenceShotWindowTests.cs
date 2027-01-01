using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceShotWindowTests
{
    [Fact]
    public void TheWindowStaysWithThePersonAndNeverPretendsToSeeOne()
    {
        // Someone walks across the picture. Another one, smaller, leaves in the second look, from the very place the first gets to.
        var looks = Enumerable.Range(0, 24).Select(index => new ShotLook(10 + index * .25, [Face(.45 - .01 * index, .15, .07, .16), .. index < 2 ? new[] { Face(.33, .175, .045, .11) } : []])).ToArray();
        var walk = SequenceShotWindow.Propose(10, looks, 1920, 1080, 9d / 16);
        Assert.Equal((24, 24, 24), (walk.Seen, walk.Followed, walk.Kept));
        Assert.Equal((10m, "hold"), (walk.Points[0].Seconds!.Value, walk.Points[^1].Curve));
        Assert.InRange(walk.Points.Count, 2, 6);
        Assert.InRange(walk.Points[0].X!.Value, .45, .52);

        // A small step does not move the window, and who does not fit beside the other is counted as out of it.
        var still = SequenceShotWindow.Propose(0, [new(0, [Face(.4, .2, .08, .2), Face(.8, .2, .08, .2)]), new(1, [Face(.42, .2, .08, .2), Face(.8, .2, .08, .2)])], 1920, 1080, 9d / 16);
        Assert.Equal("hold", Assert.Single(still.Points).Curve);
        Assert.Equal([1, 1], still.Inside);

        var nobody = SequenceShotWindow.Propose(3, [new(3, []), new(4, [])], 1920, 1080, 9d / 16);
        Assert.Equal((0, new MontagePoint(3, .5, .5, "hold")), (nobody.Seen, Assert.Single(nobody.Points)));

        static ShotFace Face(double x, double y, double width, double height) => new(x, y, width, height);
    }
}
