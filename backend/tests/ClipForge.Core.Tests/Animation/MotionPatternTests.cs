using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// The C# half of the shared fixture animation/fixtures/patterns/patterns.json (the other half is animation/tests/pattern.test.ts).
/// Frames are compared with ==; places to a millionth, because the sine changes in the last bit from one engine to another.
/// </summary>
public sealed class MotionPatternTests
{
    private static readonly JsonElement Fixture =
        JsonDocument.Parse(AnimationFixtures.ReadText(AnimationFixtures.FullPath("patterns", "patterns.json"))).RootElement;

    [Theory]
    [InlineData("")]
    [InlineData("pt-BR")]
    public void Copies_have_the_expected_place_and_time(string culture) => In(culture, () =>
    {
        foreach (var item in Cases("valid"))
        {
            var name = item.GetProperty("name").GetString()!;
            var rule = item.GetProperty("rule");
            var (pattern, issues) = MotionPattern.Resolve(rule);
            Assert.True(pattern is not null, $"{name}: {string.Join("; ", issues)}");
            Assert.Equal(rule.GetProperty("time").TryGetProperty("cycle", out var cycle) ? cycle.GetInt32() : null, pattern.Cycle);
            Assert.Equal(rule.GetProperty("time").TryGetProperty("from", out var from) ? from.GetInt32() : 0, pattern.From);
            var expected = item.GetProperty("copies").EnumerateArray().ToArray();
            Assert.Equal(expected.Length, pattern.Copies.Count);
            for (var i = 0; i < expected.Length; i++)
            {
                var copy = pattern.Copies[i];
                Assert.True(Math.Abs(expected[i][0].GetDouble() - copy.X) < 1e-6 && Math.Abs(expected[i][1].GetDouble() - copy.Y) < 1e-6, $"{name}, cópia {i}: {copy}");
                Assert.True(expected[i][4].GetInt32() == copy.Delay && expected[i][5].GetBoolean() == copy.Hidden, $"{name}, cópia {i}: {copy}");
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
            var (pattern, issues) = MotionPattern.Resolve(item.GetProperty("rule"));
            Assert.Null(pattern);
            Assert.Equal(item.GetProperty("issues").EnumerateArray().Select(issue => issue.GetString()!).Order(StringComparer.Ordinal), Keys(issues));
            Assert.All(issues, issue => Assert.InRange(issue.Message.Length, 21, 399));
        }

        var huge = JsonDocument.Parse("""{ "count": 2, "seed": 1e400, "place": { "kind": "line", "from": { "x": 0, "y": 0 }, "to": { "x": 9, "y": 9 } }, "time": { "kind": "together" } }""").RootElement;
        Assert.Equal(["number.not_finite /seed"], Keys(MotionPattern.Resolve(huge).Issues));
    });

    private static JsonElement[] Cases(string section)
    {
        var cases = Fixture.GetProperty(section).EnumerateArray().ToArray();
        Assert.NotEmpty(cases);
        return cases;
    }

    private static IEnumerable<string> Keys(IEnumerable<MotionIssue> issues) => issues.Select(issue => $"{issue.Code} {issue.Path}").Order(StringComparer.Ordinal);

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
