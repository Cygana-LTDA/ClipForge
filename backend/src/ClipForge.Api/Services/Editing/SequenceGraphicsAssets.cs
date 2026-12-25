using System.Security.Cryptography;
using ClipForge.Api.Services.Animation;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// The bridge between the sequence graphics track (v5) and the animation engine: resolves a <see cref="PutGraphics"/> to the
/// immutable revision and its completed overlay render, and opens the pinned overlay MOVs for a render. The sequence never
/// starts an animation render by itself; the overlay is a separate, persisted and cancellable job of the engine.
/// </summary>
public sealed class SequenceGraphicsAssets(AnimationStore store, AnimationRendering rendering)
{
    internal async Task<SequenceGraphicsSource> ResolveAsync(PutGraphics operation, CancellationToken ct)
    {
        AnimationValidatedRevision revision;
        try { revision = await store.LoadValidatedAsync(operation.AnimationProjectId, operation.AnimationRevisionId, ct); }
        catch (KeyNotFoundException)
        {
            throw SequenceGraphics.Error(SequenceGraphics.RevisionNotFound, "A revisão de animação não foi encontrada neste projeto de animação.");
        }
        catch (AnimationValidationFailedException)
        {
            throw SequenceGraphics.Error(SequenceGraphics.RevisionNotFound, "A revisão de animação não valida mais com o manifesto atual.");
        }
        var composition = revision.Composition;
        // A missing overlay is the Core's to refuse, after the range, the fps and the size: rendering does not fix those.
        var overlay = await rendering.FindOverlayAsync(operation.AnimationProjectId, operation.AnimationRevisionId,
            operation.FromFrame, operation.ToFrame, ct);
        return new(operation.AnimationProjectId, operation.AnimationRevisionId, revision.Revision.DocumentSha256, composition.Fps,
            composition.DurationFrames, overlay?.StartFrame ?? -1, overlay?.EndFrame ?? -1,
            overlay is null ? new(Guid.Empty, "", 0) : new(overlay.JobId, overlay.Sha256, overlay.Bytes),
            SequenceFormat.Stored(composition.GetFormat().Name));
    }

    /// <summary>
    /// <see cref="VerifyAsync(IEnumerable{SequenceGraphicsItem}, CancellationToken)"/> when the animation engine is wired;
    /// without it (tests and tools that build the sequence services by hand) only a document without graphics can render.
    /// </summary>
    internal static async Task<SequenceGraphicsInputs> VerifyAsync(SequenceGraphicsAssets? assets, IEnumerable<SequenceGraphicsItem> items,
        CancellationToken ct)
    {
        if (assets is not null) return await assets.VerifyAsync(items, ct);
        if (items.Any()) throw new SequenceMediaException("O motor de animação não está disponível para compor os gráficos desta revisão.");
        return new();
    }

    /// <summary>Opens and hashes every pinned overlay; a missing or changed file fails the render (no silent re-render).</summary>
    internal async Task<SequenceGraphicsInputs> VerifyAsync(IEnumerable<SequenceGraphicsItem> items, CancellationToken ct)
    {
        var inputs = new SequenceGraphicsInputs();
        try
        {
            foreach (var overlay in items.Select(item => item.Overlay).DistinctBy(overlay => overlay.Sha256))
                inputs.Add(overlay, await OpenVerifiedAsync(rendering.OverlayOutput(overlay.RenderJobId), overlay, ct));
            return inputs;
        }
        catch
        {
            await inputs.DisposeAsync();
            throw;
        }
    }

    private static async Task<FileStream> OpenVerifiedAsync(string path, SequenceGraphicsOverlay overlay, CancellationToken ct)
    {
        FileStream? stream = null;
        try
        {
            stream = File.OpenRead(path);
            if (stream.Length != overlay.Bytes || Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct)) != overlay.Sha256)
                throw new InvalidDataException();
            stream.Position = 0;
            return stream;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or InvalidDataException)
        {
            if (stream is not null) await stream.DisposeAsync();
            throw new SequenceMediaException(
                "O overlay do gráfico está indisponível ou diverge do SHA-256 fixado. Renderize o overlay de novo e reinsira o item. " +
                $"({SequenceGraphics.OverlayMissing})");
        }
        catch
        {
            if (stream is not null) await stream.DisposeAsync();
            throw;
        }
    }
}

/// <summary>Open, verified overlay files for one render; the handles stay open until the render ends.</summary>
internal sealed class SequenceGraphicsInputs : IAsyncDisposable
{
    private readonly Dictionary<string, (SequenceGraphicsOverlay Overlay, FileStream Stream)> files = new(StringComparer.Ordinal);
    internal string PathFor(SequenceGraphicsOverlay overlay) => files[overlay.Sha256].Stream.Name;
    internal void Add(SequenceGraphicsOverlay overlay, FileStream stream) => files.Add(overlay.Sha256, (overlay, stream));
    internal IEnumerable<SequenceGraphicsOverlay> Overlays => files.Values.Select(file => file.Overlay);

    internal async Task RecheckAsync(CancellationToken ct)
    {
        // Same reasoning as B-roll: reopen the decoder path to detect a replacement during the render.
        foreach (var (overlay, original) in files.Values)
        {
            await using var stream = File.OpenRead(original.Name);
            if (stream.Length != overlay.Bytes || Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct)) != overlay.Sha256)
                throw new SequenceMediaException("O overlay do gráfico mudou durante a leitura.");
        }
    }

    public async ValueTask DisposeAsync()
    {
        foreach (var (_, stream) in files.Values) await stream.DisposeAsync();
    }
}
