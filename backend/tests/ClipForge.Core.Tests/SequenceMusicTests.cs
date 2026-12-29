using System.Text.Json;
using ClipForge.Core.Animation;
using ClipForge.Core.Audio;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceMusicTests
{
    private const int Frame = 1600;
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "source.mp4", "hash", 0, 20_000_000,
        [new(0, "video", new(1, 15_360), 0, 307_200, null), new(1, "audio", new(1, 48_000), 0, 960_000, 48_000)]);
    private static readonly SequenceMusicAsset Song = new("song", new(new string('a', 64), "wav", 1, 10 * 48_000, -14),
        new("Tom", "Teste", "Uso de teste", "Sintético", new(2026, 12, 24), null, null, null, []));
    // Two groups of words: 1.0–1.9 s, whose gaps are too short for the music to come back, and 6.0–6.5 s.
    private static readonly AssemblyTranscript Words = new(Guid.NewGuid(), "words",
        [new(0, 1, 1.4m, "um"), new(1, 1.5m, 1.9m, "dois"), new(2, 6, 6.5m, "três")]);
    private static readonly PutMusic Bed = new(Song.Id, 0, 240, -12, DuckDb: 12);

    [Fact]
    public void TheMusicIsKeptWholeAndADocumentWithoutItKeepsItsBytes()
    {
        var plain = State(Entry(0, 8, 0));
        var after = Apply(plain, Bed with { FromSeconds = 1.5m, FadeInFrames = 15, FadeOutFrames = 30 });
        Assert.Equal(new MusicBed(Song.Id, 0, 240, 1.5m, -12, 15, 30, 12), after.Music);
        var document = Project(after);
        Assert.Equal(3, document.Version);
        var track = document.Tracks[^1];
        Assert.Equal((SequenceMusic.TrackId, "music", "frame"), (track.Id, track.Kind, track.Unit));
        Assert.Equal((0L, 240L, Song.Id), (track.Items[0].Start, track.Items[0].End, track.Items[0].AssetId));
        Assert.Equal(after.Music, JsonSerializer.Deserialize<SequenceDocument>(JsonSerializer.Serialize(document, Json), Json)!.Assembly!.Music);

        var removed = Project(Apply(after, new DeleteMusic()));
        Assert.Equal(JsonSerializer.Serialize(Project(plain), Json), JsonSerializer.Serialize(removed, Json));
        Assert.DoesNotContain("music", JsonSerializer.Serialize(removed, Json), StringComparison.OrdinalIgnoreCase);
        // What was not asked for is not written as if it had been chosen.
        var single = JsonSerializer.Serialize(Apply(plain, Bed with { DuckDb = null }).Music, Json);
        Assert.DoesNotContain("duckDb", single);
        Assert.DoesNotContain("loop", single);
        Assert.IsType<PutMusic>(JsonSerializer.Deserialize<AssemblyOperation>("""{"op":"put-music","assetId":"song","startFrame":0,"endFrame":9,"gainDb":-3}""", Json));
        Assert.Throws<JsonException>(() => JsonSerializer.Deserialize<AssemblyOperation>("""{"op":"put-music","assetId":"song","startFrame":0,"endFrame":9}""", Json));
    }

    [Fact]
    public void TheReductionFollowsTheWordsAndGoesAlongWithTheSegment()
    {
        var entry = Entry(0, 8, 0);
        var basis = Apply(State(entry), Bed);
        Assert.Equal([(1, 1.9), (6, 6.5)], Speech(basis));
        // Cutting in the middle of a word changes nothing that is heard, so nothing changes in the music.
        var right = Guid.NewGuid();
        var split = Apply(basis, new SplitSegment(entry.Input.Id, right, 36));
        Assert.Equal(Speech(basis), Speech(split));
        // The second half goes 60 frames later and its speech goes along.
        var moved = Apply(split, new MoveSegment(right, 96));
        Assert.Equal([(1, 1.2), (3.2, 3.9)], Speech(moved)[..2]);
        // What was trimmed away is not heard any more.
        Assert.Equal([(1, 1.9)], Speech(Apply(basis, new TrimSegment(entry.Input.Id, 0, 120, null, "close"))));
        Assert.Empty(Speech(Apply(basis, new SetTrackMix("audio", new(Muted: true)))));
        Assert.Empty(Speech(Apply(basis, Bed with { DuckDb = null })));
    }

    [Fact]
    public void TheCurveHasTheVolumeTheFadesAndTheDepthThatWereAsked()
    {
        var music = Apply(State(Entry(0, 8, 0)), Bed with { StartFrame = 15, FadeInFrames = 15, FadeOutFrames = 30 }).Music!;
        var speech = new AnimationSpeechRegion[] { new(2, 3), new(4, 4.5) };
        var gains = Curve(music, speech, 0, 240);
        double Db(double seconds) => 20 * Math.Log10(gains[(int)Math.Round(seconds * 48_000)]);
        Assert.Equal(0, gains[15 * Frame - 1]);
        Assert.Equal(0, gains[15 * Frame]);
        Assert.Equal(-12 - 6.02, Db(.75), 2);
        Assert.Equal(-12, Db(1.5), 3);
        Assert.Equal(-24, Db(2.5), 3);
        Assert.Equal(-24, Db(4.2), 3);
        Assert.Equal(-12, Db(3.5), 3);
        Assert.Equal(-12 - 6.02, Db(7.5), 2);
        // It is already down when the first word starts, and there is no step anywhere.
        Assert.Equal(-24, Db(2), 3);
        Assert.True(Enumerable.Range(1, gains.Length - 1).Max(i => Math.Abs(gains[i] - gains[i - 1])) < 1e-4);
        // A window is a piece of the whole, also when it starts inside a word or a ramp.
        foreach (var (from, to) in new[] { (58L, 60L), (75L, 118L), (200L, 240L) })
            Assert.Equal(gains[(int)(from * Frame)..(int)(to * Frame)], Curve(music, speech, from, to));
        Assert.All(Curve(music with { DuckDb = null }, speech, 60, 90), gain => Assert.Equal(Math.Pow(10, -.6), gain, 6));
    }

    [Fact]
    public void AShortTrackIsRefusedWithWhatIsMissingOrRepeatsWhenAsked()
    {
        var state = State(Entry(0, 20, 0), Entry(0, 20, 600));
        var error = Refused(state, Bed with { EndFrame = 420, FromSeconds = 2.5m });
        Assert.Contains("tem 7,5 s, o trecho pede 14,0 s e faltam 6,5 s", error.Message);
        Assert.Contains("loop", error.Message);
        Assert.Contains("o trecho pede 40,0 s", Refused(state, Bed with { EndFrame = 1200 }).Message);
        Assert.Equal(300, Apply(state, Bed with { EndFrame = 300 }).Music!.EndFrame);
        Refused(state, Bed with { EndFrame = 420, FromSeconds = 9.5m, Loop = true });

        var music = Apply(state, Bed with { EndFrame = 420, FromSeconds = 4, DuckDb = null, Loop = true }).Music!;
        var gains = Curve(music, [], 0, 420);
        // Six seconds each time: the wave touches zero where the track is joined to its own start, and nowhere else.
        var silent = Enumerable.Range(0, gains.Length).Where(i => gains[i] == 0).ToArray();
        Assert.Equal([6 * 48_000, 12 * 48_000], silent);
        Assert.Equal(Math.Pow(10, -.6), gains[6 * 48_000 + 240], 6);
        Assert.Equal(Math.Pow(10, -.6), gains[6 * 48_000 - 240], 6);
    }

    [Fact]
    public void WithoutATranscriptOnlyTheAutomaticReductionIsRefused()
    {
        var mute = Entry(0, 4, 0, pinned: false);
        var error = Refused(State(mute), Bed with { EndFrame = 120 });
        Assert.Contains("Fala da rua", error.Message);
        Assert.Contains("gainDb", error.Message);
        Assert.Null(Apply(State(mute), Bed with { EndFrame = 120, DuckDb = null }).Music!.DuckDb);
        // Nobody hears it, or the music is not there: there is nothing to follow.
        Apply(State(mute), new SetTrackMix("audio", new(Muted: true)), Bed with { EndFrame = 120 });
        Apply(State(mute, Entry(0, 4, 120)), Bed with { StartFrame = 120, EndFrame = 240 });
        // The order inside the batch does not matter: the words arrive after the music.
        Apply(State(mute), Bed with { EndFrame = 120 }, new WordCaptions(mute.Input.Id, Words.RevisionId, Words.ContentHash, 3));
    }

    [Fact]
    public void ACutBeforeTheEndTakesTheEndOfTheMusicAlongAndNeverLeavesItOutside()
    {
        var entry = Entry(0, 8, 0);
        var whole = Apply(State(entry), Bed with { FadeOutFrames = 30 });
        var shorter = Apply(whole, new TrimSegment(entry.Input.Id, 0, 120, null, "close"));
        Assert.Equal((120L, 120L, 30L), (shorter.DurationFrames, shorter.Music!.EndFrame, shorter.Music.FadeOutFrames));
        // Music that stopped before the end has a place somebody chose.
        var part = Apply(State(entry), Bed with { EndFrame = 200 });
        Assert.Equal(200, Apply(part, new TrimSegment(entry.Input.Id, 0, 210, null, "close")).Music!.EndFrame);
        Assert.Contains("caber na sequência", Refused(part, new TrimSegment(entry.Input.Id, 0, 120, null, "close")).Message);
        Assert.Contains("suaves", Refused(whole, new TrimSegment(entry.Input.Id, 0, 20, null, "close")).Message);
        Assert.Equal(1, Assert.Throws<AssemblyOperationException>(() => Apply(State(entry), new SetCaptions(entry.Input.Id, false), Bed with { EndFrame = 241 })).Index);
    }

    [Fact]
    public void RefusesWhatIsOutsideTheLimitsOrIsNotInTheCatalog()
    {
        var state = State(Entry(0, 8, 0));
        PutMusic[] invalid = [Bed with { AssetId = "other" }, Bed with { StartFrame = -1 }, Bed with { EndFrame = 0 }, Bed with { GainDb = 13 },
            Bed with { GainDb = double.NaN }, Bed with { DuckDb = 0 }, Bed with { DuckDb = -12 }, Bed with { DuckDb = 41 }, Bed with { FromSeconds = -1 },
            Bed with { FromSeconds = 10 }, Bed with { FadeInFrames = -1 }, Bed with { FadeInFrames = 200, FadeOutFrames = 41 },
            Bed with { FadeInFrames = long.MaxValue, FadeOutFrames = long.MaxValue }];
        foreach (var operation in invalid) Refused(state, operation);
        Refused(state, new DeleteMusic());
        Assert.Contains("acervo", Assert.Throws<AssemblyOperationException>(() => SequenceAssembler.Apply(state, [Bed], true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>())).Message);
    }

    [Fact]
    public void InALongVideoOnlyTheSpeechNearbyIsLookedAtAndTheCurveIsTheSame()
    {
        // Words that leave the music no time to come back to its volume, for ten minutes.
        var speech = Enumerable.Range(0, 1200).Select(i => new AnimationSpeechRegion(i * .5, i * .5 + (i % 2 == 0 ? .2 : .02))).ToArray();
        var gains = Curve(new(Song.Id, 0, 18_000, 0, 0, 0, 0, 12), speech, 17_900, 17_930);
        var depth = 1 - Math.Pow(10, -.6);
        for (var i = 0; i < gains.Length; i += 37)
            Assert.Equal(1 - depth * (1 - AnimationDucking.GainAt((17_900d * Frame + i) / 48_000, speech)) / .75, gains[i], 1e-6);
    }

    private static (double, double)[] Speech(SequenceAssembly assembly) =>
        SequenceMusic.Speech(assembly, new Dictionary<Guid, AssemblyTranscript> { [Words.RevisionId] = Words })
            .Select(region => (Math.Round(region.StartSeconds, 6), Math.Round(region.EndSeconds, 6))).ToArray();

    private static float[] Curve(MusicBed music, IReadOnlyList<AnimationSpeechRegion> speech, long from, long to)
    {
        var gains = new float[(to - from) * Frame];
        SequenceMusic.Gain(music, Song.Media.Samples, speech, from * Frame, gains);
        return gains;
    }

    private static AssemblySegment Entry(decimal from, decimal to, long frame, bool pinned = true) =>
        SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "Fala da rua", from, to,
            pinned ? new(Words.RevisionId, Words.ContentHash, null, null, null) : null, []), frame, true, true);

    private static SequenceAssembly State(params AssemblySegment[] segments) =>
        new(segments.Max(segment => segment.EndFrame), SequenceAssembler.DefaultTracks, segments);

    private static AssemblyOperationException Refused(SequenceAssembly basis, params AssemblyOperation[] commands) =>
        Assert.Throws<AssemblyOperationException>(() => Apply(basis, commands));

    private static SequenceAssembly Apply(SequenceAssembly basis, params AssemblyOperation[] commands) =>
        SequenceAssembler.Apply(basis, commands, true, new Dictionary<int, AssemblySegment>(),
            Enumerable.Range(0, commands.Length).ToDictionary(i => i, _ => Words),
            musicAssets: Enumerable.Range(0, commands.Length).ToDictionary(i => i, _ => Song));

    private static SequenceDocument Project(SequenceAssembly assembly) =>
        SequenceAssembler.Project(SequenceProjection.Build(Source.ProjectId, "Teste", Source, []), "Teste", assembly);
}
