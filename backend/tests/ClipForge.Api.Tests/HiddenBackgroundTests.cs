using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>A background behind a picture that covers the screen is not blurred, and no pixel of the video changes for it.</summary>
public sealed class HiddenBackgroundTests : IDisposable
{
    private readonly string _folder = Directory.CreateTempSubdirectory("clipforge-fundo-").FullName;
    private readonly ProcessRunner _runner = new(NullLogger<ProcessRunner>.Instance);
    private static readonly SourcePicture Upright = new(1080, 1920);

    public void Dispose() => Directory.Delete(_folder, true);

    private const string Frame = """{"width":1080,"height":1920,"pix_fmt":"yuv420p","sample_aspect_ratio":"1:1"}""";

    private static string Probe(string codec, string side, string frames, string format) =>
        "{\"frames\":[" + frames + "],\"streams\":[{\"codec_name\":\"" + codec + "\"" + side + "}],\"format\":{" + format + "}}";

    [Theory]
    [InlineData("h264", "", Frame, "1080x1920")]
    [InlineData("hevc", ""","side_data_list":[{"side_data_type":"Display Matrix","rotation":-90}]""", Frame, "1920x1080")]
    [InlineData("h264", ""","side_data_list":[{"side_data_type":"Display Matrix","rotation":180}]""", Frame, "1080x1920")]
    [InlineData("h264", ""","side_data_list":[{"side_data_type":"Display Matrix","rotation":-88}]""", Frame, null)]
    [InlineData("h264", ""","side_data_list":[{"side_data_type":"Frame Cropping"}]""", Frame, null)]
    [InlineData("vp9", "", Frame, null)]
    [InlineData("h264", "", """{"width":1080,"height":1920,"pix_fmt":"yuva420p"}""", null)]
    [InlineData("h264", "", """{"width":1080,"height":1920,"pix_fmt":"yuv420p","sample_aspect_ratio":"4:3"}""", null)]
    [InlineData("h264", "", """{"width":1080,"height":1920}""", null)]
    [InlineData("h264", "", Frame + """,{"width":720,"height":1280,"pix_fmt":"yuv420p","sample_aspect_ratio":"1:1"}""", null)]
    [InlineData("h264", "", "", null)]
    public void OnlyAFileKnownForCertainHasAPicture(string codec, string side, string frames, string? expected)
    {
        var picture = SourcePicture.Parse(Probe(codec, side, frames, "\"start_time\":\"0.000000\""));
        Assert.Equal(expected, picture is null ? null : $"{picture.Width}x{picture.Height}");
    }

    [Fact]
    public void AnUnreadableOrShiftedFileHasNoPicture()
    {
        Assert.Null(SourcePicture.Parse(""));
        Assert.Null(SourcePicture.Parse("{}"));
        Assert.Null(SourcePicture.Parse(Probe("h264", "", Frame, "\"start_time\":\"90.5\"")));
        Assert.Null(SourcePicture.Parse(Probe("h264", "", Frame, "")));
    }

    [Theory]
    [InlineData(1080, 1920, 1, 0, 1, 1, true)]
    [InlineData(2160, 3840, 1, 0, 1, 1, true)]
    [InlineData(1080, 1918, 1, 0, 1, 1, false)]
    [InlineData(1078, 1920, 1, 0, 1, 1, false)]
    [InlineData(1920, 1080, 1, 0, 1, 1, false)]
    [InlineData(1080, 1920, .999, 0, 1, 1, false)]
    [InlineData(1080, 1920, 1.2, 100, 1, 1, true)]
    [InlineData(1080, 1920, 1.2, 110, 1, 1, false)]
    [InlineData(1080, 1920, 1.2, -110, 1, 1, false)]
    [InlineData(1080, 1920, 1, 0, .5, .5, true)]
    [InlineData(1080, 1920, 1, 0, .5, .6, false)]
    [InlineData(1920, 1080, 1, 0, .31640625, 1, false)]
    [InlineData(1920, 1080, 1.01, 0, .31640625, 1, true)]
    public void TheEditCoversTheScreenOrKeepsItsBackground(int width, int height, double scale, double x, double cropWidth, double cropHeight, bool covers)
    {
        foreach (var even in new[] { true, false })
        {
            var layout = new EditLayout(scale, CropWidth: cropWidth, CropHeight: cropHeight);
            Assert.Equal(covers, HiddenBackground.ByLayout(new(width, height), layout, x, 0, even, 1080, 1920));
            Assert.False(HiddenBackground.ByLayout(null, layout, x, 0, even, 1080, 1920));
        }
    }

