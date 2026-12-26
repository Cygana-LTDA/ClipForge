using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing.Color;

namespace ClipForge.Api.Tests;

/// <summary>The records of the imported tables and of the saved styles (docs/index.html#cor-luts).</summary>
public sealed class ColorRecordsTests : IDisposable
{
    private readonly string root = Directory.CreateTempSubdirectory("clipforge-acervo-").FullName;
    private sealed record Item(string Name, int Turn);

    public void Dispose() => Directory.Delete(root, true);

    /// <summary>The screen lists while a person saves. Windows refuses to open a file that is being replaced, and to replace one that is open.</summary>
    [Fact]
    public async Task ARecordIsReadAndListedWhileItIsReplaced()
    {
        var records = new ColorRecords<Item>(new AppPaths(root), "color-styles", "teste");
        await records.WriteAsync("a", new("a", 0), default);
        using var done = new CancellationTokenSource();
        var readers = Enumerable.Range(0, 3).Select(index => Task.Run(async () =>
        {
            var last = 0;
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
        Assert.Single(Directory.GetFiles(root, "*", SearchOption.AllDirectories));
    }
}
