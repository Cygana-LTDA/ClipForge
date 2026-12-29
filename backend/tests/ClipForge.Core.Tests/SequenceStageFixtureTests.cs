using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Animation;
using ClipForge.Core.Audio;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

/// <summary>
/// The stage of Edição plays the edited video with its own copy of this arithmetic (frontend/src/sequence/stage). Fixtures/sequence-stage.json holds both to
/// the same numbers, and frontend/tests/sequenceStage.test.ts reads it too. The part that lives in the API is in SequenceStageLayoutTests.cs.
/// </summary>
public sealed class SequenceStageFixtureTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly JsonObject Fixture = JsonNode.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Fixtures", "sequence-stage.json")))!.AsObject();

    private static IEnumerable<JsonNode> Cases(string section) => Fixture[section]!.AsArray().Select(item => item!);
    private static T Read<T>(JsonNode? node) => node!.Deserialize<T>(Json)!;

    [Fact]
    public void AControlHasTheValueThatTheStageShows() => Assert.All(Cases("values"), item =>
    {
        var name = Read<string>(item["parameter"]);
        var at = SequenceLive.Sampler(Read<VideoFinish>(item["finish"]), name, SequenceFinishing.Video[name].Default);
        Close(Read<double[]>(item["values"]), Read<long[]>(item["clocks"]).Select(at), 1e-5);
    });

    [Fact]
    public void ATitleIsWhereTheStageWritesIt() => Assert.All(Cases("titles"), item =>
    {
        var title = Read<TimedTitle>(item["title"]);
        Close(Read<double[][]>(item["places"]).SelectMany(place => place),
            Read<long[]>(item["frames"]).SelectMany(frame => new[] { title.PlaceAt(frame).X, title.PlaceAt(frame).Y, title.OpacityAt(frame) }), 1e-5);
    });

    [Fact]
    public void AWordIsLitInTheSameFrames() => Assert.All(Cases("cues"), item =>
        Assert.Equal(Read<long[][]>(item["words"]), SequenceWordCaptions.Highlights(Read<SequenceCaption>(item["cue"]), Read<long>(item["from"]), Read<long>(item["to"]))
            .Select(word => new[] { word.FirstPiece, word.Pieces, word.From, word.To })));

    [Fact]
    public void TheMusicIsAsLoud() => Assert.All(Cases("music"), item =>
    {
        const int rate = 48_000;
        var music = item["music"]!;
        long Samples(string name) => Read<long>(music[name]) * rate / 30;
        var period = (long)((Read<double>(item["trackSeconds"]) - Read<double>(music["fromSeconds"])) * rate);
        var volume = new MusicVolume(Read<double>(music["gainDb"]), Read<double>(music["duckDb"]), Samples("startFrame"), Samples("endFrame") - Samples("startFrame"),
            Samples("fadeInFrames"), Samples("fadeOutFrames"), Read<bool>(music["loop"]) ? period : null);
        var speech = Read<double[][]>(item["speech"]).Select(region => new AnimationSpeechRegion(region[0], region[1])).ToArray();
        Close(Read<double[]>(item["gains"]), Read<double[]>(item["seconds"]).Select(seconds =>
        {
            var gain = new float[1];
            MusicGain.Fill(volume, speech, (long)Math.Round(seconds * rate), gain);
            return (double)gain[0];
        }), 1e-4);
    });

    private static void Close(IEnumerable<double> expected, IEnumerable<double> actual, double tolerance)
    {
        var (told, found) = (expected.ToArray(), actual.ToArray());
        Assert.Equal(told.Length, found.Length);
        Assert.All(told.Index(), item => Assert.True(Math.Abs(item.Item - found[item.Index]) <= tolerance, $"{item.Index}: {item.Item} ≠ {found[item.Index]}"));
    }
}
