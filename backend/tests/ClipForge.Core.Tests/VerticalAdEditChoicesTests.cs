using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// Optional choices of <c>edit.json</c> whose accepted values are the skill's own fixtures, read by adlib in the skill's
/// tests: the two readers cannot drift apart. The error has to point at the field, or at something inside it.
/// </summary>
public sealed class VerticalAdEditChoicesTests
{
    [Theory]
    [InlineData("sfx-file")]
    [InlineData("grade")]
    [InlineData("scenes")]
    [InlineData("mix-voice")]
    public void Core_and_skill_accept_and_refuse_the_same_values(string fixture)
    {
        var root = VerticalAdEditContractTests.FindRepositoryRoot();
        Assert.NotNull(root);
        using var file = JsonDocument.Parse(File.ReadAllText(Path.Combine(root, "verticalad", "tests", "fixtures", "overlay", fixture + ".json")));
        var field = file.RootElement.GetProperty("path").GetString()!;
        foreach (var item in file.RootElement.GetProperty("cases").EnumerateArray())
        {
            var name = item.GetProperty("name").GetString();
            var document = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();
            document[field] = JsonNode.Parse(item.GetProperty("value").GetRawText());

            var result = VerticalAdEditContract.Parse(document.ToJsonString());

            Assert.True(item.GetProperty("valid").GetBoolean() == result.IsValid, $"{fixture}: {name}: {string.Join("; ", result.Errors)}");
            Assert.All(result.Errors, error => Assert.StartsWith("$." + field, error.Path, StringComparison.Ordinal));
        }
    }

    [Fact]
    public void A_grade_of_the_kit_has_to_exist_there_and_be_valid()
    {
        var document = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();
        document["grade"] = JsonNode.Parse("""{"preset": "kit:estudio", "exposure": 0.2}""");
        var edit = VerticalAdEditContract.Parse(document.ToJsonString()).Require();
        Assert.Equal(("kit:estudio", 0.2), (edit.GradeSettings.Preset, edit.GradeSettings.Exposure));

        string? Code(string? grades) => VerticalAdEditContract.ValidateKitGrade(edit,
            grades is null ? null : JsonDocument.Parse(grades).RootElement).FirstOrDefault()?.Code;
        Assert.Null(Code("""{"estudio": {"gamma": 0.9, "curve": [[0, 0.05], [1, 1]]}}"""));
        Assert.Equal("unknown_grade", Code("""{"noite": {}}"""));
        Assert.Equal("unknown_grade", Code(null));
        Assert.Equal("out_of_range", Code("""{"estudio": {"brightness": 0.6}}"""));
        document["grade"] = "neutral";
        Assert.Empty(VerticalAdEditContract.ValidateKitGrade(VerticalAdEditContract.Parse(document.ToJsonString()).Require(), null));
    }
}
