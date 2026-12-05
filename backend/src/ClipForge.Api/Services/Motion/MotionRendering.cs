using System.Globalization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Motion;

internal sealed record MotionRenderRequest(Guid ProjectId, Guid RevisionId);
internal sealed record MotionRenderAsset(Guid Id, string Kind, string Path);
internal sealed record MotionRenderInput(MotionDocument Document, MotionRenderAsset[] Assets);

public sealed class MotionRendering(MotionStore store, IDbContextFactory<AppDbContext> factory,
    IExternalProcessRunner processes, MediaService media, IWebHostEnvironment environment, DownloadProgressStore progress)
{
    private readonly SemaphoreSlim _requests = new(1, 1);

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
                if (job is not null && (job.Status is JobStatus.Queued or JobStatus.Running ||
                    job.Status == JobStatus.Completed && File.Exists(Output(job.Id))))
                    return job;
            }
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

    internal async Task ProcessAsync(Guid jobId, CancellationToken ct)
    {
        var request = await MotionStore.ReadAsync<MotionRenderRequest>(Request(jobId), ct)
            ?? throw new InvalidOperationException("Solicitação de render não encontrada.");
        var document = await store.RequireRevisionAsync(request.ProjectId, request.RevisionId, ct);
        var assets = await store.AssetsAsync(request.ProjectId, ct);
        MotionStore.ValidateAssets(document, assets);
        if (File.Exists(Output(jobId))) return; // A restart can happen after atomic promotion.

        var root = Path.GetFullPath(Path.Combine(environment.ContentRootPath, "../../.."));
        var renderer = Path.Combine(root, "skills", "clipforge-vertical-ad", "renderer", "motion.cjs");
        var compositor = Path.Combine(root, "frontend", "src", "motion", "canvas.mjs");
        if (!File.Exists(renderer) || !File.Exists(compositor))
            throw new InvalidOperationException("Arquivos do compositor local não encontrados na instalação do ClipForge.");
        var assetIds = document.AllLayers().Where(layer => layer.AssetId.HasValue).Select(layer => layer.AssetId!.Value).ToHashSet();
        if (document.Audio is { } audio) assetIds.Add(audio.AssetId);
        var used = assets.Where(asset => assetIds.Contains(asset.Id))
            .Select(asset => new MotionRenderAsset(asset.Id, asset.Kind, store.AssetFile(request.ProjectId, asset))).ToArray();
        var input = Path.Combine(store.RenderPath(jobId), "render-input.json");
        var temporary = Path.Combine(store.RenderPath(jobId), "partial.mp4");
        try
        {
            await MotionStore.WriteAsync(input, new MotionRenderInput(document, used), ct);
            progress.Set(jobId, new("rendering", 5, null, null, null, null));
            void Report(string line)
            {
                if (int.TryParse(line, NumberStyles.None, CultureInfo.InvariantCulture, out var frame))
                    progress.Set(jobId, new("rendering", Math.Clamp(5 + 90d * frame / document.DurationFrames, 5, 95), null, null, null, null));
            }
            await processes.RunStreamingAsync("node", [renderer, compositor, input, temporary],
                Report, null, ct, root, TimeSpan.FromMinutes(15));
            var probe = await media.ProbeAsync(temporary, ct);
            if (!probe.HasVideo || probe.VideoCodec != "h264" || probe.Width != MotionDocument.Width || probe.Height != MotionDocument.Height ||
                probe.HasAudio != (document.Audio is not null) || (probe.HasAudio && probe.AudioCodec != "aac") ||
                Math.Abs(probe.Fps - MotionDocument.Fps) > 0.01 ||
                Math.Abs(probe.DurationSeconds - document.DurationFrames / (double)MotionDocument.Fps) > 0.05)
                throw new InvalidOperationException("O MP4 gerado não corresponde às dimensões, FPS, duração ou trilha da revisão.");
            ct.ThrowIfCancellationRequested();
            File.Move(temporary, Output(jobId), false);
        }
        finally
        {
            File.Delete(temporary);
            File.Delete(input);
            File.Delete(input + ".html");
            progress.Remove(jobId);
        }
    }

    public async Task<string?> GetOutputAsync(Guid id, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        return await db.Jobs.AnyAsync(job => job.Id == id && job.Kind == JobKinds.MotionRender && job.Status == JobStatus.Completed, ct)
            && File.Exists(Output(id)) ? Output(id) : null;
    }

    private string Request(Guid id) => Path.Combine(store.RenderPath(id), "request.json");
    private string Output(Guid id) => Path.Combine(store.RenderPath(id), "motion.mp4");
}
