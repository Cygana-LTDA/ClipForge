using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// <c>overlay.browser</c> and <c>overlay.color</c>. The cases are the skill's own fixture (test_overlay_browser.py and test_overlay_color.py read the same files with
/// adlib), so the two readers of <c>edit.json</c> cannot drift apart.
/// </summary>
public sealed class VerticalAdEditOverlayBrowserTests
{
    [Theory]
    [InlineData("browser")]
    [InlineData("color")]
    public void Core_and_skill_accept_and_refuse_the_same_values(string field)
    {
        var root = VerticalAdEditContractTests.FindRepositoryRoot();
        Assert.NotNull(root);
        using var fixture = JsonDocument.Parse(File.ReadAllText(Path.Combine(root, "verticalad", "tests",
            "fixtures", "overlay", field + ".json")));
        foreach (var item in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var name = item.GetProperty("name").GetString();
            var document = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();
            string? expected = null;
            if (item.TryGetProperty("value", out var value))
            {
                document["overlay"]![field] = JsonNode.Parse(value.GetRawText());
                if (value.ValueKind == JsonValueKind.String) expected = value.GetString();
            }

            var result = VerticalAdEditContract.Parse(document.ToJsonString());

            Assert.True(item.GetProperty("valid").GetBoolean() == result.IsValid, name);
            if (result.IsValid)
            {
                var overlay = result.Require().Overlay;
                Assert.Equal(expected, field == "color" ? overlay.Color : overlay.Browser);
            }
            else Assert.Equal(($"invalid_overlay_{field}", $"$.overlay.{field}"), (Assert.Single(result.Errors).Code, result.Errors[0].Path));
        }
    }
}
