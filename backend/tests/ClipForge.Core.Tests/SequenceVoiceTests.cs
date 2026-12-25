using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceVoiceTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "source.mp4", "hash", 0, 4_000_000,
        [new(0, "video", new(1, 15_360), 0, 61_440, null), new(1, "audio", new(1, 48_000), 0, 192_000, 48_000)]);

    [Fact]
    public void WithoutATreatmentTheSettingsKeepTheirBytes()
    {
        // The strings are those of 24/12/2026, before the voice existed.
        Assert.Equal("""{"keys":{"gain":[{"frame":0,"value":-3,"curve":"linear"}]}}""", JsonSerializer.Serialize(
            new AudioFinish(new Dictionary<string, FinishKey[]> { ["gain"] = [new(0, -3)] }), Json));
        const string mix = """{"gain":-6,"pan":0.5,"muted":false}""";
        Assert.Equal(mix, JsonSerializer.Serialize(JsonSerializer.Deserialize<TrackMix>(mix, Json), Json));
        Assert.Equal("""{"noise":60,"deEss":30}""", JsonSerializer.Serialize(new VoiceFinish(Noise: 60, DeEss: 30), Json));
    }

    [Fact]
    public void ASplitKeepsTheTreatmentOfBothHalvesAndTheDocumentGoesToTheFinishVersion()
    {
        var entry = Entry();
        var voice = new VoiceFinish(LowCut: 40, Compress: 50);
        var right = Guid.NewGuid();
        var plan = Apply(entry, new SetAudioFinish(entry.Input.Id, new(Voice: voice)), new SplitSegment(entry.Input.Id, right, 30));
        Assert.All(plan.Segments, segment => Assert.Equal(voice, segment.AudioFinish!.Settings.Voice));
        var document = SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", Source, []), "Teste", plan);
        Assert.Equal(3, document.Version);
        Assert.Equal(voice, JsonSerializer.Deserialize<SequenceDocument>(JsonSerializer.Serialize(document, Json), Json)!
            .Assembly!.Segments[1].AudioFinish!.Settings.Voice);
    }

    [Fact]
    public void TheSegmentWinsOverTheTrackAndAnEmptyTreatmentTurnsItOff()
    {
        var track = new TrackMix(Voice: new(Noise: 50));
        var own = new VoiceFinish(Clarity: 20);
        Assert.Null(SequenceVoice.Of(null, null));
        Assert.Null(SequenceVoice.Of(new(), new()));
        Assert.Equal(track.Voice, SequenceVoice.Of(null, track));
        Assert.Equal(track.Voice, SequenceVoice.Of(new(new Dictionary<string, FinishKey[]> { ["gain"] = [new(0, 1)] }), track));
        Assert.Equal(own, SequenceVoice.Of(new(Voice: own), track));
        Assert.Null(SequenceVoice.Of(new(Voice: new()), track));
        Assert.Equal("""{"keys":null,"voice":{}}""", JsonSerializer.Serialize(new AudioFinish(Voice: new()), Json));
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-1)]
    [InlineData(101)]
    public void AStrengthOutsideTheLimitsIsRefusedByName(int value)
    {
        (VoiceFinish Voice, string Name)[] parts =
        [
            (new(LowCut: value), "lowCut"), (new(Noise: value), "noise"), (new(Body: value), "body"),
            (new(Clarity: value), "clarity"), (new(DeEss: value), "deEss"), (new(Compress: value), "compress")
        ];
        var entry = Entry();
        foreach (var (voice, name) in parts)
        {
            var segment = Assert.Throws<AssemblyOperationException>(() => Apply(entry, new SetAudioFinish(entry.Input.Id, new(Voice: voice))));
            var track = Assert.Throws<AssemblyOperationException>(() => Apply(entry, new SetTrackMix("audio", new(Voice: voice))));
            Assert.Contains($"({name})", segment.Message);
            Assert.Contains("de 1 a 100", segment.Message);
            Assert.Equal(segment.Message, track.Message);
        }
    }

    [Fact]
    public void TheCleanerTakesThePlaceOfTheReductionAndGoesFromLeavingSomeOfThePlaceToAlmostNothing()
    {
        Assert.Equal("""{"clean":50}""", JsonSerializer.Serialize(new VoiceFinish(Clean: 50), Json));
        Assert.True(new VoiceFinish(Clean: 1).IsOn);
        Assert.Null(SequenceVoice.Resolve(new(Noise: 50)).CleanDb);
        // The two versions that were heard: at most 12 dB, and no limit.
        Assert.Equal(12, SequenceVoice.Resolve(new(Clean: 50)).CleanDb!.Value, 1e-9);
        Assert.Equal(100, SequenceVoice.Resolve(new(Clean: 100)).CleanDb);
        for (var strength = 2; strength <= 100; strength++)
            Assert.True(SequenceVoice.Resolve(new(Clean: strength)).CleanDb > SequenceVoice.Resolve(new(Clean: strength - 1)).CleanDb);

        var entry = Entry();
        foreach (var (voice, words) in new[] { (new VoiceFinish(Clean: 0), "(clean)"), (new(Clean: 101), "de 1 a 100"), (new(Noise: 40, Clean: 40), "Escolha um jeito só") })
        {
            Assert.Contains(words, Assert.Throws<AssemblyOperationException>(() => Apply(entry, new SetAudioFinish(entry.Input.Id, new(Voice: voice)))).Message);
            Assert.Contains(words, Assert.Throws<AssemblyOperationException>(() => Apply(entry, new SetTrackMix("audio", new(Voice: voice)))).Message);
        }
        // One on the track and the other on a segment is a choice, not a sum: the segment wins whole.
        Apply(entry, new SetTrackMix("audio", new(Voice: new(Noise: 40))), new SetAudioFinish(entry.Input.Id, new(Voice: new(Clean: 40))));
    }

    [Fact]
    public void EachPartIsOffByItselfAndGrowsWithItsStrength()
    {
        Assert.Equal(new VoiceTreatment(null, null, null, null, null, null), SequenceVoice.Resolve(new()));
        var previous = SequenceVoice.Resolve(All(1));
        for (var strength = 2; strength <= 100; strength++)
        {
            var next = SequenceVoice.Resolve(All(strength));
            Assert.True(next.LowCutHz > previous.LowCutHz && next.NoiseReductionDb > previous.NoiseReductionDb &&
                next.BodyDb > previous.BodyDb && next.Clarity!.PresenceDb > previous.Clarity!.PresenceDb &&
                next.Clarity.BoxDb < previous.Clarity.BoxDb && next.Clarity.AirDb > previous.Clarity.AirDb &&
                next.DeEss > previous.DeEss && next.CompressRatio > previous.CompressRatio);
            previous = next;
        }
        Assert.All(SequenceVoice.Presets.Values, preset => { SequenceVoice.Validate(preset); Assert.True(preset.IsOn); });
    }

    private static VoiceFinish All(int strength) => new(strength, strength, strength, strength, strength, strength);

    private static AssemblySegment Entry() =>
        SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "Fonte", 0, 4, null, []), 0, true, false);

    private static SequenceAssembly Apply(AssemblySegment entry, params AssemblyOperation[] commands) =>
        SequenceAssembler.Apply(new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]), commands, true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
}
