using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

/// <summary>The edge of a segment that is pulled back out (docs/index.html#esticar-trecho).</summary>
public sealed class SequenceExtendTests
{
    private const decimal Recording = 60.06m;
    private static readonly Guid Id = Guid.Parse("11111111-1111-4111-8111-111111111111");
    private static readonly Guid Next = Guid.Parse("22222222-2222-4222-8222-222222222222");
    private static readonly AssemblyTranscript Words = Transcript();

    [Theory]
    [InlineData(1, false)]
    [InlineData(2, false)]
    [InlineData(3, true)]
    [InlineData(4, true)]
    [InlineData(5, false)]
    [InlineData(6, true)]
    public void GoingAwayAndComingBackGivesTheSameDocument(int seed, bool rough)
    {
        var random = new Random(seed);
        for (var round = 0; round < 40; round++)
        {
            var start = Prepare(Piece(random, rough), random, out var made);
            var entry = start.Segments.First(segment => segment.Input.Id == Id);
            var (before, after) = Room(entry);
            var (left, right) = (random.Next(3) == 0 ? 0 : random.NextInt64(Math.Min(before, 90) + 1), random.Next(3) == 0 ? 0 : random.NextInt64(Math.Min(after, 90) + 1));
            if (left + right > 0)
            {
                var wider = Apply(start, new ExtendSegment(Id, left, right, "ripple"));
                Same(start, Apply(wider, new TrimSegment(Id, left, left + entry.Length, null, "close")), $"{seed}/{round} estica ({left}, {right}) e apara, depois de {made}");
            }
            var from = random.NextInt64(entry.Length);
            var to = from + 1 + random.NextInt64(entry.Length - from);
            if (from == 0 && to == entry.Length) continue;
            var shorter = Apply(start, new TrimSegment(Id, from, to, null, "close"));
            Same(start, Apply(shorter, new ExtendSegment(Id, from, entry.Length - to, "ripple")), $"{seed}/{round} apara ({from}, {to}) de {entry.Length} e estica, depois de {made}");
            // One edge at a time, and stopping on the way, gives the same as in one go.
            var half = from / 2;
            var steps = new List<AssemblyOperation>();
            if (from - half > 0) steps.Add(new ExtendSegment(Id, from - half, 0, "ripple"));
            if (entry.Length > to) steps.Add(new ExtendSegment(Id, 0, entry.Length - to, "ripple"));
            if (half > 0) steps.Add(new ExtendSegment(Id, half, 0, "ripple"));
            Same(Shown(start), Shown(Apply(shorter, [.. steps])), $"{seed}/{round} apara ({from}, {to}) e estica aos poucos, depois de {made}");
        }
    }

    [Fact]
    public void ThePictureTheCaptionsAndTheSoundAreThoseOfASegmentBornWithThatSize()
    {
        var random = new Random(9);
        for (var round = 0; round < 100; round++)
        {
            var (from, to) = (random.Next(300, 700), random.Next(720, 1200));
            var (left, right) = (random.Next(0, 200), random.Next(1, 300));
            var words = new WordCaptions(Id, Words.RevisionId, Words.ContentHash, random.Next(1, 6));
            // What a montage asks for: another text in a word, longer or with an end of sentence, and where the blocks close. Half of them on a seam of the recording.
            SegmentSeam[]? seams = null;
            if (round % 2 != 0)
            {
                to = Math.Max(to, from + 120);
                var said = Words.Words.Where(word => word.StartSeconds >= from / 30m + .5m && word.EndSeconds <= to / 30m - .5m).ToArray();
                AssemblyWord Any() => said[random.Next(said.Length)];
                words = words with { EndAtSentence = random.Next(3) != 0 ? true : null, BreakBefore = random.Next(2) == 0 ? [Any().Index] : null,
                    Texts = [.. new[] { Any(), Any() }.Select((word, at) => new CaptionWordText(word.Index, at == 0 ? "quatro palavras no lugar" : "certo.")).DistinctBy(text => text.WordIndex)] };
                if (round % 4 == 1)
                {
                    var asked = Any().StartSeconds;
                    (from, left) = ((int)decimal.Ceiling(asked * 30), 0);
                    seams = [new(from / 30m, asked)];
                    (words, to) = (words with { Texts = null, BreakBefore = null }, Math.Max(to, from + 60));
                }
            }
            var born = Apply(Cut(from - left, to + right), words, new SetFade(Id, "video", 5, 7), new SetFade(Id, "audio", 3, 4));
            var pulled = Apply(Cut(from, to), words, new SetFade(Id, "video", 5, 7), new SetFade(Id, "audio", 3, 4), new ExtendSegment(Id, left, right, "ripple"));
            // The memory of the shorter one is the only thing a segment that grew has of its own.
            Same(Shown(born), Shown(pulled), $"{round}: {words}");

            SequenceAssembly Cut(int from, int to) => new(to - from, SequenceAssembler.DefaultTracks,
                [new(new(Id, null, null, "corte", from / 30m, to / 30m, new(Words.RevisionId, Words.ContentHash, null, null, null), []), 0, new("video"), new("audio"), true, Seams: seams)]);
        }
    }

