namespace ClipForge.Api.Tests;

public sealed class ClipForgeServicesTests
{
    [Fact]
    public void A_relative_content_root_is_read_from_where_the_command_runs()
    {
        var here = Directory.GetCurrentDirectory();

        Assert.Equal(Path.GetFullPath(here), ClipForgeServices.ContentRoot(["--contentRoot", "."]));
        Assert.Equal(Path.GetFullPath(Path.Combine(here, "api")), ClipForgeServices.ContentRoot(["--contentRoot=api"]));
        Assert.Null(ClipForgeServices.ContentRoot(["--Urls", "http://127.0.0.1:0"]));
    }
}
