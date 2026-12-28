using System.Collections.Concurrent;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>A movie drawn a few cuts at a time (docs/index.html#exportacao-por-trechos).</summary>
public sealed class SequenceStretchesTests : IDisposable
{
    private readonly string root = Directory.CreateTempSubdirectory("clipforge-stretches-").FullName;
    private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);

    /// <summary>Every joint has something across it: a transition that holds the cut before, a title, a colour that moves, a blur. The encoder works here with one thread: with
    /// the two of the render, x264 gives another file now and then to the same pictures, also in one run (28/12/2026, 3 in 12 with the machine busy).</summary>
    [Theory]
    [InlineData("export", "format=yuv420p")]                                                                    // says nothing of its colours
    [InlineData("qc", "scale=out_range=pc:out_color_matrix=bt709,format=yuvj420p,setparams=colorspace=bt709")]     // as many phones record
    [Trait("Category", "Render")]
    public async Task TheFileIsTheOneOfASingleRunByteByByte(string mode, string picture) =>
        await SameAsync(mode, picture, new SequenceRenderPlan(Document(4, 6), new Dictionary<Guid, EditDocument>(), new SequenceFonts()), 4);

    /// <summary>The music goes along the whole movie. The B-roll goes from 5 to 17: it starts and ends inside a cut, and has the joints of 6 and 12 across it.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task AMusicAndABrollAcrossTheJointsAreTheOnesOfASingleRunByteByByte()
    {
        await using var added = new Layers();
        await SameAsync("export", "format=yuv420p", await added.OnAsync(new(Document(4, 6, plain: true), new Dictionary<Guid, EditDocument>()), runner, root), 6);
    }

    private async Task SameAsync(string mode, string picture, SequenceRenderPlan plan, int expected)
    {
        var source = await SourceAsync("180x320", picture);
        var spec = new SequenceReviewSpec(mode, 0, 24, [], null, null, null);
        var whole = await RenderAsync(new(new OneThread(runner)) { DrawnMiB = double.MaxValue }, 1);
        var divided = await RenderAsync(new(new OneThread(runner)) { DrawnMiB = 1, SoundCuts = 3 }, expected);
        Assert.Equal(whole.Keys.Order(), divided.Keys.Order());
        Assert.All(whole, file => Assert.True(file.Value.AsSpan().SequenceEqual(divided[file.Key]), file.Key));

        async Task<Dictionary<string, byte[]>> RenderAsync(SequenceReviewRenderer renderer, int stretches)
        {
            var work = Directory.CreateDirectory(Path.Combine(root, $"{mode}-{stretches}")).FullName;
            var read = await renderer.ReadPictureAsync(await renderer.ReadRangeAsync(plan, source, default), spec, source, default);
            Assert.Equal(stretches, renderer.Stretches(read, spec).Count);
            await renderer.RenderAsync(read, null, spec, source, work, _ => Task.CompletedTask, default);
            Assert.Empty(Directory.GetDirectories(work, "trecho-*"));
            return Directory.GetFiles(work).Where(path => Path.GetExtension(path) is ".mp4" or ".json").ToDictionary(path => Path.GetFileName(path)!, File.ReadAllBytes);
        }
    }

    /// <summary>A long horizontal export has its own pieces, and a heavy piece is drawn in stretches: each piece that is kept, and the movie, are the ones of a run for each piece.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task APieceOfAHorizontalExportIsTheOneOfASingleRunByteByByte()
    {
        var source = await SourceAsync("320x180", "format=yuv420p");
        var spec = new SequenceReviewSpec("export", 0, 32, [], null, null, null);
        await using var added = new Layers();
        var plan = await added.OnAsync(new(Document(4, 8, format: "horizontal"), new Dictionary<Guid, EditDocument>(), new SequenceFonts()), runner, root);
        var whole = await ExportAsync(new(new OneThread(runner)) { PieceFrames = 16, DrawnMiB = double.MaxValue }, "inteiros", 1, 1);
        var divided = await ExportAsync(new(new OneThread(runner)) { PieceFrames = 16, DrawnMiB = 1 }, "divididos", 3, 3);
        Assert.Equal(["s000.mov", "sequencia.mp4", "v000.mov", "v001.mov"], whole.Keys.Order());
        Assert.Equal(whole.Keys.Order(), divided.Keys.Order());
        Assert.All(whole, file => Assert.True(file.Value.AsSpan().SequenceEqual(divided[file.Key]), file.Key));
        // Only what is drawn in stretches says so in its receipt, for a change in them to make it again.
        Assert.Equal([true, false, false], new[] { "s000.mov", "v000.mov", "v001.mov" }.Select(piece => MadeOf("inteiros", piece) == MadeOf("divididos", piece)));

        string MadeOf(string name, string piece) => JsonDocument.Parse(File.ReadAllText(Path.Combine(root, name, "pedacos", piece + ".json"))).RootElement.GetProperty("made").GetString()!;

        async Task<Dictionary<string, byte[]>> ExportAsync(SequenceReviewRenderer renderer, string name, params int[] stretches)
        {
            Assert.True(renderer.InPieces(plan.Document, spec));
            Assert.Equal(stretches, SequenceReviewRenderer.Windows(spec, 16).Select(piece => renderer.Stretches(plan, piece).Count));
            var work = Directory.CreateDirectory(Path.Combine(root, name)).FullName;
            var pieces = new SequencePieces(Path.Combine(work, "pedacos"));
            await renderer.ExportPiecesAsync(await renderer.ReadPictureAsync(await renderer.ReadRangeAsync(plan, source, default), spec, source, default), spec, source, work, pieces, _ => Task.CompletedTask, default);
            return Directory.GetFiles(pieces.Folder, "*.mov").Append(Path.Combine(work, "sequencia.mp4")).ToDictionary(path => Path.GetFileName(path)!, File.ReadAllBytes);
        }
    }

    private async Task<string> SourceAsync(string size, string picture)
    {
        var source = Path.Combine(root, "fonte.mp4");
        await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", $"testsrc2=s={size}:r=30:d=2", "-f", "lavfi", "-i", "aevalsrc=0.3*sin(2*PI*(200+60*t)*t):s=44100:d=2",
            "-vf", picture, "-c:v", "libx264", "-g", "15", "-c:a", "aac", source], default);
        return source;
    }

    /// <summary>A moving B-roll and a music that starts again, both across the joints.</summary>
    private sealed class Layers : IAsyncDisposable
    {
        private readonly SequenceBrollInputs films = new();
        private SequenceMusicInput? music;

        internal async Task<SequenceRenderPlan> OnAsync(SequenceRenderPlan plan, ProcessRunner runner, string root)
        {
            var (film, song) = (Path.Combine(root, "filme.mp4"), Path.Combine(root, "musica.wav"));
            await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "mandelbrot=s=160x120:r=25", "-t", "1", "-pix_fmt", "yuv420p", "-c:v", "libx264", film,
                "-f", "lavfi", "-i", "aevalsrc=0.2*sin(2*PI*(300+400*t)*t):s=48000:d=0.6", "-map", "1:a", "-ac", "2", "-c:a", "pcm_s16le", song], default);
            var asset = new SequenceBrollAsset("filme", new(new string('b', 64), "mp4", new FileInfo(film).Length, 160, 120, 1), Credit);
            var sound = new SequenceMusicMedia(new string('f', 64), "wav", new FileInfo(song).Length, 28_800, -14);
            films.Add(asset.Media, File.OpenRead(film));
            music = new(sound, File.OpenRead(song), new Dictionary<Guid, AssemblyTranscript>());
            var end = plan.Document.DurationFrames;
            var document = plan.Document with { Assembly = plan.Document.Assembly! with { Music = new(sound.Sha256, 2, end - 2, 0, -6, 6, 6, Loop: true) } };
            return plan with { Document = SequenceBroll.Project(document, document.Name, [new(new Guid(5, 5, 5, new byte[8]), 5, end - 7, asset)]), VisualInputs = films, Music = music };
        }

        private static readonly SequenceBrollCredit Credit = new("Teste", "Teste", "Uso de teste", "Sintético", new(2026, 12, 28), null, null, null, []);

        public async ValueTask DisposeAsync()
        {
            await films.DisposeAsync();
            if (music is not null) await music.DisposeAsync();
        }
    }

    /// <summary>Windows takes a command of some 170 inputs, and one run used to open every cut.</summary>
    [Theory]
    [InlineData("export")]
    [InlineData("qc")]
    public async Task NoCommandOpensManyCutsHoweverManyThereAre(string mode)
    {
        const int cuts = 400;
        var programs = new Programs();
        var seen = new List<int>();
        var renderer = new SequenceReviewRenderer(programs);
        var plan = new SequenceRenderPlan(Document(cuts, 1, plain: true), new Dictionary<Guid, EditDocument>());
        var spec = new SequenceReviewSpec(mode, 0, cuts, [], null, null, null);
        programs.Lengths = renderer.Stretches(plan, spec).ToDictionary(stretch => $"trecho-{stretch.StartFrame}", stretch => stretch.EndFrame - stretch.StartFrame);
        // The measures of the control come from FFmpeg, and here nothing is measured.
        var error = await Record.ExceptionAsync(() => renderer.RenderAsync(plan, null, spec, "fonte.mp4", root, progress => { seen.Add(progress); return Task.CompletedTask; }, default));
        Assert.Equal(mode == "qc", error is not null);
        Assert.Equal(cuts, programs.Encoded);
        Assert.All(programs.Commands, command => Assert.InRange(command.Count(argument => argument == "-i"), 1, SequenceReviewRenderer.UsualSoundCuts + 1));
        Assert.All(programs.Commands, command => Assert.True(command.Sum(argument => argument.Length + 3) < 32_000));
        Assert.Equal(seen.Order(), seen);
        Assert.InRange(seen[^1], ProgressSpan.Drawn, 99);
        Assert.True(seen.Distinct().Count() > 5);
    }

    /// <summary>FFmpeg may end well and early, and then the person reads this.</summary>
    [Fact]
    public async Task AStretchWithFewerPicturesIsSaidInPortuguese()
    {
        var programs = new Programs();
        var renderer = new SequenceReviewRenderer(programs) { DrawnMiB = 1 };
        var plan = new SequenceRenderPlan(Document(2, 4, plain: true), new Dictionary<Guid, EditDocument>());
        programs.Lengths = new() { ["trecho-0"] = 4, ["trecho-4"] = 3 };
        var error = await Assert.ThrowsAnyAsync<IOException>(() => renderer.RenderAsync(plan, null, new("export", 0, 8, [], null, null, null), "fonte.mp4", root, _ => Task.CompletedTask, default));
        Assert.Equal("Um trecho do vídeo saiu com quadros a menos.", error.Message);
    }

    /// <summary>They meet where a layer starts or ends, and what fits is one run, as it always was.</summary>
    [Fact]
    public void AStretchHoldsWhatFitsAndNoCutIsLeftOut()
    {
        var document = Document(12, 20, plain: true);
        IReadOnlyList<(long From, long To)> Of(double most) => SequenceReviewMemory.Stretches(document, 0, 240, 1920, 1080, "h264", most, most);
        Assert.Equal([(0L, 240L)], SequenceReviewMemory.Stretches(document, 0, 240, 1920, 1080, "h264", 2000, 600));
        var few = Of(600);
        Assert.InRange(few.Count, 3, 6);
        Assert.Equal((0L, 240L), (few[0].From, few[^1].To));
        Assert.All(few.Zip(few.Skip(1)), pair => Assert.Equal(pair.First.To, pair.Second.From));
        Assert.All(few, stretch => Assert.Equal(0, stretch.From % 20));
        // A cut that alone weighs more than what is asked is still drawn.
        Assert.Equal(12, Of(1).Count);
        // A window that starts in the middle of a cut keeps its ends.
        var inside = SequenceReviewMemory.Stretches(document, 30, 190, 1920, 1080, "h264", 1, 1);
        Assert.Equal((30L, 40L), inside[0]);
        Assert.Equal((180L, 190L), inside[^1]);
    }

    [Fact]
    public void ASoundWithMoreCutsThanACommandTakesIsDividedWhereTheyStart()
    {
        var document = Document(200, 2, plain: true);
        var windows = new SequenceReviewRenderer(runner).SoundWindows(document, new("export", 0, 400, [], null, null, null));
        Assert.Equal([(0L, 120L), (120L, 240L), (240L, 360L), (360L, 400L)], windows.Select(window => (window.StartFrame, window.EndFrame)));
    }

    [Fact]
    public async Task BytesGoFromOneProgramToAnotherAndWhoeverFailsEndsBoth()
    {
        string[] copy = ["-v", "error", "-f", "data", "-i", "pipe:0", "-map", "0", "-c", "copy", "-f", "data", "pipe:1"];
        var sent = Enumerable.Range(0, 300_000).Select(value => (byte)(value * 7)).ToArray();
        using var received = new MemoryStream();
        await runner.RunPipedAsync("ffmpeg", copy, async (input, ct) => await input.WriteAsync(sent, ct), (output, ct) => output.CopyToAsync(received, ct), default);
        Assert.Equal(sent, received.ToArray());

        // Whoever writes gives up: the program, that would wait for the rest, does not stay behind.
        var gaveUp = await Assert.ThrowsAsync<InvalidDataException>(() => runner.RunPipedAsync("ffmpeg", copy, (_, _) => throw new InvalidDataException("sem quadros"), null, default));
        Assert.Equal("sem quadros", gaveUp.Message);
        // The program refuses: what it says is the reason, and not the pipe that it broke.
        var refused = await Assert.ThrowsAsync<ProcessFailedException>(() => runner.RunPipedAsync("ffmpeg", ["-v", "error", "-i", "nao-existe.mp4", "-f", "null", "-"],
            async (input, ct) => { while (true) await input.WriteAsync(sent, ct); }, null, default));
        Assert.Contains("nao-existe.mp4", refused.Result.StandardError);
        using var stop = new CancellationTokenSource(TimeSpan.FromMilliseconds(200));
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => runner.RunPipedAsync("ffmpeg", copy, (_, ct) => Task.Delay(Timeout.Infinite, ct), null, stop.Token));
    }

    public void Dispose() => Directory.Delete(root, recursive: true);

    private static SequenceDocument Document(int cuts, int frames, bool plain = false, string? format = null)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", new string('a', 64), 0, 2_000_000,
            [new(0, "video", new(1, 15_360), 0, 2 * 15_360, null), new(1, "audio", new(1, 44_100), 0, 2 * 44_100, 44_100)]);
        var segments = Enumerable.Range(0, cuts).Select(index =>
        {
            var from = index * 7 % 40 / 30m;
            var cut = SequenceAssembler.FromCut(new(new Guid(index + 1, 0, 0, new byte[8]), null, null, $"T{index}", from, from + frames / 30m, null,
                plain ? [] : [new($"c{index}", 0, .2m, $"Legenda {index}", null, null)]), (long)index * frames, true, !plain);
            return plain ? cut : cut with { VideoFinish = new(new VideoFinish(Blur: index == 1 ? 4 : 0, Transition: index is 2 or 3 ? new("dissolve", 4) : null, Grade: index % 2 == 0 ? Rising : null)) };
        }).ToArray();
        TimedTitle[]? titles = plain ? null : [new(new Guid(9, 9, 9, new byte[8]), "Título que atravessa", 4, (long)cuts * frames - 4, new(Size: 90, X: 540, Y: 320))];
        return SequenceAssembler.Project(SequenceProjection.Build(new Guid(7, 7, 7, new byte[8]), "Trechos", source, [], format), "Trechos",
            new((long)cuts * frames, SequenceAssembler.DefaultTracks, segments, Titles: titles, Format: format));
    }

    private static readonly GradeDocument Rising = new(1, 1, [new("base", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(5, .5)] })]);

    private sealed class OneThread(ProcessRunner real) : IExternalProcessRunner
    {
        private static IEnumerable<string> Alone(IEnumerable<string> arguments)
        {
            var before = "";
            foreach (var argument in arguments)
            {
                yield return before == "-threads:v" ? "1" : argument;
                before = argument;
            }
        }

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            real.RunAsync(executable, Alone(arguments), ct, workingDirectory, timeout);

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => real.RunStreamingAsync(executable, Alone(arguments), onStandardOutput, onStandardError, ct, workingDirectory, timeout);

        public Task<ProcessResult> RunPipedAsync(string executable, IEnumerable<string> arguments, Func<Stream, CancellationToken, Task>? write, Func<Stream, CancellationToken, Task>? read,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) => real.RunPipedAsync(executable, Alone(arguments), write, read, ct, workingDirectory, timeout);
    }

    /// <summary>Programs that draw nothing and give what was asked of them.</summary>
    private sealed class Programs : IExternalProcessRunner
    {
        private const int Picture = 1080 * 1920 * 3 / 2;
        internal ConcurrentBag<string[]> Commands { get; } = [];
        /// <summary>Frames of each stretch, by its folder.</summary>
        internal Dictionary<string, long> Lengths { get; set; } = [];
        internal long Encoded { get; private set; }

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            if (executable == "ffprobe" && list.Contains("json"))
            {
                const string sound = """{"codec_type":"audio","codec_name":"aac","sample_rate":"48000","start_time":"0","duration":"13.333333"}""";
                return new(0, list.Any(value => value.Contains("color_transfer", StringComparison.Ordinal)) ? """{"streams":[{"color_range":"tv"}]}"""
                    : $$"""{"streams":[{"codec_type":"video","codec_name":"h264","width":1080,"height":1920,"nb_frames":"{{Encoded}}","start_time":"0","duration":"13.333333"},{{sound}}]}""", "");
            }
            Commands.Add(list);
            await File.WriteAllTextAsync(Path.Combine(workingDirectory!, list[^1]), "som", ct);
            return new(0, "", "");
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => RunAsync(executable, arguments, ct, workingDirectory, timeout);

        public async Task<ProcessResult> RunPipedAsync(string executable, IEnumerable<string> arguments, Func<Stream, CancellationToken, Task>? write, Func<Stream, CancellationToken, Task>? read,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            Commands.Add(list);
            if (read is not null) await read(new Blank(Picture * Lengths[Path.GetFileName(workingDirectory!)]), ct);
            if (write is null) return new(0, "", "");
            var taken = new Blank(0);
            await write(taken, ct);
            Encoded = taken.Taken / Picture;
            await File.WriteAllTextAsync(Path.Combine(workingDirectory!, list[^1]), "filme", ct);
            return new(0, "", "");
        }
    }

    /// <summary>Gives so many bytes and takes any, without looking at them.</summary>
    private sealed class Blank(long left) : Stream
    {
        internal long Taken { get; private set; }
        public override bool CanRead => true;
        public override bool CanSeek => false;
        public override bool CanWrite => true;
        public override long Length => throw new NotSupportedException();
        public override long Position { get => throw new NotSupportedException(); set => throw new NotSupportedException(); }
        public override int Read(byte[] buffer, int offset, int count)
        {
            var given = (int)Math.Min(left, count);
            left -= given;
            return given;
        }
        public override void Write(byte[] buffer, int offset, int count) => Taken += count;
        public override void Flush() { }
        public override long Seek(long offset, SeekOrigin origin) => throw new NotSupportedException();
        public override void SetLength(long value) => throw new NotSupportedException();
    }
}
