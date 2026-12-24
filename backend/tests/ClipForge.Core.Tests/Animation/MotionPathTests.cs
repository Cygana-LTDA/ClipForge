using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// The C# half of the shared fixture animation/fixtures/paths/paths.json (the other half is animation/tests/path.test.ts).
/// Numbers are compared with ==, without tolerance: one bit of difference is one arithmetic out of order.
/// </summary>
public sealed class MotionPathTests
{
    private static readonly JsonElement Fixture =
        JsonDocument.Parse(AnimationFixtures.ReadText(AnimationFixtures.FullPath("paths", "paths.json"))).RootElement;

    [Theory]
    [InlineData("")]
    [InlineData("pt-BR")]
    public void Paths_have_the_expected_lengths_and_places(string culture) => In(culture, () =>
    {
        foreach (var item in Cases("paths"))
        {
            var name = item.GetProperty("name").GetString()!;
            var (path, issues) = MotionPath.Resolve(item.GetProperty("path"));
            Assert.True(path is not null, $"{name}: {string.Join("; ", issues)}");
            Same(item.GetProperty("total").GetDouble(), path.Total, name + " comprimento");
            var nodes = Numbers(item.GetProperty("nodes"));
            Assert.Equal(nodes.Length, path.Nodes.Count);
            for (var i = 0; i < nodes.Length; i++) Same(nodes[i], path.Nodes[i].Length, $"{name} nó {i}");
            var shares = Numbers(item.GetProperty("shares"));
            var places = item.GetProperty("places").EnumerateArray().Select(Numbers).ToArray();
            for (var i = 0; i < shares.Length; i++)
            {
                var (x, y) = path.At(shares[i] * path.Total);
                Same(places[i][0], x, $"{name} x em {shares[i]}");
                Same(places[i][1], y, $"{name} y em {shares[i]}");
            }
        }
    });

    [Theory]
    [InlineData("")]
    [InlineData("pt-BR")]
    public void Every_mistake_is_refused_with_its_reason_and_place(string culture) => In(culture, () =>
    {
        foreach (var item in Cases("invalid"))
        {
            var (path, issues) = MotionPath.Resolve(item.GetProperty("path"));
            Assert.Null(path);
            SameIssues(item, issues);
        }

        var huge = JsonDocument.Parse("""{ "nodes": [ { "x": 1e400, "y": 0 }, { "x": 1, "y": 1 } ] }""").RootElement;
        Assert.Equal(["number.not_finite /nodes/0/x"], Keys(MotionPath.Resolve(huge).Issues));
    });

    [Fact]
    public void A_point_of_the_progress_may_name_a_node()
    {
        foreach (var item in Cases("progress"))
        {
            var (track, issues) = MotionTrack.Resolve(item.GetProperty("track"), Timing(item));
            Assert.True(track is not null, string.Join("; ", issues));
            var frames = Numbers(item.GetProperty("frames"));
            var values = Numbers(item.GetProperty("values"));
            for (var i = 0; i < frames.Length; i++) Same(values[i], track.At(frames[i]), $"quadro {frames[i]}");
        }

        foreach (var item in Cases("invalidProgress"))
        {
            var (track, issues) = MotionTrack.Resolve(item.GetProperty("track"), Timing(item));
            Assert.Null(track);
            SameIssues(item, issues);
        }
    }

    /// <summary>A null path: the value does not walk along one.</summary>
    private static MotionTiming Timing(JsonElement item)
    {
        var written = item.GetProperty("path");
        if (written.ValueKind == JsonValueKind.Null) return new(60);
        var path = MotionPath.Resolve(written).Path;
        return path is null ? new(60, NodesUnknown: true) : new(60, NodeAt: path.NodeShare);
    }

    private static JsonElement[] Cases(string section)
    {
        var cases = Fixture.GetProperty(section).EnumerateArray().ToArray();
        Assert.NotEmpty(cases);
        return cases;
    }

    private static double[] Numbers(JsonElement list) => list.EnumerateArray().Select(number => number.GetDouble()).ToArray();

    private static IEnumerable<string> Keys(IEnumerable<MotionIssue> issues) => issues.Select(issue => $"{issue.Code} {issue.Path}").Order(StringComparer.Ordinal);

    private static void SameIssues(JsonElement item, IReadOnlyList<MotionIssue> issues)
    {
        Assert.Equal(item.GetProperty("issues").EnumerateArray().Select(issue => issue.GetString()!).Order(StringComparer.Ordinal), Keys(issues));
        Assert.All(issues, issue => Assert.InRange(issue.Message.Length, 21, 399));
    }

    private static void Same(double expected, double actual, string what) => Assert.True(expected == actual, $"{what}: {actual:R} ≠ {expected:R}");

    private static void In(string culture, Action check)
    {
        var previous = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = new CultureInfo(culture);
            check();
        }
        finally
        {
            CultureInfo.CurrentCulture = previous;
        }
    }
}
