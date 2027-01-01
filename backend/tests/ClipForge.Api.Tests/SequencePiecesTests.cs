using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>A long horizontal export goes out in pieces (docs/index.html#exportacao-em-pedacos). Here a piece is half a second.</summary>
public sealed partial class SequenceReviewTests
{
    private static readonly SequenceReviewSpec Whole = new("export", 0, 72, [], null, null, null);

    /// <summary>Every joint falls in the middle of something: a zoom, a transition that holds the last frame of the cut before, a
    /// caption, a title and a fade.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task EveryFrameAndEverySampleOfThePiecesIsTheOneOfASingleRun()
    {
        var source = Path.Combine(_root, "longa.mp4");
        // One keyframe a second: only a piece that opens near its window starts from another one.
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=6", "-f", "lavfi", "-i",
            "aevalsrc=0.3*sin(2*PI*(200+60*t)*t):s=44100:d=6", "-c:v", "libx264", "-g", "30", "-c:a", "pcm_s16le", "-f", "mov", source], default);
        var plan = LongPlan();
        var renderer = new SequenceReviewRenderer(_runner) { PieceFrames = 24, SoundCuts = 1 };
        var canvas = await renderer.CanvasColorAsync(plan, source, default);
        Assert.Equal("", canvas);

        var pictures = new List<string>();
        for (var from = 0; from < 72; from += 24) pictures.AddRange(await HashesAsync(plan, source, canvas, Whole with { StartFrame = from, EndFrame = from + 24 }, false));
        Assert.Equal(await HashesAsync(plan, source, canvas, Whole, false), pictures);
        Assert.Equal(72, pictures.Distinct().Count());

        // The piece in the middle has two cuts, one more than a command may open here, so the sound is divided where the second one starts.
        var windows = renderer.SoundWindows(plan.Document, Whole);
        Assert.Equal([(0L, 45L), (45L, 72L)], windows.Select(window => (window.StartFrame, window.EndFrame)));
        var whole = await HashesAsync(plan, source, canvas, Whole, true);
        // And joints in the middle of a cut, which are the ones of the pieces.
        foreach (var division in new[] { windows, [.. SequenceReviewRenderer.Windows(Whole, 24)] })
        {
            var sounds = new List<string>();
            foreach (var window in division) sounds.AddRange(await HashesAsync(plan, source, canvas, window, true));
            Assert.Equal(whole, sounds);
        }

        static SequenceRenderPlan LongPlan()
        {
            var described = new SequenceSource(Guid.NewGuid(), "longa.mp4", new string('a', 64), 0, 6_000_000,
                [new(0, "video", new(1, 15_360), 0, 6 * 15_360, null), new(1, "audio", new(1, 44_100), 0, 6 * 44_100, 44_100)]);
            var first = Cut(1, 3, 4.5m, 0) with
            {
                VideoFinish = new(new VideoFinish(Fit: "fill", Background: "black", Keys: new Dictionary<string, FinishKey[]>
                    { ["scaleX"] = [new(0, 1), new(44, 1.3)], ["scaleY"] = [new(0, 1), new(44, 1.3)] }))
            };
            var second = Cut(2, 0, .9m, 45) with { VideoFinish = new(new VideoFinish(Fit: "fill", Background: "black", Transition: new("dissolve", 6))) };
            var assembly = new SequenceAssembly(72, SequenceAssembler.DefaultTracks, [first, second],
                Titles: [new(Guid.NewGuid(), "Título que atravessa", 6, 66, new(Size: 90, X: 960, Y: 220))], FastFade: true, Format: "horizontal");
            return new(SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Longa", described, [], "horizontal"), "Longa", assembly),
                new Dictionary<Guid, EditDocument>());
        }

        static AssemblySegment Cut(int id, decimal from, decimal to, long at) => SequenceAssembler.FromCut(new(new Guid(id, 0, 0, new byte[8]), null, null,
            $"T{id}", from, to, null, [new("c", 0, .9m, "Legenda que atravessa a emenda", null, null)]), at, true, true);
    }

    /// <summary>The first and the last piece have the original, in the full range many phones record, and the one between them is black.
    /// Each command of FFmpeg settles the colors by itself, and all of them have to settle the same.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheColorsOfAFullRangeOriginalDoNotChangeAtAJoint()
    {
        var source = Path.Combine(_root, "celular.mp4");
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=1", "-vf", "scale=out_range=pc:out_color_matrix=bt709,format=yuv420p",
            "-c:v", "libx264", "-color_range", "pc", "-colorspace", "bt709", source], default);
        var described = new SequenceSource(Guid.NewGuid(), "celular.mp4", new string('a', 64), 0, 1_000_000, [new(0, "video", new(1, 15_360), 0, 15_360, null)]);
        var assembly = new SequenceAssembly(30, SequenceAssembler.DefaultTracks, [Cut(1, 0), Cut(2, 20)], Format: "horizontal");
        var renderer = new SequenceReviewRenderer(_runner);
        var plan = await renderer.ReadRangeAsync(new(SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Celular", described, [], "horizontal"),
            "Celular", assembly), new Dictionary<Guid, EditDocument>()), source, default);
        Assert.True(plan.FullRange);
        var canvas = await renderer.CanvasColorAsync(plan, source, default);
        Assert.Equal(",format=color_spaces=bt709:color_ranges=pc", canvas);
        var whole = Whole with { EndFrame = 30 };
        var pieces = new List<string>();
        for (var from = 0; from < 30; from += 10) pieces.AddRange(await HashesAsync(plan, source, canvas, whole with { StartFrame = from, EndFrame = from + 10 }, false));
        Assert.Equal(await HashesAsync(plan, source, "", whole, false), pieces);

        static AssemblySegment Cut(int id, long at) => SequenceAssembler.FromCut(
            new(new Guid(id, 0, 0, new byte[8]), null, null, $"T{id}", 0, 1 / 3m, null, []), at, false, false);
    }

    /// <summary>What the command of a piece draws or sounds, frame by frame, without the encoder.</summary>
    private async Task<string[]> HashesAsync(SequenceRenderPlan plan, string source, string canvas, SequenceReviewSpec window, bool sound)
    {
        var folder = Directory.CreateDirectory(Path.Combine(_root, Guid.NewGuid().ToString("N"))).FullName;
        var arguments = await SequenceReviewRenderer.PreparePieceAsync(plan, window, source, canvas, sound, folder, default);
        if (!sound && window.StartFrame == 24) Assert.Contains("1.8", arguments);
        var graph = Path.Combine(folder, "sequence.ffgraph");
        if (sound) await File.WriteAllTextAsync(graph, (await File.ReadAllTextAsync(graph)).Replace("[audio]", ",asetnsamples=1600[audio]", StringComparison.Ordinal));
        await _runner.RunAsync("ffmpeg", [.. arguments.TakeWhile(value => value is not ("-c:v" or "-c:a")), "-f", "framehash", "-hash", "md5", "quadros.txt"], default, folder);
        return (await File.ReadAllLinesAsync(Path.Combine(folder, "quadros.txt"))).Where(line => line.Length > 0 && line[0] != '#')
            .Select(line => line.Split(',')[^1].Trim()).ToArray();
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task AnInterruptedExportDoesOnlyWhatIsMissingAndDeliversTheSameVideo()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, LyingPicture);
        var revision = (await sequences.MontageAsync(project, Lying(null), false, default)).Revision!.Id;
        var pieces = Path.Combine(paths.Project(project), "sequence-review", "pieces");
        var runs = new PieceRuns(_runner) { DieAt = "v001.mov" };
        var request = Request("export");
        var job = await InPieces(runs).ScheduleAsync(project, revision, request, default);
        var meter = JobMemoryTests.Listen();
        // FFmpeg dies in the middle of the second piece, as when the application closes.
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => FinishAsync(InPieces(runs), factory, project, revision, job.Id));
        Assert.Equal(["s000.mov", "v000.mov", "v001.mov"], runs.Taken());
        Assert.False(meter.Reused);
        var folder = Assert.Single(Directory.GetDirectories(pieces));
        Assert.Equal(["s000.mov", "s000.mov.json", "v000.mov", "v000.mov.json"], Directory.GetFiles(folder).Select(Path.GetFileName).Order());

        // Asked again it is the same job. A piece whose bytes changed is made again with the ones that are missing.
        Assert.Equal(job.Id, (await InPieces(runs).ScheduleAsync(project, revision, request, default)).Id);
        await File.AppendAllTextAsync(Path.Combine(folder, "s000.mov"), "x");
        var done = await FinishAsync(InPieces(runs), factory, project, revision, job.Id);
        Assert.Equal(["s000.mov", "v001.mov"], runs.Taken());
        Assert.True(meter.Reused);                                  // the piece that was ready may be the heaviest
        Assert.Equal("generated", done.CacheStatus);
        Assert.EndsWith(SequenceReviewRenderer.PiecesRecipe, done.Result!.Inputs.Recipe);
        Assert.Empty(Directory.GetDirectories(pieces));
        Assert.True((await RunAsync(InPieces(runs), factory, project, revision, Request("export"))).Reused);

        var single = await RunAsync(Service(factory, paths), factory, project, revision, Request("export"));
        Assert.DoesNotContain(SequenceReviewRenderer.PiecesRecipe, single.Result!.Inputs.Recipe);
        var joined = await SaveAsync(InPieces(runs), project, revision, done, "emendado.mp4");
        var straight = await SaveAsync(Service(factory, paths), project, revision, single, "direto.mp4");
        Assert.Equal(await HashAsync(straight, "0:a"), await HashAsync(joined, "0:a"));
        Assert.Equal(Enumerable.Range(0, 27).Select(frame => frame * 512L), (await ShownAsync(joined)).Order());
        Assert.Equal((await ShownAsync(straight)).Order(), (await ShownAsync(joined)).Order());
        // Both are encoded apart from the same pictures: near a joint they are as close as anywhere.
        foreach (var frame in new[] { 0, 12, 13, 14, 26 })
            Assert.InRange(PixelDifference(await PixelBytesAsync(straight, frame), await PixelBytesAsync(joined, frame)), 0, 1);

        SequenceReviewService InPieces(IExternalProcessRunner runner) => LongService(factory, paths, runner);
        async Task<string> HashAsync(string path, string stream) => (await _runner.RunAsync("ffmpeg",
            ["-v", "error", "-i", path, "-map", stream, "-c", "copy", "-f", "md5", "-"], default)).StandardOutput;
        async Task<long[]> ShownAsync(string path) => (await _runner.RunAsync("ffprobe", ["-v", "error", "-select_streams", "v", "-show_entries",
            "packet=pts", "-of", "csv=p=0", path], default)).StandardOutput.Split('\n', StringSplitOptions.RemoveEmptyEntries)
            .Select(line => long.Parse(line.Trim().TrimEnd(','))).ToArray();
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task CancellingOrRunningOutOfDiskLeavesNoPieceBehind()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, LyingPicture);
        var revision = (await sequences.MontageAsync(project, Lying(null), false, default)).Revision!.Id;
        var pieces = Path.Combine(paths.Project(project), "sequence-review", "pieces");
        var refused = await Assert.ThrowsAsync<SequenceDiskException>(() => LongService(factory, paths, _runner, _ => 500_000_000)
            .ScheduleAsync(project, revision, Request("export"), default));
        Assert.Contains("há 0,5 GB livres", refused.Message);

        var runs = new PieceRuns(_runner) { DieAt = "v001.mov" };
        var service = LongService(factory, paths, runs);
        var job = await service.ScheduleAsync(project, revision, Request("export"), default);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => FinishAsync(service, factory, project, revision, job.Id));
        Assert.Single(Directory.GetDirectories(pieces));
        // The application opened again and put it back in the queue, and there the user gives it up.
        await using (var db = factory.CreateDbContext())
            await db.Jobs.Where(row => row.Id == job.Id).ExecuteUpdateAsync(set => set.SetProperty(row => row.Status, JobStatus.Queued));
        Assert.Equal(JobStatus.Cancelled, (await Queue(service).CancelAsync(job.Id, default))!.Status);
        Assert.Empty(Directory.GetDirectories(pieces));

        // The disk fills after the first piece of picture.
        long free = 100_000_000_000;
        runs.After = name => free = name == "v000.mov" ? 900_000_000 : free;
        var full = LongService(factory, paths, runs, _ => free);
        var second = await full.ScheduleAsync(project, revision, Request("export"), default);
        Assert.Contains("Não há espaço em disco", (await Assert.ThrowsAsync<SequenceDiskException>(() => FinishAsync(full, factory, project, revision, second.Id))).Message);
        Assert.Empty(Directory.GetDirectories(pieces));
        Assert.Empty(Directory.GetDirectories(Path.Combine(paths.Project(project), "sequence-review", "work")));

        JobQueue Queue(SequenceReviewService reviews) => new(factory, [SequenceReviewQueue.Definition(reviews)], new DownloadProgressStore(),
            new ConfigurationBuilder().Build(), NullLogger<JobQueue>.Instance);
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task TheCoverOfAHorizontalVariantLiesDown()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, LyingPicture);
        var montage = Lying(null) with { Segments = [new(null, .1m, .4m, null, null, null, null)] };
        var revision = (await sequences.MontageAsync(project, montage, false, default)).Revision!.Id;
        var reviews = Service(factory, paths);
        var movie = await RunAsync(reviews, factory, project, revision, Request("export"));
        var variants = new SequenceAccountVariantService(factory, paths, reviews, new(_runner), TimeProvider.System,
            NullLogger<SequenceAccountVariantService>.Instance);
        var request = VariantRequest(movie.Id, "export", "youtube:@canal", "Deitado", 5, []);
        var preview = await variants.PreviewAsync(project, revision, request, default);
        Assert.DoesNotContain("screen", System.Text.Json.JsonSerializer.Serialize(preview.Plan), StringComparison.OrdinalIgnoreCase);
        var made = await variants.CreateAsync(project, revision, request with { Approved = true, PreviewSha256 = preview.PreviewSha256 }, default);
        var (cover, _) = await variants.OpenAsync(project, revision, made.Manifest.Id, "thumbnail.png", default);
        await using (cover)
        {
            var size = await _runner.RunAsync("ffprobe", ["-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", cover.Name], default);
            Assert.Equal("960,540", size.StandardOutput.Trim());
            var exact = await DecodeAsync(await SaveAsync(reviews, project, revision, movie, "deitado.mp4"), "quadro.raw",
                ["-vf", "select=eq(n\\,5),scale=960:540:flags=lanczos", "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"]);
            var drawn = await DecodeAsync(cover.Name, "capa.raw", ["-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"]);
            Assert.True(exact.SequenceEqual(drawn));
        }
    }

    /// <summary>A movie in stretches has three programs open (docs/index.html#exportacao-por-trechos). When one fails the others are stopped, and what the job says is the reason
    /// of the one that failed: the recording that is gone when the first or the next stretch opens it, or a place where the encoder cannot write.</summary>
    [Theory]
    [InlineData("trecho-0", "sumiu.mkv")]
    [InlineData("trecho-24", "sumiu.mkv")]
    [InlineData("codificador", "sumiu/sequencia.mp4")]
    [Trait("Category", "Render")]
    public async Task AStretchThatFailsEndsTheJobWithWhatFfmpegSaidAndNotAsCancelled(string victim, string missing)
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false, $"color=c=blue:s={CoveringSize}:r=30:d=0.4", "anullsrc=r=48000:d=0.4", .4);
        var montage = Lying(null) with { Format = null, Segments = [.. Enumerable.Range(0, 3).Select(_ => new MontageSegment(null, 0, .4m, null, null, null, null))] };
        var revision = (await sequences.MontageAsync(project, montage, false, default)).Revision!.Id;
        var runs = new MissingFile(_runner, victim, source, missing);
        var reviews = new SequenceReviewService(factory, paths, new(runs) { DrawnMiB = 1 }, NullLogger<SequenceReviewService>.Instance, sequences, new ConfigurationBuilder().Build(), OpenBroll(factory, paths));
        var asked = await reviews.ScheduleAsync(project, revision, Request("export"), default);
        var finished = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var queue = new JobQueue(factory, [SequenceReviewQueue.Definition(reviews) with { TurnAsync = null }], new DownloadProgressStore(), new ConfigurationBuilder().Build(), NullLogger<JobQueue>.Instance)
        {
            StageHook = (stage, _) => { if (stage == JobQueueStage.Finished) finished.TrySetResult(); return Task.CompletedTask; }
        };
        await queue.StartAsync(default);
        try { await finished.Task.WaitAsync(TimeSpan.FromSeconds(30)); }
        finally { await queue.StopAsync(default); }
        Assert.True(runs.Used);
        await using var db = factory.CreateDbContext();
        var job = await db.Jobs.SingleAsync(row => row.Id == asked.Id);
        Assert.Equal(JobStatus.Failed, job.Status);
        Assert.StartsWith("ffmpeg falhou (código ", job.ErrorMessage);
        Assert.Contains(missing, job.ErrorMessage);
        Assert.Contains("No such file", job.ErrorMessage);
        // Nothing of it stays behind, and no program holds a file there.
        Assert.Empty(Directory.GetDirectories(Path.Combine(paths.Project(project), "sequence-review", "work")));
    }

    /// <summary>The real programs, but one of a movie in stretches is given a file that is not there: a stretch reads it, the encoder writes in it.</summary>
    private sealed class MissingFile(ProcessRunner inner, string victim, string source, string missing) : IExternalProcessRunner
    {
        internal bool Used { get; private set; }

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            inner.RunAsync(executable, arguments, ct, workingDirectory, timeout);

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => inner.RunStreamingAsync(executable, arguments, onStandardOutput, onStandardError, ct, workingDirectory, timeout);

        public Task<ProcessResult> RunPipedAsync(string executable, IEnumerable<string> arguments, Func<Stream, CancellationToken, Task>? write, Func<Stream, CancellationToken, Task>? read,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            if (write is not null && victim == "codificador") (list[^1], Used) = (missing, true);
            else if (write is null && Path.GetFileName(workingDirectory) == victim) (list, Used) = ([.. list.Select(value => value == source ? missing : value)], true);
            return inner.RunPipedAsync(executable, list, write, read, ct, workingDirectory, timeout);
        }
    }

    private SequenceReviewService LongService(TestDatabase factory, AppPaths paths, IExternalProcessRunner runner, Func<string, long>? free = null)
    {
        var renderer = free is null ? new SequenceReviewRenderer(runner) { PieceFrames = 14 }
            : new SequenceReviewRenderer(runner) { PieceFrames = 14, FreeBytes = free };
        return new(factory, paths, renderer, NullLogger<SequenceReviewService>.Instance, OpenSequences(factory, paths),
            new ConfigurationBuilder().Build(), OpenBroll(factory, paths));
    }

    /// <summary>Runs the real programs, says which pieces were drawn and kills FFmpeg in the middle of one of them.</summary>
    private sealed class PieceRuns(ProcessRunner inner) : IExternalProcessRunner
    {
        private readonly List<string> taken = [];
        internal string? DieAt { get; set; }
        internal Action<string> After { get; set; } = _ => { };

        internal string[] Taken()
        {
            var names = taken.ToArray();
            taken.Clear();
            return names;
        }

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => RunStreamingAsync(executable, arguments, null, null, ct, workingDirectory, timeout);

        public async Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var piece = executable == "ffmpeg" ? Path.GetFileName(workingDirectory) : null;
            if (piece?.EndsWith(".mov", StringComparison.Ordinal) != true) return await inner.RunStreamingAsync(executable, arguments, onStandardOutput, onStandardError, ct, workingDirectory, timeout);
            taken.Add(piece);
            using var death = CancellationTokenSource.CreateLinkedTokenSource(ct);
            if (piece == DieAt)
            {
                DieAt = null;
                death.CancelAfter(100);
            }
            var result = await inner.RunStreamingAsync(executable, arguments, onStandardOutput, onStandardError, death.Token, workingDirectory, timeout);
            After(piece);
            return result;
        }
    }
}

