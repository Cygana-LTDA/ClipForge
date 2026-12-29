using System.Text.RegularExpressions;

namespace ClipForge.Core.VerticalAds;

/// <summary>
/// Which anchor receives the track's drop when a track is applied, and who chose it. Mirrors <c>drop_anchor</c>,
/// <c>resolve_track</c> and <c>parse_note</c> of the Skill's <c>music.py</c>: the app validates an anchor and the script
/// applies one, so both read the same cases in <c>verticalad/tests/fixtures/music-anchor/cases.json</c>.
/// </summary>
/// <param name="Text">The anchor as written, or the id of the last take.</param>
/// <param name="Source"><see cref="Request"/>, <see cref="Edit"/>, <see cref="Track"/> or <see cref="LastTake"/>.</param>
public sealed partial record VerticalAdDropAnchor(string Text, string Source)
{
    public const string Request = "request", Edit = "edit", Track = "track", LastTake = "last-take";

    /// <summary>Order: the request, the edit's <c>music.dropOn</c>, the track's own anchor, the start of the last take.</summary>
    /// <param name="track">The anchor of the catalog (<c>dropOn</c>), else the one of the licence note (<see cref="FromLicenseNote"/>).</param>
    public static VerticalAdDropAnchor Choose(string? requested, VerticalAdAnchor? edit, string? track, string lastTakeId)
    {
        if (!string.IsNullOrEmpty(requested)) return new(requested, Request);
        // music.py tests the value for truth, so a numeric anchor of zero counts as no anchor there.
        if (edit is not null && !(edit.Kind == VerticalAdAnchorKind.Seconds && edit.Seconds == 0)) return new(edit.Raw, Edit);
        return string.IsNullOrEmpty(track) ? new(lastTakeId, LastTake) : new(track, Track);
    }

    /// <summary>The anchor in the «Âncora da virada:» line that <c>the track generator (audio/acervo/geradas.py)</c> writes in the licence note, or null.</summary>
    public static string? FromLicenseNote(string text) =>
        NoteLine().Match(text) is { Success: true } match ? match.Groups[1].Value : null;

    [GeneratedRegex(@"^\s*[ÂA]ncora da virada\s*:\s*([^\s(]+)", RegexOptions.Multiline | RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex NoteLine();
}