    [Fact]
    public void WhatSomebodyWroteComesBackAndWhatTheyDeletedDoesNot()
    {
        var whole = Apply(Doc(Entry(10, 20)), new WordCaptions(Id, Words.RevisionId, Words.ContentHash, 3));
        var cues = whole.Segments[0].Input.Captions;
        var written = Apply(whole, new PutCaption(Id, cues[^1].Id, null, null, "Texto corrigido aqui"), new DeleteCaption(Id, cues[^3].Id));
        var shorter = Apply(written, new TrimSegment(Id, 0, 60, null, "close"));
        Assert.DoesNotContain(shorter.Segments[0].Input.Captions, cue => cue.Text.Contains("corrigido"));
        // Another correction, while the first one is hidden.
        var again = Apply(shorter, new PutCaption(Id, cues[0].Id, null, null, "Outro começo certo"), new ExtendSegment(Id, 0, 240, "ripple")).Segments[0].Input.Captions;
        Assert.Contains(again, cue => cue.Text == "Texto corrigido aqui");
        Assert.Contains(again, cue => cue.Text == "Outro começo certo");
        Assert.DoesNotContain(again, cue => cue.Id == cues[^3].Id);
        // Further than it ever was: what is written stays, and only the words that come in get a caption.
        var further = Apply(written, new ExtendSegment(Id, 30, 90, "ripple")).Segments[0].Input.Captions;
        Assert.Contains(further, cue => cue.Text == "Texto corrigido aqui");
        Assert.DoesNotContain(further, cue => cue.Words!.Any(word => cues[^3].Words!.Any(gone => gone.Index == word.Index)));
        Assert.Contains(further, cue => cue.EndSeconds > 12m);
        // The piece of a split has the text of the other one, too.
        var split = Apply(written, new SplitSegment(Id, Next, 60), new DeleteSegment(Next, "close"), new ExtendSegment(Id, 0, 240, "ripple"));
        Assert.Contains(split.Segments[0].Input.Captions, cue => cue.Text == "Texto corrigido aqui");
    }

    [Fact]
    public void AWordWrittenOutOfACaptionDoesNotComeBackOverIt()
    {
        var whole = Apply(Doc(Entry(0, 10)), new WordCaptions(Id, Words.RevisionId, Words.ContentHash, 3));
        // Three words that become two: the last one is heard and not written.
        var cue = whole.Segments[0].Input.Captions.First(cue => cue.Words!.Count == 3 && cue.StartSeconds > 6);
        var last = (long)decimal.Ceiling(cue.Words![2].StartSeconds * 30) - 1;
        var written = Apply(whole, new PutCaption(Id, cue.Id, null, null, "Texto corrigido"));
        foreach (var most in new[] { 1, 2, 3, 4 })
        {
            // Of that caption, only the word that was written out is still on screen when the captions are made again.
            var made = Apply(written, new TrimSegment(Id, last, 300, null, "close"), new WordCaptions(Id, Words.RevisionId, Words.ContentHash, most));
            Assert.DoesNotContain(made.Segments[0].Input.Captions, cue => cue.Text.Contains(Words.Words[cue.Words![0].Index].Text.Trim()) && cue.Words[0].Shown == 0);
            var back = Apply(made, new ExtendSegment(Id, last, 0, "ripple")).Segments[0].Input.Captions;
            Assert.Equal((cue.StartSeconds, cue.Words[0].Index), back.Where(cue => cue.Text == "Texto corrigido").Select(cue => (cue.StartSeconds, cue.Words![0].Index)).Single());
            Assert.DoesNotContain(back, other => other.Text.Contains(cue.Words[2].Text.Trim()));
        }
    }

