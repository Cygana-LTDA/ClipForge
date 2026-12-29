using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceService
{
    /// <summary>The music each operation of a batch asks for, read from the catalog of the project and with its bytes checked.</summary>
    /// <param name="there">The music the sequence already has. Stretching a segment may take it farther, and only its file says how far.</param>
    internal async Task<Dictionary<int, SequenceMusicAsset>> ReadMusicAsync(Guid projectId, IReadOnlyList<AssemblyOperation> operations,
        CancellationToken ct, MusicBed? there = null)
    {
        var current = there?.AssetId;
        var found = new Dictionary<int, SequenceMusicAsset>();
        for (var index = 0; index < operations.Count; index++)
        {
            if (operations[index] is DeleteMusic) current = null;
            if (operations[index] is ExtendSegment && current is not null)
            {
                // A file that changed or lost its license does not stop the segment: the music stays with the length it has.
                try { found.Add(index, await ReadMusicAssetAsync(projectId, current, ct)); }
                catch (ArgumentException) { continue; }
            }
            if (operations[index] is not PutMusic operation) continue;
            current = operation.AssetId;
            try { found.Add(index, await ReadMusicAssetAsync(projectId, operation.AssetId, ct)); }
            catch (ArgumentException error) { throw new AssemblyOperationException(index, error.Message); }
        }
        return found;
    }

    /// <summary>The music of a clip in one request, or null when it has none.</summary>
    private async Task<SequenceMusicAsset?> MontageMusicAsync(Guid projectId, MontageMusic? music, CancellationToken ct)
    {
        if (music?.AssetId is not { } id) return null;
        try { return await ReadMusicAssetAsync(projectId, id, ct); }
        catch (ArgumentException error) { throw new MontageException("music.assetId", error.Message); }
    }

    /// <exception cref="ArgumentException">The music is not in the catalog, changed, or lost its license.</exception>
    private async Task<SequenceMusicAsset> ReadMusicAssetAsync(Guid projectId, string id, CancellationToken ct)
    {
        if (musicAssets is null) throw new ArgumentException("O acervo de música não está disponível nesta API.");
        try
        {
            var asset = await musicAssets.GetAsync(projectId, id, ct);
            await using var file = await musicAssets.OpenVerifiedAsync(asset.Media, ct);
            return asset;
        }
        catch (Exception error) when (error is KeyNotFoundException or SequenceMediaException) { throw new ArgumentException(error.Message, error); }
    }
}
