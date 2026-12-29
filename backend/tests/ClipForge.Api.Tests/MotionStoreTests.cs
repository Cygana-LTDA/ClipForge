using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Motion;
using ClipForge.Core;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class MotionStoreTests
{
    [Theory]
    [InlineData("20.000000", 600)]
    [InlineData("20.033333", 601)]          // the exact length, as FFprobe writes it
    [InlineData("20.066667", 602)]
    [InlineData("20.033", 601)]             // cut in milliseconds
    [InlineData("20.030000", 600)]          // three milliseconds short is short
    public void A_track_with_the_exact_length_of_the_video_has_all_its_frames(string seconds, int frames)
    {
        using var probe = JsonDocument.Parse("{}");
        using var stream = JsonDocument.Parse($$"""{"duration":"{{seconds}}"}""");
        Assert.Equal(frames, MotionStore.MediaFrames(probe.RootElement, stream.RootElement, audio: true));
    }

    [Fact]
    public async Task Saving_keeps_the_renderable_old_revision_and_rejects_a_stale_writer()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-motion-tests-" + Guid.NewGuid().ToString("N"));
        try
        {
            var store = new MotionStore(new AppPaths(Path.Combine(root, "data")),
                new ProcessRunner(NullLogger<ProcessRunner>.Instance));
            var source = new MotionDocument(MotionDocument.ContractName, 1, 60, "#111111", []);
            var initial = await store.CreateAsync("Teste", source, default);
            var updated = await store.SaveAsync(initial.Project.Id, initial.Project.RevisionId,
                source with { Background = "#222222" }, default);

            Assert.NotEqual(initial.Project.RevisionId, updated.Project.RevisionId);
            Assert.Equal("#111111", (await store.RequireRevisionAsync(initial.Project.Id, initial.Project.RevisionId, default)).Background);
            var conflict = await Assert.ThrowsAsync<MotionConflictException>(() =>
                store.SaveAsync(initial.Project.Id, initial.Project.RevisionId, source with { Background = "#333333" }, default));
            Assert.Contains("outra janela", conflict.Message);
            Assert.Equal("#222222", (await store.GetAsync(initial.Project.Id, default)).Document.Background);

            // The store writes what it receives: a document without color stays without it, one with color keeps it.
            Assert.Null((await store.GetAsync(initial.Project.Id, default)).Document.Color);
            var faithful = await store.CreateAsync("Com cor", source with { Color = "bt709" }, default);
            Assert.Equal("bt709", (await store.GetAsync(faithful.Project.Id, default)).Document.Color);
        }
        finally { if (Directory.Exists(root)) Directory.Delete(root, true); }
    }

    [Fact]
    public void Audio_intervals_must_fit_the_track_from_the_same_project()
    {
        var assetId = Guid.NewGuid();
        var document = new MotionDocument(MotionDocument.ContractName, 2, 30, "#111111", [],
            [new(Guid.NewGuid(), "Cena", 30, "#111111", [], "cut", 0)], new(assetId, 8, 20, 14, 1, 0, 0));
        Assert.Throws<ArgumentException>(() => MotionStore.ValidateAssets(document, []));
        var asset = new MotionAsset(assetId, "trilha.wav", "audio", "audio/wav", 25);
        Assert.Throws<ArgumentException>(() => MotionStore.ValidateAssets(document, [asset]));
        MotionStore.ValidateAssets(document, [asset with { DurationFrames = 26 }]);
    }
}
