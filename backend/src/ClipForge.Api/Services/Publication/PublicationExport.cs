using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.Timeline;
using Microsoft.EntityFrameworkCore;
using static ClipForge.Api.Services.Publication.PublicationEditorial;

namespace ClipForge.Api.Services.Publication;

public sealed partial class PublicationService
{
    public Task<PublicationPackagePreview> PreviewPackageAsync(Guid projectId, ExportPublicationPackageRequest input, CancellationToken ct) =>
        InTransactionAsync(false, async (db, token) =>
        {
            Production.ProductionProjectService.ValidateActor(input.Actor);
            var ready = await PrepareExportAsync(db, projectId, input, token);
            return new PublicationPackagePreview(projectId, ready.Revision.Id, ready.Output.Id, ready.Output.TimelineRevisionId,
                ready.Output.VideoSha256, PublicationArchive.EntryNames);
        }, ct);

    public async Task<PublicationPackageMutation> ExportPackageAsync(Guid projectId, ExportPublicationPackageRequest input,
        string key, CancellationToken ct)
    {
        const string action = "export_publication_package";
        var fingerprint = Fingerprint(projectId, action, new { input.ExpectedRevisionId, input.ExpectedOutputId }, input.Actor, key);
        var plan = await InTransactionAsync(false, async (db, token) =>
        {
            if (await ReceiptAsync(db, key, fingerprint, token) is { } replay)
                return new ExportPlan(await FindPackageAsync(db, projectId, replay.PackageId!.Value, token), null);
            var ready = await PrepareExportAsync(db, projectId, input, token);
            var existing = await FindMatchingPackageAsync(db, projectId, ready.Revision.Id, ready.Output.Id, token);
            return new ExportPlan(existing, existing is null ? ready : null);
        }, ct);

        // Keep large file copies and FFmpeg off SQLite's writer lock. Recheck both approved identities before writing the receipt.
        using var stage = plan.Content is { } content ? await archive.CreateAsync(content.Output, projectId, Detail(content.Revision),
            content.Provenance, content.ThumbnailFrame, ct) : null;
        return await InTransactionAsync(true, async (db, token) =>
        {
            if (await ReceiptAsync(db, key, fingerprint, token) is { } replay)
                return new PublicationPackageMutation(Summary(await FindPackageAsync(db, projectId, replay.PackageId!.Value, token)), true);
            var ready = await PrepareExportAsync(db, projectId, input, token);
            var package = await FindMatchingPackageAsync(db, projectId, ready.Revision.Id, ready.Output.Id, token);
            var reused = package is not null;
            if (package is null)
            {
                if (stage is null)
                    throw new InvalidDataException("O pacote previamente registrado ficou indisponível durante a exportação.");
                await archive.PublishAsync(stage, token);
                package = new PublicationPackageRecord
                {
                    Id = Guid.NewGuid(), ProductionProjectId = projectId, RevisionId = ready.Revision.Id, OutputId = ready.Output.Id,
                    TimelineRevisionId = ready.Output.TimelineRevisionId, ArchiveSha256 = stage.Sha256, ArchiveLength = stage.Length,
                    ManifestJson = System.Text.Json.JsonSerializer.Serialize(stage.Manifest, Production.ProductionJson.Options),
                    CreatedAt = timeProvider.GetUtcNow(),
                };
                db.Add(package);
            }
            Record(db, projectId, ready.Revision.Id, package.Id, key, fingerprint, action, input.Actor);
            await db.SaveChangesAsync(token);
            return new PublicationPackageMutation(Summary(package), reused);
        }, ct);
    }

    public Task<PublicationPackageDetail> GetPackageAsync(Guid projectId, Guid packageId, CancellationToken ct) =>
        InTransactionAsync(false, async (db, token) =>
        {
            var row = await FindPackageAsync(db, projectId, packageId, token);
            return new PublicationPackageDetail(Summary(row), Read<PublicationPackageManifest>(row.ManifestJson));
        }, ct);

