using System.Reflection;

namespace ClipForge.Api.Tests;

[Collection(ModuleBoundary.Turn)]
public sealed class ModuleBoundaryTests
{
    [Fact]
    public void A_new_link_is_seen_and_a_comment_is_not()
    {
        var types = ModuleBoundary.Types([("a.cs", "public sealed record Tint(int A);\ninternal static partial class Tables\n{\n    private enum Inner { A }\n}")]);
        Assert.Equal(["Tables", "Tint"], types.Order());
        Assert.Equal(["Services/Editing/Plan.cs: Tables Tint"], ModuleBoundary.Uses([("Services/Editing/Plan.cs", "var x = Color.Tables.Of(new Tint(1), Tint.Zero);"), ("b.cs", "TintOf()")], types));
        Assert.Equal("var url = \"http://x\"; ", ModuleBoundary.WithoutComments("var url = \"http://x\"; // Tint"));
    }

    [Fact]
    public void A_link_written_only_with_var_is_seen()
    {
        var types = new HashSet<string> { nameof(InferredTint) };
        (string, string)[] files = [("Plan.cs", "internal static class InferredTintUser { var tints = InferredTintSource.Make(); }"), ("Other.cs", "public sealed class Other;")];
        Assert.Equal(["Plan.cs: InferredTint"], ModuleBoundary.Uses(files, types, [typeof(InferredTint), typeof(InferredTintUser), .. typeof(InferredTintUser).GetNestedTypes(BindingFlags.NonPublic)]));
        Assert.Empty(ModuleBoundary.Uses(files, types));
        Assert.Equal((3, 2), (InferredTintUser.Count(), InferredTintUser.CountLaterAsync().Result));
    }
}

/// <summary>For <see cref="ModuleBoundaryTests.A_link_written_only_with_var_is_seen"/>: the last one uses the first and never names it.</summary>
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
