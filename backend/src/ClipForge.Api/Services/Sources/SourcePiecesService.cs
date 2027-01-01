using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Sources;

/// <param name="MarginSeconds">Kept before and after every used stretch. Absent is 3.</param>
/// <param name="ExtraRanges">Other stretches to keep, in seconds of the original.</param>
public sealed record KeepSourceRequest(Guid RequestId, decimal? MarginSeconds, IReadOnlyList<SourceRange>? ExtraRanges);

/// <param name="DeleteOriginal">Has to say the same as <see cref="SourceReleaseState.DeletesOriginal"/>: nobody deletes by accident.</param>
public sealed record ReleaseSourceRequest(bool Confirm, bool DeleteOriginal, long SourceBytes);

public sealed record SourceUse(decimal StartSeconds, decimal EndSeconds, string Reason);
public sealed record SourceRetentionState(Guid Id, Guid JobId, string JobStatus, int Progress, string? Error, long? Bytes, IReadOnlyList<SourceRange>? Ranges,
    DateTimeOffset CreatedAt, DateTimeOffset? ReleasedAt);
/// <param name="KeepsOriginalBecause">Why the file stays on the disk after a release. Null when it is deleted.</param>
public sealed record SourceReleaseState(bool Ready, string? NotReadyBecause, bool DeletesOriginal, string? KeepsOriginalBecause, long SourceBytes, long FreesBytes);
public sealed record SourcePiecesState(string Kind, string FileName, long Bytes, IReadOnlyList<SourceUse> Uses, SourceRetentionState? Retention,
    SourceReleaseState? Release);
public sealed record SourceReleaseResult(long FreedBytes, long KeptBytes, bool OriginalDeleted, string? Warning);

/// <summary>Keeps the used stretches of a long original and then lets it go (docs/index.html#fonte-trechos).</summary>
public sealed class SourcePiecesService(IDbContextFactory<AppDbContext> factory, AppPaths paths, DownloadedVideoStorage downloads, JobQueue queue, TimeProvider clock, ILogger<SourcePiecesService> logger)
{
    public const decimal DefaultMargin = 3;
    /// <summary>The render plan starts to decode two seconds before a cut.</summary>
    public const decimal MinMargin = 2;
    public const decimal MaxMargin = 60;
    public const int MaxExtraRanges = 50;

    public async Task<SourcePiecesState> StateAsync(Guid projectId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await ProjectAsync(db, projectId, ct);
        var uses = await UsesAsync(db, project, ct);
        var retention = await LatestAsync(db, projectId, ct);
        var job = retention is null ? null : await db.Jobs.AsNoTracking().SingleAsync(row => row.Id == retention.JobId, ct);
        var manifest = retention?.ManifestJson is null ? null : KeptSource.Read(retention.ManifestJson);
        SourceReleaseState? release = null;
        if (project.KeptSourceJson is null && manifest is not null)
        {
            var keeps = await KeepsOriginalBecauseAsync(db, project.Id, project.SourcePath, project.SourceIsExternal, ct);
            var blocked = Missing(uses, manifest) ?? await BusyAsync(db, projectId, ct);
            release = new(blocked is null, blocked, keeps is null, keeps, manifest.SourceBytes, keeps is null ? manifest.SourceBytes - manifest.FileBytes : 0);
        }
        return new(project.KeptSourceJson is not null ? "pieces" : project.SourceIsExternal ? "external" : "original", project.OriginalFileName,
            project.FileSizeBytes, uses, retention is null || job is null ? null : new(retention.Id, job.Id, job.Status, job.Progress, job.ErrorMessage,
                manifest?.FileBytes, manifest?.Ranges, retention.CreatedAt, retention.ReleasedAt), release);
    }

