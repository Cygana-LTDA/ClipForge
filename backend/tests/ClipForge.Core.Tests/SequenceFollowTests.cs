using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceFollowTests
{
    private const int Width = 1920;
    private const int Height = 1080;

    [Fact]
    public void AWalkAcrossThePictureKeepsThePersonInAFullScreenWindowThatMovesSmoothly()
    {
        var seen = Every(8, 300, frame => Person(frame, .3 + .4 * (1 - Math.Cos(Math.PI * frame / 300)) / 2 + .004 * (frame / 8 % 2)));
        var path = SequenceFollow.Plan(seen, 300, Width, Height)!;
        Assert.Empty(path.Review);
        Assert.Equal((1, 9d / 16), (path.Framing.Size, path.Framing.Aspect));
        SequenceFraming.Validate(path.Framing, 300);
        var previous = Window(path, 0);
        var speed = 0d;
        foreach (var item in Enumerable.Range(1, 299).Select(frame => Window(path, frame)))
        {
            var step = (item.Left - previous.Left) / item.Width;
            // Never backwards after the detector's jitter, never a jump, never a sudden change of pace.
            Assert.InRange(step, -.0005, .03);
            Assert.InRange(Math.Abs(step - speed), 0, .012);
            (previous, speed) = (item, step);
        }
        Assert.All(seen, item => Assert.True(item.Left * Width >= Window(path, item.Frame).Left && item.Right * Width <= Window(path, item.Frame).Left + Window(path, item.Frame).Width));
    }

    [Fact]
    public void SomeoneWhoStaysPutGetsAStillCamera()
    {
        var path = SequenceFollow.Plan(Every(8, 300, frame => Person(frame, .6 + .01 * Math.Sin(frame))), 300, Width, Height)!;
        Assert.InRange(Assert.Single(path.Framing.Points).X, .58, .62);
        Assert.Empty(path.Review);
    }

    [Fact]
    public void APersonWhoDisappearsIsMarkedAndTheCameraDoesNotRunAway()
    {
        var seen = Every(8, 300, frame => frame is > 100 and < 180 ? Lost(frame) : Person(frame, frame <= 100 ? .4 : .6));
        var path = SequenceFollow.Plan(seen, 300, Width, Height)!;
        Assert.Equal(new FollowReview(97, 184, SequenceFollow.PersonLost), Assert.Single(path.Review));
        Assert.All(path.Framing.Points, point => Assert.InRange(point.X, .37, .63));
        // One missed observation between two that agree is the detector blinking, not a person who left.
        Assert.Empty(SequenceFollow.Plan(Every(8, 300, frame => frame == 80 ? Lost(frame) : Person(frame, .5)), 300, Width, Height)!.Review);
        // At either end there is nobody to compare with, so the stretch is always marked.
        Assert.Equal([new FollowReview(0, 16, SequenceFollow.PersonLost), new FollowReview(281, 300, SequenceFollow.PersonLost)],
            SequenceFollow.Plan(Every(8, 300, frame => frame is < 16 or > 280 ? Lost(frame) : Person(frame, .5)), 300, Width, Height)!.Review);
        Assert.Equal(SequenceFollow.MoreThanOne, Assert.Single(SequenceFollow.Plan(Every(8, 300, frame =>
            frame == 80 ? Lost(frame) with { Gap = SequenceFollow.MoreThanOne } : Person(frame, .5)), 300, Width, Height)!.Review).Reason);
    }

    [Fact]
    public void AMoveFasterThanACameraIsMarked()
    {
        var path = SequenceFollow.Plan(Every(8, 300, frame => Person(frame, frame < 150 ? .25 : .75)), 300, Width, Height)!;
        var mark = Assert.Single(path.Review);
        Assert.Equal(SequenceFollow.FastMove, mark.Reason);
        Assert.True(mark.StartFrame <= 145 && mark.EndFrame >= 152);
    }

    [Fact]
    public void WithoutEnoughObservationsOrRoomThereIsNoPath()
    {
        Assert.Null(SequenceFollow.Plan(Every(8, 300, frame => frame < 200 ? Lost(frame) : Person(frame, .5)), 300, Width, Height));
        Assert.Null(SequenceFollow.Plan([], 300, Width, Height));
        Assert.Null(SequenceFollow.Plan(Every(8, 300, frame => Person(frame, .5)), 300, 1080, 1920));
    }

    [Fact]
    public void ARestlessThirtySecondsStillFitsThePointLimit()
    {
        var path = SequenceFollow.Plan(Every(8, 900, frame => Person(frame, .5 + .15 * Math.Sin(frame / 9d))), 900, Width, Height)!;
        Assert.InRange(path.Framing.Points.Length, 2, SequenceFraming.MaxPoints);
        SequenceFraming.Validate(path.Framing, 900);
    }

    private static FramingWindow Window(FollowPath path, long frame) => SequenceFraming.Window(path.Framing, frame, Width, Height);
    private static FollowObservation Person(long frame, double centre) => new(frame, centre - .04, .3, centre + .04, .5);
    private static FollowObservation Lost(long frame) => new(frame, 0, 0, 0, 0, SequenceFollow.PersonLost);
    private static FollowObservation[] Every(int step, long length, Func<long, FollowObservation> observe) =>
        Enumerable.Range(0, (int)(length / step) + 1).Select(index => Math.Min(length - 1, (long)index * step)).Distinct().Select(observe).ToArray();
}
