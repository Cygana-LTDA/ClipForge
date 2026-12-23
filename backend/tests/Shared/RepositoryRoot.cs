using System.Runtime.CompilerServices;

/// <summary>The checkout the tests read fixtures, Skills and scripts from; compiled into both test projects.</summary>
/// <remarks><c>CLIPFORGE_REPOSITORY_ROOT</c> wins. Without it, the folder above the test DLL and then the one above
/// this source file: a build whose output is outside the repository still finds it, with no variable set.</remarks>
internal static class RepositoryRoot
{
    public const string Variable = "CLIPFORGE_REPOSITORY_ROOT";
    private const string Marker = "ClipForge.slnx";

    /// <summary>The root, or null when the tests run away from any checkout. A variable that points at another
    /// folder is an error: a test must not quietly read somewhere else.</summary>
    public static string? Find() => Find(Environment.GetEnvironmentVariable(Variable), AppContext.BaseDirectory);

    public static string Require() => Find()
        ?? throw new DirectoryNotFoundException($"Raiz do repositório ({Marker}) não encontrada. Aponte {Variable}.");

    /// <summary>A file or folder of the checkout.</summary>
    public static string PathOf(params string[] parts) => Path.Combine([Require(), .. parts]);

    internal static string? Find(string? chosen, string output)
    {
        if (!string.IsNullOrWhiteSpace(chosen))
            return File.Exists(Path.Combine(chosen, Marker))
                ? Path.GetFullPath(chosen)
                : throw new DirectoryNotFoundException($"{Variable} não aponta para a raiz do repositório: {chosen}");
        return Above(output) ?? Above(Path.GetDirectoryName(SourcePath()));
    }

    private static string? Above(string? folder)
    {
        for (var directory = string.IsNullOrEmpty(folder) ? null : new DirectoryInfo(folder); directory is not null; directory = directory.Parent)
            if (File.Exists(Path.Combine(directory.FullName, Marker))) return directory.FullName;
        return null;
    }

    private static string SourcePath([CallerFilePath] string path = "") => path;
}
