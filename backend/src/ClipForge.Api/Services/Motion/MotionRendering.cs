using System.Globalization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Motion;

internal sealed record MotionRenderRequest(Guid ProjectId, Guid RevisionId);
internal sealed record MotionRenderAsset(Guid Id, string Kind, string Path);
internal sealed record MotionRenderFont(string Family, string Path);
internal sealed record MotionRenderInput(MotionDocument Document, MotionRenderAsset[] Assets, MotionRenderFont[] Fonts);

/// <summary>One carousel card: a v2 scene exported on its own, silent, at the document frame size.</summary>
public sealed record MotionCard(int Index, Guid SceneId, string Name, int DurationFrames);
internal sealed record MotionCardManifest(MotionCard[] Cards);

public sealed class MotionRendering(MotionStore store, IDbContextFactory<AppDbContext> factory,
    IExternalProcessRunner processes, MediaService media, MotionTools tools, DownloadProgressStore progress)
{
    private readonly SemaphoreSlim _requests = new(1, 1);
    private readonly SemaphoreSlim _frames = new(1, 1);

    public async Task<Job> CreateAsync(Guid projectId, Guid revisionId, CancellationToken ct)
    {
        await store.RequireProjectAsync(projectId, ct);
        var document = await store.RequireRevisionAsync(projectId, revisionId, ct);
        MotionStore.ValidateAssets(document, await store.AssetsAsync(projectId, ct));
        await _requests.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var pointer = store.RenderPointer(projectId, revisionId);
            var previous = await MotionStore.ReadAsync<MotionRenderPointer>(pointer, ct);
            if (previous is not null)
            {
                var job = await db.Jobs.FirstOrDefaultAsync(job => job.Id == previous.JobId && job.Kind == JobKinds.MotionRender, ct);
                // A v2 export finished before per-scene cards existed has no manifest; it is rendered
                // again so the revision gains its cards. The earlier MP4 stays available under its job.
                if (job is not null && (job.Status is JobStatus.Queued or JobStatus.Running ||
                    job.Status == JobStatus.Completed && File.Exists(Output(job.Id)) &&
                    (document.Scenes is null || File.Exists(CardManifest(job.Id)))))
                    return job;
            }
            // Refused before a new job exists, so the caller gets the reason at once instead of a failed job.
            MotionFontCoverage.Require(document, tools);
            var next = Job.Create(JobKinds.MotionRender);
            // Both files exist before dispatch. A dangling pointer after a failed DB write is safe to replace.
            await MotionStore.WriteAsync(Request(next.Id), new MotionRenderRequest(projectId, revisionId), ct);
            await MotionStore.WriteAsync(pointer, new MotionRenderPointer(next.Id), ct);
            db.Jobs.Add(next);
            await db.SaveChangesAsync(ct);
            return next;
        }
        finally { _requests.Release(); }
    }

    internal async Task<JobProject?> ProjectOfAsync(Guid jobId, CancellationToken ct) =>
        await MotionStore.ReadAsync<MotionRenderRequest>(Request(jobId), ct) is { } request && await store.FindProjectAsync(request.ProjectId, ct) is { } project
            ? new("carousel", project.Id.ToString(), project.Name) : null;

    internal async Task ProcessAsync(Guid jobId, CancellationToken ct)
    {
        var request = await MotionStore.ReadAsync<MotionRenderRequest>(Request(jobId), ct)
            ?? throw new InvalidOperationException("Solicitação de render não encontrada.");
        var document = await store.RequireRevisionAsync(request.ProjectId, request.RevisionId, ct);
        var assets = await store.AssetsAsync(request.ProjectId, ct);
        MotionStore.ValidateAssets(document, assets);
        if (File.Exists(Output(jobId))) return; // A restart can happen after atomic promotion.

        var folder = store.RenderPath(jobId);
        var input = Path.Combine(folder, "render-input.json");
        var temporary = Path.Combine(folder, "partial.mp4");
        var partialCards = Path.Combine(folder, "partial-cards");
        // Cards are promoted before the MP4, so cards without the MP4 come from an interrupted run.
        if (Directory.Exists(Cards(jobId))) Directory.Delete(Cards(jobId), true);
        if (Directory.Exists(partialCards)) Directory.Delete(partialCards, true);
        try
        {
            await WriteInputAsync(input, request.ProjectId, document, assets, ct);
            progress.Set(jobId, new("rendering", 5, null, null, null, null));
            void Report(string line)
            {
                if (int.TryParse(line, NumberStyles.None, CultureInfo.InvariantCulture, out var frame))
                    progress.Set(jobId, new("rendering", Math.Clamp(5 + 90d * frame / document.DurationFrames, 5, 95), null, null, null, null));
            }
            string[] arguments = document.Scenes is null
                ? [tools.Renderer, tools.Compositor, input, temporary]
                : [tools.Renderer, tools.Compositor, input, temporary, "--cards", partialCards];
            await processes.RunStreamingAsync("node", arguments, Report, null, ct, tools.Root, TimeSpan.FromMinutes(15));
            var probe = await media.ProbeAsync(temporary, ct);
            if (!probe.HasVideo || probe.VideoCodec != "h264" || probe.Width != document.FrameWidth || probe.Height != document.FrameHeight ||
                probe.HasAudio != (document.Audio is not null) || (probe.HasAudio && probe.AudioCodec != "aac") ||
                Math.Abs(probe.Fps - MotionDocument.Fps) > 0.01 ||
                Math.Abs(probe.DurationSeconds - document.DurationFrames / (double)MotionDocument.Fps) > 0.05)
                throw new InvalidOperationException("O MP4 gerado não corresponde às dimensões, FPS, duração ou trilha da revisão.");
            if (document.Scenes is { } scenes)
            {
                var cards = new List<MotionCard>();
                foreach (var (scene, index) in scenes.Select((scene, index) => (scene, index + 1)))
                {
                    var card = await media.ProbeAsync(Path.Combine(partialCards, CardName(index) + ".mp4"), ct);
                    if (!card.HasVideo || card.VideoCodec != "h264" || card.HasAudio ||
                        card.Width != document.FrameWidth || card.Height != document.FrameHeight ||
                        Math.Abs(card.Fps - MotionDocument.Fps) > 0.01 ||
                        Math.Abs(card.DurationSeconds - scene.DurationFrames / (double)MotionDocument.Fps) > 0.05 ||
                        !File.Exists(Path.Combine(partialCards, CardName(index) + ".png")))
                        throw new InvalidOperationException($"O card {index} não corresponde ao tamanho ou à duração da cena “{scene.Name}”.");
                    cards.Add(new(index, scene.Id, scene.Name, scene.DurationFrames));
                }
                await MotionStore.WriteAsync(Path.Combine(partialCards, "cards.json"), new MotionCardManifest(cards.ToArray()), ct);
            }
            ct.ThrowIfCancellationRequested();
            if (document.Scenes is not null) Directory.Move(partialCards, Cards(jobId));
            File.Move(temporary, Output(jobId), false);
        }
        finally
        {
            File.Delete(temporary);
            File.Delete(input);
            File.Delete(input + ".html");
            if (Directory.Exists(partialCards)) Directory.Delete(partialCards, true);
            progress.Remove(jobId);
        }
    }

    /// <summary>Paints one frame of a saved revision to PNG, without encoding a video.</summary>
    public async Task<string> RenderFrameAsync(Guid projectId, Guid revisionId, int frame, CancellationToken ct)
    {
        await store.RequireProjectAsync(projectId, ct);
        var document = await store.RequireRevisionAsync(projectId, revisionId, ct);
        if (frame < 0 || frame >= document.DurationFrames)
            throw new ArgumentException($"Escolha um quadro de 0 a {document.DurationFrames - 1}.");
        var output = store.FramePreview(projectId, revisionId, frame);
        if (File.Exists(output)) return output;
        var assets = await store.AssetsAsync(projectId, ct);
        MotionStore.ValidateAssets(document, assets);
        // One Chromium at a time for previews; an export job runs in its own queue.
        await _frames.WaitAsync(ct);
        var work = Path.Combine(Path.GetDirectoryName(output)!, "work-" + Guid.NewGuid().ToString("N"));
        try
        {
            if (File.Exists(output)) return output;
            Directory.CreateDirectory(work);
            var input = Path.Combine(work, "render-input.json");
            await WriteInputAsync(input, projectId, document, assets, ct);
            await processes.RunAsync("node", [tools.Renderer, tools.Compositor, input, work,
                "--frames", frame.ToString(CultureInfo.InvariantCulture)], ct, tools.Root, TimeSpan.FromMinutes(2));
            File.Move(Path.Combine(work, $"frame-{frame}.png"), output, true);
            return output;
        }
        finally
        {
            if (Directory.Exists(work)) Directory.Delete(work, true);
            _frames.Release();
        }
    }

    private async Task WriteInputAsync(string input, Guid projectId, MotionDocument document, MotionAsset[] assets, CancellationToken ct)
    {
        if (!File.Exists(tools.Renderer) || !File.Exists(tools.Compositor))
            throw new InvalidOperationException("Arquivos do compositor local não encontrados na instalação do ClipForge.");
        var assetIds = document.AllLayers().Where(layer => layer.AssetId.HasValue).Select(layer => layer.AssetId!.Value).ToHashSet();
        if (document.Audio is { } audio) assetIds.Add(audio.AssetId);
        var used = assets.Where(asset => assetIds.Contains(asset.Id))
            .Select(asset => new MotionRenderAsset(asset.Id, asset.Kind, store.AssetFile(projectId, asset))).ToArray();
        // A missing brand font must fail the export: the painter would otherwise fall back to Arial.
        var fonts = document.AllLayers().Select(layer => layer.FontFamily).OfType<string>()
            .Where(family => family != "Arial").Distinct()
            .Select(family => new MotionRenderFont(family, tools.FontFile(family) ??
                throw new InvalidOperationException($"A fonte “{family}” não foi encontrada nos kits de marca.")))
            .ToArray();
        // For the same reason a character the brand font lacks blocks the export and the frame preview.
        MotionFontCoverage.Require(document, tools);
        tools.RequireInstalled();
        await MotionStore.WriteAsync(input, new MotionRenderInput(document, used, fonts), ct);
    }

    public async Task<string?> GetOutputAsync(Guid id, CancellationToken ct) =>
        await CompletedAsync(id, ct) && File.Exists(Output(id)) ? Output(id) : null;

    /// <summary>Cards of a completed export, or null when the job has none (v1 documents and older exports).</summary>
    public async Task<MotionCard[]?> GetCardsAsync(Guid id, CancellationToken ct) =>
        await CompletedAsync(id, ct) ? (await MotionStore.ReadAsync<MotionCardManifest>(CardManifest(id), ct))?.Cards : null;

    public async Task<string?> GetCardFileAsync(Guid id, int index, bool poster, CancellationToken ct)
    {
        var cards = await GetCardsAsync(id, ct);
        if (cards is null || !cards.Any(card => card.Index == index)) return null;
        var file = Path.Combine(Cards(id), CardName(index) + (poster ? ".png" : ".mp4"));
        return File.Exists(file) ? file : null;
    }

    private async Task<bool> CompletedAsync(Guid id, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        return await db.Jobs.AnyAsync(job => job.Id == id && job.Kind == JobKinds.MotionRender && job.Status == JobStatus.Completed, ct);
    }

    internal static string CardName(int index) => "card-" + index.ToString("00", CultureInfo.InvariantCulture);
    private string Request(Guid id) => Path.Combine(store.RenderPath(id), "request.json");
    private string Output(Guid id) => Path.Combine(store.RenderPath(id), "motion.mp4");
    private string Cards(Guid id) => Path.Combine(store.RenderPath(id), "cards");
    private string CardManifest(Guid id) => Path.Combine(Cards(id), "cards.json");
}
