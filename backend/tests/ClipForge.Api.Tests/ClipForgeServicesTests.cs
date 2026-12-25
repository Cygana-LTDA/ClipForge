using ClipForge.Api.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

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

    [Fact]
    public void The_daily_check_of_YouTube_is_registered_as_background_work_only()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-services-" + Guid.NewGuid());
        try
        {
            var services = new ServiceCollection().AddClipForgeServices(new ConfigurationBuilder().Build(), Path.Combine(root, "data"));

            // As background work, the tests that start this list without its background work never reach the network.
            Assert.Equal(typeof(IHostedService), Assert.Single(services, added => added.ImplementationType == typeof(YtDlpHealthMonitor)).ServiceType);
            Assert.Single(services, added => added.ServiceType == typeof(YtDlpHealthStore));
        }
        finally { if (Directory.Exists(root)) Directory.Delete(root, true); }
    }
}
