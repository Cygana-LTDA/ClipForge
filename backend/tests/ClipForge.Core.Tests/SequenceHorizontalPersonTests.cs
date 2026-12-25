using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

/// <summary>The 16:9 window over made-up positions: no picture and no detector (docs/index.html#pessoa-deitada).</summary>
public sealed class SequenceHorizontalPersonTests
{
    private const int Width = 1920;
    private const int Height = 1080;
    private static readonly PersonFramingOptions Close = Options(new(.5));

    [Fact]
    public void SomeoneWhoTalksInPlaceGetsAStillCameraWithRoomAboveTheHead()
    {
        // A nod and the noise of the detector stay inside the slack.
        var framing = Only(Every(300, frame => Person(frame, .4 + .008 * Math.Sin(frame), .3 + .008 * Math.Cos(frame / 5d))), 300, Close);
        Assert.Equal((.5, 16d / 9), (framing.Framing!.Size, framing.Framing.Aspect));
        Assert.Single(framing.Framing.Points);
        Assert.Empty(framing.Review);
        var window = Window(framing, 0);
        Assert.Equal((960, 540), (window.Width, window.Height));
        Assert.InRange((.3 * Height - window.Top) / window.Height, .08, .12);
        Assert.InRange((.4 * Width - window.Left) / window.Width, .49, .51);
    }

    [Fact]
    public void AWalkIsFollowedWithoutShakingAndWithRoomAhead()
    {
        // The step repeats the jitter of the detector on top of the walk.
        var seen = Every(300, frame => Person(frame, .3 + .4 * Ease(frame / 300d) + .004 * (frame / 8 % 2), .3));
        var framing = Only(seen, 300, Close);
        Assert.Empty(framing.Review);
        SequenceFraming.Validate(framing.Framing!, 300);
        AssertSmooth(framing, 300, Close.Speed);
        var middle = Window(framing, 150);
        Assert.InRange((.5 * Width - middle.Left) / middle.Width, .38, .47);
        var back = Only(Every(300, frame => Person(frame, .7 - .4 * Ease(frame / 300d), .3)), 300, Close);
        Assert.InRange((.5 * Width - Window(back, 150).Left) / middle.Width, .53, .62);
        // Without the extra room the person crosses in the middle: the camera is not late.
        var centred = Only(seen, 300, Close with { LookRoom = 0 });
        Assert.InRange((.5 * Width - Window(centred, 150).Left) / middle.Width, .48, .52);
    }

    [Theory]
    [InlineData("left", .55, .61)]
    [InlineData("right", .39, .45)]
    public void WhoeverLooksToOneSideGetsRoomOnThatSide(string facing, double from, double to)
    {
        var framing = Only(Every(120, frame => Person(frame, .5, .3)), 120, Close with { Facing = facing });
        Assert.InRange((.5 * Width - Window(framing, 0).Left) / 960, from, to);
        Assert.Single(framing.Framing!.Points);
    }

    [Fact]
    public void HowMuchToFollowTheSlackAndTheSpeedAreTheUsers()
    {
        var walk = Every(300, frame => Person(frame, .35 + .3 * Ease(frame / 300d), .3));
        double Travel(PersonFramingOptions options) => Only(walk, 300, options with { LookRoom = 0 }).Framing!.Points is var points ? points.Max(p => p.X) - points.Min(p => p.X) : 0;
        Assert.InRange(Travel(Close), .24, .31);
        Assert.InRange(Travel(Close with { Amount = .5 }), .07, .16);
        Assert.Equal(0, Travel(Close with { Amount = 0 }));
        Assert.True(Travel(Close with { Slack = .3 }) < Travel(Close with { Slack = 0 }) - .05);
        // A quick step to the side: the camera takes the time its speed asks for.
        var step = Every(300, frame => Person(frame, frame < 140 ? .35 : frame > 160 ? .65 : .35 + (frame - 140) * .015, .3));
        foreach (var speed in new[] { .2, .8 }) AssertSmooth(Only(step, 300, Close with { Speed = speed }), 300, speed);
    }

    [Fact]
    public void AStillCameraThatCannotHoldThePersonSaysSo()
    {
        var walk = Every(300, frame => Person(frame, .1 + .8 * frame / 300d, .3));
        var refused = Only(walk, 300, Close with { Size = .35, Amount = 0 });
        Assert.Equal(SequenceHorizontalPerson.SubjectMovement, refused.Reason);
        Assert.Null(refused.Framing);
        // A short way out is proposed and marked.
        var brief = Only(Every(300, frame => Person(frame, frame > 250 ? .9 : .4, .3)), 300, Close with { Amount = 0 });
        Assert.NotNull(brief.Framing);
        Assert.NotEmpty(brief.Review);
    }

