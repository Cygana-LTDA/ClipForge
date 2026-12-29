using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>What the stage of Edição places on the screen is where the render graph places it: Fixtures/sequence-stage.json of the Core tests, which
/// frontend/tests/sequenceStage.test.ts reads too.</summary>
public sealed class SequenceStageLayoutTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly JsonObject Fixture = JsonNode.Parse(File.ReadAllText(RepositoryRoot.PathOf("backend", "tests", "ClipForge.Core.Tests", "Fixtures", "sequence-stage.json")))!.AsObject();
    private static string Arial => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Fonts), "arialbd.ttf");

    private static IEnumerable<JsonNode> Cases(string section) => Fixture[section]!.AsArray().Select(item => item!);
    private static T Read<T>(JsonNode? node) => node!.Deserialize<T>(Json)!;

    [Fact]
    public void ThePictureMovesToTheSamePlace() => Assert.All(Cases("corners"), item =>
    {
        var finish = Read<VideoFinish>(item["finish"]);
        var screen = Read<int[]>(item["screen"]);
        var now = SequenceFinishing.Geometry.ToDictionary(name => name, name => SequenceLive.Sampler(finish, name, SequenceFinishing.Video[name].Default));
        Assert.All(Read<long[]>(item["clocks"]).Zip(Read<double[][]>(item["corners"])), pair =>
            Close(pair.Second, SequenceRenderPlan.Corners(screen[0], screen[1], now, pair.First), 1e-3));
    });

    [Fact]
    public void TheLettersHaveTheWidthThatThePageMeasured()
    {
        if (!File.Exists(Arial)) return;
        var metrics = FontMetrics.Load(Arial)!;
        Assert.All(Read<Dictionary<string, double>>(Fixture["letters"]), letter => Assert.Equal(letter.Value, metrics.Width(letter.Key, 1, 0)!.Value, 1e-5));
    }

    [Fact]
    public void TheCaptionWithALitWordHasTheSameLinesAndRoom()
    {
        if (!File.Exists(Arial)) return;
        Assert.All(Cases("captions"), item =>
        {
            var spoken = Fixture["cues"]![Read<int>(item["cue"])]!;
            var cue = Read<SequenceCaption>(spoken["cue"]);
            var words = SequenceWordCaptions.Highlights(cue, Read<long>(spoken["from"]), Read<long>(spoken["to"]));
            var highlight = Read<CaptionHighlight>(item["highlight"]);
            var layer = new SequenceWordLayer(words, highlight.Color, highlight.Scale, FontMetrics.Load(Arial), Read<int>(item["size"]), Read<double>(item["tracking"]), false, null, false)
            {
                Box = highlight.Box, Edge = Read<double>(item["edge"]), Alone = words.Count == 1, MaxWidth = Read<double>(item["widest"])
            }.For(cue.Text);
            var pieces = SequenceWordCaptions.Pieces(cue.Text).ToArray();
            var lines = layer.Lines([pieces]);
            Assert.Equal(Read<string[]>(item["lines"]), lines.Select(line => string.Join(' ', line)));
            var first = 0;
            foreach (var (index, line) in lines.Index())
            {
                Close(Read<double[][]>(item["gaps"])[index], layer.Gaps(line, first).SkipLast(1), 1e-2);
                if (highlight.Box is not null) Close([Read<double[]>(item["ends"])[index]], [layer.EndRoom(line, first)], 1e-2);
                first += line.Length;
            }
            if (item["lineHeight"] is { } height) Close([Read<double>(height)], [layer.LineHeight], 1e-2);
            Assert.All(item["lit"]!.AsArray(), lit =>
            {
                var word = words[Read<int>(lit!["word"])];
                var run = string.Join(' ', pieces[word.FirstPiece..(word.FirstPiece + word.Pieces)]);
                var frame = Read<long>(lit["frame"]);
                var now = highlight.Box is { } box && frame < box.MoveFrames ? layer with { Frame = frame } : layer;
                var scale = now.ScaleNow(run);
                Close([Read<double>(lit["scale"])], [scale], 1e-4);
                if (highlight.Box is not null) Close([Read<double>(lit["halfWidth"]), Read<double>(lit["halfHeight"])], [scale * layer.HalfWidth(run), scale * layer.HalfHeight], 1e-2);
            });
        });
    }

    private static void Close(IEnumerable<double> expected, IEnumerable<double> actual, double tolerance)
    {
        var (told, found) = (expected.ToArray(), actual.ToArray());
        Assert.Equal(told.Length, found.Length);
        Assert.All(told.Index(), item => Assert.True(Math.Abs(item.Item - found[item.Index]) <= tolerance, $"{item.Index}: {item.Item} ≠ {found[item.Index]}"));
    }
}