    public async Task<SourcePiecesState> KeepAsync(Guid projectId, KeepSourceRequest input, CancellationToken ct)
    {
        if (input.RequestId == Guid.Empty) throw new ArgumentException("requestId: envie um UUID novo para cada pedido.");
        var margin = input.MarginSeconds ?? DefaultMargin;
        if (margin is < MinMargin or > MaxMargin) throw new ArgumentException($"marginSeconds: use de {MinMargin} a {MaxMargin} segundos.");
        var extras = input.ExtraRanges ?? [];
        if (extras.Count > MaxExtraRanges) throw new ArgumentException($"extraRanges: envie até {MaxExtraRanges} trechos.");
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await ProjectAsync(db, projectId, ct);
        if (await db.SourceRetentions.AsNoTracking().SingleOrDefaultAsync(row => row.Id == input.RequestId, ct) is { } known)
            return known.ProjectId == projectId ? await StateAsync(projectId, ct) : throw new SequenceConflictException("Este requestId já pertence a outro projeto.");
        if (project.KeptSourceJson is not null) throw new SequenceConflictException("A fonte deste projeto já foi liberada: só existem os trechos guardados.");
        if (!File.Exists(project.SourcePath)) throw new SequenceMediaException("O vídeo original não está no lugar em que estava.");
        for (var index = 0; index < extras.Count; index++)
            if (extras[index] is not { StartSeconds: >= 0 } extra || extra.EndSeconds <= extra.StartSeconds || extra.EndSeconds > (decimal)project.DurationSeconds + .5m)
                throw new ArgumentException($"extraRanges[{index}]: use um intervalo dentro do vídeo, com o fim depois do início.");
        var used = await UsesAsync(db, project, ct);
        var ranges = SourceRanges.Merge(used.Select(use => new SourceRange(use.StartSeconds, use.EndSeconds)).Concat(extras), margin, (decimal)project.DurationSeconds);
        if (ranges.Count == 0) throw new ArgumentException("Nenhum corte e nenhuma versão usam este vídeo ainda. Diga em extraRanges o que guardar.");
        if (await BusyAsync(db, projectId, ct) is { } busy) throw new SequenceConflictException(busy);

        var job = Job.Create(JobKinds.SourcePieces, projectId);
        db.Jobs.Add(job);
        db.SourceRetentions.Add(new()
        {
            Id = input.RequestId, ProjectId = projectId, JobId = job.Id, SourcePath = project.SourcePath, CreatedAt = clock.GetUtcNow(),
            RequestJson = JsonSerializer.Serialize(new SourcePiecesPlan(margin, ranges))
        });
        await db.SaveChangesAsync(ct);
        queue.Enqueue(job.Id);
        return await StateAsync(projectId, ct);
    }

    public async Task<SourceReleaseResult> ReleaseAsync(Guid projectId, Guid retentionId, ReleaseSourceRequest input, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await ProjectAsync(db, projectId, ct);
        var retention = await db.SourceRetentions.SingleOrDefaultAsync(row => row.Id == retentionId && row.ProjectId == projectId, ct)
            ?? throw new KeyNotFoundException("Pedido de trechos não encontrado neste projeto.");
        if (retention.ManifestJson is null) throw new SequenceConflictException("Os trechos ainda não foram guardados. Espere o trabalho terminar.");
        var manifest = KeptSource.Read(retention.ManifestJson);
        var pieces = Path.GetFullPath(Path.Combine(paths.Project(projectId), manifest.File));
        // Repeating a release only finishes what a file in use may have prevented the first time.
        if (retention.ReleasedAt is not null) return await DeleteOriginalAsync(db, project, retention, manifest, ct);

        var keeps = await KeepsOriginalBecauseAsync(db, projectId, project.SourcePath, project.SourceIsExternal, ct);
        if (!input.Confirm || input.DeleteOriginal != (keeps is null) || input.SourceBytes != manifest.SourceBytes)
            throw new ArgumentException(keeps is null
                ? $"Para liberar, confirme com confirm: true, deleteOriginal: true e sourceBytes: {manifest.SourceBytes}. O arquivo original será apagado e isso não tem volta."
                : $"Para liberar, confirme com confirm: true, deleteOriginal: false e sourceBytes: {manifest.SourceBytes}. {keeps}");
        if (project.KeptSourceJson is not null || project.SourcePath != retention.SourcePath)
            throw new SequenceConflictException("A fonte do projeto mudou depois que estes trechos foram guardados. Guarde de novo.");
        if (Missing(await UsesAsync(db, project, ct), manifest) is { } missing) throw new SequenceConflictException(missing);
        if (!File.Exists(pieces)) throw new SequenceMediaException("O arquivo com os trechos guardados não está mais no lugar. Guarde de novo.");
        await using (var file = File.OpenRead(pieces))
            if (Convert.ToHexStringLower(await SHA256.HashDataAsync(file, ct)) != manifest.FileSha256)
                throw new SequenceMediaException("O arquivo com os trechos guardados foi alterado. Guarde de novo antes de liberar a fonte.");

        // The database changes first. If the process stops here, both files exist and nothing was lost.
        await using (var transaction = await db.Database.BeginTransactionAsync(ct))
        {
            var changed = await db.Projects.Where(row => row.Id == projectId && row.SourcePath == retention.SourcePath && row.KeptSourceJson == null)
                .ExecuteUpdateAsync(set => set.SetProperty(row => row.SourcePath, pieces).SetProperty(row => row.KeptSourceJson, retention.ManifestJson)
                    .SetProperty(row => row.SourceIsExternal, false).SetProperty(row => row.FileSizeBytes, manifest.FileBytes), ct);
            // Read inside the write lock: a job queued a moment ago would still be reading the original.
            if (changed == 0 || await BusyAsync(db, projectId, ct) is not null)
                throw new SequenceConflictException(await BusyAsync(db, projectId, ct) ?? "A fonte do projeto mudou agora há pouco. Confira e tente de novo.");
            retention.ReleasedAt = clock.GetUtcNow();
            await db.SaveChangesAsync(ct);
            await transaction.CommitAsync(ct);
        }
        return await DeleteOriginalAsync(db, project, retention, manifest, CancellationToken.None);
    }

