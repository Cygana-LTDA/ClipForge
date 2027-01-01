using System.Net;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>A mask through the routes of the screen, the jobs and the export (docs/index.html#cor-mascaras).</summary>
public sealed partial class SequenceReviewTests
{
    /// <summary>In the place of the network, whose weights are not in the repository: the person is the left half of the picture.</summary>
    private sealed class HalfPerson(IExternalProcessRunner runner) : IExternalProcessRunner
    {
        internal int Runs { get; private set; }
        internal int? Fails { get; set; }
        internal CancellationTokenSource? Cancels { get; set; }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? output, Action<string>? error, CancellationToken ct, string? folder = null, TimeSpan? timeout = null) =>
            runner.RunStreamingAsync(executable, arguments, output, error, ct, folder, timeout);

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? folder = null, TimeSpan? timeout = null)
        {
            var asked = arguments.ToArray();
            if (Array.FindIndex(asked, one => one.EndsWith("person.py", StringComparison.Ordinal)) is var script && script < 0) return await runner.RunAsync(executable, asked, ct, folder, timeout);
            Runs++;
            if (Fails is { } code) throw new ProcessFailedException("python", new(code, "", "weights"));
            if (Cancels is { } source)
            {
                await File.WriteAllTextAsync(asked[script + 2], "metade", ct);
                await source.CancelAsync();
                ct.ThrowIfCancellationRequested();
            }
            var size = asked[Array.IndexOf(asked, "--size") + 1];
            await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", $"color=c=black:s={size}:r=30:d=1.2,format=gray,drawbox=w=iw/2:c=white:t=fill", "-c:v", "ffv1", asked[script + 2]], ct);
            return new(0, """{"frames": 36}""", "");
        }
    }

    private SequenceReviewService Masking(TestDatabase factory, AppPaths paths, HalfPerson person) => new(factory, paths, new(_runner, cutter: new(person)), NullLogger<SequenceReviewService>.Instance,
        OpenSequences(factory, paths), new ConfigurationBuilder().Build(), OpenBroll(factory, paths), luts: new(paths, TimeProvider.System));

    /// <summary>The upper half of the person: the picture has one quarter with colour.</summary>
    private static readonly GradeMask Quarter = new([new("pessoa", "person"),
        new("alto", "rectangle", "intersect", Values: new Dictionary<string, double> { ["y"] = .25, ["width"] = 3, ["height"] = .5, ["feather"] = 0 })]);

    private static GradeDocument Masked(GradeMask mask) => Exposure(-1) is var grade ? grade with { Layers = [grade.Layers[0] with { Mask = mask }] } : grade;

    /// <summary>The colours of the four quarters of a picture of 32 by 56: above on the left and on the right, and below.</summary>
    private static int[][] Quarters(byte[] picture) => [.. new[] { (8, 12), (24, 12), (8, 44), (24, 44) }.Select(place => picture.Skip(3 * (place.Item2 * 32 + place.Item1)).Take(3).Select(value => (int)value).ToArray())];

    [Fact]
    [Trait("Category", "Render")]
    public async Task TheScreenSeesTheMaskAndTheSameColoursAsTheExport()
    {
        var grade = Masked(Quarter);
        var (project, revision, document, factory, _, sequences, folder) = await GradedAsync(grade);
        var person = new HalfPerson(_runner);
        var paths = new AppPaths(Path.Combine(_root, "data"));
        var reviews = Masking(factory, paths, person);
        var colors = Colors(factory, paths, reviews, person);
        var segment = document.Segments[0].Id;

        // A screen does not wait for the network: it is told what to ask for.
        var refused = await Assert.ThrowsAsync<SequenceMediaException>(() => colors.ColorFrameAsync(document, segment, 8, grade, null, default));
        Uncut(refused);
        Assert.Equal(0, person.Runs);
        var item = document.Tracks.Single(track => track.Id == "video").Items.Single();
        var ask = Request("person-mask") with { TrackId = "video", ItemId = item.Id };
        var ready = await RunAsync(reviews, factory, project, revision, ask);
        var report = SequenceReviewJson.Read<SequencePersonReport>(await File.ReadAllTextAsync(await SaveAsync(reviews, project, revision, ready, "pessoa.json")));
        Assert.Equal((segment, 0L, 36L, 1), (report.SegmentId, report.StartFrame, report.EndFrame, report.Blocks.Count));
        Assert.EndsWith(PersonCut.Recipe, ready.Result!.Inputs.Recipe);

        async Task<int[][]> Shown(byte[] png, string name)
        {
            await File.WriteAllBytesAsync(Path.Combine(_root, name), png);
            return Quarters(await PixelBytesAsync(Path.Combine(_root, name), null));
        }
        var expected = Expected(Exposure(-1), 0);
        void Right(int[][] seen)
        {
            Assert.All(expected.Zip(seen[0]), pair => Assert.InRange(pair.First - pair.Second, -3, 3));
            Assert.All(seen.Skip(1), quarter => Assert.All(Plain.Zip(quarter), pair => Assert.InRange(pair.First - pair.Second, -3, 3)));
        }
        var screen = await Shown(await colors.ColorFrameAsync(document, segment, 8, grade, null, default), "tela.png");
        Right(screen);
        // The frame of the finished video, before it is compressed.
        var still = await RunAsync(reviews, factory, project, revision, Request("frame") with { StartFrame = 8 });
        var composed = Quarters(await PixelBytesAsync(await SaveAsync(reviews, project, revision, still, "quadro.png"), null));
        Assert.All(screen.SelectMany(quarter => quarter).Zip(composed.SelectMany(quarter => quarter)), pair => Assert.InRange(pair.First - pair.Second, -2, 2));
        var mask = await Shown(await colors.MaskFrameAsync(document, segment, 8, grade, "base", null, default), "mascara.png");
        Assert.Equal([[255, 255, 255], [0, 0, 0], [0, 0, 0], [0, 0, 0]], mask);
        // A layer that is off, or that changes nothing yet, already has a mask to look at.
        var off = grade with { Layers = [grade.Layers[0] with { Enabled = false, Values = null, Mask = Quarter with { Invert = true } }] };
        Assert.Equal([[0, 0, 0], [255, 255, 255], [255, 255, 255], [255, 255, 255]], await Shown(await colors.MaskFrameAsync(document, segment, 8, off, "base", null, default), "avesso.png"));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => colors.MaskFrameAsync(document, segment, 8, grade, "outra", null, default));
        Assert.Contains("imagem inteira", (await Assert.ThrowsAsync<ArgumentException>(() => colors.MaskFrameAsync(document, segment, 8, Exposure(1), "base", null, default))).Message);

        var export = await RunAsync(reviews, factory, project, revision, Request("export"));
        Assert.EndsWith(SequenceMasks.Recipe + PersonCut.Recipe, export.Result!.Inputs.Recipe);
        var video = await SaveAsync(reviews, project, revision, export, "mascara.mp4");
        foreach (var frame in new long[] { 0, 8, 35 }) Right(Quarters(await PixelBytesAsync(video, frame)));
        Assert.Equal(1, person.Runs);

        // The blocks went away to give room to others: the export makes them again, and the old answer is not repeated.
        var people = Path.Combine(folder, "people");
        foreach (var file in Directory.GetFiles(people)) File.Delete(file);
        var again = await RunAsync(reviews, factory, project, revision, ask with { RequestId = Guid.NewGuid() });
        Assert.Equal(2, person.Runs);
        Assert.NotEqual(ready.Id, again.Id);
        Assert.Single(Directory.GetFiles(people));

        await using var app = await StartContextApiAsync(factory, paths, sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var window = Masked(new([Quarter.Parts[1] with { Combine = "add" }]));
        var root = $"/api/projects/{project}/sequence";
        var answer = await client.PostAsync($"{root}/revisions/{revision}/segments/{segment}/color/mask?frame=8&layer=base", Json(Grading.Write(window)));
        Assert.Equal("image/png", answer.Content.Headers.ContentType?.MediaType);
        Assert.Equal([[255, 255, 255], [255, 255, 255], [0, 0, 0], [0, 0, 0]], await Shown(await answer.Content.ReadAsByteArrayAsync(), "rota.png"));
        // The screen that draws by itself receives the tables of each step and how they join.
        var tables = await client.PostAsync($"{root}/color/table", Json(Grading.Write(window with { Layers = [Exposure(.2).Layers[0] with { Id = "antes" }, .. window.Layers] })));
        Assert.Equal("65,65", tables.Headers.GetValues(SequenceColorPreview.TableSizeHeader).Single());
        using var steps = JsonDocument.Parse(tables.Headers.GetValues(ColorSteps.Header).Single());
        Assert.Equal([null, "base"], steps.RootElement.GetProperty("steps").EnumerateArray().Select(step => step.TryGetProperty("layer", out var layer) ? layer.GetString() : null));
        // A file of colours has no place in it.
        var cube = await client.PostAsync($"{root}/color/cube", Json(Grading.Write(window)));
        Assert.Equal(HttpStatusCode.BadRequest, cube.StatusCode);
        Assert.Contains("imagem própria", await cube.Content.ReadAsStringAsync());
    }

    /// <summary>The two grades of the screen, both unsaved, and the finished frame that has everything over it.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task AMaskIsSeenUnderTheColourOfTheSequenceAndInTheFinishedFrame()
    {
        var (project, revision, document, factory, _, _, _) = await GradedAsync(Exposure(.1));
        var person = new HalfPerson(_runner);
        var paths = new AppPaths(Path.Combine(_root, "data"));
        var reviews = Masking(factory, paths, person);
        var colors = Colors(factory, paths, reviews, person);
        var segment = document.Segments[0].Id;
        GradeDocument own = Masked(Quarter), whole = Exposure(-.5);
        string Both(GradeDocument? one, GradeDocument? two) => $$"""{"segment":{{(one is null ? "null" : Grading.Write(one))}},"sequence":{{(two is null ? "null" : Grading.Write(two))}}}""";
        var choice = SequenceColorPreview.ReadBoth(JsonDocument.Parse(Both(own, whole)).RootElement);
        Assert.Contains("máscara é por trecho", Assert.Throws<ArgumentException>(() => SequenceColorPreview.ReadBoth(JsonDocument.Parse(Both(null, own)).RootElement)).Message);

        // Nobody waits for the network here either, and the refusal says what to ask for.
        Uncut(await Assert.ThrowsAsync<SequenceMediaException>(() => colors.FinalColorFrameAsync(document, segment, 8, choice, default)));
        await RunAsync(reviews, factory, project, revision, Request("person-mask") with { TrackId = "video", ItemId = document.Tracks.Single(track => track.Id == "video").Items.Single().Id });

        async Task<int[][]> Shown(byte[] png)
        {
            var file = Path.Combine(_root, $"{Guid.NewGuid():N}.png");
            await File.WriteAllBytesAsync(file, png);
            return Quarters(await PixelBytesAsync(file, null));
        }
        var (alone, over) = (Expected(whole, 0), Expected(Exposure(-1.5), 0));
        foreach (var film in new[] { false, true })
        {
            var chosen = film ? choice with { Segment = own with { Halation = new(Values: new Dictionary<string, double> { ["strength"] = 1 }) } } : choice;
            foreach (var seen in new[] { await Shown(await colors.ColorFrameAsync(document, segment, 8, chosen.Segment, null, default, whole)), await Shown(await colors.FinalColorFrameAsync(document, segment, 8, chosen, default)) })
            {
                Assert.All(over.Zip(seen[0]), pair => Assert.InRange(pair.First - pair.Second, -3, 3));
                Assert.All(seen.Skip(1), quarter => Assert.All(alone.Zip(quarter), pair => Assert.InRange(pair.First - pair.Second, -3, 3)));
            }
        }
        Assert.Equal(1, person.Runs);
    }

    [Fact]
    public async Task WithoutTheWeightsOrWhenCancelledNothingIsLeftBehind()
    {
        var (project, revision, document, factory, _, _, folder) = await GradedAsync(Masked(Quarter));
        var person = new HalfPerson(_runner) { Fails = 3 };
        var reviews = Masking(factory, new(Path.Combine(_root, "data")), person);
        var missing = await Assert.ThrowsAsync<SequenceMediaException>(() => RunAsync(reviews, factory, project, revision, Request("frame", 3)));
        Assert.Contains("nunca os baixa sozinho", missing.Message);
        using var stop = new CancellationTokenSource();
        (person.Fails, person.Cancels) = (null, stop);
        var item = document.Tracks.Single(track => track.Id == "video").Items.Single();
        var scheduled = await reviews.ScheduleAsync(project, revision, Request("person-mask") with { TrackId = "video", ItemId = item.Id }, default);
        await using var db = factory.CreateDbContext();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => reviews.ProcessAsync(db, db.Jobs.Single(job => job.Id == scheduled.Id), stop.Token));
        Assert.Empty(Directory.Exists(folder) ? Directory.GetFiles(folder, "*.nut", SearchOption.AllDirectories) : []);
    }

    /// <summary>With the detector that comes with the program, following what was marked in the first frame.</summary>
    [PythonSchedulerFact]
    [Trait("Category", "Render")]
    public async Task AFollowedFaceBecomesAWindowThatTheEditTakes()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false,
            "testsrc2=s=640x360:r=30:d=1.5,hue=s=0[bg];mandelbrot=s=80x120:r=30,trim=end_frame=1,loop=-1:1,trim=duration=1.5[p];[bg][p]overlay=x='60+140*t':y=90:shortest=1");
        var segment = Guid.NewGuid();
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Rosto", [new(segment, null)], "horizontal"), default);
        var item = saved.Document.Tracks.Single(track => track.Kind == "video").Items[0];
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> { ["Worker:PythonExecutable"] = SchedulerRepository.Python }).Build();
        var reviews = new SequenceReviewService(factory, paths, new(_runner, configuration), NullLogger<SequenceReviewService>.Instance, OpenSequences(factory, paths), configuration, OpenBroll(factory, paths));
        var job = await RunAsync(reviews, factory, project, saved.Revision.Id, Request("mask-follow") with { TrackId = "video", ItemId = item.Id, ReframeRegion = new(60 / 640d, .25, 80 / 640d, 120 / 360d) });
        var report = SequenceReviewJson.Read<SequenceMaskFollowReport>(await File.ReadAllTextAsync(await SaveAsync(reviews, project, saved.Revision.Id, job, "rosto.json")));
        Assert.Equal((null, report.Observations), (report.Reason, report.Seen));
        // The tracker looks at a small picture and slips by some pixels of it: less than a tenth of the box.
        var part = report.Part!;
        foreach (var frame in new[] { 0, 5, 20, 40, 44 })
        {
            var now = GradeMasks.At(new([part]), frame).Parts[0];
            Assert.InRange(GradeMasks.Number(now, "x") - (60 + 140 * frame / 30d + 40) / 640, -.01, .01);
            Assert.InRange(GradeMasks.Number(now, "y") - 150 / 360d, -.015, .015);
        }
        var applied = await sequences.AssembleAsync(project, Batch(saved.Revision.Id, "Rosto", new SetVideoFinish(segment, new(Grade: Masked(new([part]))))), false, default);
        Assert.Equal(6, applied.Document.Version);
    }

    /// <summary>In the place of the tracker, which has tests of its own and takes a third of a second to look for a lost face in a picture: it sees the face where it is told to.</summary>
    private sealed class ToldTracker(IExternalProcessRunner runner, Func<int, int, bool> sees) : IExternalProcessRunner
    {
        internal List<(string[] Asked, byte[]? Before, byte[][] Pictures)> Runs { get; } = [];

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? output, Action<string>? error, CancellationToken ct, string? folder = null, TimeSpan? timeout = null) =>
            runner.RunStreamingAsync(executable, arguments, output, error, ct, folder, timeout);

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? folder = null, TimeSpan? timeout = null)
        {
            var asked = arguments.ToArray();
            if (!asked.Contains("--follow")) return await runner.RunAsync(executable, asked, ct, folder, timeout);
            var pictures = await Task.WhenAll(Directory.GetFiles(folder!, "scan-*.ppm").Order(StringComparer.Ordinal).Select(file => File.ReadAllBytesAsync(file, ct)));
            var before = Array.IndexOf(asked, "--before");
            Runs.Add((asked, before < 0 ? null : await File.ReadAllBytesAsync(asked[before + 1], ct), pictures));
            return new(0, JsonSerializer.Serialize(pictures.Select((_, index) => sees(Runs.Count - 1, index)
                ? (object)new { region = new { x = .1, y = .2, width = .25, height = .5 }, confidence = .9, gap = (string?)null } : new { region = (object?)null, confidence = .1, gap = "subject-lost" })), "");
        }
    }

    /// <summary>A long segment is looked at in stretches of thirty seconds, and the face may be away when one begins. The tracker then starts from the last picture that shows it,
    /// and not from the wall in its place.</summary>
    [PythonSchedulerFact]
    [Trait("Category", "Render")]
    public async Task TheNextStretchStartsFromTheLastPictureWithTheFace()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, "color=c=black:s=64x36:r=30:d=31,geq=lum='abs(mod(N,200)-100)+20':cb=128:cr=128", "anullsrc=r=48000:cl=mono:d=31", 31);
        var segment = Guid.NewGuid();
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Rosto", [new(segment, null)], "horizontal"), default);
        var item = saved.Document.Tracks.Single(track => track.Kind == "video").Items[0];
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> { ["Worker:PythonExecutable"] = SchedulerRepository.Python }).Build();
        // Away in the last five pictures of the first stretch and in the first five of the second.
        var tracker = new ToldTracker(_runner, (stretch, picture) => stretch == 0 ? picture < 296 : picture >= 5);
        var reviews = new SequenceReviewService(factory, paths, new(tracker, configuration), NullLogger<SequenceReviewService>.Instance, OpenSequences(factory, paths), configuration, OpenBroll(factory, paths));
        var job = await RunAsync(reviews, factory, project, saved.Revision.Id, Request("mask-follow") with { TrackId = "video", ItemId = item.Id, ReframeRegion = new(.1, .2, .25, .5) });
        var report = SequenceReviewJson.Read<SequenceMaskFollowReport>(await File.ReadAllTextAsync(await SaveAsync(reviews, project, saved.Revision.Id, job, "rosto.json")));
        Assert.Equal(2, tracker.Runs.Count);
        Assert.Equal((301, true, false), (tracker.Runs[0].Pictures.Length, tracker.Runs[0].Before is null, tracker.Runs[1].Asked.Contains("--from")));
        Assert.Equal(tracker.Runs[0].Pictures[295], tracker.Runs[1].Before);
        Assert.NotEqual(tracker.Runs[0].Pictures[296], tracker.Runs[1].Before);
        var gap = Assert.Single(report.Part!.Unseen!);
        Assert.InRange(gap.StartFrame, 886, 888);
        Assert.InRange(gap.EndFrame, 913, 915);
    }

    /// <summary>The scene changes on the very frame where the second stretch used to begin.</summary>
    [PythonSchedulerFact]
    [Trait("Category", "Render")]
    public async Task ACutBetweenTwoStretchesIsSeen()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, "color=c=black:s=64x36:r=30:d=31,geq=lum='if(lt(N,900),40,200)':cb=128:cr=128", "anullsrc=r=48000:cl=mono:d=31", 31);
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Rosto", [new(Guid.NewGuid(), null)], "horizontal"), default);
        var item = saved.Document.Tracks.Single(track => track.Kind == "video").Items[0];
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> { ["Worker:PythonExecutable"] = SchedulerRepository.Python }).Build();
        var reviews = new SequenceReviewService(factory, paths, new(new ToldTracker(_runner, (_, _) => true), configuration), NullLogger<SequenceReviewService>.Instance, OpenSequences(factory, paths), configuration, OpenBroll(factory, paths));
        var job = await RunAsync(reviews, factory, project, saved.Revision.Id, Request("mask-follow") with { TrackId = "video", ItemId = item.Id, ReframeRegion = new(.1, .2, .25, .5) });
        var report = SequenceReviewJson.Read<SequenceMaskFollowReport>(await File.ReadAllTextAsync(await SaveAsync(reviews, project, saved.Revision.Id, job, "rosto.json")));
        Assert.Equal(("internal-cut", 900L), (report.Reason, Assert.Single(report.Cuts)));
    }

    /// <summary>The program that was stopped may still hold its file for a moment. Whoever cancelled hears that, and not that a file is in use.</summary>
    [Fact]
    public async Task CancellingTheCutOutIsStillACancellationWhenItsFileIsInUse()
    {
        using var stop = new CancellationTokenSource();
        await using var held = new FileStream(Path.Combine(_root, "pessoa.nut"), FileMode.Create, FileAccess.Write, FileShare.None);
        await stop.CancelAsync();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => new PersonCutter(new Stopped()).RunAsync("fonte.mkv", new(0, "video", new(1, 30), 0, 300, null), 0, (0, 300), (32, 56), _root, stop.Token));
    }

    private sealed class Stopped : IExternalProcessRunner
    {
        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? output, Action<string>? error, CancellationToken ct, string? folder = null, TimeSpan? timeout = null) => throw new NotSupportedException();
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? folder = null, TimeSpan? timeout = null) => Task.FromCanceled<ProcessResult>(ct);
    }

    /// <summary>The refusal says as data which review makes the cut-out. The sentence is for a person.</summary>
    private static void Uncut(Exception refused)
    {
        var told = EditRefusal.Find(refused)!;
        Assert.Equal((EditRefusal.PersonMissing, "person-mask"), (told.Code, told.Values!["review"]));
        Assert.Contains("Recorte a pessoa", refused.Message);
    }

    [Fact]
    public async Task ACutOutThatDoesNotFitInTheDiskIsRefusedBeforeTheNetworkRuns()
    {
        var (project, revision, document, factory, _, _, _) = await GradedAsync(Masked(Quarter));
        var (person, paths, free) = (new HalfPerson(_runner), new AppPaths(Path.Combine(_root, "data")), 1_000_000_000L);
        var reviews = new SequenceReviewService(factory, paths, new(_runner, cutter: new(person)) { FreeBytes = _ => free }, NullLogger<SequenceReviewService>.Instance,
            OpenSequences(factory, paths), new ConfigurationBuilder().Build(), OpenBroll(factory, paths), luts: new(paths, TimeProvider.System));
        var ask = Request("person-mask") with { TrackId = "video", ItemId = document.Tracks.Single(track => track.Id == "video").Items.Single().Id };
        var refused = await Assert.ThrowsAsync<SequenceDiskException>(() => RunAsync(reviews, factory, project, revision, ask));
        Assert.Contains("1,0 GB livres", refused.Message);
        Assert.Contains("Libere pelo menos 0,1 GB", refused.Message);
        Assert.Equal(0, person.Runs);
        // Counted at 60 frames a second, this recording of 30 would still not fit.
        free = 1_010_000_000;
        Assert.Throws<SequenceDiskException>(() => SequencePiecesDisk.RequirePerson((90, 160), 1, null, free));
        await RunAsync(reviews, factory, project, revision, ask with { RequestId = Guid.NewGuid() });
        Assert.Equal(1, person.Runs);
    }

    /// <summary>Two blocks of 1280 × 720: 10 s with nothing compressed, and the two kept. A file that does not say its frames is counted at 60.</summary>
    [Theory]
    [InlineData(30d, 1_285_480_000L)]
    [InlineData(null, 1_570_960_000L)]
    [InlineData(60d, 1_570_960_000L)]
    [InlineData(120d, 2_141_920_000L)]
    public void TheRoomOfTheCutOutFollowsTheFramesOfTheRecording(double? rate, long needed)
    {
        SequencePiecesDisk.RequirePerson((1280, 720), 2, rate, needed);
        Assert.Throws<SequenceDiskException>(() => SequencePiecesDisk.RequirePerson((1280, 720), 2, rate, needed - 1));
    }

    [Fact]
    public void TheMaskOfSkinIsMadeFromTheSkinThatWasMeasured()
    {
        var face = new GradeMaskPart("rosto", "ellipse");
        var mask = new SkinMaskRequest(new(.6, .08, 50), Person: true, Face: face).Mask();
        Assert.Equal(["range", "person", "ellipse"], mask.Parts.Select(part => part.Type));
        Assert.Throws<ArgumentException>(() => new SkinMaskRequest(new(2, .08, 50)).Mask());
        Assert.Throws<ArgumentException>(() => new SkinMaskRequest(new(.6, .08, 50), Face: new("x", "person")).Mask());
    }
}
