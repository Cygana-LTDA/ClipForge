using System.Text.RegularExpressions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The colour is a part of its own (docs/index.html#cor-codigo): every type that crosses its border is written here, both ways. Only the
/// text is read, without comments. The lists may shrink by themselves; to grow, they ask for a review.
/// </summary>
public sealed partial class ColorBoundaryTests
{
    private const string Editing = "Services/Editing/", Color = Editing + "Color/";

    /// <summary>What the rest of the API uses of the colour, by file.</summary>
    private static readonly string[] UsesOfTheColor =
    [
        "ClipForgeServices.cs: ColorLuts ColorStyles SequenceColorMeasure SequenceColorService",
        "Program.cs: ColorSteps SequenceColorPreview SequenceEffects",
        "Services/Editing/SequenceAssemblyContract.cs: ColorEndpoints ColorProposals ColorStyles",
        "Services/Editing/SequenceAssemblyService.cs: SequenceGrades",
        "Services/Editing/SequenceCaptionContrast.cs: ColorLuts GradeFile PersonCut SequenceGrades",
        "Services/Editing/SequenceColorReview.cs: PersonCut SequenceMaskReview",
        "Services/Editing/SequenceEndpoints.cs: ColorEndpoints",
        "Services/Editing/SequenceGradedRenderer.cs: GradeFile PersonCut SequenceGrades",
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
    ];

    /// <summary>What the colour uses of the rest of Edição, by file.</summary>
    private static readonly string[] UsesOfTheEditing =
    [
        "Services/Editing/Color/ColorEndpoints.cs: SequenceEndpoints SequenceReviewJson SequenceService",
        "Services/Editing/Color/ColorFrames.cs: SequenceRenderPlan SequenceReviewRenderer SequenceReviewSpec",
        "Services/Editing/Color/ColorLibrary.cs: SequenceAssemblyContract SequenceConflictException SequenceMediaException SequenceReviewJson",
        "Services/Editing/Color/GradeGraph.cs: SequenceRenderPlan SequenceReviewSpec",
        "Services/Editing/Color/SequenceColorMeasure.cs: SequenceMediaException SequenceRenderPlan SequenceReviewRenderer SequenceReviewService SequenceService",
        "Services/Editing/Color/SequenceColorService.cs: SequenceMediaException SequenceRenderPlan SequenceReviewRenderer SequenceReviewService SequenceReviewSpec SequenceService",
        "Services/Editing/Color/SequenceEffects.cs: SequenceReviewService",
        "Services/Editing/Color/SequenceGrade.cs: DerivedFiles SequenceReviewRenderer SequenceReviewService",
        "Services/Editing/Color/SequenceMasks.cs: SequenceReviewJson SequenceReviewService",
        "Services/Editing/Color/SequencePerson.cs: SequenceMediaException SequenceRenderPlan SequenceReviewJson SequenceReviewRenderer SequenceReviewService",
    ];

    [Fact]
    public void The_color_and_the_rest_of_the_editing_only_know_what_is_listed()
    {
        var root = RepositoryRoot.PathOf("backend", "src", "ClipForge.Api");
        var files = Directory.EnumerateFiles(root, "*.cs", SearchOption.AllDirectories)
            .Select(path => (Name: Path.GetRelativePath(root, path).Replace('\\', '/'), Path: path))
            .Where(file => !file.Name.StartsWith("bin/") && !file.Name.StartsWith("obj/"))
            .Select(file => (file.Name, Text: Comment().Replace(File.ReadAllText(file.Path), "")))
            .ToList();
        var color = files.Where(file => file.Name.StartsWith(Color)).ToList();
        var editing = files.Where(file => file.Name.StartsWith(Editing) && !file.Name.StartsWith(Color)).ToList();
        // outside Edição the namespace has to be named; inside, it is in sight as «Color.»
        var others = files.Where(file => !file.Name.StartsWith(Editing) && file.Text.Contains("Editing.Color")).ToList();
        Assert.True(color.Count > 10 && editing.Count > 10, "a pasta da cor mudou de lugar: atualize este teste");

        Check(UsesOfTheColor, Uses([.. editing, .. others], Types(color)), nameof(UsesOfTheColor));
        Check(UsesOfTheEditing, Uses(color, Types(editing)), nameof(UsesOfTheEditing));
    }

    [Fact]
    public void A_new_link_is_seen_and_a_comment_is_not()
    {
        var types = Types([("a.cs", "public sealed record Tint(int A);\ninternal static partial class Tables\n{\n    private enum Inner { A }\n}")]);
        Assert.Equal(["Tables", "Tint"], types.Order());
        Assert.Equal(["Services/Editing/Plan.cs: Tables Tint"], Uses([("Services/Editing/Plan.cs", "var x = Color.Tables.Of(new Tint(1), Tint.Zero);"), ("b.cs", "TintOf()")], types));
        Assert.Equal("var url = \"http://x\"; ", Comment().Replace("var url = \"http://x\"; // Tint", ""));
    }

    private static void Check(string[] listed, string[] found, string list)
    {
        string[] Links(string[] lines) => [.. lines.Select(line => line.Split(": ")).SelectMany(line => line[1].Split(' ').Select(type => $"{line[0]}: {type}"))];
        var (known, now) = (Links(listed), Links(found));
        var added = now.Except(known).ToList();
        Assert.True(added.Count == 0, $"Ligação nova entre a cor e o resto da Edição. Prefira pedir pelo que já está ligado. Se ela for mesmo necessária, " +
            $"acrescente em {list} (ColorBoundaryTests.cs) e diga o porquê no commit, para a revisão ver:\n{string.Join("\n", added)}");
        var gone = known.Except(now).ToList();
        Assert.True(gone.Count == 0, $"Ligação que acabou: tire de {list}, para ela não voltar sem ninguém ver:\n{string.Join("\n", gone)}");
    }

    private static HashSet<string> Types(IEnumerable<(string Name, string Text)> files) => files.SelectMany(file => Declared().Matches(file.Text)).Select(match => match.Groups[1].Value).ToHashSet();

    private static string[] Uses(IEnumerable<(string Name, string Text)> files, HashSet<string> types) => files
        .Select(file => (file.Name, Used: Word().Matches(file.Text).Select(match => match.Value).Where(types.Contains).Distinct().Order(StringComparer.Ordinal).ToList()))
        .Where(file => file.Used.Count > 0).Select(file => $"{file.Name}: {string.Join(' ', file.Used)}").Order(StringComparer.Ordinal).ToArray();

    [GeneratedRegex(@"(?<!:)//.*|/\*[\s\S]*?\*/")]
    private static partial Regex Comment();

    /// <summary>A type of the file itself, at the start of the line: one inside another is reached through it.</summary>
    [GeneratedRegex(@"^(?:(?:public|internal|sealed|static|abstract|partial|readonly) )*(?:record struct|record|class|struct|interface|enum) (\w+)", RegexOptions.Multiline)]
    private static partial Regex Declared();

    [GeneratedRegex(@"\w+")]
    private static partial Regex Word();
}
