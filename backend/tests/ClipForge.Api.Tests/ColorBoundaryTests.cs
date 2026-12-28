using System.Reflection;
using System.Text.RegularExpressions;
using ClipForge.Api.Services.Editing.Color;

namespace ClipForge.Api.Tests;

/// <summary>
/// The colour is a part of its own (docs/index.html#cor-codigo): every type that crosses its border is written here, both ways. Only the
/// text is read, without comments, and what the compiler wrote for a <c>var</c>, which names no type. A value that is used without
/// being kept (<c>a.Colour().Bake()</c>) passes unseen. The lists may shrink by themselves; to grow, they ask for a review.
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
        "Services/Editing/SequenceStretches.cs: GradeFile",
    ];

    /// <summary>What the colour uses of the rest of Edição, by file.</summary>
    private static readonly string[] UsesOfTheEditing =
    [
        "Services/Editing/Color/ColorEndpoints.cs: SequenceEndpoints SequenceReviewJson SequenceRevision SequenceService",
        "Services/Editing/Color/ColorFrames.cs: SequenceQcStream SequenceRenderPlan SequenceReviewRenderer SequenceReviewSpec",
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

        var api = typeof(SequenceGrades).Assembly;
        Check(UsesOfTheColor, Uses([.. editing, .. others], Types(color), api), nameof(UsesOfTheColor));
        Check(UsesOfTheEditing, Uses(color, Types(editing), api), nameof(UsesOfTheEditing));
    }

    [Fact]
    public void A_new_link_is_seen_and_a_comment_is_not()
    {
        var types = Types([("a.cs", "public sealed record Tint(int A);\ninternal static partial class Tables\n{\n    private enum Inner { A }\n}")]);
        Assert.Equal(["Tables", "Tint"], types.Order());
        Assert.Equal(["Services/Editing/Plan.cs: Tables Tint"], Uses([("Services/Editing/Plan.cs", "var x = Color.Tables.Of(new Tint(1), Tint.Zero);"), ("b.cs", "TintOf()")], types));
        Assert.Equal("var url = \"http://x\"; ", Comment().Replace("var url = \"http://x\"; // Tint", ""));
    }

    [Fact]
    public void A_link_written_only_with_var_is_seen()
    {
        var types = new HashSet<string> { nameof(InferredTint) };
        (string, string)[] files = [("Plan.cs", "internal static class InferredTintUser { var tints = InferredTintSource.Make(); }"), ("Other.cs", "public sealed class Other;")];
        Assert.Equal(["Plan.cs: InferredTint"], Uses(files, types, typeof(InferredTint).Assembly));
        Assert.Empty(Uses(files, types));
        Assert.Equal((3, 2), (InferredTintUser.Count(), InferredTintUser.CountLaterAsync().Result));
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

    private static string[] Uses(IEnumerable<(string Name, string Text)> files, HashSet<string> types, Assembly? compiled = null)
    {
        var used = files.ToDictionary(file => file.Name, file => Word().Matches(file.Text).Select(match => match.Value).Where(types.Contains).ToHashSet());
        // A type may be in several files: the link is of the one with the class inside it that keeps the variable, or of the first one,
        // unless the text of another already names it.
        var owners = files.SelectMany(file => DeclaredAnywhere().Matches(file.Text).Select(match => (Type: match.Groups[1].Value, file.Name)))
            .ToLookup(owner => owner.Type, owner => owner.Name);
        foreach (var (outer, inner, type) in compiled is null ? [] : Kept(compiled, types))
        {
            var there = owners[outer].Intersect(owners[inner]).DefaultIfEmpty(owners[outer].Order(StringComparer.Ordinal).FirstOrDefault()).OfType<string>().ToList();
            if (there.Count > 0 && !there.Any(name => used[name].Contains(type))) used[there[0]].Add(type);
        }
        return [.. used.Where(file => file.Value.Count > 0).Select(file => $"{file.Key}: {string.Join(' ', file.Value.Order(StringComparer.Ordinal))}").Order(StringComparer.Ordinal)];
    }

    /// <summary>The types that each type of the assembly keeps in a variable: a local, or a field where the compiler puts the ones of an
    /// async method, an iterator and a lambda, all in types inside the one that was written.</summary>
    private static IEnumerable<(string Outer, string Inner, string Type)> Kept(Assembly assembly, HashSet<string> types)
    {
        const BindingFlags all = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly;
        static string Written(Type type) => type.DeclaringType is { } outer ? Written(outer) : type.Name.Split('`')[0];
        // The compiler gives the types it makes a name with «<».
        static string Inner(Type type) => type.Name.Contains('<') && type.DeclaringType is { } outer ? Inner(outer) : type.Name.Split('`')[0];
        static IEnumerable<Type> Inside(Type type) => type.HasElementType ? Inside(type.GetElementType()!) : type.GetGenericArguments().SelectMany(Inside).Append(type);
        return assembly.GetTypes().SelectMany(type => type.GetFields(all).Select(field => field.FieldType)
                .Concat(type.GetMethods(all).Concat<MethodBase>(type.GetConstructors(all)).SelectMany(method => method.GetMethodBody()?.LocalVariables ?? []).Select(local => local.LocalType))
                .SelectMany(Inside).Select(kept => (Written(type), Inner(type), Written(kept))))
            .Where(link => types.Contains(link.Item3)).Distinct();
    }

    [GeneratedRegex(@"(?<!:)//.*|/\*[\s\S]*?\*/")]
    private static partial Regex Comment();

    /// <summary>A type of the file itself, at the start of the line: one inside another is reached through it.</summary>
    [GeneratedRegex(@"^(?:(?:public|internal|sealed|static|abstract|partial|readonly) )*(?:record struct|record|class|struct|interface|enum) (\w+)", RegexOptions.Multiline)]
    private static partial Regex Declared();

    [GeneratedRegex(@"^[ \t]*(?:(?:public|internal|private|protected|sealed|static|abstract|partial|readonly) )*(?:record struct|record|class|struct|interface|enum) (\w+)", RegexOptions.Multiline)]
    private static partial Regex DeclaredAnywhere();

    [GeneratedRegex(@"\w+")]
    private static partial Regex Word();
}

/// <summary>For <see cref="ColorBoundaryTests.A_link_written_only_with_var_is_seen"/>: the last one uses the first and never names it.</summary>
internal sealed record InferredTint(int Level);

internal static class InferredTintSource
{
    public static Dictionary<string, InferredTint[]> Make() => new() { ["a"] = [new(1), new(2)] };
}

internal static class InferredTintUser
{
    public static int Count()
    {
        var tints = InferredTintSource.Make();
        return tints["a"].Sum(tint => tint.Level);
    }

    public static async Task<int> CountLaterAsync()
    {
        var tints = InferredTintSource.Make();
        await Task.Yield();
        return tints["a"].Length;
    }
}
