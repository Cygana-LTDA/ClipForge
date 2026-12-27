using System.Globalization;
using ClipForge.Core.Editing;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Tests;

public sealed class SequenceCurvesTests
{
    private const long Length = 9000;

    [Fact]
    public void AShapedCurveIsTheSameOfTheAnimationEngineWhateverTheCultureOfTheMachine()
    {
        var before = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("pt-BR");
            foreach (var text in new[] { "bezier(0.16,1,0.3,1)", "speed(0.2,0.6)", "bezier(0.3,0,0.3,1.8)" })
            {
                var curve = MotionCurve.Parse(text, out _)!;
                FinishKey[] keys = [new(10, -200, text), new(40, 300, "ease-in-out"), new(70, 0)];
                for (var frame = 10; frame <= 40; frame++)
                    Assert.Equal(-200 + 500 * curve.At((frame - 10) / 30d), SequenceFinishing.Sample(keys, frame, 0));
                // The simple curves of the sequence are not the ones of the engine: this one has another arithmetic there.
                Assert.Equal(300 - 300 * (.25 * .25 * (3 - 2 * .25)), SequenceFinishing.Sample(keys, 47.5, 0));
            }
        }
        finally { CultureInfo.CurrentCulture = before; }
    }

    [Fact]
    public void EveryMovementOfThePictureTakesAShapedCurve()
    {
        foreach (var name in SequenceFinishing.Video.Keys)
        {
            var range = SequenceFinishing.Video[name];
            SequenceFinishing.Validate(Moving(name, [new(0, range.Min, "speed(0.2,0.6)"), new(30, range.Max)]), Length);
        }
        SequenceFinishing.Validate(new VideoFinish(Framing: new([new(0, 0, .5, "bezier(0.16,1,0.3,1)"), new(30, 1, .5)])), Length);
    }

    [Fact]
    public void AHitOfABounceAndTheExtremeOfAnElasticAreFramesOfTheSegment()
    {
        FinishKey[] stamp = [new(30, -300, "bounce(2,0.25)"), new(43, 0, "elastic(1,0.1)"), new(60, 100)];
        Assert.Equal([0, 0, 0], Values(stamp, 35, 40, 43));
        Assert.Equal(-300 * .24, SequenceFinishing.Sample(stamp, 38, 0), 9);
        Assert.Equal(110, Enumerable.Range(43, 18).Max(frame => SequenceFinishing.Sample(stamp, frame, 0)), 9);
        // It never passes the end, so it fits where the end is the limit.
        SequenceFinishing.Validate(Moving("opacity", [new(0, 0, "bounce(3,0.5)"), new(30, 1)]), Length);
        Refused("leva o valor a 1,1", () => SequenceFinishing.Validate(Moving("opacity", [new(0, 0, "elastic(1,0.1)"), new(30, 1)]), Length));

        static double[] Values(FinishKey[] keys, params int[] frames) => frames.Select(frame => Math.Round(SequenceFinishing.Sample(keys, frame, 0), 9)).ToArray();
    }

    [Theory]
    [InlineData("elastic(9,0.1)", "quantas vezes passa do ponto")]
    [InlineData("bounce(2,0.9)", "vai de 0 a 0.5")]
    [InlineData("wiggle(2)", "Curva desconhecida")]
    [InlineData("cubic-bezier(0.16,1,0.3,1)", "Escreva bezier(x1,y1,x2,y2)")]
    [InlineData("bezier(0,16,1,0,3,1)", "a casa decimal é com ponto")]
    [InlineData(null, "Falta a curva")]
    public void ACurveThatDoesNotExistIsRefusedWithWhatToWrite(string? curve, string expected)
    {
        Refused(expected, () => SequenceFinishing.Validate(Moving("x", [new(0, 0, curve!), new(30, 100)]), Length));
        Refused(expected, () => SequenceFinishing.Validate(new VideoFinish(Framing: new([new(0, 0, .5, curve!), new(30, 1, .5)])), Length));
    }

    [Fact]
    public void SoundAndTransitionsKeepTheSimpleCurves()
    {
        const string curve = "speed(0.2,0.6)";
        foreach (var name in SequenceFinishing.Audio.Keys)
            Refused("não no som", () => SequenceFinishing.Validate(
                new AudioFinish(new Dictionary<string, FinishKey[]> { [name] = [new(0, 0, curve), new(30, 1)] }), Length));
        Refused("A transição não aceita", () => SequenceFinishing.Validate(new VideoFinish(Transition: new("dissolve", 10, curve)), Length));
    }

    [Fact]
    public void ACurveThatPassesTheRangeIsRefusedWithTheValueItReaches()
    {
        // The highest point of this curve is 18.9% beyond the end.
        const string beyond = "bezier(0.3,0,0.3,1.8)";
        Refused("leva o valor a 2,1", () => SequenceFinishing.Validate(Moving("scaleX", [new(0, 1, beyond), new(30, 1.95)]), Length));
        Refused("Centro horizontal", () => SequenceFinishing.Validate(new VideoFinish(Framing: new([new(0, 0, .5, beyond), new(30, .95, .5)])), Length));
        SequenceFinishing.Validate(Moving("scaleX", [new(0, 1, beyond), new(30, 1.5)]), Length);
        // Nothing moves between equal values, so nothing passes them.
        SequenceFinishing.Validate(Moving("scaleX", [new(0, 2, beyond), new(30, 2)]), Length);
    }

    [Fact]
    public void AShapedMovementTakesTwoMinutesOfTheVisibleSegment()
    {
        const string curve = "speed(0.2,0.6)";
        SequenceFinishing.Validate(Moving("x", [new(0, 0, curve), new(3600, 100)]), Length);
        Refused("Divida o trecho", () => SequenceFinishing.Validate(Moving("x", [new(0, 0, curve), new(3601, 100)]), Length));
        // One filter draws position, scale and rotation, so a simple curve beside a shaped one counts too.
        Refused("soma 200 s", () => SequenceFinishing.Validate(new VideoFinish(Keys: new Dictionary<string, FinishKey[]>
            { ["x"] = [new(0, 0, curve), new(3000, 100)], ["scaleX"] = [new(1000, 1), new(6000, 2)] }), Length));
        // A stop costs nothing, and neither does the part that a cut left out.
        SequenceFinishing.Validate(Moving("x", [new(0, 0, curve), new(1800, 100), new(7000, 100, curve), new(8800, 0)]), Length);
        SequenceFinishing.Validate(Moving("x", [new(0, 0, curve), new(6000, 100)]), 3000, 2500, Moving("x", [new(0, 0, curve), new(6000, 100)]));
        // The simple curves never had this limit.
        SequenceFinishing.Validate(Moving("x", [new(0, 0, "ease-out"), new(8999, 100)]), Length);
    }

    /// <summary>Each frame of a moving colour has its own table on the disk. Time standing still has none.</summary>
    [Fact]
    public void AnAnimatedColourTakesOneMinuteOfTheVisibleSegment()
    {
        static VideoFinish Coloured(bool enabled, params FinishKey[] keys) =>
            new(Grade: new(1, 1, [new("base", "adjust", enabled, Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = keys })]));
        SequenceFinishing.Validate(Coloured(true, new(0, 0), new(1800, .5)), Length);
        Refused("A cor animada soma até 1 minuto por trecho, e aqui soma 200 s.", () => SequenceFinishing.Validate(Coloured(true, new(0, 0), new(6000, .5)), Length));
        SequenceFinishing.Validate(Coloured(true, new(0, 0), new(900, .5), new(8000, .5), new(8900, 0)), Length);
        SequenceFinishing.Validate(Coloured(false, new(0, 0), new(6000, .5)), Length);
        SequenceFinishing.Validate(Coloured(true, new(0, 0), new(6000, .5)), 1500, 3000, Coloured(true, new(0, 0), new(6000, .5)));
    }

    private static VideoFinish Moving(string name, FinishKey[] keys) => new(Keys: new Dictionary<string, FinishKey[]> { [name] = keys });

    private static void Refused(string expected, Action validate) =>
        Assert.Contains(expected, Assert.Throws<ArgumentException>(validate).Message);
}
