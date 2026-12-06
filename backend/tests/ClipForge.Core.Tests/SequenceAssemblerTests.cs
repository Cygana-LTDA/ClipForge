using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceAssemblerTests
{
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "source.mp4", "hash", 0, 2_000_000,
        [new(0, "video", new(1, 15_360), 0, 30_720, null), new(1, "audio", new(1, 44_100), 0, 88_200, 44_100)]);

    [Fact]
    public void SplitPartitionsTicksAndSamplesAndClipsCrossingCaptions()
    {
        var first = Entry(.13m, .90m, 0, [new("line", .01m, .75m, "Texto")]);
        var right = Guid.NewGuid();
        var assembly = State(first);
        var plan = Apply(assembly, new SetFade(first.Input.Id, "video", 3, 4), new SplitSegment(first.Input.Id, right, 8));
        var document = Project(plan);
        var video = document.Tracks[0].Items;
        var audio = document.Tracks[1].Items;
        Assert.Equal(assembly.DurationFrames, document.DurationFrames);
        Assert.Equal((3, 0), (plan.Segments[0].Video!.Fade!.InFrames, plan.Segments[0].Video!.Fade!.OutFrames));
        Assert.Equal((0, 4), (plan.Segments[1].Video!.Fade!.InFrames, plan.Segments[1].Video!.Fade!.OutFrames));
        Assert.Equal(video[0].Source!.EndPts, video[1].Source!.StartPts);
        Assert.Equal(audio[0].Source!.EndPts, audio[1].Source!.StartPts);
        Assert.Equal(audio[0].End, audio[1].Start);
        Assert.Equal(36_960, audio[1].End);
        Assert.Equal(2, document.Tracks[2].Items.Count);
        Assert.Equal(document.Tracks[2].Items[0].End, document.Tracks[2].Items[1].Start);
    }

    [Fact]
    public void KeepPreservesTrailingBlankFramesAndCloseOnlyRemovesTargetDuration()
    {
        var first = Entry(0, 1, 0);
        var second = Entry(0, 1, 40);
        var basis = State(first, second);
        var trailing = Apply(basis, new DeleteSegment(second.Input.Id, "keep"));
        Assert.Equal(70, Project(trailing).DurationFrames);
        Assert.Equal(30, Project(trailing).Tracks[0].Items[0].End);
        var trimmed = Apply(basis, new TrimSegment(first.Input.Id, 3, 9, null, "close"));
        Assert.Equal(0, trimmed.Segments[0].StartFrame);
        Assert.Equal(16, trimmed.Segments[1].StartFrame);
        Assert.Equal(46, trimmed.DurationFrames);
        var empty = Apply(basis, new DeleteSegment(first.Input.Id, "keep"), new DeleteSegment(second.Input.Id, "keep"));
        Assert.Empty(empty.Segments);
        Assert.Equal(70, empty.DurationFrames);
    }

    [Fact]
    public void RippleInsertMovesEveryLaterSegmentAndRejectsCrossedSegments()
    {
        var first = Entry(0, 1, 0);
        var second = Entry(0, 1, 30);
        var inserted = Entry(0, .2m, 0);
        var insert = new InsertSegment(inserted.Input.Id, null, 30, "ripple");
        var inputs = new Dictionary<int, AssemblySegment> { [0] = inserted };
        var plan = SequenceAssembler.Apply(State(first, second), [insert], true, inputs, NoTranscripts);
        Assert.Equal(new long[] { 0, 30, 36 }, plan.Segments.Select(s => s.StartFrame));
        Assert.Equal(66, plan.DurationFrames);
        Assert.Throws<AssemblyOperationException>(() => SequenceAssembler.Apply(State(first, second),
            [insert with { AtFrame = 29 }], true, inputs, NoTranscripts));
    }

    [Fact]
    public void RoutingAllowsOverlapOnlyAcrossDistinctTracksAndGlobalCloseRefusesIt()
    {
        var first = Entry(0, 1, 0);
        var second = Entry(0, 1, 30);
        var id = second.Input.Id;
        var plan = Apply(State(first, second), new AddTrack("video-2", "video", "Vídeo 2"),
            new RouteSegment(id, "video", "video-2"), new RouteSegment(id, "audio", null), new MoveSegment(id, 12));
        Assert.Equal(12, Project(plan).Tracks.Single(t => t.Id == "video-2").Items[0].Start);
        Assert.Single(Project(plan).Tracks.Single(t => t.Id == "audio").Items);
        Assert.Throws<AssemblyOperationException>(() => Apply(plan, new RouteSegment(id, "audio", "audio")));
        Assert.Throws<AssemblyOperationException>(() => Apply(plan, new DeleteSegment(first.Input.Id, "close")));
        Assert.Equal(60, Apply(plan, new DeleteSegment(first.Input.Id, "keep")).DurationFrames);
    }

    [Fact]
    public void TextOnlyCaptionEditKeepsExactTimesWhileHiddenAndDeleteRemovesCue()
    {
        var entry = Entry(0, 1, 0, [new("legacy", .019m, .488m, "Antes")]);
        var id = entry.Input.Id;
        var hidden = Apply(State(entry), new SetCaptions(id, false), new PutCaption(id, "legacy", null, null, "Depois"));
        Assert.Empty(Project(hidden).Tracks.Last().Items);
        Assert.Equal(new SequenceCaption("legacy", .019m, .488m, "Depois"), Assert.Single(hidden.Segments[0].Input.Captions));
        var shown = Apply(hidden, new SetCaptions(id, true));
        Assert.Equal("Depois", Assert.Single(Project(shown).Tracks.Last().Items).Text);
        Assert.Empty(Apply(shown, new DeleteCaption(id, "legacy")).Segments[0].Input.Captions);
    }

    [Fact]
    public void CaptionLayoutKeepsFractionalTimesAndWordsAcrossSplitAndRestoresDefaultPosition()
    {
        var entry = Entry(0, 1, 0, [new("fala", .019m, .488m, "Olhe só, porque funciona.")]);
        var id = entry.Input.Id;
        var assembly = State(entry);
        var position = new CaptionPosition(430, 1200);
        var updated = Apply(assembly, new LayoutCaption(id, "fala", "Olhe só,\nporque funciona.", position));
        var caption = Assert.Single(updated.Segments[0].Input.Captions);
        Assert.Equal((.019m, .488m, position), (caption.StartSeconds, caption.EndSeconds, caption.Position));
        Assert.Equal(position, Assert.Single(Project(updated).Tracks.Single(track => track.Kind == "captions").Items).Position);
        Assert.Equal(3, Project(updated).Version);
        var split = Apply(updated, new SplitSegment(id, Guid.NewGuid(), 6));
        Assert.All(split.Segments, part => Assert.Equal(position, Assert.Single(part.Input.Captions).Position));
        var restored = Apply(updated, new LayoutCaption(id, "fala", null, null, ClearPosition: true));
        Assert.Null(Assert.Single(restored.Segments[0].Input.Captions).Position);
        Assert.Throws<AssemblyOperationException>(() => Apply(updated, new LayoutCaption(id, "fala", "Olhe porque funciona.", null)));
        Assert.Throws<AssemblyOperationException>(() => Apply(updated, new LayoutCaption(id, "fala", null, new(double.NaN, 1200))));
    }

    [Fact]
    public void TrimAndSplitKeepFinishKnotClockAndOriginalCaptionTiming()
    {
        var entry = Entry(0, 1, 0, [new("cue", .1m, .9m, "Texto")]);
        var id = entry.Input.Id;
        var keys = new Dictionary<string, FinishKey[]> { ["x"] = [new(0, 0, "ease-in"), new(8, 80, "hold"), new(12, 60)] };
        var finish = new VideoFinish(Transition: new("dissolve", 8), Keys: keys);
        var assembly = Apply(State(entry), new SetVideoFinish(id, finish),
            new SetTextFinish(id, new("Título")), new TrimSegment(id, 4, 24, null, "keep"),
            new SplitSegment(id, Guid.NewGuid(), 10));
        var projected = Project(assembly);
        Assert.Equal(3, projected.Version);
        Assert.Equal(new long[] { 4, 10 }, assembly.Segments.Select(s => s.VideoFinish!.Offset));
        Assert.All(assembly.Segments, s => Assert.Null(s.VideoFinish!.Settings.Transition));
        Assert.Equal(10, SequenceFinishing.Sample(keys["x"], 4, 0));
        Assert.Equal(80, SequenceFinishing.Sample(keys["x"], 11, 0));
        Assert.Equal(60, SequenceFinishing.Sample(keys["x"], 12, 0));
        Assert.Equal(2, projected.Tracks.Single(t => t.Id == SequenceAssembler.TitleTrackId).Items.Count);
        Assert.Equal(4, projected.Tracks.Single(t => t.Kind == "captions").Items[0].Start);
    }

    [Fact]
    public void RejectsInvalidFinishSettingsAtTheOperationIndex()
    {
        var entry = Entry(0, 1, 0);
        var id = entry.Input.Id;
        var invalid = new AssemblyOperation[]
        {
            new SetVideoFinish(id, new(Crop: new(Left: .7, Right: .3))),
            new SetVideoFinish(id, new(Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(3, 10), new(3, 20)] })),
            new SetVideoFinish(id, new(Keys: new Dictionary<string, FinishKey[]> { ["opacity"] = [new(0, 2)] })),
            new SetVideoFinish(id, new(Transition: new("dissolve", 31))),
            new SetAudioFinish(id, new(new Dictionary<string, FinishKey[]> { ["gain"] = [new(0, double.NaN)] })),
            new SetTextFinish(id, new("Texto", new(Font: "Arial,Injected"))),
            new SetTrackMix("video", new())
        };
        foreach (var operation in invalid)
        {
            var error = Assert.Throws<AssemblyOperationException>(() => Apply(State(entry), new MoveSegment(id, 2), operation));
            Assert.Equal(1, error.Index);
        }
    }

    [Fact]
    public void SplitCannotRecycleAnIdFromTheSameBatch()
    {
        var left = Entry(0, 1, 0);
        var retired = Entry(0, 1, 30);
        var error = Assert.Throws<AssemblyOperationException>(() => Apply(State(left, retired),
            new DeleteSegment(retired.Input.Id, "keep"), new SplitSegment(left.Input.Id, retired.Input.Id, 12)));
        Assert.Equal(1, error.Index);
    }

    private static AssemblySegment Entry(decimal from, decimal to, long frame, SequenceCaption[]? cues = null) =>
        SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "Fonte", from, to, null, cues ?? []), frame, true, true);

    private static SequenceAssembly State(params AssemblySegment[] segments) =>
        new(segments.Max(s => s.EndFrame), SequenceAssembler.DefaultTracks, segments);

    private static SequenceAssembly Apply(SequenceAssembly basis, params AssemblyOperation[] commands) =>
        SequenceAssembler.Apply(basis, commands, true, new Dictionary<int, AssemblySegment>(), NoTranscripts);

    private static readonly Dictionary<int, AssemblyTranscript> NoTranscripts = [];

    private static SequenceDocument Project(SequenceAssembly assembly) =>
        SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", Source, []), "Teste", assembly);
}