    private async Task<SourceReleaseResult> DeleteOriginalAsync(AppDbContext db, Project project, SourceRetention retention, KeptSource manifest, CancellationToken ct)
    {
        // After the first call the project no longer points to the original, so an external file is recognised by where it is.
        var keeps = await KeepsOriginalBecauseAsync(db, project.Id, retention.SourcePath, project.SourceIsExternal, ct);
        if (keeps is not null) return new(0, manifest.FileBytes, false, keeps);
        try
        {
            if (File.Exists(retention.SourcePath))
            {
                if (new FileInfo(retention.SourcePath).Length != manifest.SourceBytes)
                    return new(0, manifest.FileBytes, false, "O arquivo original mudou depois que os trechos foram guardados, então ficou no lugar.");
                File.Delete(retention.SourcePath);
            }
            return new(manifest.SourceBytes - manifest.FileBytes, manifest.FileBytes, true, null);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            logger.LogWarning(error, "O original do projeto {ProjectId} não pôde ser apagado depois da liberação.", project.Id);
            return new(0, manifest.FileBytes, false, "O projeto já usa os trechos, mas o original está aberto em outro programa. Feche o programa e repita a liberação.");
        }
    }

    /// <summary>Only a copy ClipForge itself made may be deleted, and only while no other project reads it.</summary>
    private async Task<string?> KeepsOriginalBecauseAsync(AppDbContext db, Guid projectId, string path, bool external, CancellationToken ct)
    {
        const string yours = "O original é um arquivo seu: ele continua onde está e só você decide apagá-lo.";
        if (external) return yours;
        var folder = Path.GetFullPath(paths.Project(projectId));
        var full = Path.GetFullPath(path);
        var uploaded = full.StartsWith(folder + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase);
        // The download job leaves this mark only when it created the file, never when it found one already there.
        var downloaded = downloads.Contains(full) && File.Exists(Path.Combine(folder, "download-created-source"));
        if (!uploaded && !downloaded) return yours;
        return await db.Projects.AnyAsync(row => row.Id != projectId && row.SourcePath == path, ct)
            ? "Outro projeto usa o mesmo arquivo original, então ele continua no lugar." : null;
    }

