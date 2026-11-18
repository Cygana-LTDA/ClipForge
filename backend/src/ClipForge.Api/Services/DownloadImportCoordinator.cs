using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Services;

public sealed record DownloadImportResult(Job Job, bool AlreadyImported);

public sealed class DownloadImportCoordinator(
    YoutubeDownloadService youtube,
    DownloadedVideoStorage downloadedVideos,
    DownloadCoordinator coordinator,
    AppPaths paths,
    IDbContextFactory<AppDbContext> factory,
    JobQueue queue,
    IOptions<StorageOptions> storageOptions)
{
    public async Task<DownloadImportResult> CreateAsync(string url, string quality, string authorizationType, string? authorizationNotes,
        Guid? discoveryId, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(authorizationType)) throw new ArgumentException("Informe o tipo de autorização.");
        if (!DownloadQualities.All.Contains(quality)) throw new ArgumentException("Qualidade de download inválida.");
        var metadata = await youtube.GetMetadataAsync(url, ct);
        if (metadata.LiveStatus == "is_upcoming")
            throw new InvalidOperationException("A live ainda não começou. Tente novamente quando ela estiver ao vivo.");
        var liveFromStart = metadata.Provider == MediaProviders.Youtube && metadata.LiveStatus == "is_live";
        await coordinator.Gate.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var canonicalUrl = string.IsNullOrWhiteSpace(metadata.WebpageUrl) ? url : metadata.WebpageUrl;
            var existing = await db.Projects.FirstOrDefaultAsync(p =>
                (p.ExternalProvider == metadata.Provider && p.ExternalMediaId == metadata.Id) || p.SourceReference == canonicalUrl, ct);
            if (existing is not null)
            {
                var active = await db.Jobs.FirstOrDefaultAsync(j => j.ProjectId == existing.Id && j.Kind == JobKinds.Download &&
                    (j.Status == JobStatus.Queued || j.Status == JobStatus.Running), ct);
                if (active is not null)
                {
                    await LinkDiscoveryAsync(db, discoveryId, existing.Id, active.Id, ct);
                    return new(active, false);
                }
                if (File.Exists(existing.SourcePath))
                {
                    var jobs = await db.Jobs.Where(j => j.ProjectId == existing.Id && j.Kind == JobKinds.Download).ToListAsync(ct);
                    var latest = jobs.MaxBy(j => j.CreatedAt);
                    await LinkDiscoveryAsync(db, discoveryId, existing.Id, latest?.Id, ct);
                    return new(latest ?? Job.Create(JobKinds.Download, existing.Id), true);
                }
            }

            var root = Path.GetPathRoot(paths.Root) ?? throw new InvalidOperationException("Não foi possível identificar a unidade de armazenamento.");
            var available = new DriveInfo(root).AvailableFreeSpace;
            if (available < storageOptions.Value.MinimumFreeSpaceBytes)
                throw new InvalidOperationException($"Espaço livre insuficiente. Reserve ao menos {storageOptions.Value.MinimumFreeSpaceBytes / (1024 * 1024 * 1024d):0.#} GB para downloads.");

            var id = Guid.NewGuid();
            var folder = paths.Project(id); Directory.CreateDirectory(folder);
            var storageKey = metadata.Provider == MediaProviders.Youtube ? metadata.Id : $"{metadata.Provider}-{metadata.Id}";
            var projectName = AppPaths.IsReservedProjectClipsName(metadata.Title) ? metadata.Title + " - Projeto" : metadata.Title;
            var project = new Project
            {
                Id = id,
                Name = projectName,
                OriginalFileName = $"{storageKey}.mp4",
                SourcePath = downloadedVideos.PathFor(storageKey),
                DurationSeconds = metadata.DurationSeconds,
                OriginalCreator = metadata.Uploader ?? "",
                SourceReference = canonicalUrl,
                ExternalProvider = metadata.Provider,
                ExternalMediaId = metadata.Id,
                AuthorizationType = authorizationType.Trim(),
                AuthorizationNotes = authorizationNotes?.Trim() ?? ""
            };
            var job = Job.Create(JobKinds.Download, projectId: id);
            await File.WriteAllTextAsync(Path.Combine(folder, "download-request.json"),
                JsonSerializer.Serialize(new DownloadJobPayload(canonicalUrl, quality, storageKey, liveFromStart)), ct);
            try
            {
                db.Projects.Add(project); db.Jobs.Add(job);
                if (discoveryId is { } mediaId)
                {
                    var media = await db.DiscoveredMedia.FirstOrDefaultAsync(m => m.Id == mediaId, ct) ?? throw new InvalidOperationException("Descoberta não encontrada.");
                    media.EditorialState = DiscoveryStates.Approved; media.DecidedAt = DateTimeOffset.UtcNow; media.ProjectId = project.Id; media.LastJobId = job.Id;
                }
                await db.SaveChangesAsync(ct); queue.Enqueue(job.Id);
                return new(job, false);
            }
            catch
            {
                try { Directory.Delete(folder, true); } catch { }
                throw;
            }
        }
        finally { coordinator.Gate.Release(); }
    }

    private static async Task LinkDiscoveryAsync(AppDbContext db, Guid? discoveryId, Guid projectId, Guid? jobId, CancellationToken ct)
    {
        if (discoveryId is not { } mediaId) return;
        var media = await db.DiscoveredMedia.FirstOrDefaultAsync(m => m.Id == mediaId, ct) ?? throw new InvalidOperationException("Descoberta não encontrada.");
        media.EditorialState = DiscoveryStates.Approved; media.DecidedAt = DateTimeOffset.UtcNow; media.ProjectId = projectId; media.LastJobId = jobId;
        await db.SaveChangesAsync(ct);
    }
}
