using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceWordCaptionsTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "fonte.mkv", new string('a', 64), 0, 20_000_000,
        [new(0, "video", new(1, 90_000), 0, 1_800_000, null)]);
    // Overlaps, touches, a long pause after "acabou" and a word without duration: what Whisper really delivers.
    private static readonly AssemblyTranscript Transcript = new(Guid.NewGuid(), new string('b', 64),
    [
        new(0, 1.00m, 1.30m, "O"), new(1, 1.28m, 1.60m, "jogo"), new(2, 1.65m, 2.02m, "acabou,"), new(3, 3.10m, 3.40m, "gente"),
        new(4, 3.40m, 3.40m, "né"), new(5, 3.45m, 3.90m, "pessoal."), new(6, 5.00m, 5.40m, "Tchau")
    ]);
    private static readonly Guid Id = Guid.NewGuid();

    private sealed record Entrance(double From, double Scale, double Overshoot, int MoveFrames, double[] Scales);

    [Fact]
    public void TheEntranceIsTheOneTheBrowserDraws()
    {
        var cases = JsonSerializer.Deserialize<Entrance[]>(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Fixtures", "word-box.json")), Json)!;
        foreach (var item in cases)
            for (var frame = 0; frame < item.Scales.Length; frame++)
                Assert.Equal(item.Scales[frame], SequenceWordCaptions.EntranceScale(item.From, item.Scale, item.Overshoot, item.MoveFrames, frame), 8);
    }

    [Fact]
    public void ABoxNeedsItsOwnTypographyAndSaneNumbersAndIsAbsentFromOldDocuments()
    {
        var box = new CaptionWordBox("#FFD400", 12, 14, 4, 6, .1);
        TextFinish Text(CaptionWordBox? box, FinishType? style) => new(CaptionStyle: style, Highlight: new("#101010", 1.2, box));
        AssemblyOperation Finish(CaptionWordBox? box, FinishType? style) => new SetTextFinish(Id, Text(box, style));
        Assert.Equal(box, Apply(State(), Request(3), Finish(box, new())).Segments[0].TextFinish!.Settings.Highlight!.Box);
        foreach (var (wrong, style) in new (CaptionWordBox, FinishType?)[]
        {
            (box, null), (box, new(Box: true)), (box with { Color = "amarelo" }, new()), (box with { Radius = -1 }, new()), (box with { MoveFrames = 16 }, new()),
            (box with { Overshoot = double.NaN }, new()), (box with { Border = 1 }, new()), (box with { EnterScale = 1.1 }, new())
        })
            Assert.Throws<AssemblyOperationException>(() => Apply(State(), Request(3), Finish(wrong, style)));
        Assert.DoesNotContain("box", JsonSerializer.Serialize(new CaptionHighlight("#FFD400", 1.2), Json));
        Assert.DoesNotContain("border", JsonSerializer.Serialize(box, Json));
    }

    [Fact]
    public void BlocksComeFromTheWordIndexesAndRespectTheChosenLimitAndPauses()
    {
        var cues = Cues(Apply(State(), Request(2)));
        Assert.Equal(["O jogo", "acabou,", "gente né", "pessoal.", "Tchau"], cues.Select(cue => cue.Text));
        Assert.Equal(["w0", "w2", "w3", "w5", "w6"], cues.Select(cue => cue.Id));
        Assert.All(cues, cue => Assert.InRange(cue.Words!.Count, 1, 2));
        // The caption clock is relative to the segment, which starts one second into the media; a breath is bridged.
        Assert.Equal((0m, .65m), (cues[0].StartSeconds, cues[0].EndSeconds));
        Assert.Equal((.65m, 1.02m), (cues[1].StartSeconds, cues[1].EndSeconds));
        Assert.Equal(Transcript.Words.Select(word => (word.Index, word.StartSeconds - 1, word.EndSeconds - 1, word.Text)),
            cues.SelectMany(cue => cue.Words!).Select(word => (word.Index, word.StartSeconds, word.EndSeconds, word.Text)));
        Assert.Equal(new CaptionPosition(540, 700), Cues(Apply(State(), Request(3) with { Position = new(540, 700) }))[0].Position);
        Assert.Equal(Transcript.RevisionId, Apply(State(), Request(3)).Segments[0].Input.Transcript!.RevisionId);
    }

    [Fact]
    public void ABlockCountsWhatIsShownAndClosesWhereItIsAsked()
    {
        var say = Request(3) with { Texts = [new(1, "which means now since"), new(2, "then")] };
        Assert.Equal(["O", "which means now since", "then", "gente né pessoal.", "Tchau"], Texts(say));
        Assert.Equal(["O jogo", "acabou,", "gente", "né pessoal.", "Tchau"], Texts(Request(3) with { BreakBefore = [2, 4] }));
        // The end is read in what is shown. A title, initials and a number are not one.
        var ends = Request(12) with { Texts = [new(0, "Mr."), new(1, "U.S."), new(3, "1.5"), new(4, "«Fim.»")] };
        Assert.Equal(["Mr. U.S. acabou,", "1.5 «Fim.» pessoal.", "Tchau"], Texts(ends));
        Assert.Equal(["Mr. U.S. acabou,", "1.5 «Fim.»", "pessoal.", "Tchau"], Texts(ends with { EndAtSentence = true }));
        Assert.Throws<AssemblyOperationException>(() => Texts(Request(3) with { BreakBefore = [40] }));
        // The segment ends at a seam asked at 3.40 s, where a word without duration starts: it is of the other side, and comes in when this one is stretched.
        var seam = State().Segments[0];
        seam = seam with { Input = seam.Input with { EndSeconds = 103 / 30m }, Seams = [new(103 / 30m, 3.4m)] };
        var placed = Apply(new(seam.EndFrame, SequenceAssembler.DefaultTracks, [seam]), Request(3), new LayoutCaption(Id, "w0", null, new(300, 700)));
        Assert.Equal(["O jogo acabou,", "gente"], Cues(placed).Select(cue => cue.Text));
        Assert.Equal(["O jogo acabou,", "gente", "né pessoal."], Cues(Apply(placed, new ExtendSegment(Id, 0, 20, "ripple"))).Select(cue => cue.Text));

        static IEnumerable<string> Texts(WordCaptions request) => Cues(Apply(State(), request)).Select(cue => cue.Text);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(3)]
    [InlineData(12)]
    public void NoFrameHasTwoBlocksOrTwoWordsLit(int maxWords)
    {
        var state = Apply(State(), Request(maxWords));
        var document = SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", Source, []), "Teste", state);
        Assert.Equal(3, document.Version);
        var items = document.Tracks.Single(track => track.Kind == "captions").Items;
        var lit = new List<string>();
        for (var frame = 0L; frame < document.DurationFrames; frame++)
        {
            var visible = items.Where(item => item.Start <= frame && frame < item.End).ToArray();
            Assert.True(visible.Length <= 1);
            if (visible.Length == 0) continue;
            var cue = Cues(state).Single(cue => visible[0].Id.EndsWith(":caption:" + cue.Id));
            var active = SequenceWordCaptions.Highlights(cue, visible[0].Start, visible[0].End)
                .Where(word => word.From <= frame && frame < word.To).ToArray();
            Assert.True(active.Length <= 1);
            if (active.Length == 1 && SequenceWordCaptions.Pieces(cue.Text)[active[0].FirstPiece] is var text && lit.LastOrDefault() != text) lit.Add(text);
        }
        Assert.Equal(["O", "jogo", "acabou,", "gente", "né", "pessoal.", "Tchau"], lit);
    }

    [Fact]
    public void ChangingTheDisplayedTextKeepsEveryTimeAndTheTranscribedWord()
    {
        var state = Apply(State(), Request(3));
        var before = Cues(state)[0];
        var after = Cues(Apply(state, new PutCaption(Id, "w0", null, null, "Esse grande jogo ACABOU!")))[0];
        Assert.Equal("Esse grande jogo ACABOU!", after.Text);
        Assert.Equal((before.StartSeconds, before.EndSeconds), (after.StartSeconds, after.EndSeconds));
        Assert.Equal(before.Words!.Select(word => word with { Shown = null }), after.Words!.Select(word => word with { Shown = null }));
        Assert.Equal([2, null, null], after.Words!.Select(word => word.Shown));

        // Regrouping keeps the correction; a word that stopped being written keeps the previous one lit.
        var regrouped = Cues(Apply(state, new PutCaption(Id, "w0", null, null, "Jogo acabou"), Request(1)));
        Assert.Equal(["Jogo", "acabou"], regrouped.Take(2).Select(cue => cue.Text));
        var shorter = Cues(Apply(state, new PutCaption(Id, "w3", null, null, "gente pessoal.")))[1];
        Assert.Equal([null, 0, null], shorter.Words!.Select(word => word.Shown));
        var lit = SequenceWordCaptions.Highlights(shorter, 63, 87);
        Assert.Equal([(0, 63L, 73L), (1, 73L, 87L)], lit.Select(word => (word.FirstPiece, word.From, word.To)));

        // Explicit borders may move, never leaving a word outside.
        var moved = Cues(Apply(state, new PutCaption(Id, "w0", 0, 40, "O jogo acabou,")))[0];
        Assert.Equal(before.Words, moved.Words);
        Assert.Throws<AssemblyOperationException>(() => Apply(state, new PutCaption(Id, "w0", 5, 40, "O jogo acabou,")));

        // The timeline sends the text as it is: what each word shows is not worked out again from it.
        const string Longer = "O belo e grande jogo já acabou, sim";
        var written = Apply(state, new PutCaption(Id, "w0", null, null, Longer));
        Assert.Equal([4, 2, 2], Cues(written)[0].Words!.Select(word => word.Shown));
        Assert.Equal(Cues(written)[0].Words, Cues(Apply(written, new PutCaption(Id, "w0", 0, 40, Longer)))[0].Words);
    }

    [Theory]
    [InlineData("vou pra casa", "vou para a casa", new[] { 1, 2, 1 })]
    [InlineData("a b c", "x", new[] { 1, 0, 0 })]
    [InlineData("a b", "a b c", new[] { 1, 2 })]
    [InlineData("b c", "a b c", new[] { 2, 1 })]
    [InlineData("sim sim não", "Sim, não", new[] { 1, 0, 1 })]
    public void TextIsAnchoredOnTheWordsThatStayed(string words, string text, int[] expected) =>
        Assert.Equal(expected, SequenceWordCaptions.Align(words.Split(' '), SequenceWordCaptions.Pieces(text)));

    [Fact]
    public void CuttingTheSegmentDividesTheWordsAndTheTextTogether()
    {
        var other = Guid.NewGuid();
        var state = Apply(State(), Request(3), new LayoutCaption(Id, "w0", "O jogo\nacabou,", null), new SplitSegment(Id, other, 18));
        var left = Assert.Single(state.Segments[0].Input.Captions);
        var right = state.Segments[1].Input.Captions[0];
        Assert.Equal(("O jogo", 2), (left.Text, left.Words!.Count));
        Assert.Equal(("acabou,", 2), (right.Text, right.Words!.Single().Index));
        Assert.All(state.Segments.SelectMany(segment => segment.Input.Captions.SelectMany(cue => cue.Words!)),
            word => Assert.True(word.StartSeconds >= 0 && word.EndSeconds >= word.StartSeconds));
    }

    [Fact]
    public void AWordRangeReplacesOnlyItsOwnStretch()
    {
        var state = Apply(State(), Request(12));
        var changed = Cues(Apply(state, Request(1) with { StartWordIndex = 1, EndWordIndex = 1, Position = new(540, 400) }));
        Assert.Equal(["O", "jogo", "acabou,", "gente né pessoal.", "Tchau"], changed.Select(cue => cue.Text));
        Assert.Equal([false, true, false, false, false], changed.Select(cue => cue.Position is not null));
        Assert.Equal(changed.Count, changed.Select(cue => cue.Id).Distinct().Count());
        // A caption without words has no safe place to divide.
        var plain = Apply(State(), new PutCaption(Id, "manual", 0, 60, "Texto livre"));
        Assert.Throws<AssemblyOperationException>(() => Apply(plain, Request(1) with { StartWordIndex = 1, EndWordIndex = 1 }));
        Assert.DoesNotContain(Cues(Apply(plain, Request(3))), cue => cue.Id == "manual");
    }

    [Fact]
    public void InvalidRequestsAreRefusedAndOldDocumentsKeepTheirBytes()
    {
        WordCaptions[] invalid =
        [
            Request(0), Request(13), Request(3) with { StartWordIndex = 1 }, Request(3) with { ContentHash = new string('c', 64) },
            Request(3) with { StartWordIndex = 2, EndWordIndex = 9 }, Request(3) with { Position = new(-1, 0) }
        ];
        foreach (var request in invalid) Assert.Throws<AssemblyOperationException>(() => Apply(State(), request));
        foreach (var finish in new TextFinish[]
        {
            new(Highlight: new("yellow", 1.1)), new(Highlight: new("#FFD400", .9)), new(Highlight: new("#FFD400", 1.6)),
            new(CaptionStyle: new(Weight: "black"))
        }) Assert.Throws<AssemblyOperationException>(() => Apply(State(), new SetTextFinish(Id, finish)));

        var old = JsonSerializer.Serialize(Apply(State(), new PutCaption(Id, "manual", 0, 60, "Texto"), new SetTextFinish(Id, new(CaptionStyle: new()))), Json);
        Assert.DoesNotContain("words", old);
        Assert.DoesNotContain("highlight", old);
        Assert.DoesNotContain("weight", old);
        Assert.DoesNotContain("shown", JsonSerializer.Serialize(Apply(State(), Request(3)), Json));
    }

    private static WordCaptions Request(int maxWords) => new(Id, Transcript.RevisionId, Transcript.ContentHash, maxWords);

    private static SequenceAssembly State()
    {
        var entry = SequenceAssembler.FromCut(new(Id, null, null, "Fonte", 1, 7, null, []), 0, false, true);
        return new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]);
    }

    private static IReadOnlyList<SequenceCaption> Cues(SequenceAssembly state) => state.Segments[0].Input.Captions;

    private static SequenceAssembly Apply(SequenceAssembly basis, params AssemblyOperation[] commands) =>
        SequenceAssembler.Apply(basis, commands, false, new Dictionary<int, AssemblySegment>(),
            Enumerable.Range(0, commands.Length).ToDictionary(index => index, _ => Transcript), recordingSeconds: 20,
            pinned: new Dictionary<Guid, AssemblyTranscript> { [Transcript.RevisionId] = Transcript });
}
