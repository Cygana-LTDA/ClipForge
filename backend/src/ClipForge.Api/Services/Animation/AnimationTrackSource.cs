using ClipForge.Api.Services.VerticalAds;
using ClipForge.Core.Animation;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Api.Services.Animation;

/// <summary>A catalog track as validation sees it, plus the absolute path of its audio file when it exists.</summary>
public sealed record AnimationTrackFile(AnimationMusicTrack Track, string? Path);

/// <summary>
/// What the track catalog offers. <see cref="Notice"/> is null when the catalog was read; otherwise it says, in words for
/// the user, why there is no track. <see cref="Searched"/> are the absolute paths where the catalog was looked for.
/// </summary>
public sealed record AnimationTrackListing(IReadOnlyList<AnimationTrackFile> Tracks, IReadOnlyList<string> Searched, string? Notice);

/// <summary>The music tracks an animation document may reference in <c>audio.music.trackId</c>.</summary>
public interface IAnimationTrackSource
{
    /// <summary>Every track of the catalog; none, with a notice, when the catalog does not exist or does not validate.</summary>
    Task<AnimationTrackListing> ListAsync(CancellationToken ct);
}

/// <summary>
/// The animation engine uses the same <c>clipforge.track-catalog</c> v1 as the vertical-ad Skill
/// (<c>Clips/_trilhas/catalogo.json</c>, maintained by <c>music.py scan</c>; the app never writes it) and the same
/// rule for a usable track: audio file present and a licence note on disk (<see cref="VerticalAdTrackCatalogStore.Describe"/>).
/// </summary>
public sealed class AnimationTrackCatalogSource(VerticalAdTrackCatalogStore catalog) : IAnimationTrackSource
{
    public async Task<AnimationTrackListing> ListAsync(CancellationToken ct)
    {
        TrackCatalog tracks;
        try
        {
            (tracks, _) = await catalog.LoadAsync(ct);
        }
        catch (VerticalAdRequestException error)
        {
            // Every trackId is then audio.music.track_not_found, with this notice as its hint. Clips/ stays outside Git, so a
            // machine without it is a normal case and not a failure of the environment.
            return new([], [catalog.CatalogPath], error.Code == "track_catalog_not_found"
                ? $"Catálogo de trilhas não encontrado nesta máquina: {catalog.CatalogPath}. Ele fica fora do Git; copie a pasta de trilhas ou rode music.py scan nela."
                : $"Catálogo de trilhas inválido em {catalog.CatalogPath}: {error.Message}");
        }

        return new(tracks.Tracks.Select(track =>
        {
            var described = catalog.Describe(track);
            return new AnimationTrackFile(new(track.Id, described.Applicable, track.Duration), catalog.TrackFile(track));
        }).ToArray(), [catalog.CatalogPath], null);
    }
}
