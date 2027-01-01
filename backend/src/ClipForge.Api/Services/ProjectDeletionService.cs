using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record ProjectDeletionResult(string Name, int RemovedClips, bool FilesRemoved, string? Warning);

public sealed class ProjectDeletionService(
    IDbContextFactory<AppDbContext> factory,
    AppPaths paths,
    DownloadedVideoStorage downloadedVideos,
    ILogger<ProjectDeletionService> logger)
{
    public async Task<ProjectDeletionResult> DeleteAsync(Guid projectId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.AsNoTracking()
            .Where(item => item.Id == projectId)
            .Select(item => new { item.Id, item.Name, item.SourcePath, item.SourceIsExternal })
            .FirstOrDefaultAsync(ct)
            ?? throw new KeyNotFoundException(NotFoundSentences.NoProject);

        var clipIds = await db.Clips.AsNoTracking().Where(item => item.ProjectId == projectId)
            .Select(item => item.Id).ToArrayAsync(ct);
        var sharedOutputDirectory = await db.Projects.AsNoTracking().AnyAsync(item =>
            item.Id != projectId && item.Name == project.Name, ct);
        var analysisRunIds = await db.AnalysisRuns.AsNoTracking().Where(item => item.ProjectId == projectId)
            .Select(item => item.Id).ToArrayAsync(ct);
        var hasActiveWork = await db.Jobs.AsNoTracking().AnyAsync(item =>
            (item.ProjectId == projectId || (item.ClipId != null && clipIds.Contains(item.ClipId.Value))) &&
            (item.Status == JobStatus.Queued || item.Status == JobStatus.Running), ct);
        if (hasActiveWork)
            throw new InvalidOperationException("Aguarde o processamento em andamento terminar ou cancele-o antes de excluir o projeto.");

        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        await db.Jobs.Where(item => item.ProjectId == projectId ||
            (item.ClipId != null && clipIds.Contains(item.ClipId.Value)) ||
            (item.AnalysisRunId != null && analysisRunIds.Contains(item.AnalysisRunId.Value)))
            .ExecuteDeleteAsync(ct);

        // Runs and candidates reference transcript revisions with RESTRICT. Remove
        // them before the project cascade reaches the revisions.
        await db.AnalysisRuns.Where(item => item.ProjectId == projectId).ExecuteDeleteAsync(ct);

        // Edit revisions form a self-referencing chain. Break the pointers before
        // deleting the clips so the cascade remains deterministic in SQLite.
        await db.Clips.Where(item => item.ProjectId == projectId)
            .ExecuteUpdateAsync(setters => setters.SetProperty(item => item.CurrentEditRevisionId, (Guid?)null), ct);
        await db.EditRevisions.Where(item => clipIds.Contains(item.ClipId))
            .ExecuteUpdateAsync(setters => setters.SetProperty(item => item.ParentRevisionId, (Guid?)null), ct);

        await db.Projects.Where(item => item.Id == projectId).ExecuteDeleteAsync(ct);
        await transaction.CommitAsync(ct);

        var failedPaths = new List<string>();
        var managedPaths = clipIds.Select(paths.Clip).Append(paths.Project(projectId));
        if (!sharedOutputDirectory && !AppPaths.IsReservedProjectClipsName(project.Name))
            managedPaths = managedPaths.Append(paths.ProjectClipsPath(project.Name));
        foreach (var path in managedPaths)
        {
            try
            {
                if (Directory.Exists(path)) Directory.Delete(path, recursive: true);
            }
            catch (Exception exception)
            {
                failedPaths.Add(path);
                logger.LogWarning(exception, "Projeto {ProjectId} foi removido do banco, mas a pasta {Path} não pôde ser apagada.", projectId, path);
            }
        }
        // A file of the user is only read, even inside the folder of downloads, and another project may be reading this one.
        var keepSource = project.SourceIsExternal || await db.Projects.AnyAsync(item => item.SourcePath == project.SourcePath, CancellationToken.None);
        try { if (!keepSource) downloadedVideos.DeleteIfManaged(project.SourcePath); }
        catch (Exception exception)
        {
            failedPaths.Add(project.SourcePath);
            logger.LogWarning(exception, "Projeto {ProjectId} foi removido do banco, mas o vídeo {Path} não pôde ser apagado.", projectId, project.SourcePath);
        }

        var warning = failedPaths.Count == 0
            ? null
            : "O projeto foi removido, mas alguns arquivos locais não puderam ser apagados. Feche programas que estejam usando esses arquivos e remova as pastas manualmente.";
        return new(project.Name, clipIds.Length, failedPaths.Count == 0, warning);
    }
}
