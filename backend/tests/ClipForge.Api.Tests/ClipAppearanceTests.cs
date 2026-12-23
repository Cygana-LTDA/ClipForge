using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class ClipAppearanceTests : IDisposable
{
    private readonly string _folder = Directory.CreateTempSubdirectory("clipforge-appearance-").FullName;
    private readonly ProcessRunner _runner = new(NullLogger<ProcessRunner>.Instance);

    public void Dispose() => Directory.Delete(_folder, true);

    [Theory]
    [InlineData(true, true, true)]
    [InlineData(false, true, true)]
    [InlineData(true, false, true)]
    [InlineData(true, true, false)]
    [InlineData(false, false, false)]
    public async Task EachDecorationTurnsOffByItselfAndTheValidatorExpectsExactlyTheChoice(bool number, bool title, bool progress)
    {
        var classic = await Ass(null);
        var appearance = new ClipAppearance(ShowNumber: number, ShowTitle: title, ShowProgress: progress);
        var content = await Ass(appearance);
        Assert.Equal(title, content.Contains("Meu título"));
        Assert.Equal(number, content.Contains("#07"));
        Assert.Equal(progress ? 40 : 0, content.Split('\n').Count(line => line.StartsWith("Dialogue: 1,", StringComparison.Ordinal)));
        Assert.Equal(number && title && progress, content == classic);
        RenderValidationService.ValidateCaptionArtifact(Ass(), false, CaptionStyles.Karaoke, null, appearance);
        if (content != classic)
            Assert.Throws<InvalidOperationException>(() =>
                RenderValidationService.ValidateCaptionArtifact(Ass(), false, CaptionStyles.Karaoke, null));
    }

    [Fact]
    public async Task OmittedAppearanceKeepsTheClassicGraphAndFullScreenDropsTheBlur()
    {
        var calls = new List<string>();
        var media = new MediaService(new FilterRecorder(calls));
        var edit = new EditDocument(1, 0, 2, new(Scale: 1.5, PositionX: .2), new(), new(false, []));
        await media.RenderVerticalAsync("a.mp4", "b.mp4", 0, 2, null, default);
        await media.RenderVerticalAsync("a.mp4", "b.mp4", 0, 2, null, default, new());
        await media.RenderEditAsync("a.mp4", "b.mp4", edit, null, false, default);
        await media.RenderVerticalAsync("a.mp4", "b.mp4", 0, 2, null, default, new(ClipAppearance.FullScreen));
        await media.RenderEditAsync("a.mp4", "b.mp4", edit with { Appearance = new(ClipAppearance.FullScreen) }, null, false, default);
        Assert.Equal("[0:v]split=2[base][front];[base]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:10[bg];" +
            "[front]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[composed]", calls[0]);
        Assert.Equal(calls[0], calls[1]);
        Assert.Contains("boxblur", calls[2]);
        Assert.All(calls.Skip(3), filter =>
        {
            Assert.DoesNotContain("boxblur", filter);
            Assert.Contains("force_original_aspect_ratio=increase,crop=1080:1920", filter);
        });
    }

    [Fact]
    public void ClassicAndOmittedAreTheSameCutAndAnUnknownBackgroundIsRefused()
    {
        Assert.Null(ClipAppearance.Serialize(null));
        Assert.Null(ClipAppearance.Serialize(new()));
        var chosen = new ClipAppearance(ClipAppearance.FullScreen, ShowTitle: false);
        Assert.Equal(chosen, ClipAppearance.Parse(ClipAppearance.Serialize(chosen)));
        Assert.Throws<ArgumentException>(() => ClipAppearance.Serialize(new("green")));
        var document = new EditDocument(1, 0, 2, new(), new(), new(false, []));
        Assert.DoesNotContain("appearance", SequenceReviewJson.Write(document));
        Assert.Throws<ArgumentException>(() => EditRevisionService.Validate(document with { Appearance = new("green") }, 10));
    }

    [Fact]
    public void ASequenceKeepsTheFullScreenOfTheSavedCut()
    {
        var finish = SequenceService.CutFraming(new(Scale: 1.2), new(ClipAppearance.FullScreen));
        Assert.Equal(("fill", "black"), (finish.Fit, finish.Background));
        var classic = SequenceService.CutFraming(new());
        Assert.Equal(("fit", "blur"), (classic.Fit, classic.Background));

        var edit = Guid.NewGuid();
        var source = new SequenceSource(Guid.NewGuid(), "a.mp4", "hash", 0, 2_000_000, [new(0, "video", new(1, 15_360), 0, 30_720, null)]);
        var document = SequenceProjection.Build(Guid.NewGuid(), "Teste", source, [new(Guid.NewGuid(), edit, null, "Corte", 0, 2, null, [])]);
        Assert.Contains("boxblur", Graph(null));
        Assert.DoesNotContain("boxblur", Graph(new(ClipAppearance.FullScreen)));

        string Graph(ClipAppearance? appearance) => new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>
            { [edit] = new(1, 0, 2, new(), new(), new(false, []), appearance) }).Compile("a.mp4",
            new("export", 0, document.DurationFrames, [], null, null, null), "b.mp4", video: true, audio: false, measure: false, image: false, wave: false).Graph;
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task FullScreenWithoutDecorationsRendersOnlyThePicture()
    {
        var source = Path.Combine(_folder, "source.mp4");
        await _runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=320x180:r=30:d=1.5", "-an", "-c:v", "libx264", source], default);
        var bare = new ClipAppearance(ClipAppearance.FullScreen, false, false, false);
        await Ass(bare);
        var media = new MediaService(_runner);
        var output = Path.Combine(_folder, "full.mp4");
        await media.RenderVerticalAsync(source, output, 0, 1.4, Ass(), default, bare);
        await new RenderValidationService(media).ValidateAsync(output, 1.4, false, false, Ass(), CaptionStyles.Karaoke, null, default, bare);
        var edited = Path.Combine(_folder, "edited.mp4");
        await media.RenderEditAsync(source, edited, new(1, 0, 1.4, new(Scale: .8), new(), new(false, []), bare), Ass(), false, default);
        foreach (var movie in new[] { output, edited })
            Assert.Equal("1:1", (await _runner.RunAsync("ffprobe", ["-v", "error", "-select_streams", "v:0", "-show_entries",
                "stream=sample_aspect_ratio", "-of", "csv=p=0", movie], default)).StandardOutput.Trim());
        var raw = Path.Combine(_folder, "pixels.raw");
        await _runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-i", output, "-vf", "scale=27:48:flags=area", "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", raw], default);
        var pixels = await File.ReadAllBytesAsync(raw);
        Assert.Equal(27 * 48 * 3, pixels.Length);
        for (var index = 0; index < pixels.Length; index += 3)
            Assert.True(pixels[index] > 220 && pixels[index + 1] < 30 && pixels[index + 2] < 30);
    }

    private string Ass() => Path.Combine(_folder, "clip.ass");

    private async Task<string> Ass(ClipAppearance? appearance)
    {
        await TranscriptService.CreateAnimatedClipAssAsync(null, Ass(), 0, 6, 7, "Meu título", default, includeCaptions: false, appearance: appearance);
        return await File.ReadAllTextAsync(Ass());
    }
}

file sealed class FilterRecorder(List<string> filters) : IExternalProcessRunner
{
    public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
        string? workingDirectory = null, TimeSpan? timeout = null) =>
        RunStreamingAsync(executable, arguments, null, null, ct, workingDirectory, timeout);

    public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
        Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
    {
        var list = arguments.ToArray();
        filters.Add(list[Array.IndexOf(list, "-filter_complex") + 1]);
        return Task.FromResult(new ProcessResult(0, "", ""));
    }
}
