using System.Text.Json;
using ClipForge.Api.Services;

namespace ClipForge.Api.Tests;

public sealed class JsonFileTests : IDisposable
{
    private readonly string _folder = Path.Combine(Path.GetTempPath(), "clipforge-json-" + Guid.NewGuid().ToString("N"));

    public void Dispose() => Directory.Delete(_folder, true);

    [Fact]
    public async Task Saving_waits_for_who_is_reading_and_leaves_no_partial_file()
    {
        var file = Path.Combine(_folder, "a.json");
        await JsonFile.WriteAsync(file, new[] { 1 }, JsonSerializerOptions.Default, default);
        var reader = File.OpenRead(file);
        var saving = JsonFile.WriteAsync(file, new[] { 2 }, JsonSerializerOptions.Default, default);
        await Task.Delay(50);
        if (OperatingSystem.IsWindows()) Assert.False(saving.IsCompleted);
        await reader.DisposeAsync();
        await saving;

        Assert.Equal(2, (await JsonFile.ReadAsync<int[]>(file, JsonSerializerOptions.Default, default))!.Single());
        Assert.Equal([file], Directory.GetFiles(_folder));
        Assert.Null(await JsonFile.ReadAsync<int[]>(Path.Combine(_folder, "none.json"), JsonSerializerOptions.Default, default));
    }

    [Fact]
    public async Task Cancelled_while_it_waits_the_old_document_stays()
    {
        var file = Path.Combine(_folder, "a.json");
        await JsonFile.WriteAsync(file, new[] { 1 }, JsonSerializerOptions.Default, default);
        using var cancel = new CancellationTokenSource();
        cancel.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => JsonFile.WriteAsync(file, new[] { 2 }, JsonSerializerOptions.Default, cancel.Token));
        Assert.Equal(1, (await JsonFile.ReadAsync<int[]>(file, JsonSerializerOptions.Default, default))!.Single());
        Assert.Equal([file], Directory.GetFiles(_folder));
    }
}