    [Fact]
    public void APersonWhoLeavesIsMarkedAndTheCameraDoesNotRun()
    {
        var seen = Every(300, frame => frame is > 100 and < 180 ? Lost(frame) : Person(frame, frame <= 100 ? .4 : .6, .3));
        var framing = Only(seen, 300, Close);
        Assert.Equal(new FollowReview(97, 184, SequenceFollow.PersonLost), Assert.Single(framing.Review));
        Assert.All(framing.Framing!.Points, point => Assert.InRange(point.X, .38, .66));
        AssertSmooth(framing, 300, Close.Speed);
    }

    [Fact]
    public void WithoutThePersonThereIsNoWindowAndTheMessageSaysWhatToDo()
    {
        var nobody = Only(Every(300, Lost), 300, Close);
        Assert.Equal(SequenceHorizontalPerson.ConfidenceLoss, nobody.Reason);
        Assert.Contains("menos da metade", nobody.Message);
        var several = Only(Every(300, frame => frame < 200 ? Lost(frame) with { Gap = SequenceFollow.MoreThanOne } : Person(frame, .5, .3)), 300, Close);
        Assert.Equal(SequenceFollow.MoreThanOne, several.Reason);
        Assert.Contains("uma região em volta de todos", several.Message);
        Assert.Equal(SequenceHorizontalPerson.ConfidenceLoss, Only([], 300, Close).Reason);
    }

    [Fact]
    public void TheWholeOriginalNeedsNoWindow()
    {
        var whole = Only(Every(300, Lost), 300, Options(new(1)));
        Assert.Equal((null, null), (whole.Framing, whole.Reason));
    }

    [Theory]
    // A standing original shows 31.6% of its height: a head and shoulders fit, a whole body does not, at any size.
    [InlineData(1080, 1920, .14, 1, null)]
    [InlineData(1080, 1920, .5, 1, "32% da altura")]
    [InlineData(1440, 1080, .5, 1, null)]
    [InlineData(2560, 1080, .5, .8, null)]
    [InlineData(1920, 1080, .5, .5, "pelo menos 0,56")]
    [InlineData(1920, 1080, .5, .56, null)]
    public void AnyShapeFillsTheScreenWithoutStretchingOrIsRefusedWithTheReason(int width, int height, double tall, double size, string? refused)
    {
        var framing = SequenceHorizontalPerson.Plan([new(120, Every(120, frame => new FollowObservation(frame, .4, .2, .55, .2 + tall)))], width, height, Options(new(size)))[0];
        if (refused is not null)
        {
            Assert.Equal(SequenceHorizontalPerson.PersonTooLarge, framing.Reason);
            Assert.Contains(refused, framing.Message);
            return;
        }
        Assert.Empty(framing.Review);
        var window = SequenceFraming.Window(framing.Framing!, 60, width, height);
        Assert.InRange(window.Width / window.Height, 1.774, 1.782);
        Assert.True(window.Left >= 0 && window.Top >= 0 && window.Left + window.Width <= width && window.Top + window.Height <= height);
        Assert.True(window.Left <= .4 * width && window.Left + window.Width >= .55 * width && window.Top <= .2 * height && window.Top + window.Height >= (.2 + tall) * height);
    }

    [Fact]
    public void ACutInTheMiddleOfAMovementDoesNotShow()
    {
        double Walk(long frame) => .3 + .4 * Ease(frame / 300d);
        var whole = Every(300, frame => Person(frame, Walk(frame), .3));
        PersonShot First(PersonSeam seam) => new(151, whole.Where(item => item.Frame < 151).ToArray(), seam);
        PersonShot Second(PersonSeam seam) => new(149, whole.Where(item => item.Frame >= 151).Select(item => item with { Frame = item.Frame - 151 }).ToArray(), seam);
        var joined = SequenceHorizontalPerson.Plan([First(PersonSeam.Apart), Second(PersonSeam.Same)], Width, Height, Close);
        var step = Window(joined[1], 0).Left - Window(joined[0], 150).Left;
        Assert.InRange(step, 0, Close.Speed * 960 / 30 + 1);
        Assert.False(SequenceHorizontalPerson.Jumps(joined[0].Framing!, 150, joined[1].Framing!, 0, Width, Height));

        // Apart, each one has its own camera, and the picture jumps.
        var apart = SequenceHorizontalPerson.Plan([First(PersonSeam.Apart), Second(PersonSeam.Apart)], Width, Height, Close with { Amount = 0 });
        Assert.True(SequenceHorizontalPerson.Jumps(apart[0].Framing!, 150, apart[1].Framing!, 0, Width, Height));
    }

    [Theory]
    [InlineData(.43, true)]
    [InlineData(.7, false)]
    public void ASkipInTheSameTakeKeepsTheCameraOnlyWhenThePersonIsInTheSamePlace(double after, bool same)
    {
        PersonShot Shot(double at, PersonSeam seam) => new(90, Every(90, frame => Person(frame, at, .3)), seam);
        var framings = SequenceHorizontalPerson.Plan([Shot(.4, PersonSeam.Apart), Shot(after, PersonSeam.Skip)], Width, Height, Close);
        Assert.Equal(same, framings[0].Framing!.Points[^1].X == framings[1].Framing!.Points[0].X);
        Assert.All(framings, framing => Assert.Empty(framing.Review));
        if (!same) Assert.InRange(framings[1].Framing!.Points[0].X, .69, .71);
    }

