using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

/// <summary>The voice in the clip in one request, and in the operation that changes a segment that was already cut.</summary>
public sealed class SequenceMontageVoiceTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "rua.mp4", new string('a', 64), 0, 20_000_000,
        [new(0, "video", new(1, 90_000), 0, 1_800_000, null), new(1, "audio", new(1, 48_000), 0, 960_000, 48_000)]);
    private static readonly MontageContext Context = new(Guid.NewGuid(), Source, 1920, 1080, null);
    private static readonly VoiceFinish Wind = SequenceVoice.Presets["wind"];

    private static ClipMontage Montage(params MontageSegment[] segments) => new(SequenceMontage.Contract, 1,
        Guid.Parse("4ac2a75c-6c65-44d2-9a4c-0a5f4be6a111"), null, "Clipe", null, null, segments, null, null, null);

    private static MontageSegment Piece(decimal start, decimal end, VoiceFinish? voice = null, MontageSegmentVolume? volume = null) =>
        new(null, start, end, null, null, null, volume, voice);

    [Fact]
    public void TheMontageAndTheOperationsWriteTheSameDocument()
    {
        var montage = Montage(Piece(0, 2), Piece(4, 5, new(Noise: 20), new(-3, null, null, null)), Piece(6, 7, new())) with
            { Voice = Wind, Volume = new(-2, null) };
        var result = SequenceMontage.Compile(montage, Context);
        var ids = result.Segments.Select(piece => piece.SegmentIds[0]).ToArray();

        var plain = SequenceMontage.Compile(Montage(Piece(0, 2), Piece(4, 5), Piece(6, 7)), Context).Document;
        var assembly = SequenceAssembler.Apply(plain.Assembly!,
        [
            new SetTrackMix("audio", new(-2, Voice: Wind)),
            new SetAudioFinish(ids[1], new(new Dictionary<string, FinishKey[]> { ["gain"] = [new(0, -3)] }, new(Noise: 20))),
            new SetAudioFinish(ids[2], new(Voice: new()))
        ], true, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), default);
        Assert.Equal(JsonSerializer.Serialize(SequenceAssembler.Project(plain, "Clipe", assembly), Json), JsonSerializer.Serialize(result.Document, Json));

        var heard = result.Document.Assembly!.Segments
            .Select(segment => SequenceVoice.Of(segment.AudioFinish?.Settings, result.Document.Assembly.Tracks.Single(track => track.Id == "audio").Mix));
        Assert.Equal([Wind, new(Noise: 20), null], heard);
    }

    [Fact]
    public void WithoutAVoiceTheRequestAndTheDocumentKeepTheirBytes()
    {
        // The hash of a saved request covers this JSON: a new member in it would turn a repeated old request into a conflict.
        var montage = Montage(Piece(0, 2));
        Assert.DoesNotContain("voice", JsonSerializer.Serialize(montage, Json));
        var plain = JsonSerializer.Serialize(SequenceMontage.Compile(montage, Context).Document, Json);
        Assert.DoesNotContain("voice", plain);
        Assert.Equal(plain, JsonSerializer.Serialize(SequenceMontage.Compile(montage with { Voice = new() }, Context).Document, Json));
        Assert.DoesNotContain("preserveClock", JsonSerializer.Serialize<AssemblyOperation>(new SetAudioFinish(Guid.NewGuid(), new()), Json));
    }

    [Fact]
    public void AWrongStrengthIsReportedInItsFieldAndASilentPlaceSaysTheVoiceWasNotUsed()
    {
        var problems = Assert.Throws<MontageException>(() => SequenceMontage.Compile(
            Montage(Piece(0, 1, new(DeEss: 0))) with { Voice = new(Noise: 101) }, Context)).Problems;
        Assert.Equal(["segments[0].voice", "voice"], problems.Select(problem => problem.Field).Order());
        Assert.Contains(problems, problem => problem.Message.Contains("deEss"));

        var muted = SequenceMontage.Compile(Montage(Piece(0, 1, Wind, new(null, true, null, null))), Context);
        Assert.Equal(("voice-without-sound", "segments[0].voice"), (Assert.Single(muted.Notes).Code, muted.Notes[0].Field));
        var silent = SequenceMontage.Compile(Montage(Piece(0, 1)) with { Voice = Wind }, Context with { Source = Source with { Streams = [Source.Streams[0]] } });
        Assert.Equal("voice", Assert.Single(silent.Notes).Field);
    }

    [Fact]
    public void ChangingTheVoiceOfATrimmedSegmentKeepsItsVolumeAnimation()
    {
        var keys = new Dictionary<string, FinishKey[]> { ["gain"] = [new(0, -12, "ease-in"), new(50, 0)] };
        var document = SequenceMontage.Compile(Montage(Piece(0, 2)), Context).Document;
        var id = document.Assembly!.Segments[0].Input.Id;
        SequenceAssembly Apply(params AssemblyOperation[] operations) => SequenceAssembler.Apply(document.Assembly!, operations, true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), default);
        AssemblyOperation[] cut = [new SetAudioFinish(id, new(keys)), new TrimSegment(id, 20, 40, null, "close")];

        var kept = Apply([.. cut, new SetAudioFinish(id, new(keys, Wind), PreserveClock: true)]).Segments[0].AudioFinish!;
        Assert.Equal((20L, Wind, 50L), (kept.Offset, kept.Settings.Voice, kept.Settings.Keys!["gain"][1].Frame));
        // Without the clock the keys are read in the segment itself, as they always were.
        Assert.Throws<AssemblyOperationException>(() => Apply([.. cut, new SetAudioFinish(id, new(keys, Wind))]));
        Assert.Throws<AssemblyOperationException>(() => Apply(new SetAudioFinish(id, new(keys), PreserveClock: true)));
    }
}
