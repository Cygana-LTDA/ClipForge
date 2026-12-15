using ClipForge.Api.Services.VerticalAds;
using ClipForge.Core.Animation;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Api.Services.Animation;

/// <summary>A catalog track as validation sees it, plus the absolute path of its audio file when it exists.</summary>
public sealed record AnimationTrackFile(AnimationMusicTrack Track, string? Path);

/// <summary>The music tracks an animation document may reference in <c>audio.music.trackId</c>.</summary>
public interface IAnimationTrackSource
{
    /// <summary>Every track of the catalog; empty when the catalog does not exist or does not validate.</summary>
    Task<IReadOnlyList<AnimationTrackFile>> ListAsync(CancellationToken ct);
}

/// <summary>
/// The animation engine uses the same <c>clipforge.track-catalog</c> v1 as the vertical-ad Skill
/// (<c>Clips/_trilhas/catalogo.json</c>, maintained by <c>music.py scan</c>; the app never writes it) and the same
/// rule for a usable track: audio file present and a licence note on disk (<see cref="VerticalAdTrackCatalogStore.Describe"/>).
/// </summary>
public sealed class AnimationTrackCatalogSource(VerticalAdTrackCatalogStore catalog) : IAnimationTrackSource
{
    public async Task<IReadOnlyList<AnimationTrackFile>> ListAsync(CancellationToken ct)
    {
        TrackCatalog tracks;
        try
        {
            (tracks, _) = await catalog.LoadAsync(ct);
        }
        catch (VerticalAdRequestException)
        {
            // Missing or invalid catalog: every trackId is then audio.music.track_not_found, whose hint names music.py scan.
            return [];
        }

        return tracks.Tracks.Select(track =>
        {
            var described = catalog.Describe(track);
            return new AnimationTrackFile(new(track.Id, described.Applicable, track.Duration), catalog.TrackFile(track));
        }).ToArray();
    }
}
