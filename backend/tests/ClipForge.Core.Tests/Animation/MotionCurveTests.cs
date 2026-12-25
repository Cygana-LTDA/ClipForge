using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Animation;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// The C# half of the shared fixture animation/fixtures/curves/curves.json (the other half is animation/tests/curves.test.ts).
/// Numbers are compared with ==, without tolerance: one bit of difference is one arithmetic out of order.
/// </summary>
public sealed class MotionCurveTests
{
    private static readonly JsonElement Fixture =
        JsonDocument.Parse(AnimationFixtures.ReadText(AnimationFixtures.FullPath("curves", "curves.json"))).RootElement;

    /// <summary>The user's machine runs in pt-BR, where the decimal separator is a comma.</summary>
    public static TheoryData<string> Cultures => new() { "", "pt-BR" };

    [Theory]
    [MemberData(nameof(Cultures))]
    public void Curves_give_exactly_the_expected_numbers(string culture) => In(culture, () =>
    {
        foreach (var item in Cases("curves"))
        {
            var text = Text(item, "curve");
            var curve = Curve(text);
            var frames = item.GetProperty("frames").GetDouble();
            var values = Numbers(item, "values");
            var at = Numbers(item, "at");
            Assert.Equal(values.Length, at.Length);
            for (var i = 0; i < at.Length; i++) Same(values[i], curve.At(at[i] / frames), $"{text} {at[i]}/{frames}");
        }

        foreach (var item in Cases("extents"))
        {
            var curve = Curve(Text(item, "curve"));
            Same(item.GetProperty("min").GetDouble(), curve.Min, curve.Text + " min");
            Same(item.GetProperty("max").GetDouble(), curve.Max, curve.Text + " max");
            var turns = item.GetProperty("turns").EnumerateArray().ToArray();
            Assert.Equal(turns.Length, curve.Turns.Count);
            for (var i = 0; i < turns.Length; i++)
            {
                Same(turns[i].GetProperty("u").GetDouble(), curve.Turns[i].U, curve.Text + " u");
                Same(turns[i].GetProperty("value").GetDouble(), curve.Turns[i].Value, curve.Text + " value");
            }
        }

        foreach (var item in Cases("fits"))
        {
            var frames = item.GetProperty("frames").GetInt32();
            var curve = Curve(Text(item, "curve")).Fit(frames);
            Assert.Equal(Numbers(item, "stretches"), curve.Stretches);
            var values = Numbers(item, "values");
            for (var k = 0; k <= frames; k++) Same(values[k], curve.At((double)k / frames), $"{curve.Text} {k}/{frames}, ajustada");
        }
    });

    [Theory]
    [MemberData(nameof(Cultures))]
    public void Tracks_give_exactly_the_expected_numbers(string culture) => In(culture, () =>
    {
        foreach (var item in Cases("tracks"))
        {
            var name = Text(item, "name");
            var track = Track(item, item.TryGetProperty("prop", out var prop) ? Timing(item) with { Prop = prop.GetString()! } : Timing(item));
            var at = Numbers(item, "at");
            var values = Numbers(item, "values");
            for (var i = 0; i < at.Length; i++) Same(values[i], track.At(at[i]), $"{name}, quadro {at[i]}");
            var (min, max) = track.Extent();
            Same(item.GetProperty("min").GetDouble(), min, name + " min");
            Same(item.GetProperty("max").GetDouble(), max, name + " max");
            var turns = item.GetProperty("turns").EnumerateArray().ToArray();
            var read = track.Turns();
            Assert.Equal(turns.Length, read.Count);
            for (var i = 0; i < turns.Length; i++)
            {
                Same(turns[i].GetProperty("frame").GetDouble(), read[i].Frame, name + " turn frame");
                Same(turns[i].GetProperty("value").GetDouble(), read[i].Value, name + " turn value");
            }
        }

        foreach (var item in Cases("rounding"))
        {
            Same(item.GetProperty("pixel").GetDouble(), MotionTrack.RoundHalfUp(item.GetProperty("value").GetDouble()), "arredondamento");
        }
    });

