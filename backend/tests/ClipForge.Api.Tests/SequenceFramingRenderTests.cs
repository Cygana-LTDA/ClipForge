using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    // The brightness grows with X in the source, so an output column says which source column it came from. It is grey because
    // the colour matrix of the fixture and of the MP4 differ, and grey does not depend on it.
    private const string Ramp = "color=black:s=640x360:r=30:d=1.2,format=rgb24,geq=r='40+X*180/640':g='40+X*180/640':b='40+X*180/640'";

    [Fact]
    [Trait("Category", "Render")]
    public async Task FramingTravelsInsideTheSourceWithoutBackgroundAndSurvivesTrimAndSplit()
    {
        var (project, original, factory, paths, sequences) = await SetupAsync(false, Ramp);
        var id = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Base", [new(id, null)]), default);
        // The black background would only show up if the window failed to cover the canvas.
        var framing = new SourceFraming([new(0, 0, .5), new(10, .4, .5, "ease-in-out"), new(24, .9, .5), new(30, .6, .5)]);
        var finish = new SetVideoFinish(id, new(Fit: "fit", Background: "black", Framing: framing));
        var whole = await sequences.AssembleAsync(project, Batch(initial.Revision.Id, "Movimento", finish), false, default);
        var reviews = Service(factory, paths);
        var movie = await SaveAsync(reviews, project, whole.Revision!.Id,
            await RunAsync(reviews, factory, project, whole.Revision.Id, Request("export")), "framing.mp4");
        var ramp = await PixelBytesAsync(original, 0, "640:360");
        foreach (var frame in new[] { 0L, 5, 10, 17, 24, 27, 35 })
        {
            var window = SequenceFraming.Window(framing, frame, 640, 360);
            var pixels = await PixelBytesAsync(movie, frame, "54:96:flags=area");
            foreach (var column in new[] { 0, 13, 27, 40, 53 })
            {
                var source = window.Left + (column + .5) / 54 * window.Width;
                Assert.InRange(pixels[(48 * 54 + column) * 3] - ramp[(180 * 640 + (int)source) * 3], -4, 4);
            }
            // The still a person approves in the browser comes from the same graph as the MP4.
            var still = await SaveAsync(reviews, project, whole.Revision.Id,
                await RunAsync(reviews, factory, project, whole.Revision.Id, Request("frame", frame)), $"framing-{frame}.png");
            var shown = await PixelBytesAsync(still, null, "54:96:flags=area");
            Assert.InRange(pixels.Zip(shown, (a, b) => Math.Abs(a - b)).Average(), 0, 3);
        }

        var pieces = await sequences.AssembleAsync(project, Batch(whole.Revision.Id, "Aparado e dividido",
            new TrimSegment(id, 6, 33, null, "close"), new SplitSegment(id, Guid.NewGuid(), 14)), false, default);
        var cut = await SaveAsync(reviews, project, pieces.Revision!.Id,
            await RunAsync(reviews, factory, project, pieces.Revision.Id, Request("export")), "framing-cut.mp4");
        foreach (var frame in new[] { 0L, 13, 14, 26 })
            Assert.InRange(PixelDifference(await PixelBytesAsync(movie, frame + 6), await PixelBytesAsync(cut, frame)), 0, 2);
    }

    [Fact]
    public void FramingWithEveryPointOnBothAxesFitsTheExpressionParserAndOldFinishesKeepTheirGraph()
    {
        var id = Guid.NewGuid();
        var points = Enumerable.Range(0, SequenceFraming.MaxPoints).Select(i => new FramingPoint(i, i % 2, (i + 1) % 2, "ease-in-out")).ToArray();
        Assert.Contains(":exact=1,scale=1080:1920:flags=lanczos,", Graph(new(Framing: new(points))));
        Assert.Contains(":exact=1,scale=1080:960:flags=lanczos,", Graph(new(Framing: new(points, Aspect: 1.125))));
        Assert.Contains("[fg0]crop='max(2,floor(iw*0.9/2)*2)':'max(2,floor(ih*1/2)*2)':iw*0.1:ih*0," +
            "scale=1080:1920:force_original_aspect_ratio=increase:force_divisible_by=2,crop=1080:1920,format=yuva420p,setsar=1[f0]",
            Graph(new(Fit: "fill", Crop: new(Left: .1))));

        string Graph(VideoFinish finish)
        {
            var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", "hash", 0, 4_000_000, [new(0, "video", new(1, 15_360), 0, 61_440, null)]);
            var entry = SequenceAssembler.FromCut(new(id, null, null, "Fonte", 0, 4, null, []), 0, false, false);
            var assembly = SequenceAssembler.Apply(new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]), [new SetVideoFinish(id, finish)],
                false, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
            var document = SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", source, []), "Teste", assembly);
            return new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>()).Compile("fonte.mp4",
                new("export", 0, document.DurationFrames, [], null, null, null), "saida.mp4",
                video: true, audio: false, measure: false, image: false, wave: false).Graph;
        }
    }
}
