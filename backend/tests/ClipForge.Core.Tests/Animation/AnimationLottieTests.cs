using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// The Lottie validator against the shared fixture <c>lottie/cases.json</c>, which the TypeScript twin also runs: same
/// set of (code, path) in both.
/// </summary>
public sealed class AnimationLottieTests
{
    private static readonly byte[] Fixture = File.ReadAllBytes(AnimationFixtures.FullPath("lottie", "cases.json"));
    private static readonly JsonElement Cases = JsonDocument.Parse(Fixture).RootElement;

    public static TheoryData<string> CaseNames() => new(Cases.GetProperty("cases").EnumerateArray().Select(item => item.GetProperty("name").GetString()!));
    public static TheoryData<string> TextNames() => new(Cases.GetProperty("texts").EnumerateArray().Select(item => item.GetProperty("name").GetString()!));

    [Fact]
    public void Tables_match_the_shared_fixture()
    {
        Assert.Equal(AnimationLottie.LayerTypes, Cases.GetProperty("layerTypes").EnumerateArray().Select(item => item.GetInt32()));
        Assert.Equal(AnimationLottie.MaskModes, Cases.GetProperty("maskModes").EnumerateArray().Select(item => item.GetString()!));
        var shapes = Cases.GetProperty("shapes").EnumerateObject().ToArray();
        Assert.Equal(AnimationLottie.Shapes.Keys.Order(StringComparer.Ordinal), shapes.Select(item => item.Name).Order(StringComparer.Ordinal));
        foreach (var shape in shapes) Assert.Equal(AnimationLottie.Shapes[shape.Name], shape.Value.EnumerateArray().Select(item => item.GetString()!));
    }

    [Theory]
    [MemberData(nameof(CaseNames))]
    public void Case_reports_the_same_issues_as_the_typescript_validator(string name)
    {
        var item = Cases.GetProperty("cases").EnumerateArray().Single(entry => entry.GetProperty("name").GetString() == name);
        var document = JsonNode.Parse(Fixture)!["base"]!;
        if (item.TryGetProperty("set", out var set))
        {
            foreach (var change in set.EnumerateObject())
            {
                var (parent, key) = Locate(document, change.Name);
                var value = JsonNode.Parse(change.Value.GetRawText());
                if (parent is JsonArray list) list[int.Parse(key)] = value;
                else parent[key] = value;
            }
        }

        if (item.TryGetProperty("remove", out var remove))
        {
            foreach (var pointer in remove.EnumerateArray())
            {
                var (parent, key) = Locate(document, pointer.GetString()!);
                if (parent is JsonArray list) list.RemoveAt(int.Parse(key));
                else parent.AsObject().Remove(key);
            }
        }

        AssertIssues(item, AnimationLottie.Validate(Encoding.UTF8.GetBytes(document.ToJsonString())));
    }

    [Theory]
    [MemberData(nameof(TextNames))]
    public void Text_reports_the_same_issues_as_the_typescript_validator(string name)
    {
        var item = Cases.GetProperty("texts").EnumerateArray().Single(entry => entry.GetProperty("name").GetString() == name);
        AssertIssues(item, AnimationLottie.Validate(Encoding.UTF8.GetBytes(item.GetProperty("text").GetString()!)));
    }

    [Fact]
    public void An_accepted_file_reports_its_size_rate_and_frames()
    {
        var bytes = Encoding.UTF8.GetBytes(Cases.GetProperty("base").GetRawText());
        Assert.Equal(new AnimationLottieInfo(200, 200, 60, 60), AnimationLottie.Validate(bytes).Info);
        Assert.NotNull(AnimationLottie.Validate((byte[])[0xEF, 0xBB, 0xBF, .. bytes]).Info);
    }

    private static (JsonNode Parent, string Key) Locate(JsonNode root, string pointer)
    {
        var tokens = pointer[1..].Split('/');
        var node = tokens[..^1].Aggregate(root, (current, token) => current is JsonArray list ? list[int.Parse(token)]! : current[token]!);
        return (node, tokens[^1]);
    }

    private static void AssertIssues(JsonElement item, AnimationLottieResult result)
    {
        var expected = item.GetProperty("issues").EnumerateArray().Select(issue => $"{issue[0].GetString()} {issue[1].GetString()}").Order(StringComparer.Ordinal).ToArray();
        Assert.Equal(expected, result.Issues.Select(issue => $"{issue.Code} {issue.Path}").Order(StringComparer.Ordinal));
        Assert.Equal(expected.Length == 0, result.Info is not null);
    }
}