    /// <summary>Corrects a caption, cuts through the middle of it, makes the captions again and brings the recording back, with any of these left out and in any
    /// order that comes: <see cref="Apply"/> looks at what comes out of each gesture.</summary>
    [Fact]
    public void NoTwoCaptionsAreOnScreenTogetherWhateverTheGestures()
    {
        var random = new Random(5);
        for (var round = 0; round < 40; round++)
        {
            var start = random.Next(0, 1200) / 30m;
            var assembly = Again(Doc(Entry(start, start + 10)));
            for (var turn = 0; turn < 3; turn++)
            {
                if (assembly.Segments[0].Input.Captions is not { Count: > 0 } cues) { assembly = Again(assembly); continue; }
                var cue = cues[random.Next(cues.Count)];
                if (random.Next(4) != 0) assembly = Apply(assembly, new PutCaption(Id, cue.Id, null, null, random.Next(2) == 0 ? "certo" : "bem certo"));
                var (length, inside) = (assembly.Segments[0].Length, (long)(cue.Words![^random.Next(1, Math.Min(3, cue.Words.Count + 1))].StartSeconds * 30));
                if (inside > 0 && inside < length) assembly = Apply(assembly, random.Next(3) != 0 ? new TrimSegment(Id, inside, length, null, "close") : new TrimSegment(Id, 0, inside, null, "close"));
                if (random.Next(4) != 0) assembly = Again(assembly);
                if (random.Next(4) == 0 && assembly.Segments[0].Input.Captions is { Count: > 0 } left) assembly = Apply(assembly, new DeleteCaption(Id, left[random.Next(left.Count)].Id));
                var (before, after) = Room(assembly.Segments[0]);
                if (before + after > 0) assembly = Apply(assembly, new ExtendSegment(Id, Math.Min(before, random.Next(30, 300)), Math.Min(after, random.Next(30, 300)), "ripple"));
            }
        }

        SequenceAssembly Again(SequenceAssembly assembly)
        {
            try { return Apply(assembly, new WordCaptions(Id, Words.RevisionId, Words.ContentHash, random.Next(1, 6))); }
            catch (AssemblyOperationException) { return assembly; }     // nobody speaks there
        }
    }

    [Fact]
    public void APieceRemembersWhatIsNearItsEdgeAndTheRestComesFromTheTranscript()
    {
        var cut = Apply(Doc(Entry(0, 60)), new WordCaptions(Id, Words.RevisionId, Words.ContentHash, 3));
        var cues = cut.Segments[0].Input.Captions;
        var (near, far) = (cues.First(cue => cue.StartSeconds > 25), cues.First(cue => cue.StartSeconds > 40));
        var gone = cues.First(cue => cue.StartSeconds > 27);
        var split = Apply(cut, new PutCaption(Id, near.Id, null, null, "Perto da borda"), new PutCaption(Id, far.Id, null, null, "Longe"), new DeleteCaption(Id, gone.Id),
            new SplitSegment(Id, Next, 600), new DeleteSegment(Next, "close"));
        var back = Apply(split, new ExtendSegment(Id, 0, 1200, "ripple")).Segments[0].Input.Captions;
        Assert.Equal("Perto da borda", back.Single(cue => cue.Id == near.Id).Text);
        // Further than that, it says what was said, and not what somebody wrote.
        Assert.Equal((far.Text, far.StartSeconds, far.EndSeconds), back.Where(cue => cue.Id == far.Id).Select(cue => (cue.Text, cue.StartSeconds, cue.EndSeconds)).Single());
        Assert.DoesNotContain(back, cue => cue.Id == gone.Id);
        Assert.Equal(cues.Count - 1, back.Count);
        // Cut without dividing, nothing is forgotten: there is only one of it.
        var trimmed = Apply(cut, new PutCaption(Id, far.Id, null, null, "Longe"), new TrimSegment(Id, 0, 600, null, "close"), new ExtendSegment(Id, 0, 1200, "ripple"));
        Assert.Contains(trimmed.Segments[0].Input.Captions, cue => cue.Text == "Longe");
    }

