using System.Collections.Concurrent;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services.Jobs;

public sealed class DownloadProgressStore
{
    private readonly ConcurrentDictionary<Guid, DownloadProgress> _items = new();
    public DownloadProgress? Get(Guid jobId) => _items.GetValueOrDefault(jobId);
    public void Set(Guid jobId, DownloadProgress progress) =>
        _items[jobId] = progress with { ActivityAt = progress.ActivityAt ?? DateTimeOffset.UtcNow };
    public void Remove(Guid jobId) => _items.TryRemove(jobId, out _);
}
