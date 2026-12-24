using System.Text;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Publication;
using ClipForge.Core.Editing;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

internal sealed class SequenceAccountVariantService(IDbContextFactory<AppDbContext> factory, AppPaths paths,
    SequenceReviewService reviews, SequenceAccountVariantMedia media, TimeProvider clock, ILogger<SequenceAccountVariantService> logger)
{
    private readonly SemaphoreSlim _export = new(1, 1);

    internal async Task<SequenceVariantPreview> PreviewAsync(Guid projectId, Guid revisionId, SequenceVariantRequest request, CancellationToken ct)
    {
        var (preview, movie) = await PrepareAsync(projectId, revisionId, request, ct);
        await movie.DisposeAsync();
        return preview;
    }

    internal async Task<SequenceVariantResult> CreateAsync(Guid projectId, Guid revisionId, SequenceVariantRequest request, CancellationToken ct)
    {
        var requestHash = SequenceReviewService.Hash(SequenceReviewJson.Write(new { revisionId, request }));
        // One synchronous remux at a time avoids duplicate local work on retries. The SQLite
        // unique constraint is still the publication boundary across processes.
        await _export.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var existing = await FindRequestAsync(db, projectId, request.RequestId, ct);
            if (existing is not null) return await ReplayAsync(existing, requestHash, ct);

            var (preview, movie) = await PrepareAsync(projectId, revisionId, request, ct);
            await using (movie)
            {
                if (preview.PreviewSha256 != request.PreviewSha256)
                    throw new SequenceConflictException("A revisão, o MP4 ou os campos diferem da prévia confirmada. Gere outra prévia.");
                return await SealAsync(db, preview, requestHash, movie, ct);
            }
        }
        finally { _export.Release(); }
    }

    internal async Task<SequenceVariantPage> ListAsync(Guid projectId, Guid revisionId, int offset, int limit, CancellationToken ct)
    {
        if (offset < 0 || limit is < 1 or > 100)
            throw new ArgumentException("Informe offset não negativo e limit entre 1 e 100.");
        await using var db = await factory.CreateDbContextAsync(ct);
        await SequenceService.FindRevisionAsync(db, projectId, revisionId, ct);
        var rows = await db.SequenceAccountVariants.AsNoTracking().Where(v => v.ProjectId == projectId && v.RevisionId == revisionId)
            .OrderByDescending(v => v.CreatedAtUtcTicks).ThenByDescending(v => v.Id).Skip(offset).Take(limit + 1).ToArrayAsync(ct);
        return new(rows.Take(limit).Select(row => ToResult(row)).ToArray(), rows.Length > limit ? offset + limit : null);
    }

    internal async Task<SequenceVariantResult> ReadAsync(Guid projectId, Guid revisionId, Guid id, CancellationToken ct) =>
        ToResult(await FindAsync(projectId, revisionId, id, ct));

    internal async Task<(FileStream Stream, PublicationManifestEntry File)> OpenAsync(Guid projectId, Guid revisionId, Guid id,
        string name, CancellationToken ct)
    {
        if (name is not (SequenceVariantRequest.ManifestName or SequenceVariantRequest.MovieName or SequenceVariantRequest.CoverName))
            throw new KeyNotFoundException("Arquivo da variante não encontrado.");
        var row = await FindAsync(projectId, revisionId, id, ct);
        var manifest = ToResult(row).Manifest;
        var file = name == SequenceVariantRequest.ManifestName
            ? new(name, "application/json", Encoding.UTF8.GetByteCount(row.ManifestJson), row.ManifestSha256)
            : manifest.Files.SingleOrDefault(item => item.Path == name) ??
                throw new KeyNotFoundException("A variante não inclui este arquivo.");
        return (await OpenAsync(row, file, ct), file);
    }

    private async Task<(SequenceVariantPreview Preview, FileStream Stream)> PrepareAsync(Guid projectId, Guid revisionId,
        SequenceVariantRequest request, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var row = await SequenceService.FindRevisionAsync(db, projectId, revisionId, ct);
        var revisionSha = SequenceReviewService.Hash(row.DocumentJson);
        var document = SequenceService.ToRevision(row).Document;
        var duration = document.DurationFrames;
        if (request.Editorial.CoverFrame >= duration)
            throw new ArgumentException("O quadro de capa está fora da duração desta revisão.");
        if (request.Editorial.CoverFrame is not null && SequenceHorizontal.Is(document.Format))
            throw new ArgumentException(SequenceHorizontal.Refusal(SequenceHorizontalDelivery.VariantCover) + " Prepare a variante sem o quadro de capa.");
        var job = await reviews.ReadAsync(projectId, revisionId, request.Source.JobId, ct);
        if (job.Result is not { } receipt || receipt.ProjectId != projectId || receipt.RevisionId != revisionId ||
            receipt.Inputs.RevisionSha256 != revisionSha)
            throw new SequenceConflictException("Escolha um MP4 confirmado desta revisão.");

        var tags = request.PublicTags();
        SequenceVariantApprovedMovie approved;
        FileStream movie;
        if (request.Source.Kind == SequenceVariantRequest.ExportSource)
        {
            if (receipt is not { Spec.Mode: "export", Artifact.Name: "sequencia.mp4", Artifact.ContentType: "video/mp4" } ||
                receipt.Spec.StartFrame != 0 || receipt.Spec.EndFrame != duration)
                throw new SequenceConflictException("Escolha uma exportação MP4 completa desta revisão.");
            (movie, _) = await reviews.OpenAsync(projectId, revisionId, job.Id, ct);
            approved = new(job.Id, request.Source.Kind, receipt.Signature, receipt.Artifact);
        }
        else
        {
            if (receipt.Spec.AudioLevel is not { Adjustment: "gain" or "normalize" } level ||
                receipt.Inputs.ReferenceArtifactSha256 is not { } originalSha)
                throw new SequenceConflictException("Escolha um MP4 ajustado confirmado desta revisão.");
            var (adjusted, artifact) = await reviews.OpenAudioFinishingAsync(projectId, revisionId, job.Id,
                SequenceReviewRequest.AudioLevelMode, "mp4", ct);
            movie = adjusted;
            approved = new(job.Id, request.Source.Kind, receipt.Signature, artifact, level.ExportJobId, originalSha);
        }
        var plan = new SequenceVariantPlan(SequenceVariantRequest.Contract, SequenceVariantRequest.ContractVersion, projectId, revisionId,
            revisionSha, request.RequestId, approved, request.Editorial, tags, duration,
            document.Broll?.Items.Select(item => item.Asset).DistinctBy(asset => asset.Id).ToArray());
        return (new(plan, SequenceReviewService.Hash(SequenceReviewJson.Write(plan))), movie);
    }

    private async Task<SequenceVariantResult> SealAsync(AppDbContext db, SequenceVariantPreview preview, string requestHash,
        FileStream movie, CancellationToken ct)
    {
        var plan = preview.Plan;
        var id = VariantId(plan);
        var root = paths.Project(plan.ProjectId);
        var staging = paths.SafeUnderRoot(Path.Combine(root, "sequence-variants", "staging", Guid.NewGuid().ToString("N")));
        var destination = ResultFolder(plan.ProjectId, id);
        try
        {
            var row = Directory.Exists(destination)
                ? await RecoverAsync(destination, preview, requestHash, ct)
                : await MaterializeAsync(staging, destination, preview, requestHash, movie, ct);
            db.SequenceAccountVariants.Add(row);
            // Finish the SQLite commit once the whole folder is sealed. Cancellation can be
            // retried by UUID whether the HTTP response reached the caller or not. The same
            // UUID also recovers a verified folder sealed before a process interruption.
            try { await db.SaveChangesAsync(CancellationToken.None); }
            catch (DbUpdateException error) when (error.InnerException is SqliteException { SqliteExtendedErrorCode: 1555 or 2067 })
            {
                db.ChangeTracker.Clear();
                var existing = await FindRequestAsync(db, plan.ProjectId, plan.RequestId, ct);
                if (existing is null) throw;
                return await ReplayAsync(existing, requestHash, ct);
            }
            catch (DbUpdateException error) when (error.InnerException is SqliteException { SqliteExtendedErrorCode: 787 })
            {
                throw new SequenceConflictException("O projeto ou a revisão deixou de existir durante a exportação.");
            }
            return ToResult(row);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or ProcessFailedException or
            System.ComponentModel.Win32Exception or JsonException or InvalidOperationException or KeyNotFoundException)
        {
            logger.LogWarning(error, "Falha preparando os arquivos da variante local {VariantId}.", id);
            throw new SequenceMediaException("Não foi possível preparar ou verificar os arquivos locais da variante.");
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            throw new SequenceMediaException("O processamento dos arquivos da variante excedeu o tempo local.");
        }
        finally { Cleanup(staging); }
    }

    private async Task<SequenceAccountVariant> MaterializeAsync(string staging, string destination, SequenceVariantPreview preview,
        string requestHash, FileStream movie, CancellationToken ct)
    {
        var plan = preview.Plan;
        Directory.CreateDirectory(staging);
        var streamHashes = await media.CopyMovieAsync(staging, movie, plan, ct);
        var files = new List<PublicationManifestEntry>
        {
            await SequenceAccountVariantMedia.DescribeAsync(staging, SequenceVariantRequest.MovieName, "video/mp4", ct)
        };
        if (plan.Editorial.CoverFrame is { } frame)
        {
            await media.CaptureCoverAsync(staging, frame, ct);
            files.Add(await SequenceAccountVariantMedia.DescribeAsync(staging, SequenceVariantRequest.CoverName, "image/png", ct));
        }
        var stamp = clock.GetUtcNow();
        var manifest = new SequenceVariantManifest(plan.Schema, plan.Version, VariantId(plan), plan, preview.PreviewSha256, new(true, stamp),
            plan.Mp4Tags.Count == 0 ? "byte-copy" : "stream-copy", streamHashes, files);
        var json = SequenceReviewJson.Write(manifest);
        await File.WriteAllTextAsync(Path.Combine(staging, SequenceVariantRequest.ManifestName), json, ct);
        ct.ThrowIfCancellationRequested();
        Directory.CreateDirectory(Path.GetDirectoryName(destination)!);
        try { Directory.Move(staging, destination); }
        catch (IOException) when (Directory.Exists(destination))
        {
            return await RecoverAsync(destination, preview, requestHash, ct);
        }
        return BuildRow(manifest, json, requestHash);
    }

    private async Task<SequenceAccountVariant> RecoverAsync(string folder, SequenceVariantPreview preview, string requestHash,
        CancellationToken ct)
    {
        var path = Path.Combine(folder, SequenceVariantRequest.ManifestName);
        if (new FileInfo(path).Length is < 1 or > 196_608)
            throw new SequenceMediaException("O manifesto selado da variante está inválido.");
        var json = await File.ReadAllTextAsync(path, ct);
        var manifest = SequenceReviewJson.Read<SequenceVariantManifest>(json);
        if (manifest.PreviewSha256 != preview.PreviewSha256 ||
            SequenceReviewService.Hash(SequenceReviewJson.Write(manifest.Plan)) != preview.PreviewSha256)
            throw new SequenceConflictException("Este requestId já pertence a outra variante selada no projeto.");
        var plan = preview.Plan;
        var expectedMode = plan.Mp4Tags.Count == 0 ? "byte-copy" : "stream-copy";
        if (manifest.Id != VariantId(plan) || manifest.Schema != plan.Schema || manifest.Version != plan.Version ||
            manifest.Approval is not { Confirmed: true } || manifest.VideoMode != expectedMode ||
            manifest.Files is null || manifest.Files.Count != (plan.Editorial.CoverFrame is null ? 1 : 2) ||
            manifest.Files[0] is not { Path: SequenceVariantRequest.MovieName, MediaType: "video/mp4" } ||
            expectedMode == "byte-copy" && manifest.Files[0].Sha256 != plan.Movie.Artifact.Sha256 ||
            manifest.Files.Count == 2 && manifest.Files[1] is not { Path: SequenceVariantRequest.CoverName, MediaType: "image/png" })
            throw new SequenceMediaException("Os arquivos da variante selada estão inválidos.");
        var row = BuildRow(manifest, json, requestHash);
        await VerifyFilesAsync(row, manifest, ct);
        return row;
    }

    private static SequenceAccountVariant BuildRow(SequenceVariantManifest manifest, string json, string requestHash) => new()
    {
        Id = manifest.Id, ProjectId = manifest.Plan.ProjectId, RevisionId = manifest.Plan.RevisionId, RequestId = manifest.Plan.RequestId,
        ManifestJson = json, ManifestSha256 = SequenceReviewService.Hash(json), RequestSha256 = requestHash,
        CreatedAtUtcTicks = manifest.Approval.ApprovedAt.UtcTicks
    };

    private static Guid VariantId(SequenceVariantPlan plan) =>
        Guid.ParseExact(SequenceReviewService.Hash($"account-variant:{plan.ProjectId:D}:{plan.RequestId:D}")[..32], "N");

    private async Task<SequenceVariantResult> ReplayAsync(SequenceAccountVariant row, string requestHash, CancellationToken ct)
    {
        if (row.RequestSha256 != requestHash)
            throw new SequenceConflictException("Este requestId já pertence a outra exportação de variante no projeto.");
        var result = ToResult(row, replayed: true);
        await VerifyFilesAsync(row, result.Manifest, ct);
        return result;
    }

    private async Task VerifyFilesAsync(SequenceAccountVariant row, SequenceVariantManifest manifest, CancellationToken ct)
    {
        foreach (var file in manifest.Files)
            await using (await OpenAsync(row, file, ct)) { }
        await using (await OpenAsync(row, new(SequenceVariantRequest.ManifestName, "application/json",
            Encoding.UTF8.GetByteCount(row.ManifestJson), row.ManifestSha256), ct)) { }
    }

    private async Task<SequenceAccountVariant> FindAsync(Guid projectId, Guid revisionId, Guid id, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        return await db.SequenceAccountVariants.AsNoTracking()
            .SingleOrDefaultAsync(v => v.ProjectId == projectId && v.RevisionId == revisionId && v.Id == id, ct) ??
            throw new KeyNotFoundException("Variante desta revisão não encontrada.");
    }

    private static Task<SequenceAccountVariant?> FindRequestAsync(AppDbContext db, Guid projectId, Guid requestId, CancellationToken ct) =>
        db.SequenceAccountVariants.AsNoTracking().SingleOrDefaultAsync(v => v.ProjectId == projectId && v.RequestId == requestId, ct);

    private static SequenceVariantResult ToResult(SequenceAccountVariant row, bool replayed = false)
    {
        if (SequenceReviewService.Hash(row.ManifestJson) != row.ManifestSha256)
            throw new SequenceMediaException("O registro do manifesto local está alterado.");
        var manifest = SequenceReviewJson.Read<SequenceVariantManifest>(row.ManifestJson);
        return new(manifest, row.ManifestSha256, replayed);
    }

    private Task<FileStream> OpenAsync(SequenceAccountVariant row, PublicationManifestEntry file, CancellationToken ct) =>
        SequenceReviewService.OpenVerifiedFileAsync(Path.Combine(ResultFolder(row.ProjectId, row.Id), file.Path), file.Bytes,
            file.Sha256, "O arquivo confirmado da variante está ausente ou alterado.", ct);

    private string ResultFolder(Guid projectId, Guid id) =>
        paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-variants", "results", id.ToString("N")));

    private void Cleanup(string folder)
    {
        try { if (Directory.Exists(folder)) Directory.Delete(folder, recursive: true); }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            logger.LogWarning(error, "Não foi possível remover o diretório temporário da variante {Folder}.", folder);
        }
    }
}

internal sealed record SequenceVariantPage(SequenceVariantResult[] Items, int? NextOffset);
