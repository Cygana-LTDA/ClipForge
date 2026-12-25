using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>From what the detector saw to the operation and to the picture (docs/index.html#pessoa-deitada). The path itself is tested
/// in the Core, without media.</summary>
public sealed partial class SequenceReviewTests
{
    private static readonly PersonFramingOptions Closer = new(.5);

    /// <summary>The texts are what these requests were before the field existed: they are stored, and the signature of a result is made of them.</summary>
    [Fact]
    public void ARequestWithoutPersonFramingIsTheSameTextItAlwaysWas()
    {
        var id = Guid.Parse("11111111-1111-1111-1111-111111111111");
        var request = Request("reframing", 0, 30) with { RequestId = id, TrackId = "video", FollowPerson = true };
        Assert.Equal("""{"schema":"clipforge.sequence-review","version":1,"requestId":"11111111-1111-1111-1111-111111111111","mode":"reframing","startFrame":0,"endFrame":30,"boardCount":null,"trackId":"video","itemId":null,"referenceRevisionId":null,"textProfile":null,"reframeRegion":null,"audioLevel":null,"pause":null,"followPerson":true}""", SequenceReviewJson.Write(request));
        Assert.Equal("""{"mode":"reframing","startFrame":0,"endFrame":30,"frames":[],"trackId":"video","itemId":null,"referenceRevisionId":null,"followPerson":true}""", SequenceReviewJson.Write(request.Resolve(DocumentIn(null), null)));
        Assert.Equal("""{"mode":"frame","startFrame":3,"endFrame":4,"frames":[3],"trackId":null,"itemId":null,"referenceRevisionId":null}""", SequenceReviewJson.Write(Request("frame", 3).Resolve(DocumentIn("horizontal"), null)));
    }

    [Fact]
    public void PersonFramingIsAskedForInTheHorizontalAndRefusedAnywhereElse()
    {
        var follow = Request("reframing", 0, 30) with { TrackId = "video", FollowPerson = true };
        var spec = (follow with { PersonFraming = Closer }).Resolve(DocumentIn("horizontal"), null);
        Assert.Equal(Closer with { Amount = 1 }, spec.PersonFraming);
        Assert.Equal(spec, SequenceReviewJson.Read<SequenceReviewSpec>(SequenceReviewJson.Write(spec)) with { Frames = spec.Frames });
        Assert.Contains("Diga quanto aproximar", Refused(follow, "horizontal"));
        Assert.Contains("Tamanho da janela: use um valor entre 0.1 e 1", Refused(follow with { PersonFraming = new(2) }, "horizontal"));
        Assert.Contains("só vale no reenquadramento de um vídeo deitado", Refused(follow with { PersonFraming = Closer }, null));
        Assert.Contains("só vale no reenquadramento de um vídeo deitado", Refused(Request("frame", 0) with { PersonFraming = Closer }, "horizontal"));
        foreach (var wrong in new[] { """{"amount":1}""", """{"size":0.5,"zoom":2}""", """{"size":"0.5"}""" })
            Assert.Throws<ArgumentException>(() => SequenceReviewRequest.Parse(System.Text.Json.JsonDocument.Parse(
                $$"""{"schema":"clipforge.sequence-review","version":1,"requestId":"{{Guid.NewGuid()}}","mode":"reframing","personFraming":{{wrong}}}""").RootElement));

        static string Refused(SequenceReviewRequest request, string? format) =>
            Assert.Throws<SequenceChoiceException>(() => request.Resolve(DocumentIn(format), null)).Message;
    }

    private static SequenceDocument DocumentIn(string? format) => SequenceProjection.Build(Guid.NewGuid(), "A",
        new(Guid.NewGuid(), "a.mp4", "hash", 0, 2_000_000, [new(0, "video", new(1, 15_360), 0, 30_720, null)]),
        [new(Guid.NewGuid(), null, null, "A", 0, 2, null, [])], format);

    [Fact]
    public void AHorizontalProposalKeepsTheClockAndTheColourAndGoesOnThroughASplit()
    {
        var finish = new TimedFinish<VideoFinish>(new(Keys: new Dictionary<string, FinishKey[]>
            { ["scaleX"] = [new(0, 1.2)], ["brightness"] = [new(0, .1)] }), 40);
        var shots = new[] { Shot(100, 0, finish), Shot(220, 120, null), Shot(340, 900, null) };
        var results = SequenceReframing.Frame(shots, 1920, 1080, SequenceHorizontalPerson.Require("horizontal", true, true, Closer)!, manual: false);
        Assert.All(results, result => Assert.Equal(("proposal", null), (result.Status, result.Reason)));
        var settings = results[0].Operation!.Settings!;
        Assert.Equal(("fill", "black"), (settings.Fit, settings.Background));
        Assert.Equal(["brightness"], settings.Keys!.Keys);
        Assert.Equal((true, false), (results[0].Operation!.PreserveClock, results[1].Operation!.PreserveClock));
        Assert.Equal((40, 159, 0), (settings.Framing!.Points[0].Frame, settings.Framing.Points[^1].Frame, results[1].Operation!.Settings!.Framing!.Points[0].Frame));
        SequenceFinishing.Validate(settings, 120, 40, geometry: SequenceGeometry.Horizontal);
        Assert.InRange(Math.Abs(settings.Framing.Points[^1].X - results[1].Operation!.Settings!.Framing!.Points[0].X), 0, .008);
        Assert.Equal([PersonSeam.Same, PersonSeam.Skip], [SequenceReframing.Seam(shots[0], shots[1]), SequenceReframing.Seam(shots[1], shots[2])]);
        Assert.Equal(PersonSeam.Apart, SequenceReframing.Seam(shots[0], shots[2]));

        // Somebody's own movement stays, and the others are still framed.
        shots[0] = shots[0] with { Finish = new(settings) };
        results = SequenceReframing.Frame(shots, 1920, 1080, SequenceHorizontalPerson.Require("horizontal", true, true, Closer)!, manual: false);
        Assert.Equal(["manual-geometry", null, null], results.Select(result => result.Reason));

        // Someone who walks half of the picture during the three pieces.
        static ReframeShot Shot(long start, long source, TimedFinish<VideoFinish>? finish) => new(Guid.NewGuid(), finish, new(), start, 120,
            new(0, source * 512, (source + 120) * 512), 512, Enumerable.Range(0, 15).Select(index =>
                new ReframeSample(start + index * 8, new(.2 + (start - 100 + index * 8) / 360d * .5, .3, .08, .2), .9, null)).ToArray());
    }

    /// <summary>A region that holds still, on a real file: no Python. The proposal is drawn by the same graph as the export.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task ARegionOfTheHorizontalFillsTheScreenWithoutBarsOrStretching()
    {
        // A square target: it has to stay a square.
        var (document, source) = await LyingDocumentAsync("color=c=0x305983:s=640x360:r=30:d=0.8,drawbox=x=380:y=100:w=60:h=60:c=red:t=fill");
        var (finding, proposed) = await FrameAsync(document, source, new(.575, .25, .13, .22), follow: false, new(.5, Headroom: .2));
        Assert.Equal(("proposal", null), (finding.Status, finding.Reason));
        Assert.Equal(6, finding.Enlargement);
        Assert.Empty(finding.Review!);
        var pixels = await ScreenAsync(proposed, source, 5);
        bool Red(int x, int y) => pixels[(y * 1920 + x) * 3] > 180 && pixels[(y * 1920 + x) * 3 + 2] < 60;
        var columns = Enumerable.Range(0, 1920).Where(x => Enumerable.Range(0, 108).Any(y => Red(x, y * 10))).ToArray();
        var rows = Enumerable.Range(0, 1080).Where(y => Enumerable.Range(0, 192).Any(x => Red(x * 10, y))).ToArray();
        // 60 pixels of the original enlarged six times, both ways.
        Assert.InRange(columns.Length, 352, 368);
        Assert.InRange(rows.Length, 352, 368);
        Assert.InRange(columns.Average(), 940, 990);
        Assert.All(new[] { (2, 2), (1917, 2), (2, 1077), (1917, 1077) }, corner => Assert.True(pixels[(corner.Item2 * 1920 + corner.Item1) * 3 + 2] > 90, $"{corner}"));

        // Closer than the target allows: refused with the size that would do, and nothing to apply.
        var (refused, _) = await FrameAsync(document, source, new(.575, .25, .13, .22), follow: false, new(.2));
        Assert.Equal((SequenceHorizontalPerson.PersonTooLarge, null), (refused.Reason, refused.Operation));
        Assert.Contains("pelo menos 0,25", refused.Message);
        var (whole, _) = await FrameAsync(document, source, new(.575, .25, .13, .22), follow: false, new(1));
        Assert.Equal(("safe", null), (whole.Status, whole.Operation));
    }

    /// <summary>The whole measurement of someone who walks, with the scripts that are published: scan, tracker, path and picture.</summary>
    [PythonSchedulerFact]
    [Trait("Category", "Render")]
    public async Task ThePersonPointedAtStaysOnTheHorizontalScreen()
    {
        // The picture under the person is another one, so that the tracker has something to tell apart.
        var (document, source) = await LyingDocumentAsync("testsrc2=s=640x360:r=30:d=3,hue=s=0[bg];mandelbrot=s=80x120:r=30,trim=duration=3,loop=-1:1,trim=duration=3[p];[bg][p]overlay=x='60+140*t':y=90:shortest=1");
        var (finding, proposed) = await FrameAsync(document, source, new(60 / 640d, .25, 80 / 640d, 120 / 360d), follow: true, Closer with { LookRoom = 0 });
        Assert.Equal("proposal", finding.Status);
        Assert.DoesNotContain(finding.Samples, sample => sample.Region is null);
        var framing = Assert.IsType<SetVideoFinish>(finding.Operation).Settings!.Framing!;
        Assert.True(framing.Points.Length > 1);
        foreach (var frame in new[] { 20, 45, 70 })
        {
            var window = SequenceFraming.Window(framing, frame, 640, 360);
            Assert.InRange((60 + 140 * frame / 30d + 40 - window.Left) / window.Width, .35, .65);
        }
        Assert.Equal((6, 1920), (proposed.Version, proposed.Geometry.Width));
    }

    /// <summary>From the request to the exported file, with the detector that comes with the program: what the review proposes is accepted as
    /// it is, and the simulation and the revision are the same document.</summary>
    [PythonSchedulerFact]
    [Trait("Category", "Render")]
    public async Task TheProposalForThePersonIsAppliedAsItComes()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false,
            "testsrc2=s=640x360:r=30:d=1.5,hue=s=0[bg];mandelbrot=s=80x120:r=30,trim=end_frame=1,loop=-1:1,trim=duration=1.5[p];[bg][p]overlay=x='60+140*t':y=90:shortest=1");
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Deitada", [new(Guid.NewGuid(), null)], "horizontal"), default);
        var item = saved.Document.Tracks.Single(track => track.Kind == "video").Items[0];
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["Worker:PythonExecutable"] = SchedulerRepository.Python }).Build();
        var reviews = new SequenceReviewService(factory, paths, new(_runner, configuration), NullLogger<SequenceReviewService>.Instance,
            OpenSequences(factory, paths), configuration, OpenBroll(factory, paths));
        var job = await RunAsync(reviews, factory, project, saved.Revision.Id, Request("reframing", 0, item.End) with
            { TrackId = "video", ItemId = item.Id, ReframeRegion = new(60 / 640d, .25, 80 / 640d, 120 / 360d), FollowPerson = true, PersonFraming = Closer });
        var opened = await reviews.OpenAsync(project, saved.Revision.Id, job.Id, default);
        SequenceReframeReport report;
        using (var reader = new StreamReader(opened.Stream)) report = SequenceReviewJson.Read<SequenceReframeReport>(await reader.ReadToEndAsync());
        Assert.Equal(Closer with { Amount = 1 }, report.PersonFraming);
        Assert.All(report.Evidence, evidence => Assert.NotNull(evidence.Proposed));
        var operation = Assert.IsType<SetVideoFinish>(Assert.Single(report.Findings).Operation);
        Assert.True(operation.Settings!.Framing!.Points[^1].X > operation.Settings.Framing.Points[0].X);

        var simulated = await sequences.AssembleAsync(project, Batch(saved.Revision.Id, "Pessoa", operation), true, default);
        var applied = await sequences.AssembleAsync(project, Batch(saved.Revision.Id, "Pessoa", operation), false, default);
        Assert.Equal(SequenceReviewJson.Write(simulated.Document.Assembly), SequenceReviewJson.Write(applied.Document.Assembly));
        Assert.Equal(6, applied.Document.Version);
        Assert.NotNull((await RunAsync(reviews, factory, project, applied.Revision!.Id, Request("export"))).Result);
    }

    private async Task<(SequenceDocument Document, string Source)> LyingDocumentAsync(string video)
    {
        var (project, source, _, _, sequences) = await SetupAsync(false, video);
        return ((await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Deitada", [new(Guid.NewGuid(), null)], "horizontal"), default)).Document, source);
    }

    // One step below the request, to read the finding and the picture without a job. It writes in the document what the operation would.
    private async Task<(ReframeFinding Finding, SequenceDocument Proposed)> FrameAsync(SequenceDocument document, string source,
        SequenceReframeRegion region, bool follow, PersonFramingOptions options)
    {
        var renderer = new SequenceReviewRenderer(_runner, new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["Worker:PythonExecutable"] = SchedulerRepository.Python }).Build());
        var work = Directory.CreateDirectory(Path.Combine(_root, Guid.NewGuid().ToString("N"))).FullName;
        var publish = Directory.CreateDirectory(Path.Combine(work, "publicado")).FullName;
        var assembly = SequenceService.AssemblyBasis(document, new Dictionary<Guid, EditRevision>(), hasAudio: true);
        var item = document.Tracks.Single(track => track.Kind == "video").Items[0];
        var spec = new SequenceReviewSpec("reframing", 0, document.DurationFrames, [], "video", item.Id, null, ReframeRegion: region, FollowPerson: follow ? true : null);
        var (findings, _, _) = await renderer.MeasureAsync(new(document, new Dictionary<Guid, EditDocument>()), assembly, spec,
            await renderer.ReframeDetectorAsync(manual: !follow, default), source, work, publish, [], _ => Task.CompletedTask, options, default);
        var finding = Assert.Single(findings);
        Assert.NotEmpty(Directory.GetFiles(publish, "reframe-source-*.png"));
        var settings = (finding.Operation as SetVideoFinish)?.Settings;
        return (finding, SequenceAssembler.Project(document, document.Name, assembly with
            { Segments = assembly.Segments.Select(entry => entry with { VideoFinish = settings is null ? null : new(settings) }).ToArray() }));
    }

    private async Task<byte[]> ScreenAsync(SequenceDocument document, string source, long frame)
    {
        var work = Directory.CreateDirectory(Path.Combine(_root, Guid.NewGuid().ToString("N"))).FullName;
        await new SequenceReviewRenderer(_runner).RenderAsync(new(document, new Dictionary<Guid, EditDocument>()), null,
            new("frame", frame, frame + 1, [frame], null, null, null), source, work, _ => Task.CompletedTask, default);
        return await PixelBytesAsync(Path.Combine(work, "quadro.png"), 0, "1920:1080");
    }
}
