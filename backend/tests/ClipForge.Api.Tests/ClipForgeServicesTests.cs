using System.Text.RegularExpressions;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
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

    /// <summary>Everybody edits this file when the routes live in it.</summary>
    [Fact]
    public void The_start_of_the_program_only_calls_the_routes_of_each_area()
    {
        var start = File.ReadAllText(RepositoryRoot.PathOf("backend", "src", "ClipForge.Api", "Program.cs"));
        Assert.Equal("/api/health", Assert.Single(Regex.Matches(start, """\.Map(?:Get|Post|Put|Patch|Delete|Methods|Group)\("([^"]*)""").Select(match => match.Groups[1].Value)));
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

    /// <summary>One frame at a time and one measure at a time, for everybody: the turn is a field of the service, so a second one would open a second turn.</summary>
    [Fact]
    public void The_colour_of_a_sequence_has_one_turn_for_frames_and_one_for_measures()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-services-" + Guid.NewGuid());
        try
        {
            var services = new ServiceCollection().AddClipForgeServices(new ConfigurationBuilder().Build(), Path.Combine(root, "data"));
            foreach (var type in new[] { typeof(SequenceReviewService), typeof(SequenceColorService), typeof(SequenceColorMeasure), typeof(SequenceReviewRenderer), typeof(ColorLuts) })
                Assert.Equal(ServiceLifetime.Singleton, Assert.Single(services, added => added.ServiceType == type).Lifetime);
        }
        finally { if (Directory.Exists(root)) Directory.Delete(root, true); }
    }
}
