using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Theory]
    [InlineData("""{"streams":[{"pix_fmt":"yuvj420p","color_range":"pc"}]}""", true)]
    [InlineData("""{"streams":[{"pix_fmt":"yuv420p10le","color_range":"pc"}]}""", true)]
    [InlineData("""{"streams":[{"pix_fmt":"yuvj420p"}]}""", true)]
    [InlineData("""{"streams":[{"pix_fmt":"yuv420p","color_range":"tv"}]}""", false)]
    [InlineData("""{"streams":[{"pix_fmt":"yuv420p"}]}""", false)]
    [InlineData("""{"streams":[]}""", false)]
    [InlineData("{}", false)]
    public void OnlyWhatTheFileSaysMakesItFullRange(string probe, bool full) => Assert.Equal(full, SequenceReviewRenderer.IsFullRange(probe));

    /// <summary>A phone recording in the whole range comes out of the horizontal in the range of television, with the same colours, and
    /// out of the vertical as it always did.</summary>
    [Theory]
    [InlineData("horizontal", "tv")]
    [InlineData(null, "pc")]
    [Trait("Category", "Render")]
    public async Task AFullRangeOriginalIsConvertedOnlyInTheHorizontal(string? format, string range)
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false,
            "color=c=0xc8a578:s=320x180:r=30:d=0.2,scale=out_range=pc:out_color_matrix=bt709,format=yuvj420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709", "anullsrc=r=48000:d=0.2", .2);
        Assert.Equal("pc", await RangeAsync(source));
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Celular", [new(Guid.NewGuid(), null)], format), default);
        var reviews = Service(factory, paths);
        var movie = await SaveAsync(reviews, project, saved.Revision.Id, await RunAsync(reviews, factory, project, saved.Revision.Id, Request("export")), "celular.mp4");
        Assert.Equal(range, await RangeAsync(movie));
        var (before, after) = (Pixels(await PixelBytesAsync(source, null, "1920:1080"))(960, 540), Pixels(await PixelBytesAsync(movie, null, "1920:1080"))(960, 540));
        Assert.All([before.R - after.R, before.G - after.G, before.B - after.B], change => Assert.InRange(change, -4, 4));

        async Task<string> RangeAsync(string path) => (await _runner.RunAsync("ffprobe",
            ["-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_range", "-of", "csv=p=0", path], default)).StandardOutput.Trim();
    }
}
