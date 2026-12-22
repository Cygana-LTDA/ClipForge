using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// On/off fields of <c>captions</c>. The cases are the skill's own fixture (tests/test_caption_flags.py reads the same
/// file with adlib), so the two readers of <c>edit.json</c> cannot drift apart.
/// </summary>
public sealed class VerticalAdEditCaptionFlagsTests
{
    [Fact]
    public void Core_and_skill_accept_and_refuse_the_same_values()
    {
        var root = VerticalAdEditContractTests.FindRepositoryRoot();
        Assert.NotNull(root);
        using var fixture = JsonDocument.Parse(File.ReadAllText(Path.Combine(root, "skills", "clipforge-vertical-ad", "tests",
            "fixtures", "captions", "edit-flags.json")));
        var fields = fixture.RootElement.GetProperty("fields").EnumerateArray().Select(item => item.GetString()!).ToArray();
        Assert.Equal(["fitSafe", "dropBackground", "joinShort"], fields);

        foreach (var field in fields)
            foreach (var item in fixture.RootElement.GetProperty("cases").EnumerateArray())
            {
                var name = $"{field}: {item.GetProperty("name").GetString()}";
                var document = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();
                var captions = new JsonObject();
                document["captions"] = captions;
                if (item.TryGetProperty("value", out var value)) captions[field] = JsonNode.Parse(value.GetRawText());

                var result = VerticalAdEditContract.Parse(document.ToJsonString());

                Assert.True(item.GetProperty("valid").GetBoolean() == result.IsValid, name);
                if (result.IsValid) Assert.True(item.GetProperty("on").GetBoolean() == Read(result.Require(), field), name);
                else Assert.Equal(("invalid_type", $"$.captions.{field}"), (Assert.Single(result.Errors).Code, result.Errors[0].Path));
            }
    }

    private static bool Read(VerticalAdEdit edit, string field) => field switch
    {
        "fitSafe" => edit.CaptionsFitSafe,
        "dropBackground" => edit.CaptionsDropBackground,
        "joinShort" => edit.CaptionsJoinShort,
        _ => throw new ArgumentOutOfRangeException(nameof(field), field, null),
    };
}
