using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

/// <summary>The rules of a colour that moves, which the render of the Edição and the program of the vertical ad share (docs/index.html#cor-render).</summary>
public sealed class GradeMotionTests
{
    /// <summary>A table that only one of the two walks over the cube calls enough is not enough: before 26/12/2026 the Edição asked the short one and the ad the long one, and no
    /// table may be smaller than it was in either.</summary>
    [Theory]
    [InlineData("color-isolation", """{"hue":20.3,"width":41,"softness":31.6,"rest":0}""", .916, true)]
    [InlineData("teal-orange", """{"tealHue":222.3,"orangeHue":44.5,"highlightAmount":18,"skinHue":35}""", .467, false)]
    public void TheSmallTableHasToPassInBothWalks(string type, string values, double strength, bool enoughForTheLongWalk)
    {
        var grade = Moving(type, values, strength);
        Assert.Equal(enoughForTheLongWalk, GradeStages.Fold(Grading.Compile(Grading.At(grade, 10)), 36).Ninetynine <= 1);
        Assert.Equal(64, GradeMotion.Size(grade, _ => null));
    }

    [Fact]
    public void APlainAnimationKeepsTheSmallTableAndAStillGradeTheOneOfItsStage()
    {
        Assert.Equal(36, GradeMotion.Size(Moving("adjust", """{"exposure":0.6}""", 1), _ => null));
        Assert.Equal(GradeTable.DefaultSize, GradeMotion.Size(Grading.At(Moving("adjust", """{"exposure":0.6}""", 1), 10), _ => null));
        Assert.Equal([216, 512, 729, 1000, 1331], new[] { 36, 64, 81, 100, 121 }.Select(GradeMotion.Side));
    }

    private static GradeDocument Moving(string type, string values, double strength) => Grading.Read(FormattableString.Invariant(
        $$$"""{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"{{{type}}}","values":{{{values}}},"keys":{"strength":[{"frame":0,"value":0},{"frame":10,"value":{{{strength}}}}]}}]}"""));
}
