using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceService
{
    /// <summary>The music each operation of a batch asks for, read from the catalog of the project and with its bytes checked.</summary>
    internal async Task<Dictionary<int, SequenceMusicAsset>> ReadMusicAsync(Guid projectId, IReadOnlyList<AssemblyOperation> operations,
        CancellationToken ct)
    {
        var found = new Dictionary<int, SequenceMusicAsset>();
        for (var index = 0; index < operations.Count; index++)
        {
            if (operations[index] is not PutMusic operation) continue;
            if (musicAssets is not { } catalog) throw new AssemblyOperationException(index, "O acervo de música não está disponível nesta API.");
            try
            {
                var asset = await catalog.GetAsync(projectId, operation.AssetId, ct);
                await using var file = await catalog.OpenVerifiedAsync(asset.Media, ct);
                found.Add(index, asset);
            }
            catch (Exception error) when (error is ArgumentException or KeyNotFoundException or SequenceMediaException)
            {
                throw new AssemblyOperationException(index, error.Message);
            }
        }
        return found;
    }
}