    [Fact]
    public void AFinishingThatMovesOnTheCanvasKeepsItsBackground()
    {
        bool Covers(VideoFinish finish, SourcePicture? picture) => HiddenBackground.ByFinish(picture, finish, 1080, 1920);
        var lying = new SourcePicture(1920, 1080);
        Assert.True(Covers(new(), Upright));
        Assert.False(Covers(new(), lying));
        Assert.True(Covers(new("fill"), lying));
        Assert.False(Covers(new("fill"), null));
        Assert.False(Covers(new(Crop: new(Left: .1)), Upright));
        Assert.True(Covers(new(Crop: new(.1, .1, .1, .1)), Upright));
        Assert.True(Covers(new(Framing: new([new(0, .5, .5)])), lying));
        Assert.False(Covers(new(Framing: new([new(0, .5, .5)], Aspect: 1)), Upright));
        foreach (var name in SequenceFinishing.Geometry)
            Assert.False(Covers(new("fill", Keys: new Dictionary<string, FinishKey[]> { [name] = [new(0, 1)] }), Upright));
        Assert.False(Covers(new("fill", Live: new Dictionary<string, LiveMotion> { ["x"] = new(Wobble: new(1, 1, .6, 7)) }), Upright));
        Assert.True(Covers(new(Keys: new Dictionary<string, FinishKey[]> { ["opacity"] = [new(0, .5)], ["contrast"] = [new(0, 1.2)] }), Upright));
    }

    public static TheoryData<string, string, bool> Cuts => new()
    {
        { "9:16 exato", "1080x1920", true }, { "9:16 menor", "720x1280", true }, { "gravado de lado", "gira", true },
        { "quase 9:16", "1080x1918", false }, { "com corte", "1080x1920", true }, { "corte de largura ímpar", "1920x1080", true },
        { "maior e fora do centro", "1080x1920", true }, { "menor que a tela", "1080x1920", false },
        { "acabamento: cor, foco e opacidade", "1080x1920", true }, { "acabamento: corte", "1080x1920", true },
        { "acabamento: janela que se move", "1920x1080", true }, { "acabamento: preencher", "1080x1350", true },
        { "acabamento: zoom", "1080x1920", false }
    };

    [Theory]
    [MemberData(nameof(Cuts))]
    [Trait("Category", "Render")]
    public async Task EveryFrameOfASequenceIsTheSameWithoutTheHiddenBackground(string name, string size, bool hidden)
    {
        const int frames = 3;
        await SourceAsync(size);
        var picture = await SourcePicture.ReadAsync(_runner, Path.Combine(_folder, "fonte.mp4"), "0", [(0, .1)], default);
        Assert.NotNull(picture);
        EditLayout layout = name switch
        {
            "com corte" => new(CropX: .2, CropY: .3, CropWidth: .5, CropHeight: .5),
            "corte de largura ímpar" => new(1.01, CropX: .3, CropWidth: .31640625),
            "maior e fora do centro" => new(1.25, .13, -.11),
            "menor que a tela" => new(.9), _ => new()
        };
        VideoFinish? finish = name switch
        {
            "acabamento: cor, foco e opacidade" => new(Blur: 1.5, Keys: new Dictionary<string, FinishKey[]>
                { ["brightness"] = [new(0, .1), new(2, -.1)], ["saturation"] = [new(0, 1.4)], ["opacity"] = [new(0, .3), new(2, 1)] }),
            "acabamento: corte" => new(Crop: new(.05, .1, .15, .1)),
            "acabamento: janela que se move" => new(Framing: new([new(0, .3, .5), new(2, .7, .5)])),
            "acabamento: preencher" => new("fill"),
            "acabamento: zoom" => new(Keys: new Dictionary<string, FinishKey[]> { ["scaleX"] = [new(0, 1), new(2, 1.3)], ["scaleY"] = [new(0, 1), new(2, 1.3)] }),
            _ => null
        };
        var (plan, spec) = Plan(layout, finish, frames);
        var today = Compile(plan, spec).Graph;
        var graph = Compile(plan with { Picture = picture }, spec).Graph;
        Assert.Contains("boxblur=20:10", today);
        // The only thing that changes in the graph. A background that stays is the same command, with the same frames.
        Assert.Equal(hidden ? today.Replace("boxblur=20:10", "boxblur=20:0") : today, graph);
        if (!hidden && name != "quase 9:16") return;
        var before = await FramesAsync(plan, spec, today);
        Assert.Equal(frames, before.Length);
        if (hidden) Assert.Equal(before, await FramesAsync(plan, spec, graph));
        // The proof sees a single line of background: forced, the same case comes out different.
        else Assert.NotEqual(before, await FramesAsync(plan, spec, graph.Replace("boxblur=20:10", "boxblur=20:0")));
    }