    [Fact]
    public void OneShotThatIsRefusedDoesNotSpoilItsNeighbours()
    {
        PersonShot Shot(Func<long, FollowObservation> observe) => new(90, Every(90, observe), PersonSeam.Same);
        var framings = SequenceHorizontalPerson.Plan([Shot(frame => Person(frame, .4, .3)), Shot(Lost), Shot(frame => Person(frame, .6, .3))], Width, Height, Close);
        Assert.Equal([null, SequenceHorizontalPerson.ConfidenceLoss, null], framings.Select(framing => framing.Reason));
        Assert.InRange(framings[2].Framing!.Points[0].X, .59, .61);
    }

    [Fact]
    public void ARestlessThirtySecondsStillFitsThePointLimit()
    {
        var framing = Only(Every(900, frame => Person(frame, .5 + .15 * Math.Sin(frame / 9d), .3)), 900, Close with { Speed = 2, Slack = 0 });
        Assert.InRange(framing.Framing!.Points.Length, 2, SequenceFraming.MaxPoints);
        SequenceFraming.Validate(framing.Framing, 900);
    }

    [Fact]
    public void OptionsAreRefusedInsteadOfAdjusted()
    {
        Assert.Null(SequenceHorizontalPerson.Require(null, true, true, null));
        Assert.Equal((1, 0), (Options(new(.5)).Amount, SequenceHorizontalPerson.Require("horizontal", true, false, new(.5))!.Amount));
        Assert.Contains("só vale", Refused(null, true, true, new(.5)));
        Assert.Contains("só vale", Refused("horizontal", false, true, new(.5)));
        Assert.Contains("Diga quanto aproximar", Refused("horizontal", true, true, null));
        Assert.Equal("followPerson", Refusal("horizontal", true, false, new(.5, .5)).Field);
        Assert.Equal(("personFraming.size", "person-framing-missing"), (Refusal("horizontal", true, true, null).Field, Refusal("horizontal", true, true, null).Reason));
        Assert.All(new PersonFramingOptions[] { new(0), new(1.1), new(double.NaN), new(.5, 1.1), new(.5, Slack: -.1), new(.5, Slack: .4), new(.5, Speed: 0), new(.5, Speed: 3),
            new(.5, Headroom: .5), new(.5, LookRoom: .4), new(.5, Facing: "up") }, options =>
        {
            var refusal = Refusal("horizontal", true, true, options);
            Assert.StartsWith("personFraming.", refusal.Field);
            Assert.DoesNotContain("personFraming", refusal.Message);
        });

        static string Refused(string? format, bool reframing, bool follow, PersonFramingOptions? options) =>
            Refusal(format, reframing, follow, options).Message;
        static SequenceChoiceException Refusal(string? format, bool reframing, bool follow, PersonFramingOptions? options) =>
            Assert.Throws<SequenceChoiceException>(() => SequenceHorizontalPerson.Require(format, reframing, follow, options));
    }

    /// <summary>No jump, no shake and never faster than what was asked, give or take the straight stretches of the path.</summary>
    private static void AssertSmooth(PersonFraming framing, long length, double speed)
    {
        var steps = Enumerable.Range(1, (int)length - 1).Select(frame => (Window(framing, frame).Left - Window(framing, frame - 1).Left) / 960).ToArray();
        Assert.All(steps, step => Assert.InRange(Math.Abs(step), 0, speed / 30 * 1.15 + .0002));
        Assert.All(steps.Zip(steps.Skip(1), (one, other) => Math.Abs(other - one)), change => Assert.InRange(change, 0, .008));
        Assert.False(steps.Any(step => step > .0005) && steps.Any(step => step < -.0005));
    }

    private static PersonFramingOptions Options(PersonFramingOptions options) => SequenceHorizontalPerson.Require("horizontal", true, true, options)!;
    private static PersonFraming Only(FollowObservation[] seen, long length, PersonFramingOptions options) =>
        Assert.Single(SequenceHorizontalPerson.Plan([new(length, seen)], Width, Height, options));
    private static FramingWindow Window(PersonFraming framing, long frame) => SequenceFraming.Window(framing.Framing!, frame, Width, Height);
    private static double Ease(double ratio) => (1 - Math.Cos(Math.PI * ratio)) / 2;
    private static FollowObservation Person(long frame, double centre, double top) => new(frame, centre - .04, top, centre + .04, top + .2);
    private static FollowObservation Lost(long frame) => new(frame, 0, 0, 0, 0, SequenceFollow.PersonLost);
    private static FollowObservation[] Every(long length, Func<long, FollowObservation> observe) =>
        Enumerable.Range(0, (int)(length / 8) + 1).Select(index => Math.Min(length - 1, (long)index * 8)).Distinct().Select(observe).ToArray();
}