    public async Task<FileStream> OpenPackageAsync(Guid projectId, Guid packageId, CancellationToken ct)
    {
        var package = await InTransactionAsync(false, (db, token) => FindPackageAsync(db, projectId, packageId, token), ct);
        return await archive.OpenPackageAsync(package.ArchiveSha256, package.ArchiveLength, ct);
    }

    public async Task<byte[]> GetThumbnailAsync(Guid projectId, Guid revisionId, Guid outputId, CancellationToken ct)
    {
        var ready = await InTransactionAsync(false, async (db, token) =>
        {
            var revision = await FindRevisionAsync(db, projectId, revisionId, token);
            var output = await timeline.RequireCurrentApprovedOutputAsync(db, projectId, outputId, token);
            RequireMatchingOutput(revision, output);
            return (Output: output, Frame: ThumbnailFrame(output, Detail(revision).Document));
        }, ct);
        return await archive.GetThumbnailAsync(ready.Output, ready.Frame, ct);
    }

    public Task<PublicationProvenance> GetProvenanceAsync(Guid projectId, Guid outputId, CancellationToken ct) =>
        InTransactionAsync(false, async (db, token) =>
        {
            var output = await timeline.RequireCurrentApprovedOutputAsync(db, projectId, outputId, token);
            var script = await CurrentScriptAsync(db, projectId, output.ScriptRevisionId, token);
            return await ProvenanceAsync(db, projectId, script, output, null, token);
        }, ct);

    private async Task<ExportContent> PrepareExportAsync(AppDbContext db, Guid projectId, ExportPublicationPackageRequest input,
        CancellationToken ct)
    {
        if (input.ExpectedRevisionId == Guid.Empty || input.ExpectedOutputId == Guid.Empty)
            throw BadRequest("invalid_publication_export", "Informe a revisão editorial e o vídeo aprovados.");
        var revision = await RequireCurrentRevisionAsync(db, projectId, input.ExpectedRevisionId, ct);
        var script = await CurrentScriptAsync(db, projectId, revision.ScriptRevisionId, ct);
        if (revision.Review is not { Decision: Approved } review || review.OutputId != input.ExpectedOutputId
            || !Read<PublicationChecklist>(review.ChecklistJson).Complete)
            throw Conflict("publication_approval_required", "A revisão editorial precisa de checklist humano aprovado para este vídeo.");
        var output = await timeline.RequireCurrentApprovedOutputAsync(db, projectId, input.ExpectedOutputId, ct);
        RequireMatchingOutput(revision, output);
        var document = Detail(revision).Document;
        var provenance = await ProvenanceAsync(db, projectId, script, output, document.Disclosure, ct);
        return new ExportContent(revision, output, provenance, ThumbnailFrame(output, document));
    }

    private static int ThumbnailFrame(TimelineApprovedOutput output, PublicationEditorialDocument document)
    {
        var selected = document.Thumbnails[document.SelectedThumbnail];
        var span = output.SceneSpans.SingleOrDefault(scene => scene.ParagraphId == selected.ParagraphId);
        if (span is null || span.StartFrame < 0 || span.FrameCount < 1 || (long)span.StartFrame + span.FrameCount > output.DurationFrames)
            throw Conflict("publication_thumbnail_scene_missing", "A thumbnail selecionada precisa apontar para uma cena do vídeo aprovado.");
        return span.StartFrame + span.FrameCount / 2;
    }