    [Theory]
    [MemberData(nameof(Cultures))]
    public void Links_give_the_expected_numbers_frames_and_mistakes(string culture) => In(culture, () =>
    {
        foreach (var item in Cases("links"))
        {
            var name = Text(item, "name");
            var duration = item.GetProperty("durationFrames").GetInt32();
            var clocks = item.GetProperty("clocks");
            var track = Track(item, new(duration, Links: true, Clock: clock => (clocks.GetProperty(clock).GetProperty("start").GetInt32(), clocks.GetProperty(clock).GetProperty("frames").GetInt32())));
            var at = Numbers(item, "at");
            var values = Numbers(item, "values");
            for (var i = 0; i < at.Length; i++) Same(values[i], track.At(at[i]), $"{name}, quadro {at[i]}");
            var (min, max) = track.Extent();
            Same(item.GetProperty("min").GetDouble(), min, name + " min");
            Same(item.GetProperty("max").GetDouble(), max, name + " max");
            Assert.Equal(Numbers(item, "frames"), track.Frames(duration).Select(frame => (double)frame));
            Assert.Empty(track.Warnings());
        }

        foreach (var item in Cases("invalidLinks"))
        {
            var result = MotionTrack.Resolve(item.GetProperty("track"), new(60, Links: true));
            SameIssues(item, result.Issues);
            Assert.Equal(result.Issues.Count > 0, result.Track is null);
            Assert.Contains("track.reserved /link", Keys(MotionTrack.Resolve(item.GetProperty("track"), new(60)).Issues));
            if (result.Track is not { } track) continue;
            Assert.Empty(track.Frames(60));
            Assert.Throws<InvalidOperationException>(() => track.At(0));
        }

        foreach (var item in Cases("linkRanges"))
        {
            var issues = Track(item, new(60, Links: true)).RangeIssues(item.GetProperty("min").GetDouble(), item.GetProperty("max").GetDouble());
            Assert.Equal(item.GetProperty("paths").EnumerateArray().Select(path => path.GetString()), issues.Select(issue => issue.Path));
        }
    });

    [Theory]
    [MemberData(nameof(Cultures))]
    public void Mistakes_warnings_and_ranges_have_the_same_code_and_path(string culture) => In(culture, () =>
    {
        foreach (var item in Cases("invalidCurves"))
        {
            Assert.Null(MotionCurve.Parse(Text(item, "curve"), out var error));
            Assert.Equal(Text(item, "code"), error?.Code);
        }

        var invalid = Fixture.GetProperty("invalidTracks");
        foreach (var item in invalid.GetProperty("cases").EnumerateArray())
        {
            var result = MotionTrack.Resolve(item.GetProperty("track"), Timing(invalid));
            Assert.Null(result.Track);
            SameIssues(item, result.Issues);
        }

        foreach (var item in Cases("partialTiming"))
        {
            SameIssues(item, MotionTrack.Resolve(item.GetProperty("track"), Timing(item)).Issues);
        }

        foreach (var item in Cases("warnings")) SameIssues(item, Track(item, Timing(item)).Warnings());

        foreach (var item in Cases("ranges"))
        {
            var issues = Track(item, Timing(item)).RangeIssues(item.GetProperty("min").GetDouble(), item.GetProperty("max").GetDouble());
            Assert.Equal(item.GetProperty("paths").EnumerateArray().Select(path => ("track.range", path.GetString()!)), issues.Select(issue => (issue.Code, issue.Path)));
        }
    });

    [Fact]
    public void A_number_out_of_double_is_not_finite_where_a_number_is_read()
    {
        var points = JsonDocument.Parse("""{ "points": [ { "frame": 1e400, "value": -1e400 } ] }""").RootElement;
        Assert.Equal(["number.not_finite /points/0/frame", "number.not_finite /points/0/value"], Keys(MotionTrack.Resolve(points, new(30)).Issues));
        var value = JsonDocument.Parse("""{ "value": 1e400 }""").RootElement;
        Assert.Equal(["number.not_finite /value"], Keys(MotionTrack.Resolve(value, new(30)).Issues));
    }

    [Fact]
    public void Messages_keep_the_decimal_point_in_a_pt_BR_machine() => In("pt-BR", () =>
    {
        var track = MotionTrack.Resolve(JsonDocument.Parse("""{ "points": [ { "frame": 0, "value": 0, "curve": "bezier(.34,1.56,.64,1)" }, { "frame": 12, "value": 1 } ] }""").RootElement, new(30)).Track!;
        var message = Assert.Single(track.RangeIssues(0, 1)).Message;
        Assert.Contains("a 1.", message);
        Assert.DoesNotMatch("[0-9],[0-9]{4} ", message);
    });

