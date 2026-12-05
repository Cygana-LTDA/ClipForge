using ClipForge.Api.Services;
using ClipForge.Api.Services.Motion;
using ClipForge.Core;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class MotionStoreTests
{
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
        }
        finally { if (Directory.Exists(root)) Directory.Delete(root, true); }
    }
}
