using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// <c>overlay.browser</c>. The cases are the skill's own fixture (tests/test_overlay_browser.py reads the same file with
/// adlib), so the two readers of <c>edit.json</c> cannot drift apart.
/// </summary>
public sealed class VerticalAdEditOverlayBrowserTests
{
    [Fact]
    public void Core_and_skill_accept_and_refuse_the_same_modes()
    {
        var root = VerticalAdEditContractTests.FindRepositoryRoot();
        Assert.NotNull(root);
        using var fixture = JsonDocument.Parse(File.ReadAllText(Path.Combine(root, "skills", "clipforge-vertical-ad", "tests",
            "fixtures", "overlay", "browser.json")));
        foreach (var item in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var name = item.GetProperty("name").GetString();
            var document = JsonNode.Parse(VerticalAdEditContractTests.Read("edit-v2-pixel.json"))!.AsObject();
            string? expected = null;
            if (item.TryGetProperty("value", out var value))
            {
                document["overlay"]!["browser"] = JsonNode.Parse(value.GetRawText());
                if (value.ValueKind == JsonValueKind.String) expected = value.GetString();
            }

            var result = VerticalAdEditContract.Parse(document.ToJsonString());

            Assert.True(item.GetProperty("valid").GetBoolean() == result.IsValid, name);
            if (result.IsValid) Assert.Equal(expected, result.Require().Overlay.Browser);
            else Assert.Equal(("invalid_overlay_browser", "$.overlay.browser"), (Assert.Single(result.Errors).Code, result.Errors[0].Path));
        }
    }
}
