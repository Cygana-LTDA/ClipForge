using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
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
        Assert.Throws<InvalidOperationException>(pipes.RequireRead);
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

    public void Dispose() => Directory.Delete(folder, recursive: true);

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
