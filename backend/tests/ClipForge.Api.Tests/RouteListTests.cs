using System.Text.Json;

namespace ClipForge.Api.Tests;

/// <summary>
/// The list that ASP.NET writes of every route (OpenAPI), for an agent to choose one with the API on (docs/index.html#api). It is out of the tests that
/// run on every change: a route without its sentence already stops in <see cref="RouteRecordTests"/>, and writing the whole list takes half a second.
/// </summary>
[Collection(LocalApi.Name)]
public sealed class RouteListTests(LocalApi api)
{
    /// <summary>It is on wherever the API is, and not only for who develops it.</summary>
    [Fact]
    public async Task The_list_of_the_routes_says_what_each_one_is_for()
    {
        using var list = JsonDocument.Parse(await api.Client.GetStringAsync("/openapi/v1.json"));
        var routes = list.RootElement.GetProperty("paths").EnumerateObject().Where(path => path.Name.StartsWith("/api/", StringComparison.Ordinal))
            .SelectMany(path => path.Value.EnumerateObject().Select(route => (Name: $"{route.Name} {path.Name}", Says: route.Value.TryGetProperty("summary", out var summary) ? summary.GetString() : null))).ToArray();
        Assert.True(routes.Length > ApiPipelineTests.Routes().Length, $"só {routes.Length} rotas na lista automática");        // the record leaves /api/health out
        Assert.Empty(routes.Where(route => string.IsNullOrEmpty(route.Says)).Select(route => route.Name));
    }
}
