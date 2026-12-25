using System.Text.Json;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// The lists of grounds and of what <c>motion.move</c> squashes against the shared fixture <c>layer-hosting/cases.json</c>. The TypeScript side compares the same
/// fixture and the catalogue with its own list, so a new entry only passes once it is in both languages.
/// </summary>
public sealed class AnimationLayerHostingTests
{
    [Fact]
    public void Grounds_match_the_shared_fixture()
    {
        Assert.Equal(Shared("grounds").Order(), AnimationLayerHosting.GroundElements.Order());
    }

    /// <summary>In order: the message of the error names them so.</summary>
    [Fact]
    public void Squashed_elements_match_the_shared_fixture()
    {
        Assert.Equal(Shared("squash"), AnimationLayerHosting.SquashElements);
    }

    [Fact]
    public void Repeated_elements_match_the_shared_fixture()
    {
        Assert.Equal(Shared("repeatable"), AnimationLayerHosting.RepeatableElements);
    }

    private static string[] Shared(string list)
    {
        using var cases = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("layer-hosting", "cases.json")));
        return [.. cases.RootElement.GetProperty(list).EnumerateArray().Select(item => item.GetString()!)];
    }
}
