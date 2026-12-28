using System.Globalization;
using System.Text.Json.Nodes;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

public sealed class AnimationCanonicalJsonTests
{
    /// <summary>Expected strings are what JavaScript's String(n) and JSON.stringify produce.</summary>
    [Theory]
    [InlineData(0.0, "0")]
    [InlineData(230.0, "230")]
    [InlineData(-40.5, "-40.5")]
    [InlineData(0.8, "0.8")]
    [InlineData(0.6666667, "0.6666667")]
    [InlineData(985000000.0, "985000000")]
    [InlineData(1.65e9, "1650000000")]
    [InlineData(123456789012345680000.0, "123456789012345680000")]
    [InlineData(1e21, "1e+21")]
    [InlineData(1.5e300, "1.5e+300")]
    [InlineData(0.000001, "0.000001")]
    [InlineData(1e-7, "1e-7")]
    [InlineData(1.25e-7, "1.25e-7")]
    [InlineData(0.1 + 0.2, "0.30000000000000004")]
    [InlineData(5e-324, "5e-324")]
    [InlineData(double.MaxValue, "1.7976931348623157e+308")]
    public void Numbers_use_the_ecmascript_form(double value, string expected) =>
        Assert.Equal(expected, AnimationCanonicalJson.FormatNumber(value));

    [Fact]
    public void Negative_zero_is_written_as_zero() => Assert.Equal("0", AnimationCanonicalJson.FormatNumber(-0.0));

    [Fact]
    public void Number_format_does_not_depend_on_the_current_culture()
    {
        var previous = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = new CultureInfo("pt-BR");
            Assert.Equal("-40.5", AnimationCanonicalJson.FormatNumber(-40.5));
            Assert.Equal("1e-7", AnimationCanonicalJson.FormatNumber(1e-7));
        }
        finally
        {
            CultureInfo.CurrentCulture = previous;
        }
    }

    [Fact]
    public void Serialization_is_deterministic_sorts_prop_keys_and_escapes_like_json_stringify()
    {
        var composition = Composition(new JsonObject
        {
            ["zeta"] = "aspas \" barra \\ tab \t nova\nlinha \u0001 ç 🔊 <tag>",
            ["Alpha"] = 90.0,
            ["alpha"] = new JsonArray(1.5, true, false, null),
            ["nested"] = new JsonObject { ["b"] = 1, ["a"] = 2 },
        });

        var first = AnimationCanonicalJson.Serialize(composition);
        var second = AnimationCanonicalJson.Serialize(composition with { });

        Assert.Equal(first, second);
        Assert.Contains(
            """},"props":{"Alpha":90,"alpha":[1.5,true,false,null],"nested":{"a":2,"b":1},"zeta":"aspas \" barra \\ tab \t nova\nlinha \u0001 ç 🔊 <tag>"}""",
            first);
        Assert.StartsWith(
            """{"contract":"clipforge.animation-document","version":1,"revisionId":"f2000000-0000-4000-8000-000000000009","documentSha256":"d","manifestSha256":"m","width":1080,"height":1920,"fps":30,"durationFrames":30,"brand":"pixel","narration":null,"words":null,"data":[],"scenes":[""",
            first);
    }

    [Fact]
    public void Indented_output_parses_to_the_same_value()
    {
        var composition = Composition(new JsonObject { ["title"] = "Oi", ["list"] = new JsonArray() });

        var compact = System.Text.Json.JsonDocument.Parse(AnimationCanonicalJson.Serialize(composition));
        var indented = System.Text.Json.JsonDocument.Parse(AnimationCanonicalJson.Serialize(composition, indented: true));

        Assert.True(AnimationFixtures.JsonEquals(compact.RootElement, indented.RootElement, ordered: true, out var difference), difference);
        Assert.Contains("\n  \"version\": 1,", AnimationCanonicalJson.Serialize(composition, indented: true));
    }

    [Fact]
    public void Plan_splits_in_chunks_of_300_frames_over_at_most_five_workers()
    {
        var plan = AnimationRenderPlan.ForVideo(1801);

        Assert.Equal(5, plan.Workers);
        Assert.Equal(7, plan.Chunks.Count);
        Assert.Equal(new AnimationRenderChunk(6, 1800, 1801, 1), plan.Chunks[6]);
        Assert.Equal(new AnimationRenderPlan(1, null, []).Workers, AnimationRenderPlan.ForFrames().Workers);
    }

    /// <summary>The fields of v2 enter only when the document writes them: a saved revision keeps its composition byte for byte.</summary>
    [Fact]
    public void Tail_and_source_without_page_are_written_only_when_they_exist()
    {
        var plain = Composition(new JsonObject());
        var timed = plain with { Scenes = [plain.Scenes[0] with { Timing = new(null, 0, 4) }] };
        var held = plain with { Scenes = [plain.Scenes[0] with { Timing = new(null, 0, 4, 6) }] };
        string Source(AnimationDataSource source) => AnimationCanonicalJson.Serialize(plain with { Data = [new("s", "S", null, "linear", [new(1, 2)], source)] });

        Assert.Contains("\"timing\":{\"wordStart\":0,\"wordEnd\":4}", AnimationCanonicalJson.Serialize(timed));
        Assert.Contains("\"timing\":{\"wordStart\":0,\"wordEnd\":4,\"tailFrames\":6}", AnimationCanonicalJson.Serialize(held));
        Assert.Contains("\"source\":{\"publisher\":\"P\",\"url\":\"https://x.test\",\"accessedAt\":\"2026-12-28\"}", Source(new("P", null, "https://x.test", "2026-12-28")));
        Assert.Contains("\"source\":{\"publisher\":\"P\",\"origin\":\"calculation\",\"note\":\"3 + 4\",\"accessedAt\":\"2026-12-28\"}",
            Source(new("P", null, null, "2026-12-28", AnimationDataSource.CalculationOrigin, "3 + 4")));
    }

    private static AnimationComposition Composition(JsonObject props) => new(
        AnimationComposition.ContractName, 1, Guid.Parse("f2000000-0000-4000-8000-000000000009"), "d", "m",
        1080, 1920, 30, 30, "pixel", null, null, [],
        [
            new AnimationCompositionScene("a0000000-0000-4000-8000-000000000001", "A", "template", 0, 30, 30,
                new AnimationSceneTiming(30, null, null), new AnimationTransition("cut"),
                new AnimationEntryReference("basic.title-card", 1), props, null),
        ]);
}
