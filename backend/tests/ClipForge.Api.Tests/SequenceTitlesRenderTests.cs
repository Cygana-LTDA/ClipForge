using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task TimedTitleCrossesTheCutWithAColourPerLineAndLeavesSmoothly()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, "color=black:s=320x180:r=30:d=2", duration: 2);
        var id = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Base", [new(id, null)]), default);
        var title = new PutTitle(Guid.NewGuid(), "MMMM\nMMMM", 5, 50, new(Size: 140, Outline: 0, Shadow: 0, X: 540, Y: 600),
            ["#FF0000", "#00FF00"], FadeOutFrames: 10);
        var saved = await sequences.AssembleAsync(project, Batch(initial.Revision.Id, "Título",
            new SplitSegment(id, Guid.NewGuid(), 25), title), false, default);
        Assert.Contains(SequenceTitles.TrackId, saved.Diff.Tracks.Added);
        var recoloured = await sequences.AssembleAsync(project, Batch(saved.Revision!.Id, "Cor",
            title with { LineColors = ["#FF0000", "#0000FF"] }), true, default);
        Assert.Contains(SequenceTitles.TrackId, recoloured.Diff.Tracks.Changed);

        var reviews = Service(factory, paths);
        var movie = await SaveAsync(reviews, project, saved.Revision.Id,
            await RunAsync(reviews, factory, project, saved.Revision.Id, Request("export")), "title.mp4");
        var full = await Ink(movie, 20);
        Assert.True(full.Red > 1 && full.Green > 1 && full.RedRow < full.GreenRow);
        Assert.Equal((0, 0), await Total(movie, 4));
        // The same drawing on both sides of the cut, without a gap on the first frame of the second segment.
        Assert.InRange((await Ink(movie, 25)).Red / full.Red, .95, 1.05);
        Assert.InRange((await Ink(movie, 45)).Red / full.Red, .3, .7);
        Assert.Equal((0, 0), await Total(movie, 50));
        var still = await SaveAsync(reviews, project, saved.Revision.Id,
            await RunAsync(reviews, factory, project, saved.Revision.Id, Request("frame", 45)), "title.png");
        var difference = PixelDifference(await PixelBytesAsync(movie, 45), await PixelBytesAsync(still, null));
        Assert.InRange(difference, 0, 2);

        async Task<(int, int)> Total(string path, long frame)
        {
            var ink = await Ink(path, frame);
            return ((int)ink.Red, (int)ink.Green);
        }

        async Task<(double Red, double Green, double RedRow, double GreenRow)> Ink(string path, long frame)
        {
            var pixels = await PixelBytesAsync(path, frame, "54:96:flags=area");
            double red = 0, green = 0, redRow = 0, greenRow = 0;
            for (var index = 0; index < pixels.Length; index += 3)
            {
                var row = index / 3 / 54;
                // A small threshold ignores the chroma noise of the encoder.
                double r = Math.Max(0, pixels[index] - 8), g = Math.Max(0, pixels[index + 1] - 8);
                red += r; green += g; redRow += r * row; greenRow += g * row;
            }
            return (red / 1000, green / 1000, red == 0 ? 0 : redRow / red, green == 0 ? 0 : greenRow / green);
        }
    }
}
