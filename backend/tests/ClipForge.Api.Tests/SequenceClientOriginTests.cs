using System.Net;
using System.Net.Http.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    public async Task ARevisionKeepsWhoWroteItAndAReplayDoesNotChangeIt()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false);
        await using var app = await StartContextApiAsync(factory, paths, sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var segment = Guid.NewGuid();
        var create = new { requestId = Guid.NewGuid(), expectedCurrentRevisionId = (Guid?)null, name = "Agente", segments = new[] { new { id = segment, editRevisionId = (Guid?)null } } };
        var created = await (await client.PostAsJsonAsync($"/api/projects/{project}/sequence/revisions", create)).Content.ReadFromJsonAsync<SequenceRevision>();
        var edit = new
        {
            contract = "clipforge.sequence-operations", version = 1, requestId = Guid.NewGuid(), expectedCurrentRevisionId = created!.Revision.Id,
            name = "Pessoa", operations = new[] { new { op = "move", segmentId = segment, atFrame = 3 } },
        };
        Assert.Equal(HttpStatusCode.OK, (await ApplyAsync("editor")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await ApplyAsync(null)).StatusCode);

        await using var db = factory.CreateDbContext();
        Assert.Equal(new[] { ("Agente", "api"), ("Pessoa", "editor") },
            (await db.EditingSequenceRevisions.OrderBy(row => row.Number).ToListAsync()).Select(row => (row.Name, row.Client!)));

        async Task<HttpResponseMessage> ApplyAsync(string? origin)
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, $"/api/projects/{project}/sequence/operations/apply") { Content = JsonContent.Create(edit) };
            if (origin is not null) request.Headers.Add(RequestClient.ClientHeader, origin);
            return await client.SendAsync(request);
        }
    }
}
