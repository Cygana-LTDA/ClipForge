using System.Net;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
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
        var film = SegmentFilm;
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

        var table = await client.PostAsync($"{root}/color/table", Json(Grading.Write(film)));
        Assert.Equal("halation,grain", table.Headers.GetValues(SequenceEffects.MissingHeader).Single());
        Assert.False((await client.PostAsync($"{root}/color/table", Json(Grading.Write(Exposure(-.3))))).Headers.Contains(SequenceEffects.MissingHeader));
        var estimate = await client.GetStringAsync($"{root}/revisions/{revision}/export-estimate");
        Assert.Matches("\"frames\":36,\"seconds\":\\d+,\"grainBytes\":5832000,\"grainMostBytes\":7668000", estimate);
        Assert.Contains("\"code\":\"grain-size\"", await (await client.PostAsync($"{root}/color/notices", Json(Grading.Write(film)))).Content.ReadAsStringAsync());
        Assert.Equal(HttpStatusCode.BadRequest, (await client.PostAsync(frame + "&final=true&clock=3", Json(Grading.Write(film)))).StatusCode);
    }

    private static readonly GradeDocument SegmentFilm = Exposure(-.3) with { Halation = new(), Grain = new(Values: new Dictionary<string, double> { ["amount"] = 100 }) };
    private static readonly GradeDocument SequenceFilm = Exposure(.5) with { Halation = new(Values: new Dictionary<string, double> { ["threshold"] = .3, ["hue"] = 200 }), Grain = new() };

    private static StringContent Pair(GradeDocument? segment, GradeDocument? sequence) =>
        Json($$"""{"segment":{{(segment is null ? "null" : Grading.Write(segment))}},"sequence":{{(sequence is null ? "null" : Grading.Write(sequence))}}}""");

    [Fact]
    [Trait("Category", "Render")]
    public async Task TheFinalFrameTakesTheTwoColoursTogether()
    {
        var (project, revision, document, factory, _, sequences, _) = await GradedAsync(SegmentFilm);
        await using var app = await StartContextApiAsync(factory, new(Path.Combine(_root, "data")), sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var frame = $"/api/projects/{project}/sequence/revisions/{revision}/segments/{document.Segments[0].Id}/color/frame?frame=8";
        var video = await FramePixelsAsync(await client.GetAsync(frame + "&final=true"));
        // Both at once, as the screen sends them: null is no colour, and the pair gives what the saved pair gives, with a halo in each.
        async Task<byte[]> Final(string at, GradeDocument? segment, GradeDocument? sequence) => await FramePixelsAsync(await client.PostAsync(at + "&final=true", Pair(segment, sequence)));
        var saved = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), revision, "Duas cores", [new SetSequenceGrade(SequenceFilm)]), false, default);
        var other = frame.Replace($"{revision}", $"{saved.Revision!.Id}");
        var two = await FramePixelsAsync(await client.GetAsync(other + "&final=true"));
        Assert.NotEqual(video, two);
        Assert.Equal(two, await Final(frame, SegmentFilm, SequenceFilm));
        Assert.Equal(video, await Final(other, SegmentFilm, null));
        // A grade alone is the one of the segment, and the saved one of the sequence stays.
        Assert.Equal(two, await FramePixelsAsync(await client.PostAsync(other + "&final=true", Json(Grading.Write(SegmentFilm)))));
        var alone = await Final(other, null, SequenceFilm);
        Assert.NotEqual(two, alone);
        Assert.Equal(alone, await Final(frame, null, SequenceFilm));
    }

    /// <summary>Without the finished video, the halo of each one shows.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheFrameOfTheRecordingHasTheHaloOfTheTwoColours()
    {
        var (project, revision, document, factory, _, sequences, _) = await GradedAsync(SegmentFilm);
        await using var app = await StartContextApiAsync(factory, new(Path.Combine(_root, "data")), sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var frame = $"/api/projects/{project}/sequence/revisions/{revision}/segments/{document.Segments[0].Id}/color/frame?frame=8";
        var shown = new List<byte[]>();
        foreach (var (one, all) in new[] { (SegmentFilm, SequenceFilm), (SegmentFilm with { Halation = null }, SequenceFilm), (SegmentFilm, SequenceFilm with { Halation = null }) })
            shown.Add(await FramePixelsAsync(await client.PostAsync(frame, Pair(one, all))));
        Assert.NotEqual(shown[0], shown[1]);
        Assert.NotEqual(shown[0], shown[2]);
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
