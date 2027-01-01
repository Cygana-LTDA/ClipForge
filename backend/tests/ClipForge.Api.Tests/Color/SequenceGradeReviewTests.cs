using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

/// <summary>A grade saved in the sequence, through the reviews, the export and the routes of the screen (docs/index.html#cor-render).</summary>
public sealed partial class SequenceReviewTests
{
    // Flat, 9:16 and with its marks, so the picture covers the screen and one pixel says it all.
    private const string Flat = "color=c=0x806040:s=90x160:r=30:d=1.2,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:range=tv:color_primaries=bt709:color_trc=bt709";

    /// <summary>What FFmpeg reads in it: the source filter rounds the colour it was asked for.</summary>
    private static readonly int[] Plain = [124, 93, 59];

    private static GradeDocument Exposure(double from, double? to = null) => new(1, 1, [to is null
        ? new("base", "adjust", Values: new Dictionary<string, double> { ["exposure"] = from })
        : new("base", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, from), new(20, to.Value)] })]);

    /// <param name="person">The network of <paramref name="reviews"/>, so that a test counts the runs of both.</param>
    private SequenceColorService Colors(TestDatabase factory, AppPaths paths, SequenceReviewService reviews, IExternalProcessRunner? person = null) =>
        new(factory, paths, new(paths, TimeProvider.System), new(_runner, cutter: person is null ? null : new(person)), reviews);

    private async Task<(Guid Project, Guid Revision, SequenceDocument Document, TestDatabase Factory, SequenceReviewService Reviews, SequenceService Sequences, string Folder)> GradedAsync(
        GradeDocument grade)
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, Flat, "anullsrc=r=48000:d=1.2");
        var segment = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Cor", [new(segment, null)]), default);
        var saved = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), initial.Revision.Id, "Cor",
            [new SetVideoFinish(segment, new(Fit: "fill", Background: "black", Grade: grade))]), false, default);
        return (project, saved.Revision!.Id, saved.Document, factory, Service(factory, paths), sequences, Path.Combine(paths.Project(project), "sequence-review"));
    }

    private static int[] Expected(GradeDocument grade, long clock)
    {
        var graded = GradeTable.Bake(Grading.At(grade, clock), SequenceGrades.Size(grade)).Sample(new(Plain[0] / 255d, Plain[1] / 255d, Plain[2] / 255d));
        return new[] { graded.R, graded.G, graded.B }.Select(value => (int)Math.Round(255 * Math.Clamp(value, 0, 1))).ToArray();
    }

    private static void Near(int[] expected, byte[] rgb) => Assert.All(expected.Zip(rgb.Skip(3 * (28 * 32 + 16)).Take(3)), pair => Assert.InRange(pair.Second - pair.First, -3, 3));

    [Fact]
    [Trait("Category", "Render")]
    public async Task ASavedGradeComesOutInTheFrameInTheStretchInTheComparisonAndInTheExport()
    {
        var grade = Exposure(-.6, .6);
        var (project, revision, document, factory, reviews, sequences, folder) = await GradedAsync(grade);
        async Task<string> Render(SequenceReviewRequest request, string name) =>
            await SaveAsync(reviews, project, revision, await RunAsync(reviews, factory, project, revision, request), name);

        var export = await Render(Request("export"), "cor.mp4");
        foreach (var frame in new long[] { 0, 10, 30 }) Near(Expected(grade, frame), await PixelBytesAsync(export, frame));
        Near(Expected(grade, 14), await PixelBytesAsync(await Render(Request("frame", 14), "cor.png"), null));
        Near(Expected(grade, 13), await PixelBytesAsync(await Render(Request("segment", 11, 16), "trecho.mp4"), 2));

        var receipt = (await reviews.ListAsync(project, revision, default)).Select(job => job.Result!).ToArray();
        Assert.All(receipt, item => Assert.EndsWith(SequenceGrades.Recipe, item.Inputs.Recipe));
        // Nothing of the animation stays behind, in the scratch or in the results.
        Assert.Empty(Directory.GetFiles(folder, "*.f32", SearchOption.AllDirectories));

        // Without a grade in this revision, and with one in the reference: the marks of the original are read for the other side.
        var bare = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), revision, "Sem cor",
            [new SetVideoFinish(document.Segments[0].Id, new(Fit: "fill", Background: "black"))]), false, default);
        var job = await RunAsync(reviews, factory, project, bare.Revision!.Id, Request("comparison", 5) with { ReferenceRevisionId = revision });
        var sides = await PixelBytesAsync(await SaveAsync(reviews, project, bare.Revision.Id, job, "lados.png"), null, "64:56");
        Assert.All(Plain.Zip(sides.Skip(3 * (28 * 64 + 16)).Take(3)), pair => Assert.InRange(pair.Second - pair.First, -3, 3));
        Assert.All(Expected(grade, 5).Zip(sides.Skip(3 * (28 * 64 + 48)).Take(3)), pair => Assert.InRange(pair.Second - pair.First, -3, 3));
        var plain = await RunAsync(reviews, factory, project, bare.Revision.Id, Request("frame", 5));
        Assert.Equal(SequenceReviewRenderer.Recipe, plain.Result!.Inputs.Recipe);
    }

    [Fact]
    public async Task AStillTableIsKeptInTheProjectAndUsedAgain()
    {
        var (project, revision, _, factory, reviews, _, folder) = await GradedAsync(Exposure(.5));
        await RunAsync(reviews, factory, project, revision, Request("frame", 3));
        var table = Assert.Single(Directory.GetFiles(Path.Combine(folder, "colors")));
        Assert.EndsWith(".cube", table);
        await RunAsync(reviews, factory, project, revision, Request("frame", 4));
        Assert.Equal(table, Assert.Single(Directory.GetFiles(Path.Combine(folder, "colors"))));
    }

    /// <summary>Two windows ask for the same light video. Each one waits for a work of its own, so who gives up takes nothing from the other.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task GivingUpTheLightVideoCleansItsFilesAndLeavesTheOtherRequestAlone()
    {
        var (project, revision, document, factory, _, _, folder) = await GradedAsync(Exposure(.5));
        var ask = Request("color-source") with { TrackId = "video", ItemId = document.Tracks.Single(track => track.Id == "video").Items.Single().Id };
        using var gaveUp = new CancellationTokenSource();
        var reviews = Service(factory, new AppPaths(Path.Combine(_root, "data")), new Halfway(_runner, gaveUp));
        var (left, kept) = (await reviews.ScheduleAsync(project, revision, ask, default), await reviews.ScheduleAsync(project, revision, ask with { RequestId = Guid.NewGuid() }, default));
        Assert.NotEqual(left.Id, kept.Id);
        await using (var db = factory.CreateDbContext())
            await Assert.ThrowsAnyAsync<OperationCanceledException>(async () => await reviews.ProcessAsync(db, await db.Jobs.SingleAsync(row => row.Id == left.Id), gaveUp.Token));
        Assert.DoesNotContain(Directory.GetFiles(folder, "*", SearchOption.AllDirectories), path => path.EndsWith(".mp4", StringComparison.Ordinal));
        Assert.Empty(Directory.GetDirectories(Path.Combine(folder, "work")));

        var done = await FinishAsync(reviews, factory, project, revision, kept.Id);
        Near(Plain, await PixelBytesAsync(await SaveAsync(reviews, project, revision, done, "leve.mp4"), 20));
    }

    /// <summary>The person gives up when FFmpeg already wrote a part of the first light video.</summary>
    private sealed class Halfway(ProcessRunner inner, CancellationTokenSource gaveUp) : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? folder = null, TimeSpan? timeout = null) =>
            inner.RunAsync(executable, arguments, ct, folder, timeout);

        public async Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? output, Action<string>? error, CancellationToken ct, string? folder = null, TimeSpan? timeout = null)
        {
            if (gaveUp.IsCancellationRequested) return await inner.RunStreamingAsync(executable, arguments, output, error, ct, folder, timeout);
            await File.WriteAllTextAsync(Path.Combine(folder!, SequenceColorPreview.SourceFile), "metade", ct);
            await gaveUp.CancelAsync();
            throw new OperationCanceledException(ct);
        }
    }

    /// <summary>The picture without the grade, the light video of it and the picture FFmpeg coloured, as the screen asks for them.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheScreenReceivesThePictureWithoutTheGradeAndTheTableThatColoursIt()
    {
        var saved = Exposure(-1);
        var (project, revision, document, factory, reviews, sequences, _) = await GradedAsync(saved);
        var item = document.Tracks.Single(track => track.Id == "video").Items.Single();
        var video = await SaveAsync(reviews, project, revision, await RunAsync(reviews, factory, project, revision,
            Request("color-source") with { TrackId = "video", ItemId = item.Id }), "leve.mp4");
        Near(Plain, await PixelBytesAsync(video, 20));
        Assert.Equal("90,160,tv,bt709,bt709,bt709,36", (await _runner.RunAsync("ffprobe", ["-v", "error", "-show_entries",
            "stream=width,height,color_range,color_space,color_transfer,color_primaries,nb_frames", "-of", "csv=p=0", video], default)).StandardOutput.Trim());

        await using var app = await StartContextApiAsync(factory, new(Path.Combine(_root, "data")), sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var root = $"/api/projects/{project}/sequence";
        var frame = $"{root}/revisions/{revision}/segments/{document.Segments[0].Id}/color/frame?frame=8";
        Near(Plain, await PictureAsync(await client.GetAsync(frame)));
        // The one that is being chosen, and not the one that was saved. The clock can be another one, as when the start was trimmed.
        var chosen = Exposure(-.6, .6);
        Near(Expected(chosen, 8), await PictureAsync(await client.PostAsync(frame, Json(Grading.Write(chosen)))));
        Near(Expected(chosen, 18), await PictureAsync(await client.PostAsync(frame + "&clock=18", Json(Grading.Write(chosen)))));
        // With the one of the sequence, which comes after and counts the frames of the sequence: here the segment is at 18 of its clock and the sequence at 8.
        var whole = new GradeDocument(1, 1, [new("tudo", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["temperature"] = [new(0, 0), new(16, 60)] })]);
        var (first, second) = (Grading.Compile(Grading.At(chosen, 18)), Grading.Compile(Grading.At(whole, 8)));
        var both = second(first(new(Plain[0] / 255d, Plain[1] / 255d, Plain[2] / 255d)).Clip()).Clip();
        Near([.. new[] { both.R, both.G, both.B }.Select(value => (int)Math.Round(255 * value))], await PictureAsync(await client.PostAsync(frame + "&clock=18",
            Json($$"""{"segment":{{Grading.Write(chosen)}},"sequence":{{Grading.Write(whole)}}}"""))));
        Near(Plain, await PictureAsync(await client.PostAsync(frame, Json("""{"segment":null,"sequence":null}"""))));
        Assert.Equal(HttpStatusCode.BadRequest, (await client.PostAsync(frame, Json("""{"segment":null,"other":null}"""))).StatusCode);

        var answer = await client.PostAsync($"{root}/color/table?frame=8", Json(Grading.Write(chosen)));
        Assert.Equal("36", answer.Headers.GetValues(SequenceColorPreview.TableSizeHeader).Single());
        Assert.Equal("application/octet-stream", answer.Content.Headers.ContentType!.MediaType);
        Assert.Equal(SequenceColorPreview.Tables(chosen, 8, null, default).Values, await answer.Content.ReadAsByteArrayAsync());

        foreach (var (wrong, message) in new[] { ("""{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust","values":{"exposure":99}}]}""", "exposure"), ("""{"version":7}""", "") })
        {
            var refused = await client.PostAsync($"{root}/color/table", Json(wrong));
            Assert.Equal(HttpStatusCode.BadRequest, refused.StatusCode);
            Assert.Contains(message, await refused.Content.ReadAsStringAsync());
        }
        // Beside the message goes what the screen needs to say it with its own names, also when the grade is inside a batch.
        const string dark = """{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust","values":{"exposure":99}}]}""";
        const string told = """{"code":"out-of-range","layer":"a","values":{"control":"exposure","min":-4,"max":4,"unit":"stops"}}""";
        var answers = new[] { await client.PostAsync($"{root}/color/table", Json(dark)), await client.PostAsync($"{root}/operations/preview", Json($$$"""
            {"contract":"clipforge.sequence-operations","version":1,"requestId":"{{{Guid.NewGuid()}}}","expectedCurrentRevisionId":"{{{revision}}}","name":"Cor","operations":[{"op":"grade-sequence","settings":{{{dark}}}}]}
            """)) };
        foreach (var body in await Task.WhenAll(answers.Select(async refused => JsonNode.Parse(await refused.Content.ReadAsStringAsync())!)))
            Assert.Equal(told, body["refusal"]!.ToJsonString());
        Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync(frame + "0000")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync($"{root}/revisions/{revision}/segments/{Guid.NewGuid()}/color/frame?frame=8")).StatusCode);
    }

    private async Task<byte[]> PictureAsync(HttpResponseMessage response)
    {
        Assert.Equal("image/png", response.Content.Headers.ContentType?.MediaType);
        var path = Path.Combine(_root, $"{Guid.NewGuid():N}.png");
        await File.WriteAllBytesAsync(path, await response.Content.ReadAsByteArrayAsync());
        return await PixelBytesAsync(path, null);
    }

    private static StringContent Json(string body) => new(body, Encoding.UTF8, MediaTypeHeaderValue.Parse("application/json"));

    /// <summary>The joint falls in the middle of the animation, and in the transition that holds the last coloured frame.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task ThePiecesOfALongExportHaveTheColoursOfASingleRun()
    {
        var source = Path.Combine(_root, "longa.mp4");
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=3", "-c:v", "libx264", "-g", "30", source], default);
        var described = new SequenceSource(Guid.NewGuid(), "longa.mp4", new string('a', 64), 0, 3_000_000, [new(0, "video", new(1, 15_360), 0, 3 * 15_360, null)]);
        AssemblySegment Cut(int id, decimal from, decimal to, long at, GradeDocument grade, FinishTransition? transition = null) =>
            SequenceAssembler.FromCut(new(new Guid(id, 0, 0, new byte[8]), null, null, $"T{id}", from, to, null, []), at, false, false) with
            { VideoFinish = new(new VideoFinish(Fit: "fill", Background: "black", Grade: grade, Transition: transition)) };
        var assembly = new SequenceAssembly(36, SequenceAssembler.DefaultTracks, [Cut(1, 0, .7m, 0, Exposure(-.6, .6)), Cut(2, 1, 1.5m, 21, Exposure(.4), new("dissolve", 6))], Format: "horizontal");
        var plan = new SequenceRenderPlan(SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Longa", described, [], "horizontal"), "Longa", assembly),
            new Dictionary<Guid, EditDocument>());
        var renderer = new SequenceReviewRenderer(_runner);
        plan = await renderer.ReadRangeAsync(plan, source, default);
        var canvas = await renderer.CanvasColorAsync(plan, source, default);
        var pieces = new List<string>();
        for (var from = 0; from < 36; from += 12) pieces.AddRange(await FramesAsync(from, from + 12));
        Assert.Equal(await FramesAsync(0, 36), pieces);

        async Task<string[]> FramesAsync(long from, long to)
        {
            var folder = Directory.CreateDirectory(Path.Combine(_root, Guid.NewGuid().ToString("N"))).FullName;
            var grades = new List<GradeFile>();
            var arguments = await SequenceReviewRenderer.PreparePieceAsync(plan, Whole with { StartFrame = from, EndFrame = to }, source, canvas, false, folder, default, grades);
            Assert.NotEmpty(grades);
            await SequenceGrades.WriteAsync(grades, folder, null, default);
            await _runner.RunAsync("ffmpeg", [.. arguments.TakeWhile(value => value != "-c:v"), "-f", "framehash", "-hash", "md5", "quadros.txt"], default, folder);
            return (await File.ReadAllLinesAsync(Path.Combine(folder, "quadros.txt"))).Where(line => line.Length > 0 && line[0] != '#').Select(line => line.Split(',')[^1].Trim()).ToArray();
        }
    }
}
