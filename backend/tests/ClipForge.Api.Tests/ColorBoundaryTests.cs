using ClipForge.Api.Services.Editing.Color;

namespace ClipForge.Api.Tests;

/// <summary>
/// The colour is a part of its own (docs/index.html#cor-codigo): every type that crosses its border is written here, both ways, as
/// <see cref="ModuleBoundary"/> reads them.
/// </summary>
[Collection(ModuleBoundary.Turn)]
public sealed class ColorBoundaryTests
{
    private const string Editing = "Services/Editing/", Color = Editing + "Color/";

    /// <summary>What the rest of the API uses of the colour, by file.</summary>
    private static readonly string[] UsesOfTheColor =
    [
        "ClipForgeServices.cs: ColorLuts ColorStyles SequenceColorMeasure SequenceColorService",
        "Program.cs: ColorSteps SequenceColorPreview SequenceEffects",
        "Services/Editing/SequenceAssemblyContract.cs: ColorEndpoints ColorProposals ColorStyles",
        "Services/Editing/SequenceAssemblyService.cs: SequenceGrades",
        "Services/Editing/SequenceColorReview.cs: ColorFrames PersonCut SequenceMaskFollowReport SequenceMaskReview SequencePersonReport",
        "Services/Editing/SequenceEndpoints.cs: ColorEndpoints",
        "Services/Editing/SequenceGradedRenderer.cs: GradeFile PersonCut SequenceGrades TablePipes",
        "Services/Editing/SequenceOperationPreview.cs: ColorLuts SequenceGrades",
        "Services/Editing/SequencePerceptionRenderer.cs: GradeFile",
        "Services/Editing/SequencePieces.cs: GradeFile PersonCut SequenceEffects",
        "Services/Editing/SequenceReframingRenderer.cs: GradeFile SequenceMaskFollowReport SequenceMaskReview",
        "Services/Editing/SequenceRenderPlan.cs: DecodedPicture GradeFile GradeGraph PersonCut SequenceGrades",
        "Services/Editing/SequenceRenderPlanColor.cs: GradeGraph GradeMemory PersonCut SequenceGrades SourceColor",
        "Services/Editing/SequenceReviewContract.cs: SequenceColorPreview SequenceMaskReview",
        "Services/Editing/SequenceReviewEstimate.cs: SequenceColorPreview SequenceEffects SequenceGrades SequenceMaskReview",
        "Services/Editing/SequenceReviewMemory.cs: SequenceColorPreview SequenceEffects SequenceGrades SequenceMaskReview",
        "Services/Editing/SequenceReviewQueue.cs: SequenceMaskReview",
        "Services/Editing/SequenceReviewRenderer.cs: GradeFile PersonCutter",
        "Services/Editing/SequenceReviewService.cs: ColorFrames ColorLuts GradeFile PersonCut SequenceColorPreview SequenceEffects SequenceGrades SequenceMaskReview SequenceMasks",
        "Services/Editing/SequenceReviewSteps.cs: SequenceColorPreview SequenceMaskReview",
        "Services/Editing/SequenceService.cs: ColorLuts",
        "Services/Editing/SequenceSourceRange.cs: SequenceGrades SourceColor",
        "Services/Editing/SequenceStills.cs: ColorLuts GradeFile PersonCut SequenceGrades",
        "Services/Editing/SequenceStretches.cs: GradeFile",
    ];

    /// <summary>What the colour uses of the rest of Edição, by file.</summary>
    private static readonly string[] UsesOfTheEditing =
    [
        "Services/Editing/Color/ColorEndpoints.cs: SequenceEndpoints SequenceReviewJson SequenceRevision SequenceService",
        "Services/Editing/Color/ColorFrames.cs: SequenceQcStream SequenceRenderPlan SequenceReviewRenderer SequenceReviewSpec",
        "Services/Editing/Color/ColorLibrary.cs: SequenceAssemblyContract SequenceConflictException SequenceReviewJson",
        "Services/Editing/Color/GradeGraph.cs: SequenceRenderPlan SequenceReviewSpec",
        "Services/Editing/Color/SequenceColorMeasure.cs: SequenceRenderPlan SequenceReviewRenderer SequenceReviewService SequenceService",
        "Services/Editing/Color/SequenceColorService.cs: SequenceRenderPlan SequenceReviewRenderer SequenceReviewService SequenceReviewSpec SequenceService",
        "Services/Editing/Color/SequenceEffects.cs: SequenceReviewService",
        "Services/Editing/Color/SequenceGrade.cs: DerivedFiles SequenceReviewRenderer SequenceReviewService",
        "Services/Editing/Color/SequenceMasks.cs: SequenceReviewJson SequenceReviewService",
        "Services/Editing/Color/SequencePerson.cs: SequenceRenderPlan SequenceReviewJson SequenceReviewRenderer SequenceReviewService",
    ];

    [Fact]
    public void The_color_and_the_rest_of_the_editing_only_know_what_is_listed()
    {
        var files = ModuleBoundary.ReadApi();
        var color = files.Where(file => file.Name.StartsWith(Color)).ToList();
        var editing = files.Where(file => file.Name.StartsWith(Editing) && !file.Name.StartsWith(Color)).ToList();
        // outside Edição the namespace has to be named; inside, it is in sight as «Color.»
        var others = files.Where(file => !file.Name.StartsWith(Editing) && file.Text.Contains("Editing.Color")).ToList();
        Assert.True(color.Count > 10 && editing.Count > 10, "a pasta da cor mudou de lugar: atualize este teste");

        var api = typeof(SequenceGrades).Assembly;
        const string between = "a cor e o resto da Edição";
        ModuleBoundary.Check(UsesOfTheColor, ModuleBoundary.Uses([.. editing, .. others], ModuleBoundary.Types(color), api), nameof(UsesOfTheColor), between);
        ModuleBoundary.Check(UsesOfTheEditing, ModuleBoundary.Uses(color, ModuleBoundary.Types(editing), api), nameof(UsesOfTheEditing), between);
    }
}