    [Fact]
    public void ThePieceSaysFromWhereItForgotWhatSomebodyChanged()
    {
        var made = Apply(Doc(Entry(0, 60)), new WordCaptions(Id, Words.RevisionId, Words.ContentHash, 3));
        var cues = made.Segments[0].Input.Captions;
        SequenceCaption At(decimal second) => cues.First(cue => cue.StartSeconds >= second);
        var (first, near, far) = (At(2), At(25), At(45));
        var split = Apply(made, new PutCaption(Id, first.Id, null, null, "Cedo"), new PutCaption(Id, near.Id, null, null, "Perto"),
            new PutCaption(Id, far.Id, null, null, "Longe"), new SplitSegment(Id, Next, 600));
        var (left, right) = (split.Segments.Single(entry => entry.Input.Id == Id), split.Segments.Single(entry => entry.Input.Id == Next));
        static ForgottenPart[] Forgot(AssemblySegment entry) => [.. entry.Rest?.Forgot ?? []];
        static ForgottenPart Part(SequenceCaption cue) => new(cue.StartSeconds, cue.EndSeconds);
        Assert.Equal([Part(far)], Forgot(left));
        Assert.Equal([Part(first)], Forgot(right));

        // Up to there it is all back; past it, the piece shows what it has, and there is nothing left to say.
        var alone = Apply(split, new DeleteSegment(Next, "close"));
        var reached = (long)Math.Floor(far.StartSeconds * 30) - 600;
        Assert.Equal([Part(far)], Forgot(Apply(alone, new ExtendSegment(Id, 0, reached, "ripple")).Segments[0]));
        Assert.Empty(Forgot(Apply(alone, new ExtendSegment(Id, 0, reached + 120, "ripple")).Segments[0]));
        // One more is still out there, and the captions made again do not bring it back either.
        var last = At(53);
        var two = Apply(made, new PutCaption(Id, far.Id, null, null, "Longe"), new PutCaption(Id, last.Id, null, null, "Mais longe"),
            new SplitSegment(Id, Next, 600), new DeleteSegment(Next, "close"));
        Assert.Equal([Part(far), Part(last)], Forgot(two.Segments[0]));
        Assert.Equal([Part(last)], Forgot(Apply(two, new ExtendSegment(Id, 0, reached + 120, "ripple")).Segments[0]));
        var again = new WordCaptions(Id, Words.RevisionId, Words.ContentHash, 5);
        Assert.Equal([Part(far), Part(last)], Forgot(Apply(two, again).Segments[0]));
        Assert.Equal([Part(last)], Forgot(Apply(two, again, new ExtendSegment(Id, 0, reached + 120, "ripple")).Segments[0]));
        // Many of them take little room, and none is left out.
        var all = cues.Where(cue => cue.StartSeconds > 31).Where((_, at) => at % 2 == 0).ToArray();
        var many = Forgot(Apply(made, [.. all.Select(cue => new PutCaption(Id, cue.Id, null, null, "Outra")), new SplitSegment(Id, Next, 600)])
            .Segments.Single(entry => entry.Input.Id == Id));
        Assert.InRange(many.Length, 1, 20);
        Assert.All(all, cue => Assert.Contains(many, part => part.StartSeconds <= cue.StartSeconds && part.EndSeconds >= cue.EndSeconds));
        // Nobody changed anything: nothing is forgotten.
        Assert.All(Apply(made, new SplitSegment(Id, Next, 600)).Segments, entry => Assert.Empty(Forgot(entry)));
    }

    [Fact]
    public void TheDocumentDoesNotGrowWithThePiecesTimesTheCaptions()
    {
        // Two minutes without a pause to start the blocks again, which is where one correction used to move all the others.
        var said = Words with { Words = [.. Enumerable.Range(0, 400).Select(index => new AssemblyWord(index, index * .3m, index * .3m + .3m, $" p{index}"))] };
        var entry = Entry(0, 120);
        var cut = Run(Doc(entry), new WordCaptions(Id, said.RevisionId, said.ContentHash, 4));
        cut = Run(cut, new PutCaption(Id, cut.Segments[0].Input.Captions[1].Id, null, null, "Menos palavras"), new LayoutCaption(Id, cut.Segments[0].Input.Captions[0].Id, null, new(300, 700)),
            new PutCaption(Id, cut.Segments[0].Input.Captions[3].Id, null, null, "Uma correção com mais palavras do que o bloco pede"));
        var one = Run(cut, new TrimSegment(Id, 30, 3600, null, "close")).Segments[0].Rest!.Captions!;
        Assert.Equal((false, 3), (one.All, one.Cues!.Count));
        Assert.Empty(one.Gone ?? []);

        // Nothing makes captions without words again, so here each piece has a copy of the ones near it.
        var typed = Doc(entry with { Input = entry.Input with { Captions = [.. cut.Segments[0].Input.Captions.Select((cue, index) => cue with { Id = $"c{index}", Words = null })] } });
        foreach (var (start, most) in new[] { (cut, 3), (typed, 24) })
        {
            var pieces = start;
            for (var at = 144; at < 3600; at += 144) pieces = Run(pieces, new SplitSegment(pieces.Segments[^1].Input.Id, Guid.NewGuid(), at));
            Assert.Equal(25, pieces.Segments.Count);
            Assert.All(pieces.Segments, piece => Assert.InRange(piece.Rest!.Captions!.Cues?.Count ?? 0, 0, most));
        }

        SequenceAssembly Run(SequenceAssembly assembly, params AssemblyOperation[] operations) => SequenceAssembler.Apply(assembly, operations, true, new Dictionary<int, AssemblySegment>(),
            operations.Index().Where(step => step.Item is WordCaptions).ToDictionary(step => step.Index, _ => said), recordingSeconds: 120, pinned: new Dictionary<Guid, AssemblyTranscript> { [said.RevisionId] = said });
    }

