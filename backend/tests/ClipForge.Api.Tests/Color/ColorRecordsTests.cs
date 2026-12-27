using System.Diagnostics;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using Microsoft.Extensions.DependencyInjection;

namespace ClipForge.Api.Tests;

/// <summary>The records of the imported tables and of the saved styles (docs/index.html#cor-luts).</summary>
public sealed class ColorRecordsTests : IDisposable
{
    private readonly string root = Directory.CreateTempSubdirectory("clipforge-acervo-").FullName;
    private sealed record Item(string Name, int Turn);

    public void Dispose() => Directory.Delete(root, true);

    /// <summary>The screen lists while a person saves, in this ClipForge or in another one on the same data. Windows refuses to open a file that is being
    /// replaced, and to replace one that is open.</summary>
    [Fact]
    public async Task ARecordIsReadAndListedWhileItIsReplaced()
    {
        var records = Program();
        await records.WriteAsync("a", new("a", 0), default);
        using var done = new CancellationTokenSource();
        var readers = Enumerable.Range(0, 3).Select(index => Task.Run(async () =>
        {
            var (last, records) = (0, Program());
            while (!done.IsCancellationRequested)
            {
                var item = index == 0 ? Assert.Single(await records.ListAsync(default)) : await records.ReadAsync("a", default);
                // Always there, whole, and never an older one than before.
                Assert.InRange(item!.Turn, last, 100);
                last = item.Turn;
            }
        })).ToArray();
        try { for (var turn = 1; turn <= 100; turn++) await records.WriteAsync("a", new("a", turn), default); }
        finally { await done.CancelAsync(); }
        await Task.WhenAll(readers);
        Assert.Equal(100, (await records.ReadAsync("a", default))!.Turn);
        Assert.Equal(["a.json", "touching.lock"], Directory.GetFiles(root, "*", SearchOption.AllDirectories).Select(Path.GetFileName).Order());

        // Each has its own turns, as each program does.
        ColorRecords<Item> Program() => new(new AppPaths(root), "color-styles", "teste", ColorTurn.Usual);
    }

    [Fact]
    public async Task TwoProgramsDoNotSaveTheSameNameAtTheSameTime()
    {
        var grade = JsonDocument.Parse("""{"name":"Praia","grade":{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust","values":{"exposure":1}}]}}""").RootElement;
        var tries = await Task.WhenAll(Enumerable.Range(0, 6).Select(_ => Task.Run(async () =>
        {
            try { await Styles().PutAsync(Guid.NewGuid(), grade, default); return ""; }
            catch (SequenceConflictException error) { return error.Message; }
        })));
        Assert.Equal(["", .. Enumerable.Repeat("Já existe um estilo chamado «Praia». Use outro nome.", 5)], tries.Order());
        Assert.Single(await Styles().ListAsync(true, default));
    }

    /// <summary>The other program is a real one, and it is killed with the turn in its hand.</summary>
    [PythonSchedulerFact]
    public async Task AProgramThatHoldsTheTurnIsWaitedForAndLeavesItWhenItDies()
    {
        var place = Path.Combine(root, "production", "color-styles", "writing.lock");
        Directory.CreateDirectory(Path.GetDirectoryName(place)!);
        // The byte of FileLocks, asked for by the system call that the scheduler in Python uses.
        using var other = Process.Start(new ProcessStartInfo(SchedulerRepository.Python, ["-I", "-c",
            "import msvcrt, sys, time; f = open(sys.argv[1], 'a+b'); f.seek(1 << 30); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); print('ok', flush=True); time.sleep(60)", place])
            { RedirectStandardOutput = true, CreateNoWindow = true })!;
        try
        {
            Assert.Equal("ok", await other.StandardOutput.ReadLineAsync());
            var id = Guid.NewGuid();
            var refused = await Assert.ThrowsAsync<SequenceConflictException>(() => Styles(TimeSpan.FromMilliseconds(60)).RetireAsync(id, default));
            Assert.StartsWith("Outro ClipForge aberto está mexendo", refused.Message);
            var waiting = Styles().RetireAsync(id, default);
            other.Kill();
            // It got the turn, and only then found out that there is no such style.
            await Assert.ThrowsAsync<KeyNotFoundException>(() => waiting);
        }
        finally { if (!other.HasExited) other.Kill(); }
    }

    [Fact]
    public void TheProgramStartsWithTheUsualWait()
    {
        using var services = new ServiceCollection().AddSingleton(new AppPaths(root)).AddSingleton(TimeProvider.System).AddSingleton<ColorLuts>().AddSingleton<ColorStyles>().BuildServiceProvider();
        Assert.NotNull(services.GetRequiredService<ColorStyles>());
    }

    private ColorStyles Styles(TimeSpan? patience = null) => new(new AppPaths(root), new(new AppPaths(root), TimeProvider.System), TimeProvider.System, patience);
}
