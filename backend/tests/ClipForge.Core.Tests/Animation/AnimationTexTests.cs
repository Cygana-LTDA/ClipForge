using System.Text.Json;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// The closed TeX grammar against the shared fixture <c>tex/cases.json</c>, which the TypeScript twin also checks
/// (and which it proves KaTeX can draw).
/// </summary>
public sealed class AnimationTexTests
{
    private static readonly JsonElement Cases = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("tex", "cases.json"))).RootElement;

    [Fact]
    public void Tables_match_the_shared_fixture()
    {
        Assert.Equal(AnimationTex.MaxDepth, Cases.GetProperty("maxDepth").GetInt32());
        Assert.Equal(AnimationTex.TextCharacters, Cases.GetProperty("textCharacters").GetString());
        var symbols = Cases.GetProperty("symbols");
        Assert.Equal(AnimationTex.Symbols.Keys.Order(), symbols.EnumerateObject().Select(item => item.Name).Order());
        foreach (var kind in symbols.EnumerateObject()) AssertSame(AnimationTex.Symbols[kind.Name], kind.Value);
        AssertSame(AnimationTex.Spaces, Cases.GetProperty("spaces"));
        AssertSame(AnimationTex.OneArgument, Cases.GetProperty("oneArgument"));
        AssertSame(AnimationTex.UppercaseArgument, Cases.GetProperty("uppercaseArgument"));
        AssertSame(AnimationTex.TextArgument, Cases.GetProperty("textArgument"));
        AssertSame(AnimationTex.TwoArguments, Cases.GetProperty("twoArguments"));
        AssertSame(AnimationTex.Delimiters, Cases.GetProperty("delimiters"));
    }

    [Fact]
    public void Accepted_formulas_have_no_error()
    {
        foreach (var tex in Cases.GetProperty("accepted").EnumerateArray().Select(item => item.GetString()!))
        {
            Assert.True(AnimationTex.Check(tex) is null, $"{tex}: {AnimationTex.Check(tex)}");
        }
    }

    [Fact]
    public void Refused_formulas_report_the_same_offset_as_the_typescript_validator()
    {
        foreach (var item in Cases.GetProperty("refused").EnumerateArray())
        {
            var tex = item.GetProperty("tex").GetString()!;
            var error = AnimationTex.Check(tex);
            Assert.True(error is not null, $"aceitou: {tex}");
            Assert.True(item.GetProperty("at").GetInt32() == error.At, $"{tex}: {error.At}");
            // The message goes into JSON: half of a surrogate pair would make it unwritable.
            Assert.DoesNotContain(error.Message, char.IsSurrogate);
        }
    }

    private static void AssertSame(IReadOnlySet<string> code, JsonElement fixture) =>
        Assert.Equal(fixture.EnumerateArray().Select(item => item.GetString()!).Order(StringComparer.Ordinal), code.Order(StringComparer.Ordinal));
}