public sealed class SequencePiecesStoreTests : IDisposable
{
    private readonly string root = Directory.CreateTempSubdirectory("clipforge-pieces-").FullName;

    [Fact]
    public async Task APieceIsOnlyFoundWithTheSameInputsAndTheSameBytes()
    {
        var pieces = new SequencePieces(Path.Combine(root, "assinatura"));
        Assert.Null(await pieces.FindAsync("v000.mov", "entrada", default));
        Assert.Equal(6, await PutAsync());
        Assert.Equal(6, await pieces.FindAsync("v000.mov", "entrada", default));
        Assert.Null(await pieces.FindAsync("v000.mov", "outra", default));
        Assert.Empty(Directory.GetFiles(pieces.Folder));

        // The interruption between the piece and its receipt, a torn receipt, and a file that somebody changed keeping its size.
        foreach (var spoil in new Action<string>[] { path => File.Delete(path + ".json"), path => File.WriteAllText(path + ".json", "{\"made\":"),
            path => File.WriteAllText(path, "pedaçO"[..5]), File.Delete })
        {
            await PutAsync();
            spoil(Path.Combine(pieces.Folder, "v000.mov"));
            Assert.Null(await pieces.FindAsync("v000.mov", "entrada", default));
            Assert.Empty(Directory.GetFiles(pieces.Folder));
        }

        async Task<long> PutAsync()
        {
            var finished = Path.Combine(root, "piece.mov");
            await File.WriteAllTextAsync(finished, "pedaco");
            return await pieces.PutAsync("v000.mov", "entrada", finished, default);
        }
    }

