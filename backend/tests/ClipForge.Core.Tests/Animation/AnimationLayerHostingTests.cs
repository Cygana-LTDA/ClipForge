using System.Text.Json;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// The list of grounds against the shared fixture <c>layer-hosting/cases.json</c>. The TypeScript side compares the same
/// fixture and the catalogue with its own list, so a new ground of the catalogue only passes once it is in both languages.
/// </summary>
public sealed class AnimationLayerHostingTests
{
    [Fact]
    public void Grounds_match_the_shared_fixture()
    {
        using var cases = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("layer-hosting", "cases.json")));
        var grounds = cases.RootElement.GetProperty("grounds").EnumerateArray().Select(item => item.GetString()!);
        Assert.Equal(grounds.Order(), AnimationLayerHosting.GroundElements.Order());
    }
}
