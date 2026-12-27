using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The bar of an export follows the frames that FFmpeg says it has drawn.</summary>
public sealed class SequenceProgressTests : IDisposable
{
    private readonly string root = Directory.CreateTempSubdirectory("clipforge-progress-").FullName;

    [Theory]
    [InlineData("frame=15", false, .5)]
    [InlineData("frame= 30", false, 1d)]
    [InlineData("frame=31", false, 1d)]
    [InlineData("out_time_us=500000", true, .5)]
    [InlineData("out_time_us=-9223372036854775807", true, null)]
    [InlineData("out_time_us=N/A", true, null)]
    [InlineData("out_time_us=500000", false, null)]
    [InlineData("frame=15", true, null)]
    [InlineData("frame=muitos", false, null)]
    [InlineData("progress=end", false, null)]
    public void ALineTellsHowMuchIsReadyOrNothing(string line, bool sound, double? share) => Assert.Equal(share, FfmpegProgress.Share(line, 30, sound));

    /// <summary>The vertical and the short horizontal go out in one run, a long horizontal in pieces, and a preparation may already have taken a part of the bar.</summary>
    [Theory]
    [InlineData(null, 20, false)]
    [InlineData(null, 40, false)]
    [InlineData("horizontal", 20, false)]
    [InlineData("horizontal", 20, true)]
    [InlineData("horizontal", 40, true)]
    public async Task TheBarWalksWithTheFramesAndNeverReachesTheEndBeforeTheFileIsChecked(string? format, int from, bool pieces)
    {
        var seen = new List<int>();
        var runner = new Drawing(format is null ? (1080, 1920) : (1920, 1080), () => seen.Count);
        var renderer = new SequenceReviewRenderer(runner) { PieceFrames = 30, FreeBytes = _ => long.MaxValue / 4 };
        var plan = new SequenceRenderPlan(Document(format), new Dictionary<Guid, EditDocument>());
        var spec = new SequenceReviewSpec("export", 0, 60, [], null, null, null);
        Task Report(int progress) { seen.Add(progress); return Task.CompletedTask; }

        if (pieces) await renderer.ExportPiecesAsync(plan, spec, "fonte.mp4", root, new(Path.Combine(root, "pedacos")), Report, default, from);
        else await renderer.RenderAsync(plan, null, spec, "fonte.mp4", root, Report, default, from);

        Assert.Equal(seen.Order(), seen);
        Assert.InRange(seen[^1], ProgressSpan.Drawn, 99);
        // The half that FFmpeg announced had moved the bar before it announced the rest: of the sound and of each of the two pieces, or of the whole.
        var drawing = (ProgressSpan.Drawn - from - 10) / 4;
        Assert.Subset(seen.ToHashSet(), pieces ? [from + 5, from + 10 + drawing, from + 10 + 3 * drawing] : new HashSet<int> { (from + ProgressSpan.Drawn) / 2 });
    }

    [Fact]
    public async Task AReportThatFailsStopsTheProgramBeforeItIsHeard()
    {
        var stopped = false;
        var runner = new Endless(() => stopped = true);
        await Assert.ThrowsAsync<IOException>(() => FfmpegProgress.RunAsync(runner, [], new(30, false, _ => throw new IOException("banco")), root, TimeSpan.FromMinutes(1), default));
        Assert.True(stopped);
    }

    public void Dispose() => Directory.Delete(root, recursive: true);

    private static SequenceDocument Document(string? format)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", new string('a', 64), 0, 4_000_000, [new(0, "video", new(1, 30), 0, 120, null)]);
        var cut = SequenceAssembler.FromCut(new(new(1, 0, 0, new byte[8]), null, null, "Corte", 0, 2, null, []), 0, false, false);
        return SequenceAssembler.Project(SequenceProjection.Build(new(9, 0, 0, new byte[8]), "Andamento", source, [], format), "Andamento",
            new(60, SequenceAssembler.DefaultTracks, [cut], Format: format));
    }

    /// <summary>Draws nothing: says the first half, waits until it was reported, and says the rest.</summary>
    private sealed class Drawing((int Width, int Height) screen, Func<int> reports) : IExternalProcessRunner
    {
        private int frames = 60;

        public async Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            Assert.Equal(FfmpegProgress.Arguments, list[..FfmpegProgress.Arguments.Length]);
            var piece = Path.GetFileName(workingDirectory!);
            frames = piece.StartsWith('v') && piece.EndsWith(".mov", StringComparison.Ordinal) ? 30 : 60;
            await File.WriteAllTextAsync(Path.Combine(workingDirectory!, list[^1]), piece, ct);
            var before = reports();
            foreach (var (line, sound) in new[] { ($"frame={frames / 2}", false), ($"out_time_us={frames * 1_000_000L / 60}", true) })
                if (sound == piece.StartsWith('s')) onStandardOutput!(line);
            while (reports() == before) await Task.Yield();
            onStandardOutput!("frame=" + frames);
            onStandardOutput("progress=end");
            return new(0, "", "");
        }

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            if (executable == "ffmpeg")
            {
                await File.WriteAllTextAsync(list[^1], "emendado", ct);
                frames = 60;
                return new(0, "", "");
            }
            if (list.Contains("stream=color_space,color_range")) return new(0, """{"streams":[]}""", "");
            var seconds = FormattableString.Invariant($"{frames / 30d:R}");
            var video = $$"""{"codec_type":"video","codec_name":"h264","width":{{screen.Width}},"height":{{screen.Height}},"nb_frames":"{{frames}}","start_time":"0","duration":"{{seconds}}"}""";
            string Sound(string codec) => $$"""{"codec_type":"audio","codec_name":"{{codec}}","sample_rate":"48000","start_time":"0","duration":"{{seconds}}"}""";
            var folder = Path.GetFileName(workingDirectory!);
            var streams = !folder.EndsWith(".mov", StringComparison.Ordinal) ? $"{video},{Sound("aac")}" : folder[0] == 's' ? Sound("pcm_f32le") : video;
            return new(0, $$"""{"streams":[{{streams}}]}""", "");
        }
    }

    private sealed class Endless(Action stopped) : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            throw new NotSupportedException();

        public async Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            onStandardOutput!("frame=1");
            try { await Task.Delay(Timeout.Infinite, ct); }
            finally { stopped(); }
            return new(0, "", "");
        }
    }
}