    [Fact]
    public void ADocumentWithEveryCaptionInItsMemoryStillOpens()
    {
        // As it was written when one correction made the short form give up: all of them, the ones on screen too.
        var whole = Apply(Doc(Entry(10, 20)), new WordCaptions(Id, Words.RevisionId, Words.ContentHash, 3));
        var cues = whole.Segments[0].Input.Captions;
        var written = Apply(whole, new PutCaption(Id, cues[^1].Id, null, null, "Certo"));
        var old = Apply(written, new TrimSegment(Id, 0, 60, null, "close"));
        old = old with { Segments = [old.Segments[0] with { Rest = new(10, 20, Captions: new(3, Cues: written.Segments[0].Input.Captions, All: true)) }] };
        old = JsonSerializer.Deserialize<SequenceAssembly>(JsonSerializer.Serialize(old, Json), new JsonSerializerOptions(Json) { AllowOutOfOrderMetadataProperties = true })!;
        Same(Shown(written), Shown(Apply(old, new ExtendSegment(Id, 0, 240, "ripple"))), "o documento antigo volta inteiro");
        Assert.Contains(Apply(old, new SplitSegment(Id, Next, 30), new ExtendSegment(Next, 0, 240, "ripple")).Segments[1].Input.Captions, cue => cue.Text == "Certo");

        // Of when a word written as three took the place of one: the caption it names is the one after it, in those blocks, and no word comes twice.
        for (var at = 1; at < cues.Count; at++)
        {
            var memory = new CaptionRest(3, Texts: [new(cues[at - 1].Words![0].Index, "a b c")], Cues: [cues[at] with { Position = new(300, 700) }]);
            var counted = old with { Segments = [old.Segments[0] with { Rest = new(10, 20, Captions: memory) }] };
            var spoken = Apply(counted, new ExtendSegment(Id, 0, 240, "ripple")).Segments[0].Input.Captions.SelectMany(cue => cue.Words!).Select(word => word.Index).ToArray();
            Assert.True(spoken.Distinct().SequenceEqual(spoken), $"o bloco {at} repete palavras: {string.Join(' ', spoken)}");
        }
    }

    [Fact]
    public void WithoutATranscriptOnlyTheCaptionsItHadComeBack()
    {
        var entry = Entry(10, 20);
        entry = entry with { Input = entry.Input with { Transcript = null, Captions = [new("a", 1, 4, "Primeira"), new("b", 5, 9, "Segunda")] } };
        var back = Apply(Doc(entry), new TrimSegment(Id, 60, 180, null, "close"), new ExtendSegment(Id, 60, 120, "ripple"), new ExtendSegment(Id, 30, 30, "ripple"));
        Assert.Equal([("Primeira", 2m, 5m), ("Segunda", 6m, 10m)], back.Segments[0].Input.Captions.Select(cue => (cue.Text, cue.StartSeconds, cue.EndSeconds)));
        // Nobody asked this one for captions: it goes on without any.
        Assert.Empty(Apply(Doc(Entry(10, 20)), new ExtendSegment(Id, 30, 30, "ripple")).Segments[0].Input.Captions);
    }

