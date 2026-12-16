using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// <c>clipforge.animation-brand-guide</c> v1 against the shared test manifest: the API refuses a guide whose tokens,
/// values, font families or templates no longer match the manifest (a stale build), so the author never reads advice
/// about a token that does not exist.
/// </summary>
public sealed class AnimationBrandGuideTests
{
    private static readonly AnimationManifest Manifest =
        AnimationFixtures.LoadManifest(AnimationFixtures.FullPath("manifest", "animation.manifest.json"));

    private static JsonObject Fixture() =>
        JsonNode.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("brand-guide", "brand-guides.json")))!.AsObject();

    private static AnimationBrandGuideParseResult Parse(JsonNode guide) =>
        AnimationBrandGuideParser.Parse(Encoding.UTF8.GetBytes(guide.ToJsonString()), Manifest);

    [Fact]
    public void The_fixture_guide_matches_the_test_manifest()
    {
        var result = AnimationBrandGuideParser.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("brand-guide", "brand-guides.json")), Manifest);
        Assert.True(result.Valid, string.Join("; ", result.Issues.Select(issue => $"{issue.Code} {issue.Path} {issue.Message}")));
        Assert.Equal(["pixel"], result.Guides.Keys);
        Assert.Equal("Exo 2", result.Guides["pixel"]["fonts"]![0]!["family"]!.GetValue<string>());
        Assert.Matches("^[0-9a-f]{64}$", result.Sha256);
    }

    [Fact]
    public void Unknown_tokens_changed_values_uncovered_colors_and_unknown_templates_are_refused()
    {
        var guide = Fixture();
        var brand = guide["brands"]![0]!.AsObject();
        var colors = brand["colors"]!.AsArray();
        colors[0]!["value"] = "#000000"; // bg changed in the brand code but not rebuilt
        colors.RemoveAt(colors.Count - 1); // data.cyan has no usage line
        colors.Add(new JsonObject { ["token"] = "neon", ["value"] = "#39FF14", ["use"] = "x" });
        brand["fonts"]!.AsArray().Add(new JsonObject { ["token"] = "serif", ["family"] = "Serif", ["use"] = "x" });
        brand["templates"]!.AsArray().Add(new JsonObject { ["id"] = "nope.scene", ["versions"] = new JsonArray(1), ["name"] = "x", ["use"] = "x" });
        brand["templates"]![0]!["versions"] = new JsonArray(1, 7);

        var result = Parse(guide);

        Assert.False(result.Valid);
        Assert.Empty(result.Guides);
        var found = result.Issues.Select(issue => (issue.Code, issue.Path)).ToHashSet();
        Assert.Contains((AnimationBrandGuideParser.ValueMismatchCode, "/brands/0/colors/0/value"), found);
        Assert.Contains((AnimationBrandGuideParser.TokenUnknownCode, "/brands/0/colors/7/token"), found);
        Assert.Contains((AnimationBrandGuideParser.TokenUnknownCode, "/brands/0/colors"), found);
        Assert.Contains((AnimationBrandGuideParser.TokenUnknownCode, "/brands/0/fonts/2/token"), found);
        Assert.Contains((AnimationBrandGuideParser.TemplateUnknownCode, "/brands/0/templates/1/id"), found);
        Assert.Contains((AnimationBrandGuideParser.TemplateUnknownCode, "/brands/0/templates/0/versions"), found);
    }

    [Fact]
    public void A_guide_for_a_brand_outside_the_manifest_or_of_another_contract_is_refused()
    {
        var guide = Fixture();
        guide["brands"]![0]!["brand"] = "ghost";
        Assert.Equal(AnimationBrandGuideParser.BrandUnknownCode, Assert.Single(Parse(guide).Issues).Code);

        var other = Fixture();
        other["version"] = 2;
        Assert.Equal(AnimationBrandGuideParser.InvalidCode, Assert.Single(Parse(other).Issues).Code);
    }
}
