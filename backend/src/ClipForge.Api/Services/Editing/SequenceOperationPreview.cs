using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewService
{
    private readonly SemaphoreSlim operationPreviewSlot = new(1, 1);

    internal Task<byte[]> RenderZoomPreviewAsync(SequenceDocument document, ZoomFrames frames, CancellationToken ct)
    {
        long?[] requested = [frames.Before, frames.During, frames.After];
        var samples = requested.OfType<long>().ToArray();
        var spec = new SequenceReviewSpec("board", samples.Min(), samples.Max() + 1, samples, null, null, null);
        return RenderOperationPreviewAsync(document, null, spec, ct);
    }

    internal Task<byte[]> RenderCaptionPreviewAsync(SequenceDocument basis, SequenceDocument proposed,
        long frame, CancellationToken ct) => RenderOperationPreviewAsync(basis, proposed,
            new("comparison", frame, frame + 1, [frame], null, null, null), ct);

    internal Task<byte[]> RenderBrollPreviewAsync(SequenceDocument document, SequenceBrollPlacement item, CancellationToken ct)
    {
        var frames = new[] { item.StartFrame - 1, item.StartFrame, item.EndFrame - 1, item.EndFrame }
            .Where(frame => frame >= 0 && frame < document.DurationFrames).Distinct().ToArray();
        return RenderOperationPreviewAsync(document, null,
            new("board", frames[0], frames[^1] + 1, frames, null, null, null), ct);
    }

    /// <summary>
    /// The frames around a graphics item (one before, the first, the last and one after, as the B-roll board — one row of
    /// the four-column board), composed by the same FFmpeg graph as the export: this board is the browser preview of the overlay.
    /// </summary>
    internal Task<byte[]> RenderGraphicsPreviewAsync(SequenceDocument document, SequenceGraphicsItem item, CancellationToken ct)
    {
        var frames = new[] { item.StartFrame - 1, item.StartFrame, item.EndFrame - 1, item.EndFrame }
            .Where(frame => frame >= 0 && frame < document.DurationFrames).Distinct().Order().ToArray();
        return RenderOperationPreviewAsync(document, null,
            new("board", frames[0], frames[^1] + 1, frames, null, null, null), ct);
    }

    private async Task<byte[]> RenderOperationPreviewAsync(SequenceDocument document, SequenceDocument? reference,
        SequenceReviewSpec spec, CancellationToken ct)
    {
        if (!await operationPreviewSlot.WaitAsync(0, ct))
            throw new SequenceConflictException("Outra prévia de montagem está em execução. Tente novamente em instantes.");
        try
        {
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
            deadline.CancelAfter(TimeSpan.FromSeconds(90));
            try { return await RenderProposedAsync(document, reference, spec, deadline.Token); }
            catch (OperationCanceledException) when (!ct.IsCancellationRequested)
            {
                throw new SequenceMediaException("A geração dos quadros da proposta excedeu 90 segundos.");
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException or ProcessFailedException)
            {
                logger.LogWarning(error, "Falha ao gerar a prévia de montagem do projeto {ProjectId}.", document.Source.ProjectId);
                throw new SequenceMediaException("Não foi possível gerar os quadros da proposta. Confira o original e o FFmpeg local.");
            }
        }
        finally { operationPreviewSlot.Release(); }
    }

    private async Task<byte[]> RenderProposedAsync(SequenceDocument document, SequenceDocument? reference,
        SequenceReviewSpec spec, CancellationToken ct)
    {
        var projectId = document.Source.ProjectId;
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.AsNoTracking().SingleAsync(p => p.Id == projectId, ct);
        var sourcePath = project.SourcePath;
        var kept = Sources.KeptSource.Of(project);
        var editIds = document.Segments.Concat(reference?.Segments ?? []).Select(s => s.EditRevisionId).OfType<Guid>().Distinct().ToArray();
        var edits = await ReadRenderEditsAsync(db, projectId, editIds, ct);
        await using var source = File.OpenRead(sourcePath);
        var fileHash = await HashAsync(source, ct);
        if (fileHash != (kept?.FileSha256 ?? document.Source.Sha256) || kept is not null && kept.Source.Sha256 != document.Source.Sha256)
            throw new SequenceMediaException("O SHA-256 do original diverge da revisão do lote.");

        var parsed = edits.ToDictionary(e => e.Key, e => EditRevisionService.Parse(e.Value));
        await using var visual = await brollAssets.VerifyAsync((document.Broll?.Items ?? []).Concat(reference?.Broll?.Items ?? []), ct);
        var fonts = new SequenceFonts();
        await using var graphics = await SequenceGraphicsAssets.VerifyAsync(graphicsAssets,
            (document.Graphics?.Items ?? []).Concat(reference?.Graphics?.Items ?? []), ct);
        var plan = await renderer.ReadRangeAsync(new(document, parsed, fonts, visual, graphics) { Kept = kept?.Ranges }, sourcePath, ct, reference) with
        {
            Luts = await ColorLuts.OpenAsync(luts, new[] { document, reference }.OfType<SequenceDocument>().SelectMany(SequenceGrades.Of), ct)
        };
        var referencePlan = reference is null ? null : plan with { Document = reference };
        // The compiled proposal lives only in this request. The board uses the same
        // renderer as saved reviews, and only this request's temporary files are removed.
        var work = Directory.CreateTempSubdirectory("clipforge-operation-preview-").FullName;
        try
        {
            var (name, _) = await renderer.RenderAsync(plan, referencePlan, spec, sourcePath, work, _ => Task.CompletedTask, ct);
            source.Position = 0;
            if (await HashAsync(source, ct) != fileHash)
                throw new SequenceMediaException("O original foi alterado durante a leitura.");
            await visual.RecheckAsync(ct);
            await graphics.RecheckAsync(ct);
            return await File.ReadAllBytesAsync(Path.Combine(work, name), ct);
        }
        finally
        {
            if (Path.GetDirectoryName(work) == Path.TrimEndingDirectorySeparator(Path.GetFullPath(Path.GetTempPath())))
                RemoveScratch(work);
        }
    }
}