    [Fact]
    public void OnlyTheMostRecentInterruptedExportsAreKeptAndNotForLong()
    {
        var now = DateTimeOffset.UtcNow;
        foreach (var (name, days) in new[] { ("atual", 30), ("ontem", 1), ("anteontem", 2), ("antes", 3) })
            Directory.SetLastWriteTimeUtc(Directory.CreateDirectory(Path.Combine(root, name)).FullName, now.UtcDateTime.AddDays(-days));
        Remove();
        Assert.Equal(["anteontem", "atual", "ontem"], Left());
        Directory.SetLastWriteTimeUtc(Path.Combine(root, "anteontem"), now.UtcDateTime.AddDays(-8));
        Remove();
        Assert.Equal(["atual", "ontem"], Left());

        void Remove() => SequencePieces.RemoveOld(root, Path.Combine(root, "atual"), now, folder => Directory.Delete(folder, true));
        IEnumerable<string?> Left() => Directory.GetDirectories(root).Select(Path.GetFileName).Order();
    }

    [Fact]
    public void TheDiskAskedForFollowsTheSizeOfThePiecesThatAreReady()
    {
        // Twenty minutes: the pieces, their sound and the finished video at the same time.
        Assert.Equal(36_000L * (2 * 130_000 + 12_800), SequencePiecesDisk.Needed(36_000, 0, 0, false));
        Assert.Equal(27_000L * 50_001 + 36_000 * 50_001, SequencePiecesDisk.Needed(36_000, 9_000, 450_000_000, true));
        SequencePiecesDisk.Require(36_000, 0, 0, false, 10_820_800_000);
        Assert.Contains("até 10,9 GB e há 10,9 GB livres. Libere pelo menos 0,1 GB",
            Assert.Throws<SequenceDiskException>(() => SequencePiecesDisk.Require(36_000, 0, 0, false, 10_820_799_999)).Message);
    }

    [Fact]
    public void OnlyALongHorizontalExportIsDivided()
    {
        var renderer = new SequenceReviewRenderer(new ProcessRunner(NullLogger<ProcessRunner>.Instance));
        Assert.True(renderer.InPieces(Document("horizontal"), Spec("export", 901)));
        Assert.False(renderer.InPieces(Document("horizontal"), Spec("export", 900)));
        Assert.False(renderer.InPieces(Document("horizontal"), Spec("qc", 36_000)));
        Assert.False(renderer.InPieces(Document(null), Spec("export", 5_400)));
        // One take has its sound in one run, however long it is.
        Assert.Equal(new[] { (0L, 36_000L) }, renderer.SoundWindows(Document("horizontal"), Spec("export", 36_000)).Select(window => (window.StartFrame, window.EndFrame)));

        static SequenceReviewSpec Spec(string mode, long frames) => new(mode, 0, frames, [], null, null, null);
        static SequenceDocument Document(string? format) => SequenceProjection.Build(Guid.NewGuid(), "Longa",
            new(Guid.NewGuid(), "a.mp4", new string('a', 64), 0, 1_000_000, []), [], format);
    }

    public void Dispose() => Directory.Delete(root, recursive: true);
}
