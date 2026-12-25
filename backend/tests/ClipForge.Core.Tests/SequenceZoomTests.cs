using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceZoomTests
{
    [Theory]
    [InlineData("in", 1.2, 4, "ease-out")]
    [InlineData("out", .8, 4, "ease-in-out")]
    [InlineData("punch-in", 1.3, 0, "hold")]
    [InlineData("progressive", 1.4, 4, "linear")]
    public void CompilesRegionAndReturnToEditableKeysWithoutReplacingOtherFinishing(string preset, double factor,
        int ramp, string curve)
    {
        var rotation = new FinishKey[] { new(0, -2), new(29, 2) };
        var audio = new TimedFinish<AudioFinish>(new(new Dictionary<string, FinishKey[]> { ["gain"] = [new(0, -3)] }));
        var text = new TimedFinish<TextFinish>(new("Título"));
        var original = new VideoFinish(Fit: "fill", Background: "black", Crop: new(Left: .1, Top: .15), Blur: 3,
            Transition: new("dip-black", 4), Keys: new Dictionary<string, FinishKey[]>
            {
                ["x"] = [new(0, 50, "ease-out"), new(2, 20, "hold"), new(28, 100)],
                ["rotation"] = rotation
            });
        var entry = Entry() with { VideoFinish = new(original), AudioFinish = audio, TextFinish = text };
        var zoom = Event(entry) with { Preset = preset, Factor = factor, RampFrames = ramp };
        var applied = Apply(entry, [zoom]).Segments.Single();
        var settings = applied.VideoFinish!.Settings;
        Assert.Equal(original, settings with { Keys = original.Keys });
        Assert.Same(audio, applied.AudioFinish);
        Assert.Same(text, applied.TextFinish);
        Assert.Same(entry.Input.Captions, applied.Input.Captions);
        Assert.Same(rotation, settings.Keys!["rotation"]);
        var scales = settings.Keys["scaleX"];
        Assert.Equal(scales, settings.Keys["scaleY"]);
        Assert.Equal(1, SequenceFinishing.Sample(scales, 5, 0));
        Assert.Equal(factor, SequenceFinishing.Sample(scales, 6 + ramp, 0));
        Assert.Equal(1, SequenceFinishing.Sample(scales, 24, 0));
        Assert.Equal(curve, scales.Single(point => point.Frame == 6).Curve);
        var xs = settings.Keys["x"];
        Assert.Equal(factor * (20 - .25 * 1080) + .25 * 1080, SequenceFinishing.Sample(xs, 6 + ramp, 0), 10);
        for (var frame = 0; frame < 30; frame++)
            if (frame < 6 || frame >= 24)
                Assert.Equal(SequenceFinishing.Sample(original.Keys!["x"], frame, 0), SequenceFinishing.Sample(xs, frame, 0));
    }

    [Fact]
    public void TheRampTakesACurveThereAndBackAndAPunchInRefusesIt()
    {
        var entry = Entry();
        var zoom = Event(entry) with { Preset = "in", Factor = 1.2, RampFrames = 4, Curve = "speed(0.2,0.6)" };
        var scales = Apply(entry, [zoom]).Segments.Single().VideoFinish!.Settings.Keys!["scaleX"];
        Assert.Equal(2, scales.Count(point => point.Curve == zoom.Curve));
        Assert.Contains("não tem curva", Assert.Throws<AssemblyOperationException>(() =>
            Apply(entry, [zoom with { Preset = "punch-in", RampFrames = 0 }])).Message);
    }

    /// <summary>Whoever asked for a zoom wrote a factor, and never saw the scale of the finishing.</summary>
    [Fact]
    public void AFactorBeyondTheLimitIsRefusedInTheWordsOfTheRequest()
    {
        var entry = Entry();
        var zoom = Event(entry) with { Preset = "in", RampFrames = 4, Region = new(.5, .5, .1, .1) };
        string Refusal(AssemblySegment segment, double factor) => Assert.Throws<AssemblyOperationException>(() => Apply(segment, [zoom with { Factor = factor }])).Message;
        Assert.Contains("factor: neste trecho, use um valor entre 0.1 e 2.", Refusal(entry, 2.2));
        Apply(entry, [zoom with { Factor = 2 }]);
        // Over a picture that is already enlarged there is less room, and the number of the message is accepted.
        var enlarged = entry with { VideoFinish = new(new VideoFinish(Keys: new Dictionary<string, FinishKey[]> { ["scaleX"] = [new(0, 1.3)], ["scaleY"] = [new(0, 1.3)] })) };
        Assert.Contains("use um valor entre 0.08 e 1.53. O trecho já está com escala 1.3.", Refusal(enlarged, 2));
        Apply(enlarged, [zoom with { Factor = 1.53 }]);
    }

    [Fact]
    public void ResolvesWordAgainstImmutablePinAndUsesTheVisiblePartOfATrimmedAnimation()
    {
        var entry = Entry();
        var revision = Guid.NewGuid();
        entry = entry with { Input = entry.Input with { Transcript = new(revision, "digest", null, null, null) },
            VideoFinish = new(new(Keys: new Dictionary<string, FinishKey[]> {
                ["brightness"] = [new(0, 0), new(50, .1)] }), 20) };
        var command = Event(entry) with { AtFrame = null, Word = new(revision, "digest", 1) };
        var source = new AssemblyTranscript(revision, "digest", [new(0, .5m, .65m, "Um"), new(1, .71m, .8m, "Dois")]);
        var transcripts = new Dictionary<int, AssemblyTranscript> { [0] = source };
        var applied = Apply(entry, [command], transcripts).Segments.Single();
        Assert.Equal(entry.Input.Transcript, applied.Input.Transcript);
        Assert.Equal(20, applied.VideoFinish!.Offset);
        Assert.Contains(applied.VideoFinish.Settings.Keys!["scaleX"], point => point.Frame == 26 && point.Curve == "ease-out");
        Assert.Equal(entry.VideoFinish.Settings.Keys!["brightness"], applied.VideoFinish.Settings.Keys["brightness"]);
        var edited = Apply(applied, [new SetVideoFinish(entry.Input.Id, applied.VideoFinish.Settings, PreserveClock: true)]).Segments.Single();
        Assert.Equal(applied.VideoFinish, edited.VideoFinish);
        Assert.Equal(0, Assert.Throws<AssemblyOperationException>(() =>
            Apply(entry, [command with { Word = command.Word! with { ContentHash = "stale" } }], transcripts)).Index);
        var unrelated = command with { Word = new(Guid.NewGuid(), "digest", 1) };
        Assert.Throws<AssemblyOperationException>(() => Apply(entry, [unrelated],
            new Dictionary<int, AssemblyTranscript> { [0] = source with { RevisionId = unrelated.Word!.TranscriptRevisionId } }));
    }

    [Fact]
    public void RejectsImpossibleTimingRegionGeometryAndConflictingAnimationAtTheOperationIndex()
    {
        var entry = Entry();
        var zoom = Event(entry);
        ZoomSegment[] invalid = [
            zoom with { Word = new(Guid.NewGuid(), "digest", 0) },
            zoom with { AtFrame = entry.EndFrame }, zoom with { ReturnFrame = long.MinValue },
            zoom with { ReturnFrame = 112 }, zoom with { Factor = 3 },
            zoom with { Region = new(.75, .5, .6, .2) }, zoom with { Region = new(.5, .5, .9, .2) },
            zoom with { Preset = "punch-in", RampFrames = 0, ReturnFrame = null },
            zoom with { Preset = "out" },
        ];
        foreach (var command in invalid)
            Assert.Equal(1, Assert.Throws<AssemblyOperationException>(() => Apply(entry,
                [new SetCaptions(entry.Input.Id, false), command])).Index);
        var animated = entry with { VideoFinish = new(new(Keys: new Dictionary<string, FinishKey[]> {
            ["x"] = [new(0, 0, "ease-out"), new(9, 300)] })) };
        Assert.Contains("cruza a animação", Assert.Throws<AssemblyOperationException>(() => Apply(animated, [zoom])).Message);
        var historical = new Dictionary<Guid, VideoFinish> { [Guid.Empty] = new(Keys: new Dictionary<string, FinishKey[]> {
            ["scaleX"] = [new(0, 2.5)], ["scaleY"] = [new(0, 2.5)] }) };
        var cut = entry with { Input = entry.Input with { EditRevisionId = Guid.Empty } };
        Assert.Equal(0, Assert.Throws<AssemblyOperationException>(() => SequenceAssembler.Apply(
            new(cut.EndFrame, SequenceAssembler.DefaultTracks, [cut]), [zoom with { Preset = "out", Factor = .6 }],
            true, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), cutFraming: historical)).Index);
    }

    private static ZoomSegment Event(AssemblySegment segment) =>
        new(segment.Input.Id, "in", 106, null, new(.75, .5, .24, .3), 1.2, 3, 124);

    private static AssemblySegment Entry() =>
        SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "Trecho", .5m, 1.5m, null,
            [new("fala", .1m, .8m, "Frase")]), 100, hasAudio: true, captionsEnabled: true);

    private static SequenceAssembly Apply(AssemblySegment entry, IReadOnlyList<AssemblyOperation> operations,
        IReadOnlyDictionary<int, AssemblyTranscript>? transcripts = null) => SequenceAssembler.Apply(
            new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]), operations, true,
            new Dictionary<int, AssemblySegment>(), transcripts ?? new Dictionary<int, AssemblyTranscript>());
}