    [Theory]
    [InlineData("1080x1920", true)]
    [InlineData("1080x1918", false)]
    [Trait("Category", "Render")]
    public async Task EveryFrameOfACutOnItsOwnIsTheSameToo(string size, bool hidden)
    {
        var source = await SourceAsync(size);
        var filters = new List<string>();
        var media = new MediaService(new Listening(_runner, filters));
        var picture = await media.ReadPictureAsync(source, 0, .1, null, default);
        Assert.NotNull(picture);
        Assert.Null(await media.ReadPictureAsync(source, 0, .1, new(ClipAppearance.FullScreen), default));
        var edit = new EditDocument(1, 0, .1, new(1.3, .2, CropX: .1, CropY: .1, CropWidth: .8, CropHeight: .8), new(), new(false, []));
        var hashes = new List<string[]>();
        foreach (var known in new[] { null, picture })
        {
            await media.RenderVerticalAsync(source, Path.Combine(_folder, "corte.mp4"), 0, .1, null, default, picture: known);
            hashes.Add(await HashAsync(["-i", "corte.mp4"]));
            await media.RenderEditAsync(source, Path.Combine(_folder, "edicao.mp4"), edit, null, false, default, known);
            hashes.Add(await HashAsync(["-i", "edicao.mp4"]));
        }
        Assert.Equal(hashes[0], hashes[2]);
        Assert.Equal(hashes[1], hashes[3]);
        Assert.NotEqual(hashes[0], hashes[1]);
        Assert.All(filters.Take(2), filter => Assert.Contains("boxblur=20:10", filter));
        Assert.Equal(hidden, filters[2].Contains("boxblur=20:0", StringComparison.Ordinal));
        Assert.Contains("boxblur=20:0", filters[3]);
    }

    private async Task<string> SourceAsync(string size)
    {
        var turned = size == "gira";
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", $"testsrc2=s={(turned ? "1920x1080" : size)}:r=30:d=0.2",
            "-frames:v", "4", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-video_track_timescale", "30", "lida.mp4"], default, _folder);
        if (turned) await _runner.RunAsync("ffmpeg", ["-v", "error", "-display_rotation", "90", "-i", "lida.mp4", "-c", "copy", "fonte.mp4"], default, _folder);
        else File.Move(Path.Combine(_folder, "lida.mp4"), Path.Combine(_folder, "fonte.mp4"));
        return Path.Combine(_folder, "fonte.mp4");
    }

    private static (SequenceRenderPlan Plan, SequenceReviewSpec Spec) Plan(EditLayout layout, VideoFinish? finish, int frames)
    {
        var (id, edit) = (Guid.NewGuid(), Guid.NewGuid());
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", "x", 0, 4_000_000 / 30, [new(0, "video", new(1, 30), 0, 4, null)]);
        var input = new SequenceSegmentInput(id, edit, null, "a", 0, frames / 30m, null, []);
        var document = SequenceProjection.Build(Guid.NewGuid(), "a", source, [input]);
        if (finish is not null)
            document = SequenceAssembler.Project(document, "a", SequenceAssembler.Apply(
                new(frames, SequenceAssembler.DefaultTracks, [SequenceAssembler.FromCut(input, 0, false, false)]),
                [new SetVideoFinish(id, finish)], false, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>()));
        return (new(document, new Dictionary<Guid, EditDocument> { [edit] = new(1, 0, .1, layout, new(), new(false, [])) }),
            new("export", 0, frames, [], null, null, null));
    }

    private async Task<string[]> FramesAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string graph)
    {
        await File.WriteAllTextAsync(Path.Combine(_folder, "sequence.ffgraph"), graph);
        return Hashes(await _runner.RunAsync("ffmpeg", Compile(plan, spec).Arguments, default, _folder));
    }

    private static (IReadOnlyList<string> Arguments, string Graph) Compile(SequenceRenderPlan plan, SequenceReviewSpec spec) =>
        plan.Compile("fonte.mp4", spec, "", true, false, false, false, false, ["-map", "[video]", "-f", "framemd5", "-"]);

    private async Task<string[]> HashAsync(string[] input) =>
        Hashes(await _runner.RunAsync("ffmpeg", ["-v", "error", .. input, "-map", "0:v", "-f", "framemd5", "-"], default, _folder));

    private static string[] Hashes(ProcessResult result) => result.StandardOutput.Split('\n', StringSplitOptions.RemoveEmptyEntries)
        .Where(line => line[0] != '#').Select(line => line.Split(',')[^1].Trim()).ToArray();

    private sealed class Listening(ProcessRunner inner, List<string> filters) : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            if (Array.IndexOf(list, "-filter_complex") is >= 0 and var at) filters.Add(list[at + 1]);
            return inner.RunAsync(executable, list, ct, workingDirectory, timeout);
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onOutput,
            Action<string>? onError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            inner.RunStreamingAsync(executable, arguments, onOutput, onError, ct, workingDirectory, timeout);
    }
}