    private static async Task<PublicationProvenance> ProvenanceAsync(AppDbContext db, Guid projectId,
        EnglishScriptRevisionDetail script, TimelineApprovedOutput output, string? disclosure, CancellationToken ct)
    {
        var research = await ResearchAsync(db, projectId, script.ResearchRevisionId, ct);
        var keys = output.Document.Scenes.Select(scene => scene.VisualSelectionId).Distinct().ToArray();
        var selections = await db.Set<VisualSceneSelection>().AsNoTracking().Where(row => keys.Contains(row.Id)
            && row.ScriptRevisionId == output.ScriptRevisionId).ToDictionaryAsync(row => row.Id, ct);
        var ordered = new List<VisualSceneSelection>(output.Document.Scenes.Length);
        foreach (var scene in output.Document.Scenes)
        {
            if (!selections.TryGetValue(scene.VisualSelectionId, out var selection)
                || selection.SceneId != scene.ParagraphId || selection.AssetId != scene.VisualAssetId)
                throw Conflict("publication_visual_provenance_missing", "Uma cena não possui a seleção visual aprovada que consta no vídeo.");
            ordered.Add(selection);
        }
        var credits = await CreditsAsync(db, projectId, ordered, ct);
        if (output.Document.Music?.AssetId != output.Music?.AssetId)
            throw Conflict("publication_music_provenance_missing", "A trilha usada no vídeo não possui a proveniência aprovada.");
        var music = output.Music is { } item ? new PublicationMusicCredit(item.AssetId, item.Title, item.Creator, item.License,
            item.Sha256, item.Authorization, item.SourceUrl) : null;
        return new PublicationProvenance(script.BriefRevisionId, script.ResearchRevisionId, script.Id, output.NarrationRevisionId,
            output.TimelineRevisionId, output.Id, research, credits, music, disclosure);
    }

    private static async Task<IReadOnlyList<PublicationVisualCredit>> CreditsAsync(AppDbContext db, Guid projectId,
        IReadOnlyList<VisualSceneSelection> selections, CancellationToken ct)
    {
        var identifiers = selections.Select(row => row.AssetId).OfType<Guid>().Distinct().ToArray();
        var assets = await db.Set<VisualAsset>().AsNoTracking().Where(row => row.ProductionProjectId == projectId && identifiers.Contains(row.Id))
            .ToDictionaryAsync(row => row.Id, ct);
        var credits = new List<PublicationVisualCredit>(selections.Count);
        foreach (var selection in selections)
        {
            if (!selection.AssetId.HasValue || !assets.TryGetValue(selection.AssetId.Value, out var asset))
                throw Conflict("publication_visual_provenance_missing", "O material selecionado não está associado à produção.");
            credits.Add(new PublicationVisualCredit(asset.Id, selection.Id, selection.SceneId, asset.Title, asset.Provider, asset.Creator,
                asset.SourceUrl, asset.License, asset.LicenseUrl, asset.AccessedAt, asset.Sha256, asset.Authorization, asset.Restrictions,
                Read<string[]>(asset.ReviewFlagsJson), selection.Reason));
        }
        return credits;
    }

    private static async Task<ResearchDossierDocument> ResearchAsync(AppDbContext db, Guid projectId, Guid revisionId, CancellationToken ct)
    {
        var json = await db.Set<ResearchDossierRevision>().AsNoTracking().Where(row => row.Id == revisionId
            && row.ProductionProjectId == projectId).Select(row => row.DocumentJson).SingleOrDefaultAsync(ct)
            ?? throw Conflict("publication_research_required", "A revisão de pesquisa do roteiro não está disponível.");
        return Read<ResearchDossierDocument>(json);
    }

    private static async Task<PublicationPackageRecord> FindPackageAsync(AppDbContext db, Guid projectId, Guid packageId, CancellationToken ct) =>
        await db.Set<PublicationPackageRecord>().AsNoTracking().SingleOrDefaultAsync(row => row.ProductionProjectId == projectId && row.Id == packageId, ct)
        ?? throw NotFound("publication_package_not_found", "Pacote editorial não encontrado.");

    private static Task<PublicationPackageRecord?> FindMatchingPackageAsync(AppDbContext db, Guid projectId, Guid revisionId, Guid outputId,
        CancellationToken ct) => db.Set<PublicationPackageRecord>().AsNoTracking().SingleOrDefaultAsync(row => row.ProductionProjectId == projectId
            && row.RevisionId == revisionId && row.OutputId == outputId, ct);

    private sealed record ExportPlan(PublicationPackageRecord? Existing, ExportContent? Content);
    private sealed record ExportContent(PublicationEditorialRevision Revision, TimelineApprovedOutput Output,
        PublicationProvenance Provenance, int ThumbnailFrame);
}
