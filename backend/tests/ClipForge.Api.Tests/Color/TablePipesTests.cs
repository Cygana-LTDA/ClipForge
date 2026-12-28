using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>The table of a conversion given to FFmpeg by a pipe, so that it is not read twice (docs/index.html#tabela-por-pipe).</summary>
public sealed class TablePipesTests : IDisposable
{
    private readonly string folder = Directory.CreateTempSubdirectory("clipforge-pipes-").FullName;
    private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);
    private static readonly string[] Arguments = ["-v", "error", "-nostdin", "-/filter_complex", "sequence.ffgraph", "-map", "[video]", "-f", "framemd5", "-"];

    /// <summary>Two segments with the same table and one with another, as in a sequence of several cameras.</summary>
    [Fact]
    public async Task ThePictureIsTheOneOfTheFileAndEachTableIsAskedTwice()
    {
        Assert.True(await TablePipes.ReadsTwiceAsync(runner, default), "O FFmpeg desta máquina não lê a tabela como o programa espera: ele volta ao arquivo, e exportar com HDR fica mais lento.");
        var files = new[] { await TableAsync("um", .4), await TableAsync("dois", -.4) };
        await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), "testsrc2=s=64x64:r=5:d=1,format=gbrp16le,split=3[a][b][c];" +
            string.Join(';', new[] { ("a", files[0]), ("b", files[1]), ("c", files[0]) }.Select(cut => $"[{cut.Item1}]lut3d=file={cut.Item2.Name}:interp=tetrahedral[g{cut.Item1}]")) + ";[ga][gb][gc]hstack=3[video]");
        var expected = await runner.RunAsync("ffmpeg", Arguments, default, folder);
        var opened = await TablePipes.OpenAsync(files, Arguments, folder, () => Task.FromResult(true), default);
        Assert.NotNull(opened);
        await using var pipes = opened.Value.Pipes;
        // Nobody read anything yet: what came out of such a run would have the small table.
        Assert.Throws<TablePipes.NotReadException>(pipes.RequireRead);
        // The files are not what is read.
        foreach (var file in files) File.Delete(Path.Combine(folder, file.Name));
        Assert.Equal(expected.StandardOutput, (await runner.RunAsync("ffmpeg", opened.Value.Arguments, default, folder)).StandardOutput);
        pipes.RequireRead();
    }

    [Fact]
    public async Task ASmallTableAndAnFfmpegThatReadsInAnotherWayUseTheFile()
    {
        var large = await TableAsync("grande", .4);
        await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), $"lut3d=file={large.Name}:interp=tetrahedral");
        Assert.Null(await TablePipes.OpenAsync([large], Arguments, folder, () => Task.FromResult(false), default));
        Assert.Null(await TablePipes.OpenAsync([large with { Size = 65 }], Arguments, folder, () => throw new InvalidOperationException("não se pergunta"), default));
        // An FFmpeg that opens the table once draws with the one of the first round.
        Assert.False(await TablePipes.ReadsTwiceAsync(new Once(), default));
    }

    /// <summary>One run that did not open the real tables does not stop the job: it is made again with the file, and the next ones do not try the pipe.</summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)]       // the pictures go to another program, which cannot give one back
    public async Task ARunThatDidNotReadTheTablesIsMadeAgainWithTheFile(bool piped)
    {
        var table = await TableAsync("grande", .4);
        await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), $"testsrc2=s=64x64:r=5:d=1,format=gbrp16le,lut3d=file={table.Name}:interp=tetrahedral[video]");
        string[] arguments = ["-v", "error", "-nostdin", "-n", "-/filter_complex", "sequence.ffgraph", "-map", "[video]", "-pix_fmt", "rgb24", "-c:v", "rawvideo", "-f", "rawvideo", piped ? "pipe:1" : "quadros.raw"];
        await runner.RunAsync("ffmpeg", [.. arguments[..^1], "certo.raw"], default, folder);
        var expected = await File.ReadAllBytesAsync(Path.Combine(folder, "certo.raw"));
        var (programs, log) = (new SmallTable(runner), new Said());
        var renderer = new SequenceReviewRenderer(programs, logger: log);
        for (var run = 1; run <= 2; run++)
        {
            Assert.Equal(expected, await DrawAsync());
            // The question and the refused run happen once.
            Assert.Equal((1, 1, run), (programs.Asked, programs.Refused, programs.Drawn));
            Assert.Single(log.Warnings);
        }

        async Task<byte[]> DrawAsync()
        {
            using var taken = new MemoryStream();
            await renderer.RunGradedAsync(Empty, [table], arguments, folder, TimeSpan.FromMinutes(1), default, read: !piped ? null : async (pictures, tablesRead, ct) =>
            {
                var picture = new byte[64 * 64 * 3];
                await pictures.ReadExactlyAsync(picture, ct);
                tablesRead();
                await taken.WriteAsync(picture, ct);
                await pictures.CopyToAsync(taken, ct);
            });
            if (piped) return taken.ToArray();
            var output = Path.Combine(folder, "quadros.raw");
            var bytes = await File.ReadAllBytesAsync(output);
            File.Delete(output);
            return bytes;
        }
    }

    [Fact]
    public async Task AnFfmpegThatReadsInAnotherWayIsSaidOnceInTheLog()
    {
        var table = await TableAsync("grande", .4);
        await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), $"lut3d=file={table.Name}:interp=tetrahedral");
        var log = new Said();
        var renderer = new SequenceReviewRenderer(new Once(), logger: log);
        for (var run = 0; run < 2; run++)
            await renderer.RunGradedAsync(Empty, [table], Arguments, folder, TimeSpan.FromMinutes(1), default);
        Assert.Contains("Até a API reiniciar", Assert.Single(log.Warnings));
    }

    /// <summary>A machine too busy to answer in time says nothing about its FFmpeg: that run uses the file, and the next one asks again.</summary>
    [Fact]
    public async Task AnFfmpegThatDidNotAnswerInTimeIsAskedAgain()
    {
        var table = await TableAsync("grande", .4);
        await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), $"lut3d=file={table.Name}:interp=tetrahedral");
        var (programs, log) = (new Late(), new Said());
        var renderer = new SequenceReviewRenderer(programs, logger: log);
        for (var run = 0; run < 2; run++)
            await renderer.RunGradedAsync(Empty, [table], Arguments, folder, TimeSpan.FromMinutes(1), default);
        Assert.Equal((2, 2), (programs.Asked, programs.Drawn));
        Assert.Empty(log.Warnings);
    }

    public void Dispose() => Directory.Delete(folder, recursive: true);

    private static SequenceRenderPlan Empty => new(SequenceProjection.Build(Guid.NewGuid(), "Tabelas",
        new(Guid.NewGuid(), "fonte.mov", new string('0', 64), 0, 1_000_000, [new(0, "video", new(1, 30), 0, 30, null)]), []), new Dictionary<Guid, EditDocument>());

    private sealed class Said : ILogger<SequenceReviewRenderer>
    {
        internal List<string> Warnings { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter)
        {
            if (logLevel >= LogLevel.Warning) Warnings.Add(formatter(state, exception));
        }
    }

    /// <summary>The question runs out of time, as <see cref="ProcessRunner"/> says it.</summary>
    private sealed class Late : IExternalProcessRunner
    {
        internal int Asked { get; private set; }
        internal int Drawn { get; private set; }

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            if (!arguments.Contains("sequence.ffgraph"))
            {
                Asked++;
                return Task.FromException<ProcessResult>(new OperationCanceledException());
            }
            Drawn++;
            return Task.FromResult(new ProcessResult(0, "", ""));
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => RunAsync(executable, arguments, ct, workingDirectory, timeout);
    }

    /// <summary>Answers the question well, and then ends the run of the pipes without opening the real tables.</summary>
    private sealed class SmallTable(ProcessRunner real) : IExternalProcessRunner
    {
        internal int Asked { get; private set; }
        internal int Refused { get; private set; }
        internal int Drawn { get; private set; }

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            if (Wrong(list)) await File.WriteAllTextAsync(Path.Combine(workingDirectory!, list[^1]), "quadros errados", ct);
            else return await real.RunAsync(executable, list, ct, workingDirectory, timeout);
            return new(0, "", "");
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => RunAsync(executable, arguments, ct, workingDirectory, timeout);

        public async Task<ProcessResult> RunPipedAsync(string executable, IEnumerable<string> arguments, Func<Stream, CancellationToken, Task>? write, Func<Stream, CancellationToken, Task>? read,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            if (!Wrong(list)) return await real.RunPipedAsync(executable, list, write, read, ct, workingDirectory, timeout);
            await read!(new MemoryStream(new byte[5 * 64 * 64 * 3]), ct);
            return new(0, "", "");
        }

        private bool Wrong(string[] arguments)
        {
            var wrong = arguments.Contains("sequence-pipes.ffgraph");
            if (wrong) Refused++;
            else if (arguments.Contains("sequence.ffgraph")) Drawn++;
            else Asked++;
            return wrong;
        }
    }

    /// <summary>It says that it is large, and is a small one: what is measured here is who reads it.</summary>
    private async Task<GradeFile> TableAsync(string name, double exposure)
    {
        var grade = new GradeDocument(1, 1, [new("base", "adjust", Values: new Dictionary<string, double> { ["exposure"] = exposure })]);
        await File.WriteAllBytesAsync(Path.Combine(folder, name + ".cube"), SequenceGrades.Cube(GradeTable.Bake(grade, 9), default));
        return new(name + ".cube", grade, GradeTable.MaxSize, []);
    }

    private sealed class Once : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            Task.FromResult(new ProcessResult(0, "MD5=", ""));

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => throw new NotSupportedException();
    }
}
