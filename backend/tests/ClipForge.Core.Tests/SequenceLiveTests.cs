using System.Text.Json;
using ClipForge.Core.Editing;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Tests;

/// <summary>Repetition and tremble of the picture of a segment (docs/index.html#ritmo-edicao).</summary>
public sealed class SequenceLiveTests
{
    private const int Length = 120;
    private static readonly LiveWobble Hand = new(8, .7, .8, 11);

    [Fact]
    public void TheValuesAreTheOnesOfTheAnimationEngine()
    {
        FinishKey[] keys = [new(10, -20, "speed(0.2,0.6)"), new(34, 30, "elastic(1,0.1)"), new(50, 0)];
        var repeat = new LiveRepeat("ping-pong", Finish: "brake", PauseFrames: 3);
        var finish = Finish("x", new(repeat, Hand, Length), keys);
        SequenceFinishing.Validate(finish, Length);
        var engine = MotionTrack.Resolve(JsonDocument.Parse("""
            { "points": [{ "frame": 10, "value": -20, "curve": "speed(0.2,0.6)" }, { "frame": 34, "value": 30, "curve": "elastic(1,0.1)" }, { "frame": 50, "value": 0 }],
              "repeat": { "mode": "ping-pong", "finish": "brake", "pauseFrames": 3 }, "wobble": { "amount": 8, "hz": 0.7, "smooth": 0.8, "seed": 11 } }
            """).RootElement, new(Length, Prop: "x")).Track!;
        var values = SequenceLive.Sampler(finish, "x", 0);
        // Any order: the last frame first.
        for (var frame = Length - 1; frame >= 0; frame--) Assert.Equal(engine.At(frame), values(frame), 9);
        Assert.Equal(values(Length - 1), values(Length + 40));
    }

    [Fact]
    public void AddGoesOnFromWhereItEndedAndTheOtherParametersStayAsTheyWere()
    {
        var turning = Finish("rotation", new(new("add", Passes: 3), Frames: Length), [new(0, 0), new(20, 40)]);
        Assert.Equal([20d, 60, 100, 120], new[] { 10L, 30, 50, 90 }.Select(SequenceLive.Sampler(turning, "rotation", 0)));
        Assert.Equal(1, SequenceLive.Sampler(turning, "scaleX", 1)(15));
    }

    [Fact]
    public void CuttingTheSegmentKeepsTheMovementAndTheDocumentOnlyHasTheFieldWhenAsked()
    {
        var id = Guid.NewGuid();
        var entry = SequenceAssembler.FromCut(new(id, null, null, "Fonte", 0, 4, null, []), 0, false, false);
        AssemblySegment[] Apply(params AssemblyOperation[] operations) => [.. SequenceAssembler.Apply(new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]), operations, false,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>()).Segments];
        var shaken = new SetVideoFinish(id, Finish("y", new(Wobble: Hand)));
        var whole = Assert.Single(Apply(shaken)).VideoFinish!;
        Assert.Equal(Length, whole.Settings.Live!["y"].Frames);
        var late = Assert.Single(Apply(shaken, new TrimSegment(id, 30, 120, null, "close"))).VideoFinish!;
        Assert.Equal((30, (long?)Length), (late.Offset, late.Settings.Live!["y"].Frames));
        Assert.DoesNotContain("live", JsonSerializer.Serialize(new VideoFinish(), new JsonSerializerOptions(JsonSerializerDefaults.Web)), StringComparison.Ordinal);
    }

    [Fact]
    public void WhatCannotBeDoneIsRefusedWithTheReason()
    {
        FinishKey[] way = [new(0, 0), new(20, 40)];
        Refused("não se repete nem treme", Finish("opacity", new(Wobble: Hand, Frames: Length)));
        Refused("diga repeat ou wobble", Finish("x", new(Frames: Length)));
        Refused("dois quadros-chave ou mais", Finish("x", new(new("restart", Passes: 2), Frames: Length)));
        Refused("só: passes", Finish("x", new(new("restart"), Frames: Length), way));
        Refused("salto de hold", Finish("x", new(new("ping-pong", Passes: 2), Frames: Length), [new(0, 0, "hold"), new(20, 40)]));
        Refused("caem em quadros inteiros", Finish("x", new(new("restart", Passes: 2, PeriodFrames: 14.0625), Frames: Length), [new(0, 0, "bounce(1,0.2)"), new(20, 40)]));
        Refused("hz é quantas vezes", Finish("x", new(Wobble: Hand with { Hz = 9 }, Frames: Length)));
        Refused("até 2 minutos", Finish("x", new(Wobble: Hand, Frames: 3601)));
        Refused("de 0 a 240, fora de -180 a 180", Finish("rotation", new(new("add", Passes: 6), Frames: 121), way));

        static void Refused(string expected, VideoFinish finish) =>
            Assert.Contains(expected, Assert.Throws<ArgumentException>(() => SequenceFinishing.Validate(finish, 4000)).Message);
    }

    [Theory]
    [InlineData("fill", 1, false)]
    [InlineData("fill", 1.05, true)]
    [InlineData("fit", 1, true)]
    public void APictureThatFillsTheScreenNeedsRoomToTremble(string fit, double scale, bool accepted)
    {
        var finish = new VideoFinish(fit, "black", Live: new Dictionary<string, LiveMotion>
        {
            ["x"] = new(Wobble: Hand, Frames: Length), ["rotation"] = new(Wobble: Hand with { Amount = .5 }, Frames: Length)
        }, Keys: new Dictionary<string, FinishKey[]> { ["scaleX"] = [new(0, scale)], ["scaleY"] = [new(0, scale)] });
        if (accepted) SequenceFinishing.Validate(finish, Length);
        else Assert.Contains("scaleX e scaleY a partir de 1.04", Assert.Throws<ArgumentException>(() => SequenceFinishing.Validate(finish, Length)).Message);
    }

    private static VideoFinish Finish(string name, LiveMotion live, FinishKey[]? keys = null) => new(
        Keys: keys is null ? null : new Dictionary<string, FinishKey[]> { [name] = keys }, Live: new Dictionary<string, LiveMotion> { [name] = live });
}
