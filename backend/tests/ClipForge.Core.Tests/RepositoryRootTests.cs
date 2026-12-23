namespace ClipForge.Core.Tests;

public sealed class RepositoryRootTests
{
    [Fact]
    public void The_root_is_found_from_the_output_from_the_source_and_from_the_variable()
    {
        var root = RepositoryRoot.Find(null, AppContext.BaseDirectory);
        Assert.NotNull(root);
        Assert.True(File.Exists(Path.Combine(root, "ClipForge.slnx")));
        Assert.Equal(root, RepositoryRoot.Find(null, Path.GetTempPath()));      // an output outside the repository
        Assert.Equal(root, RepositoryRoot.Find(root, Path.GetTempPath()));
        Assert.Throws<DirectoryNotFoundException>(() => RepositoryRoot.Find(Path.GetTempPath(), AppContext.BaseDirectory));
    }
}
