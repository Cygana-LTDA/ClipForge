using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Core;

namespace ClipForge.Api.Tests;

public sealed class EnglishScriptLimitsTests
{
    [Fact]
    public void Limits_follow_the_longest_video_of_each_format_and_never_shrink()
    {
        Assert.Equal(new EnglishScriptLimits(20, 80, 400), EnglishScriptLimits.For(FrameFormat.Horizontal));
        Assert.Equal(new EnglishScriptLimits(3, 40, 200), EnglishScriptLimits.For(FrameFormat.Vertical));
    }

    [Fact]
    public void Script_of_the_longest_video_is_accepted_and_the_next_paragraph_or_block_is_refused_with_the_count()
    {
        Assert.Equal(400, Validate(Script(80, 5)).WordCount / 2);

        var paragraphs = Script(80, 5);
        paragraphs = paragraphs with { Sections = [.. paragraphs.Sections.SkipLast(1), Section(6)] };
        var error = Assert.Throws<ProductionRequestException>(() => Validate(paragraphs));
        Assert.Equal("invalid_script_paragraphs", error.Code);
        Assert.Contains("401 parágrafos e o limite é 400", error.Message);

        error = Assert.Throws<ProductionRequestException>(() => Validate(Script(81, 1)));
        Assert.Equal("invalid_script_sections", error.Code);
        Assert.Contains("de 1 a 80 blocos", error.Message);
        Assert.Contains("Este tem 81", error.Message);
    }

    private static EnglishScriptDuration Validate(EnglishScriptDocument document) =>
        EnglishScriptValidation.ValidateDocument(document, [], "en", 2);

    private static EnglishScriptDocument Script(int blocks, int paragraphs) =>
        new("Long video", "en", [.. Enumerable.Range(0, blocks).Select(_ => Section(paragraphs))], [], EnglishScriptDocument.FreeStructure);

    private static EnglishScriptSection Section(int paragraphs) => new(Guid.NewGuid(), "Block", "section",
        [.. Enumerable.Range(0, paragraphs).Select(_ => new EnglishScriptParagraph(Guid.NewGuid(), "Two words.", "editorial", [], 0))]);
}
