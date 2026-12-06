using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewService
{
    private readonly SemaphoreSlim zoomPreviewSlot = new(1, 1);

    internal async Task<byte[]> RenderZoomPreviewAsync(SequenceDocument document, ZoomFrames frames, CancellationToken ct)
    {
        if (!await zoomPreviewSlot.WaitAsync(0, ct))
            throw new SequenceConflictException("Outra prévia de zoom está em execução. Tente novamente em instantes.");
        try
        {
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
            deadline.CancelAfter(TimeSpan.FromSeconds(90));
            try { return await RenderZoomBoardAsync(document, frames, deadline.Token); }
            catch (OperationCanceledException) when (!ct.IsCancellationRequested)
            {
                throw new SequenceMediaException("A geração dos quadros do zoom excedeu 90 segundos.");
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException or ProcessFailedException)
            {
                logger.LogWarning(error, "Falha ao gerar a prévia de zoom do projeto {ProjectId}.", document.Source.ProjectId);
                throw new SequenceMediaException("Não foi possível gerar os quadros do zoom. Confira o original e o FFmpeg local.");
            }
        }
        finally { zoomPreviewSlot.Release(); }
    }

    private async Task<byte[]> RenderZoomBoardAsync(SequenceDocument document, ZoomFrames frames, CancellationToken ct)
    {
        var projectId = document.Source.ProjectId;
        await using var db = await factory.CreateDbContextAsync(ct);
        var sourcePath = await db.Projects.AsNoTracking().Where(p => p.Id == projectId).Select(p => p.SourcePath)
            .SingleAsync(ct);
        var editIds = document.Segments.Select(s => s.EditRevisionId).OfType<Guid>().Distinct().ToArray();
        var edits = await ReadRenderEditsAsync(db, projectId, editIds, ct);
        await using var source = File.OpenRead(sourcePath);
        if (await HashAsync(source, ct) != document.Source.Sha256)
            throw new SequenceMediaException("O SHA-256 do original diverge da revisão do lote.");

        long?[] requested = [frames.Before, frames.During, frames.After];
        var samples = requested.OfType<long>().ToArray();
        var spec = new SequenceReviewSpec("board", samples.Min(), samples.Max() + 1, samples, null, null, null);
        var plan = new SequenceRenderPlan(document, edits.ToDictionary(e => e.Key, e => EditRevisionService.Parse(e.Value)),
            new SequenceFonts());
        // The compiled proposal lives only in this request. The board uses the same
        // renderer as saved reviews, and only this request's temporary files are removed.
        var work = Directory.CreateTempSubdirectory("clipforge-zoom-").FullName;
        try
        {
            var (name, _) = await renderer.RenderAsync(plan, null, spec, sourcePath, work, _ => Task.CompletedTask, ct);
            source.Position = 0;
            if (await HashAsync(source, ct) != document.Source.Sha256)
                throw new SequenceMediaException("O original foi alterado durante a leitura.");
            return await File.ReadAllBytesAsync(Path.Combine(work, name), ct);
        }
        finally
        {
            if (Path.GetDirectoryName(work) == Path.TrimEndingDirectorySeparator(Path.GetFullPath(Path.GetTempPath())))
                RemoveScratch(work);
        }
    }
}
