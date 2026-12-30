using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

/// <summary>
/// What each gesture of the timeline does, in Fixtures/gestures.json. The screen shows a gesture before this code answers, with its own account of it
/// (frontend/src/sequence/base/projectOperations.ts), and frontend/tests/projectOperations.test.ts reads the same results.
/// </summary>
public sealed class SequenceGestureFixtureTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { AllowOutOfOrderMetadataProperties = true };
    private static readonly JsonObject Fixture = JsonNode.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Fixtures", "gestures.json")))!.AsObject();

    public static TheoryData<string> Cases => [.. Fixture["cases"]!.AsArray().Select(item => item!["name"]!.GetValue<string>())];

    [Theory]
    [MemberData(nameof(Cases))]
    public void TheGestureDoesWhatTheScreenShows(string name)
    {
        var item = Fixture["cases"]!.AsArray().Single(item => item!["name"]!.GetValue<string>() == name)!;
        var document = Fixture["document"]!.Deserialize<SequenceDocument>(Json)!;
        // Blocks of words, in the last segment of this case only: without a transcript they could not be stretched in the other ones.
        if (item["words"] is { } words)
        {
            var last = document.Assembly!.Segments[^1];
            var captions = words["captions"]!.Deserialize<SequenceCaption[]>(Json)!;
            document = document with { Assembly = document.Assembly with { Segments = [.. document.Assembly.Segments.SkipLast(1), last with { Input = last.Input with { Captions = captions } }] } };
        }
        var result = Summary(Apply(document, item["operations"]!.Deserialize<AssemblyOperation[]>(Json)!));
        Assert.True(JsonNode.DeepEquals(item["result"], result), result.ToJsonString());
    }

    /// <summary>The screen refuses a gesture that needs more than this, and the API the whole request.</summary>
    [Fact]
    public void TheScreenKnowsHowManyOperationsAVersionTakes() => Assert.Equal(SequenceAssembler.MaxOperations, Fixture["maxOperations"]!.GetValue<int>());

    private static SequenceDocument Apply(SequenceDocument document, AssemblyOperation[] operations)
    {
        var basis = document.Assembly! with { Broll = document.Broll?.Items, Graphics = document.Graphics?.Items };
        var assets = operations.Index().Where(step => step.Item is PutBroll)
            .ToDictionary(step => step.Index, step => basis.Broll!.Single(item => item.Id == ((PutBroll)step.Item).Id).Asset);
        var graphics = operations.Index().Where(step => step.Item is PutGraphics).ToDictionary(step => step.Index, step =>
        {
            var put = (PutGraphics)step.Item;
            return new SequenceGraphicsSource(put.AnimationProjectId, put.AnimationRevisionId, "hash", 30, 300, put.FromFrame, put.ToFrame, new(Guid.Empty, "hash", 1));
        });
        return SequenceAssembler.Project(document, document.Name, SequenceAssembler.Apply(basis, operations, true, new Dictionary<int, AssemblySegment>(),
            new Dictionary<int, AssemblyTranscript>(), visualAssets: assets, graphicsSources: graphics, recordingSeconds: document.Source.DurationMicroseconds / 1_000_000m,
            musicAssets: operations.Index().Where(step => step.Item is ExtendSegment or PutMusic).ToDictionary(step => step.Index, _ => new SequenceMusicAsset(basis.Music!.AssetId,
                new("hash", "wav", 1, 100 * 48_000, null), new("Tom", "Teste", "Uso de teste", "Sintético", new(2026, 12, 24), null, null, null, [])))));
    }

    private static JsonObject Summary(SequenceDocument document) => new()
    {
        ["durationFrames"] = document.DurationFrames,
        ["segments"] = Lines(document.Segments.Select(item => $"{item.Id} {item.StartFrame}-{item.EndFrame} {Milliseconds(item.SourceStartSeconds)}-{Milliseconds(item.SourceEndSeconds)}")),
        ["entries"] = Lines(document.Assembly!.Segments.Select(item => $"{item.Input.Id} {item.StartFrame} {Route(item.Video)} {Route(item.Audio)} {item.VideoFinish?.Offset ?? 0}")),
        ["items"] = Lines(document.Tracks.SelectMany(track => track.Items.Select(item => $"{track.Id} {item.Id} {item.Start}-{item.End}")))
    };
    private static JsonArray Lines(IEnumerable<string> lines) => [.. lines.Select(line => JsonValue.Create(line))];
    private static string Route(AssemblyRoute? route) => route is null ? "-" : $"{route.TrackId}({route.Fade?.InFrames ?? 0},{route.Fade?.OutFrames ?? 0})";
    private static long Milliseconds(decimal seconds) => (long)decimal.Round(seconds * 1000, MidpointRounding.AwayFromZero);
}
