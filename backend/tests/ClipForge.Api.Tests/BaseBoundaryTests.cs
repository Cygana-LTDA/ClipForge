using System.Reflection;

namespace ClipForge.Api.Tests;

/// <summary>
/// The base is what every subject of the API uses, so it knows none of them (docs/index.html#arquitetura-fronteiras). Everything it uses of the
/// rest of the API is written here, as <see cref="ModuleBoundary"/> reads it: the list of folders in scripts/boundaries.json lets the base use the
/// models, only because it takes a member with the name of a type for a link.
/// </summary>
[Collection(ModuleBoundary.Turn)]
public sealed class BaseBoundaryTests
{
    private const string Base = "Services/Base/";

    /// <summary>The turn of the machine, for every program that starts, and the lock of a file between programs, which the queue of the machine already had. A subject may not enter here: the piece that needs one is of that subject.</summary>
    /// <remarks>«Clip», «Project» and «Usage» are members with the name of a type: the reading is by words.</remarks>
    private static readonly string[] UsesOfTheRest =
    [
        "Services/Base/FolderTurn.cs: FileLocks",
        "Services/Base/Infrastructure.cs: Clip JobMemoryMeter JobProcessPriority Project",
        "Services/Base/ProcessTreeKiller.cs: Usage",
    ];

    [Fact]
    public void The_base_knows_no_subject_of_the_api()
    {
        var files = ModuleBoundary.ReadApi();
        var common = files.Where(file => file.Name.StartsWith(Base)).ToList();
        var rest = files.Where(file => !file.Name.StartsWith(Base)).ToList();
        Assert.True(common.Count > 5 && rest.Count > 10, "a pasta da base mudou de lugar: atualize este teste");

        ModuleBoundary.Check(UsesOfTheRest, ModuleBoundary.Uses(common, ModuleBoundary.Types(rest), ModuleBoundary.ApiTypes), nameof(UsesOfTheRest), "a base e o resto da API");
        var sentences = typeof(NotFoundSentences).GetFields(BindingFlags.Static | BindingFlags.NonPublic).Select(field => $"\"{field.GetRawConstantValue()}\"").ToArray();
        Assert.True(sentences.Length >= 6, "as frases do 404 mudaram de lugar: atualize este teste");
        Assert.Equal([Base + "NotFoundSentences.cs"], files.Where(file => sentences.Any(sentence => file.Text.Contains(sentence, StringComparison.Ordinal))).Select(file => file.Name));
    }
}