    [Fact]
    public void EverythingStaysAtItsInstantOfTheRecording()
    {
        var finish = new VideoFinish(Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(0, 0), new(60, 90)], ["opacity"] = [new(10, 1), new(50, .5)] },
            Live: new Dictionary<string, LiveMotion> { ["rotation"] = new(Wobble: new(2, 1, .5, 7)) });
        var start = Apply(Doc(Entry(10, 14)), new SetVideoFinish(Id, finish), new SetAudioFinish(Id, new(new Dictionary<string, FinishKey[]> { ["gain"] = [new(0, 0), new(30, -6)] })));
        var before = start.Segments[0].VideoFinish!;
        var entry = Apply(start, new ExtendSegment(Id, 45, 20, "ripple")).Segments[0];
        Assert.Equal((-45, -45), (entry.VideoFinish!.Offset, entry.AudioFinish!.Offset));
        foreach (var name in new[] { "x", "rotation" })
            for (var frame = 0; frame < 120; frame++)
                Assert.Equal(SequenceLive.Sampler(before.Settings, name, 0)(frame), SequenceLive.Sampler(entry.VideoFinish.Settings, name, 0)(entry.VideoFinish.Offset + 45 + frame));
        // What came in takes a zoom of its own, before the clock of the finish starts.
        var still = Apply(Doc(Entry(10, 14)), new SetVideoFinish(Id, new(Fit: "fill")), new ExtendSegment(Id, 45, 0, "ripple"));
        var zoomed = Apply(still, new ZoomSegment(Id, "progressive", 10, null, new(.5, .5, .4, .4), 1.4, 12, null)).Segments[0].VideoFinish!;
        Assert.Equal((-45L, -36L), (zoomed.Offset, zoomed.Settings.Keys!["scaleX"][0].Frame));
        Assert.Equal(zoomed.Settings.Keys["scaleX"][0].Frame, Apply(Doc(Entry(10, 14)) with { Segments = [Entry(10, 14) with { VideoFinish = zoomed }] },
            new SetVideoFinish(Id, zoomed.Settings with { Blur = 2 }, PreserveClock: true)).Segments[0].VideoFinish!.Settings.Keys!["scaleX"][0].Frame);
    }

    [Fact]
    public void WhatIsAroundMovesAwayOrStaysAndStopsIt()
    {
        var both = new SequenceAssembly(500, SequenceAssembler.DefaultTracks, [Entry(10, 14) with { StartFrame = 100 }, Other(230)]);
        Assert.Equal([(100, 160), (270, 60)], Places(Apply(both, new ExtendSegment(Id, 10, 30, "ripple"))));
        Assert.Equal([(90, 140), (230, 60)], Places(Apply(both, new ExtendSegment(Id, 10, 10, "gap"))));
        Assert.Equal(540, Apply(both, new ExtendSegment(Id, 10, 30, "ripple")).DurationFrames);
        Assert.Equal(500, Apply(both, new ExtendSegment(Id, 10, 10, "gap")).DurationFrames);
        Assert.Contains("sobreposição", Refused(both, new ExtendSegment(Id, 0, 11, "gap")));
        Assert.Contains("espaço livre", Refused(both, new ExtendSegment(Id, 101, 0, "gap")));
        var layered = both with
        {
            Tracks = [.. SequenceAssembler.DefaultTracks, new("alto", "video", "Alto")],
            Segments = [both.Segments[0], Other(150) with { Video = new("alto"), Audio = null }]
        };
        Assert.Contains("nenhuma outra faixa", Refused(layered, new ExtendSegment(Id, 0, 5, "ripple")));
    }

    [Fact]
    public void TheRecordingIsTheLimitAndTheReasonIsSaid()
    {
        var start = Doc(Entry(10, 14));
        Assert.Equal(0, Apply(start, new ExtendSegment(Id, 300, 0, "ripple")).Segments[0].Input.StartSeconds);
        Assert.Contains("há 300 quadros", Refused(start, new ExtendSegment(Id, 301, 0, "ripple")));
        // 60.06 s: the last frame is a piece of one, as in a segment inserted whole.
        Assert.Equal(Recording, Apply(start, new ExtendSegment(Id, 0, 1382, "ripple")).Segments[0].Input.EndSeconds);
        Assert.Contains("há 1382 quadros", Refused(start, new ExtendSegment(Id, 0, 1383, "ripple")));
        foreach (var wrong in new[] { new ExtendSegment(Id, 0, 0, "ripple"), new(Id, -1, 5, "ripple"), new(Id, 5, 5, "close") }) Refused(start, wrong);
        var captioned = Apply(start, new WordCaptions(Id, Words.RevisionId, Words.ContentHash, 3));
        Assert.Contains("transcrição", Assert.Throws<AssemblyOperationException>(() => SequenceAssembler.Apply(captioned, [new ExtendSegment(Id, 1, 0, "ripple")], true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), recordingSeconds: Recording)).Message);
        // What a longer segment may not animate is refused, never cut.
        var titled = Apply(start, new SetTextFinish(Id, new("Título", Keys: new Dictionary<string, FinishKey[]> { ["opacity"] = [new(0, 0), new(10, 1)] })));
        Assert.Contains("300 quadros", Refused(titled, new ExtendSegment(Id, 0, 181, "ripple")));
    }

    [Fact]
    public void MusicThatGoesToTheEndFollowsItAsFarAsItsFileHasSound()
    {
        var whole = Doc(Entry(10, 14)) with { Music = new("musica", 0, 120, 0, -18, 10, 20) };
        var shorter = Bed(whole, 0, new TrimSegment(Id, 0, 90, null, "close"));
        Assert.Equal(90, shorter.Music!.EndFrame);
        Same(whole, Bed(shorter, 120, new ExtendSegment(Id, 0, 30, "ripple")), "a música volta com o trecho");
        Assert.Equal(whole.Music, Bed(whole, 200, new ExtendSegment(Id, 0, 40, "gap"), new TrimSegment(Id, 0, 120, null, "close")).Music);
        Assert.Equal([160, 130, 120, 160], new[] { 200, 130, 100, 100 }.Index().Select(item =>
            (int)Bed(whole with { Music = whole.Music! with { Loop = item.Index == 3 } }, item.Item, new ExtendSegment(Id, 40, 0, "ripple")).Music!.EndFrame));
        // Music that stops before the end is where somebody put it.
        Assert.Equal(100, Bed(whole with { Music = whole.Music! with { EndFrame = 100 } }, 200, new ExtendSegment(Id, 0, 30, "ripple")).Music!.EndFrame);

        static SequenceAssembly Bed(SequenceAssembly assembly, int frames, params AssemblyOperation[] operations) => SequenceAssembler.Apply(assembly, operations, true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), recordingSeconds: Recording,
            musicAssets: frames == 0 ? null : Enumerable.Range(0, operations.Length).ToDictionary(index => index, _ => new SequenceMusicAsset("musica", new("hash", "wav", 1, frames * 1600L, null),
                new("Tom", "Teste", "Uso de teste", "Sintético", new(2026, 12, 24), null, null, null, []))));
    }

    [Fact]
    public void ADocumentThatNeedsNoMemoryDoesNotGetOne()
    {
        var cut = Apply(Doc(Entry(10, 20)), new TrimSegment(Id, 30, 200, null, "close"), new SplitSegment(Id, Next, 60));
        Assert.DoesNotContain("rest", JsonSerializer.Serialize(cut, Json));
        // With captions it is how they were asked for, not a copy of them.
        var captioned = Apply(Doc(Entry(0, 60)), new WordCaptions(Id, Words.RevisionId, Words.ContentHash, 3), new SplitSegment(Id, Next, 611));
        Assert.All(captioned.Segments, entry => Assert.InRange(JsonSerializer.Serialize(entry.Rest, Json).Length, 0, 200));
    }

    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    private static (int, int)[] Places(SequenceAssembly assembly) => [.. assembly.Segments.Select(entry => ((int)entry.StartFrame, (int)entry.Length))];
    private static AssemblySegment Entry(decimal start, decimal end) => new(new(Id, null, null, "corte", start, end,
        new(Words.RevisionId, Words.ContentHash, null, null, null), []), 0, new("video"), new("audio"), true);
    private static AssemblySegment Other(long at) => Entry(30, 32) with { StartFrame = at, Input = Entry(30, 32).Input with { Id = Next } };
    private static SequenceAssembly Doc(AssemblySegment entry) => new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]);
    private static (long Before, long After) Room(AssemblySegment entry) =>
        ((long)decimal.Floor(entry.Input.StartSeconds * 30 + 1e-9m), (long)decimal.Ceiling((Recording - entry.Input.StartSeconds) * 30 - 1e-9m) - entry.Length);

    /// <summary>Everything that reaches the video, without the memory of where the edges were.</summary>
    private static SequenceAssembly Shown(SequenceAssembly assembly) => assembly with { Segments = [.. assembly.Segments.Select(entry => entry with { Rest = null })] };

    /// <summary>Whatever the gestures, what comes out of them is looked at here: two captions of a segment are never on screen together, nor the same word in two.</summary>
    private static SequenceAssembly Apply(SequenceAssembly assembly, params AssemblyOperation[] operations)
    {
        var made = SequenceAssembler.Apply(assembly, operations, true, new Dictionary<int, AssemblySegment>(),
            operations.Index().Where(step => step.Item is WordCaptions or TrimSegment { Words: not null }).ToDictionary(step => step.Index, _ => Words),
            recordingSeconds: Recording, pinned: new Dictionary<Guid, AssemblyTranscript> { [Words.RevisionId] = Words });
        foreach (var captions in made.Segments.Select(entry => entry.Input.Captions))
        {
            foreach (var (one, next) in captions.Zip(captions.Skip(1)))
                if (next.StartSeconds < one.EndSeconds - 1e-9m)
                    Assert.Fail($"«{one.Text}» {one.StartSeconds:0.###}–{one.EndSeconds:0.###} e «{next.Text}» {next.StartSeconds:0.###}–{next.EndSeconds:0.###} se cruzam, depois de {string.Join("; ", operations.Select(step => step.ToString()))}");
            var said = captions.SelectMany(cue => cue.Words ?? []).Select(word => word.Index).ToArray();
            Assert.Equal(said.Distinct(), said);
        }
        return made;
    }

    private static string Refused(SequenceAssembly assembly, AssemblyOperation operation) => Assert.Throws<AssemblyOperationException>(() => Apply(assembly, operation)).Message;

    private static AssemblyTranscript Transcript()
    {
        var random = new Random(77);
        var words = new List<AssemblyWord>();
        for (var at = .4m; at < 59.4m;)
        {
            var length = random.Next(8, 60) / 100m;
            words.Add(new(words.Count, at, at + length, $" palavra{words.Count}{(random.Next(6) == 0 ? "." : "")}"));
            // Words of a transcript can overlap by a few hundredths.
            at += length + (random.Next(8) == 0 ? random.Next(80, 180) / 100m : random.Next(-2, 9) / 100m);
        }
        return new(Guid.Parse("33333333-3333-4333-8333-333333333333"), "hash", words);
    }

    /// <summary>A cut of the recording with another one after it, both with what a person puts in them.</summary>
    /// <param name="rough">Its edges fall between two frames, as those of a saved cut do.</param>
    private static SequenceAssembly Piece(Random random, bool rough)
    {
        var start = random.Next(0, 900) / 30m + (rough ? random.Next(0, 33) / 1000m : 0);
        var entry = Entry(start, start + random.Next(40, 420) / 30m + (rough ? random.Next(0, 33) / 1000m : 0));
        return new(entry.EndFrame + 60, SequenceAssembler.DefaultTracks, [entry, Other(entry.EndFrame)]);
    }

    private static SequenceAssembly Prepare(SequenceAssembly assembly, Random random, out string made)
    {
        var done = new List<string>();
        for (var count = random.Next(2, 9); count > 0; count--)
        {
            var entry = assembly.Segments.First(segment => segment.Input.Id == Id);
            var cues = entry.Input.Captions;
            var (before, after) = Room(entry);
            var length = entry.Length;
            AssemblyOperation? operation = random.Next(14) switch
            {
                0 or 1 => new WordCaptions(Id, Words.RevisionId, Words.ContentHash, random.Next(1, 6), Position: random.Next(2) == 0 ? new(500, 1500) : null, EndAtSentence: random.Next(3) == 0 ? true : null),
                2 => new SetFade(Id, random.Next(2) == 0 ? "video" : "audio", random.NextInt64(Math.Min(20, length / 2) + 1), random.NextInt64(Math.Min(20, length / 2) + 1)),
                3 => new SetVideoFinish(Id, new(Transition: length >= 10 && random.Next(2) == 0 ? new("dissolve", 10) : null, Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(0, 0), new(random.NextInt64(1, Math.Max(2, length)), 50)] })),
                4 => new SetVideoFinish(Id, new(Framing: new([new(0, .2, .5), new(random.NextInt64(1, Math.Max(2, length)), .7, .4)], .6))),
                5 when length > 30 => new ZoomSegment(Id, "progressive", entry.StartFrame + random.NextInt64(1, 10), null, new(.5, .5, .4, .4), 1.2, 8, null),
                6 when cues.Count > 0 => new PutCaption(Id, cues[random.Next(cues.Count)].Id, null, null, "corrigido à mão"),
                7 when cues.Count > 0 => new LayoutCaption(Id, cues[random.Next(cues.Count)].Id, null, new(300, 700)),
                8 when cues.Count > 0 => new DeleteCaption(Id, cues[random.Next(cues.Count)].Id),
                9 when length > 4 => new TrimSegment(Id, random.NextInt64(length / 3), length - random.NextInt64(length / 3), null, "close"),
                10 when before + after > 0 => new ExtendSegment(Id, random.NextInt64(Math.Min(before, 60) + 1), random.NextInt64(Math.Min(after, 60) + 1), "ripple"),
                12 when cues.Count > 0 => new PutCaption(Id, cues[random.Next(cues.Count)].Id, null, null, "certo"),
                13 when cues.Count > 0 => Timed(cues, random.Next(cues.Count), length),
                11 when length > 4 => new SplitSegment(Id, Guid.NewGuid(), entry.StartFrame + random.NextInt64(length / 2, length)),
                _ => null
            };
            if (operation is null or ExtendSegment { StartFrames: 0, EndFrames: 0 }) continue;
            try { assembly = Apply(assembly, operation); done.Add(operation.ToString()); }
            // A zoom over another movement, a caption where nobody speaks, or times that leave a word of it out: the draw goes on without it.
            catch (AssemblyOperationException error) when (operation is ZoomSegment or WordCaptions or PutCaption { FromFrame: not null }) { _ = error; }
        }
        made = string.Join("; ", done);
        return assembly;

        // A caption that somebody holds on screen for all the time that its neighbours leave.
        static PutCaption? Timed(IReadOnlyList<SequenceCaption> cues, int index, long length)
        {
            var from = index == 0 ? 0 : (long)decimal.Ceiling(cues[index - 1].EndSeconds * 30);
            var to = index == cues.Count - 1 ? length : (long)decimal.Floor(cues[index + 1].StartSeconds * 30);
            return to > from ? new(Id, cues[index].Id, from, to, cues[index].Text) : null;
        }
    }

    private static void Same(SequenceAssembly expected, SequenceAssembly actual, string what)
    {
        var (one, other) = (Text(expected), Text(actual));
        if (one == other) return;
        var at = one.Zip(other).TakeWhile(pair => pair.First == pair.Second).Count();
        Assert.Fail($"{what}\n{one[Math.Max(0, at - 300)..Math.Min(one.Length, at + 200)]}\n---\n{other[Math.Max(0, at - 300)..Math.Min(other.Length, at + 200)]}");

        // A third of a second recurs: the 27th digit depends on the way, and no frame or sample does.
        static string Text(SequenceAssembly assembly) => Rounded(JsonSerializer.SerializeToNode(assembly, Json)!)!.ToJsonString();
        static JsonNode? Rounded(JsonNode? node) => node switch
        {
            JsonObject item => new JsonObject(item.Select(pair => KeyValuePair.Create(pair.Key, Rounded(pair.Value)))),
            JsonArray list => new JsonArray([.. list.Select(Rounded)]),
            JsonValue value when value.GetValueKind() == JsonValueKind.Number => JsonValue.Create(Math.Round(value.GetValue<JsonElement>().GetDouble(), 9)),
            _ => node?.DeepClone()
        };
    }
}