    /// <summary>The same table as in animation/tests/manifest.test.ts: a track prop of the manifest and what is wrong with it.</summary>
    [Theory]
    [InlineData("""{ "min": 0, "max": 1 }""", null, null)]
    [InlineData("""{ "min": 0, "max": 1, "default": { "value": 1 } }""", null, null)]
    [InlineData("""{ "max": 1 }""", "manifest.prop_schema_invalid", "/min")]
    [InlineData("""{ "min": 2, "max": 1 }""", "manifest.prop_schema_invalid", "/max")]
    [InlineData("""{ "min": 0, "max": 1, "unit": "px" }""", "manifest.prop_schema_invalid", "/unit")]
    [InlineData("""{ "min": 0, "max": 1, "default": 1 }""", "manifest.default_invalid", "/default")]
    [InlineData("""{ "min": 0, "max": 1, "default": { "value": 2 } }""", "manifest.default_invalid", "/default")]
    [InlineData("""{ "min": 0, "max": 1, "default": { "points": [{ "frame": 0, "value": 1 }] } }""", "manifest.default_invalid", "/default")]
    [InlineData("""{ "min": 0, "max": 1, "along": "road" }""", null, null)]
    [InlineData("""{ "min": 0, "max": 1, "along": "sea" }""", "manifest.prop_schema_invalid", "/along")]
    [InlineData("""{ "min": 0, "max": 1, "along": 1 }""", "manifest.prop_schema_invalid", "/along")]
    public void Track_props_of_a_manifest(string fields, string? code, string? path)
    {
        var manifest = System.Text.Json.Nodes.JsonNode.Parse(AnimationFixtures.ReadText(AnimationFixtures.FullPath("manifest", "templates.manifest.json")))!;
        var prop = System.Text.Json.Nodes.JsonNode.Parse(fields)!.AsObject();
        prop["type"] = "track";
        prop["required"] = false;
        var templates = manifest["templates"]!.AsArray();
        templates[^1]!["props"]!["x"] = prop;
        templates[^1]!["props"]!["road"] = new System.Text.Json.Nodes.JsonObject { ["type"] = "path", ["required"] = true };
        var issues = AnimationManifestParser.Parse(manifest.ToJsonString()).Issues.Select(issue => (issue.Code, issue.Path));
        Assert.Equal(code is null ? [] : [(code, $"/templates/{templates.Count - 1}/props/x{path}")], issues);
    }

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

    private static JsonElement[] Cases(string section)
    {
        var cases = Fixture.GetProperty(section).EnumerateArray().ToArray();
        Assert.NotEmpty(cases);
        return cases;
    }

    private static string Text(JsonElement item, string name) => item.GetProperty(name).GetString()!;

    private static double[] Numbers(JsonElement item, string name) => item.GetProperty(name).EnumerateArray().Select(number => number.GetDouble()).ToArray();

    private static MotionCurve Curve(string text)
    {
        var curve = MotionCurve.Parse(text, out var error);
        Assert.True(curve is not null, $"{text}: {error?.Message}");
        return curve;
    }

    /// <summary><c>words</c>: a map; null when the narration has an error; "none" when there is no narration.</summary>
    private static MotionTiming Timing(JsonElement item)
    {
        var duration = item.GetProperty("durationFrames");
        int? frames = duration.ValueKind == JsonValueKind.Null ? null : duration.GetInt32();
        if (!item.TryGetProperty("words", out var words) || words.ValueKind == JsonValueKind.String) return new(frames);
        if (words.ValueKind == JsonValueKind.Null) return new(frames, WordsUnknown: true);
        return new(frames, word => words.TryGetProperty(word.ToString(CultureInfo.InvariantCulture), out var frame) ? frame.GetInt32() : null);
    }

    private static MotionTrack Track(JsonElement item, MotionTiming timing)
    {
        var (track, issues) = MotionTrack.Resolve(item.GetProperty("track"), timing);
        Assert.True(track is not null, string.Join("; ", issues));
        return track;
    }

    private static IEnumerable<string> Keys(IEnumerable<MotionIssue> issues) => issues.Select(issue => $"{issue.Code} {issue.Path}").Order(StringComparer.Ordinal);

    private static void SameIssues(JsonElement item, IReadOnlyList<MotionIssue> issues)
    {
        Assert.Equal(item.GetProperty("issues").EnumerateArray().Select(issue => $"{Text(issue, "code")} {Text(issue, "path")}").Order(StringComparer.Ordinal), Keys(issues));
        Assert.All(issues, issue => Assert.InRange(issue.Message.Length, 21, 399));
    }

    private static void Same(double expected, double actual, string what) => Assert.True(expected == actual, $"{what}: {actual:R} ≠ {expected:R}");
}
