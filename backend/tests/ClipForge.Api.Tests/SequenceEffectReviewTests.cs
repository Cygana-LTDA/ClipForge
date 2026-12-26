using System.Net;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>Halation and grain through the reviews and the routes of the screen (docs/index.html#cor-halo-grao).</summary>
public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheFinalFrameOfTheColourRouteIsTheOneOfTheVideo()
    {
        var film = Exposure(-.3) with { Halation = new(), Grain = new(Values: new Dictionary<string, double> { ["amount"] = 100 }) };
        var (project, revision, document, factory, reviews, sequences, _) = await GradedAsync(film);
        var job = await RunAsync(reviews, factory, project, revision, Request("frame", 8));
        Assert.EndsWith(SequenceGrades.Recipe + SequenceEffects.Recipe, job.Result!.Inputs.Recipe);
        var video = await FramePixelsAsync(await SaveAsync(reviews, project, revision, job, "quadro-8.png"));

        await using var app = await StartContextApiAsync(factory, new(Path.Combine(_root, "data")), sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var root = $"/api/projects/{project}/sequence";
        var frame = $"{root}/revisions/{revision}/segments/{document.Segments[0].Id}/color/frame?frame=8";
        Assert.Equal(video, await FramePixelsAsync(await client.GetAsync(frame + "&final=true")));
        // The one that is being chosen takes the place of the saved one. The same one gives the same frame, and without the grain it is another.
        Assert.Equal(video, await FramePixelsAsync(await client.PostAsync(frame + "&final=true", Json(Grading.Write(film)))));
        Assert.NotEqual(video, await FramePixelsAsync(await client.PostAsync(frame + "&final=true", Json(Grading.Write(film with { Grain = null })))));
        // As the grade of the sequence, its grain does not replace the one of the segment, and its exposure comes on top.
        Assert.NotEqual(video, await FramePixelsAsync(await client.PostAsync(frame + "&final=true&sequence=true", Json(Grading.Write(Exposure(.5))))));

        var table = await client.PostAsync($"{root}/color/table", Json(Grading.Write(film)));
        Assert.Equal("halation,grain", table.Headers.GetValues(SequenceEffects.MissingHeader).Single());
        Assert.False((await client.PostAsync($"{root}/color/table", Json(Grading.Write(Exposure(-.3))))).Headers.Contains(SequenceEffects.MissingHeader));
        var estimate = await client.GetStringAsync($"{root}/revisions/{revision}/export-estimate");
        Assert.Matches("\"frames\":36,\"seconds\":\\d+,\"grainBytes\":5832000,\"grainMostBytes\":7668000", estimate);
        Assert.Contains("\"code\":\"grain-size\"", await (await client.PostAsync($"{root}/color/notices", Json(Grading.Write(film)))).Content.ReadAsStringAsync());
        foreach (var wrong in new[] { "&final=true&clock=3", "&sequence=true" })
            Assert.Equal(HttpStatusCode.BadRequest, (await client.PostAsync(frame + wrong, Json(Grading.Write(film)))).StatusCode);
    }

    private async Task<byte[]> FramePixelsAsync(HttpResponseMessage response)
    {
        Assert.Equal("image/png", response.Content.Headers.ContentType?.MediaType);
        var path = Path.Combine(_root, $"{Guid.NewGuid():N}.png");
        await File.WriteAllBytesAsync(path, await response.Content.ReadAsByteArrayAsync());
        return await FramePixelsAsync(path);
    }

    /// <summary>A piece of the middle at its own size: made smaller, the grain would go away.</summary>
    private Task<byte[]> FramePixelsAsync(string path) => PixelBytesAsync(path, null, "iw:ih,crop=64:64");
}