    private static async Task<string?> BusyAsync(AppDbContext db, Guid projectId, CancellationToken ct) =>
        await db.Jobs.AnyAsync(job => (job.ProjectId == projectId || db.Clips.Any(clip => clip.Id == job.ClipId && clip.ProjectId == projectId)) &&
            (job.Status == JobStatus.Queued || job.Status == JobStatus.Running), ct)
            ? "Há um trabalho deste projeto na fila ou em andamento. Espere terminar." : null;

    private static string? Missing(IReadOnlyList<SourceUse> uses, KeptSource manifest)
    {
        var missing = uses.Where(use => !SourceRanges.Covers(manifest.Ranges, use.StartSeconds, use.EndSeconds)).ToArray();
        return missing.Length == 0 ? null : "Estes usos do vídeo não estão nos trechos guardados. Guarde de novo antes de liberar: " +
            string.Join("; ", missing.Take(5).Select(use => $"{use.Reason} ({KeptSource.Clock(use.StartSeconds)} a {KeptSource.Clock(use.EndSeconds)})")) +
            (missing.Length > 5 ? $"; e mais {missing.Length - 5}." : ".");
    }

    /// <summary>What still needs the original: every cut and its saved edit, the current version of the sequence and the exported ones.</summary>
    private static async Task<IReadOnlyList<SourceUse>> UsesAsync(AppDbContext db, Project project, CancellationToken ct)
    {
        var uses = new List<SourceUse>();
        var clips = await db.Clips.AsNoTracking().Where(clip => clip.ProjectId == project.Id).ToListAsync(ct);
        var edits = await db.EditRevisions.AsNoTracking().Where(edit => clips.Select(clip => clip.CurrentEditRevisionId).Contains(edit.Id)).ToDictionaryAsync(edit => edit.Id, ct);
        foreach (var clip in clips.OrderBy(clip => clip.SequenceNumber))
        {
            Add(clip.StartSeconds, clip.EndSeconds, $"corte {clip.SequenceNumber}");
            if (clip.CurrentEditRevisionId is { } id && edits.TryGetValue(id, out var saved) && EditRevisionService.Parse(saved) is { } edit)
                Add(edit.StartSeconds, edit.EndSeconds, $"edição do corte {clip.SequenceNumber}");
        }
        var current = await db.EditingSequences.AsNoTracking().Where(row => row.ProjectId == project.Id).Select(row => (Guid?)row.CurrentRevisionId).SingleOrDefaultAsync(ct);
        var exports = (await db.SequenceReviewWorks.AsNoTracking().Where(work => work.Job.ProjectId == project.Id && work.Job.Status == JobStatus.Completed)
            .Select(work => new { work.RevisionId, work.SpecJson }).ToListAsync(ct))
            .Where(work => SequenceReviewJson.Read<SequenceReviewSpec>(work.SpecJson).Mode == "export").Select(work => work.RevisionId).ToHashSet();
        if (current is { } now) exports.Add(now);
        var revisions = await db.EditingSequenceRevisions.AsNoTracking().Where(row => exports.Contains(row.Id)).OrderBy(row => row.Number).ToListAsync(ct);
        foreach (var revision in revisions)
            foreach (var segment in SequenceService.ToRevision(revision).Document.Segments)
                uses.Add(new(segment.SourceStartSeconds, segment.SourceEndSeconds, $"sequência v{revision.Number}, {segment.Label}"));
        return uses.Distinct().OrderBy(use => use.StartSeconds).ThenBy(use => use.EndSeconds).ToArray();

        void Add(double start, double end, string reason) => uses.Add(new((decimal)start, (decimal)end, reason));
    }

    // SQLite cannot order by DateTimeOffset.
    private static async Task<SourceRetention?> LatestAsync(AppDbContext db, Guid projectId, CancellationToken ct) =>
        (await db.SourceRetentions.AsNoTracking().Where(row => row.ProjectId == projectId).ToListAsync(ct))
            .OrderByDescending(row => row.ReleasedAt is not null).ThenByDescending(row => row.CreatedAt).FirstOrDefault();

    private static async Task<Project> ProjectAsync(AppDbContext db, Guid projectId, CancellationToken ct) =>
        await db.Projects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == projectId, ct) ?? throw new KeyNotFoundException(NotFoundSentences.NoProject);
}
