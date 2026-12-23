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
        Guid? discoveryId, CancellationToken ct, double? startSeconds = null, double? endSeconds = null)
    {
        if (string.IsNullOrWhiteSpace(authorizationType)) throw new ArgumentException("Informe o tipo de autorização.");
        if (!DownloadQualities.All.Contains(quality)) throw new ArgumentException("Qualidade de download inválida.");
        var metadata = await youtube.GetMetadataAsync(url, ct);
        if (metadata.LiveStatus == "is_upcoming")
            throw new InvalidOperationException("A live ainda não começou. Tente novamente quando ela estiver ao vivo.");
        var section = DownloadSection.From(startSeconds, endSeconds, metadata.DurationSeconds);
        // The seconds of a running broadcast move until it ends, so an interval would not name a fixed piece of it.
        if (section is not null && metadata.LiveStatus is "is_live" or "post_live")
            throw new InvalidOperationException("Só dá para baixar um intervalo depois que a live terminar e a gravação ficar pronta.");
        var liveFromStart = metadata.Provider == MediaProviders.Youtube && metadata.LiveStatus == "is_live";
        await coordinator.Gate.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var pageUrl = string.IsNullOrWhiteSpace(metadata.WebpageUrl) ? url : metadata.WebpageUrl;
            var canonicalUrl = section is null ? pageUrl : FormattableString.Invariant($"{pageUrl}#t={section.StartSeconds:0.###},{section.EndSeconds:0.###}");
            var mediaId = section is null ? metadata.Id : $"{metadata.Id}@{section.Key}";
            var existing = await db.Projects.FirstOrDefaultAsync(p =>
                (p.ExternalProvider == metadata.Provider && p.ExternalMediaId == mediaId) || p.SourceReference == canonicalUrl, ct);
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

            EnsureFreeSpace();

            var id = Guid.NewGuid();
            var folder = paths.Project(id); Directory.CreateDirectory(folder);
            var storageKey = metadata.Provider == MediaProviders.Youtube ? metadata.Id : $"{metadata.Provider}-{metadata.Id}";
            if (section is not null) storageKey += "-" + section.Key;
            var projectName = AppPaths.IsReservedProjectClipsName(metadata.Title) ? metadata.Title + " - Projeto" : metadata.Title;
            if (section is not null) projectName += $" (trecho {section.Key})";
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
                ExternalMediaId = mediaId,
                AuthorizationType = authorizationType.Trim(),
                AuthorizationNotes = authorizationNotes?.Trim() ?? ""
            };
            var job = Job.Create(JobKinds.Download, projectId: id);
            await File.WriteAllTextAsync(Path.Combine(folder, "download-request.json"),
                JsonSerializer.Serialize(new DownloadJobPayload(pageUrl, quality, storageKey, liveFromStart, section)), ct);
            try
            {
                db.Projects.Add(project); db.Jobs.Add(job);
                if (discoveryId is { } discovered)
                {
                    var media = await db.DiscoveredMedia.FirstOrDefaultAsync(m => m.Id == discovered, ct) ?? throw new InvalidOperationException("Descoberta não encontrada.");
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

    public async Task<Job> CreateAudioAsync(string url, string authorizationType, string? authorizationNotes, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(authorizationType)) throw new ArgumentException("Informe o tipo de autorização.");
        var metadata = await youtube.GetMetadataAsync(url, ct);
        if (metadata.LiveStatus == "is_upcoming")
            throw new InvalidOperationException("A live ainda não começou. Tente novamente quando ela estiver ao vivo.");

        await coordinator.Gate.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var reusable = await db.Jobs.AsNoTracking().Where(job => job.Kind == JobKinds.DownloadAudio &&
                (job.Status == JobStatus.Queued || job.Status == JobStatus.Running || job.Status == JobStatus.Completed)).ToListAsync(ct);
            foreach (var existing in reusable.OrderByDescending(job => job.CreatedAt))
            {
                if (existing.Status == JobStatus.Completed && !File.Exists(AudioDownloadPayload.OutputPath(paths, existing.Id))) continue;
                var saved = await AudioDownloadPayload.ReadAsync(paths, existing.Id, ct);
                if (saved?.Provider == metadata.Provider && saved.MediaId == metadata.Id) return existing;
            }

            EnsureFreeSpace();
            var job = Job.Create(JobKinds.DownloadAudio);
            var folder = paths.AudioDownload(job.Id);
            var payload = new AudioDownloadPayload(metadata.WebpageUrl, metadata.Provider, metadata.Id, metadata.Title,
                authorizationType.Trim(), authorizationNotes?.Trim() ?? "",
                metadata.Provider == MediaProviders.Youtube && metadata.LiveStatus == "is_live");
            Directory.CreateDirectory(folder);
            try
            {
                // Persist the request before the job so restart recovery can replay the same source.
                await File.WriteAllTextAsync(AudioDownloadPayload.RequestPath(paths, job.Id), JsonSerializer.Serialize(payload), ct);
                db.Jobs.Add(job);
                await db.SaveChangesAsync(ct);
            }
            catch
            {
                try { Directory.Delete(folder, true); } catch { }
                throw;
            }
            queue.Enqueue(job.Id);
            return job;
        }
        finally { coordinator.Gate.Release(); }
    }

    private void EnsureFreeSpace()
    {
        var root = Path.GetPathRoot(paths.Root) ?? throw new InvalidOperationException("Não foi possível identificar a unidade de armazenamento.");
        var available = new DriveInfo(root).AvailableFreeSpace;
        if (available < storageOptions.Value.MinimumFreeSpaceBytes)
            throw new InvalidOperationException($"Espaço livre insuficiente. Reserve ao menos {storageOptions.Value.MinimumFreeSpaceBytes / (1024 * 1024 * 1024d):0.#} GB para downloads.");
    }

    private static async Task LinkDiscoveryAsync(AppDbContext db, Guid? discoveryId, Guid projectId, Guid? jobId, CancellationToken ct)
    {
        if (discoveryId is not { } mediaId) return;
        var media = await db.DiscoveredMedia.FirstOrDefaultAsync(m => m.Id == mediaId, ct) ?? throw new InvalidOperationException("Descoberta não encontrada.");
        media.EditorialState = DiscoveryStates.Approved; media.DecidedAt = DateTimeOffset.UtcNow; media.ProjectId = projectId; media.LastJobId = jobId;
        await db.SaveChangesAsync(ct);
    }
}

internal sealed record AudioDownloadPayload(string Url, string Provider, string MediaId, string Title,
    string AuthorizationType, string AuthorizationNotes, bool LiveFromStart)
{
    internal static string RequestPath(AppPaths paths, Guid id) => Path.Combine(paths.AudioDownload(id), "download-request.json");
    internal static string OutputPath(AppPaths paths, Guid id) => Path.Combine(paths.AudioDownload(id), "audio.mp3");

    internal static async Task<AudioDownloadPayload?> ReadAsync(AppPaths paths, Guid id, CancellationToken ct)
    {
        try
        {
            await using var stream = File.OpenRead(RequestPath(paths, id));
            return await JsonSerializer.DeserializeAsync<AudioDownloadPayload>(stream, cancellationToken: ct);
        }
        catch (FileNotFoundException) { return null; }
        catch (DirectoryNotFoundException) { return null; }
        catch (JsonException) { return null; }
    }
}
