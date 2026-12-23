using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Animation;

/// <summary>
/// Everything outside the document that validation needs, assembled by the API from the
/// database and the disk (the Core never reads them itself): the parsed manifest, the transcript
/// revisions that a narration may reference, the narration revisions, the assets of the project,
/// the font files present on disk with their hashes and the music tracks of the track catalog.
/// </summary>
/// <remarks>
/// <see cref="RevisionId"/>, <see cref="DocumentSha256"/> and <see cref="ManifestSha256"/> identify
/// the composition, as in the TypeScript validator. When a hash is omitted the Core uses the
/// SHA-256 of the bytes it validated (<see cref="AnimationManifest.Sha256"/> for the manifest);
/// the revision id stays null until the API assigns it.
/// </remarks>
public sealed record AnimationValidationContext(
    AnimationManifest Manifest,
    IReadOnlyList<AnimationTranscriptRevision> Transcripts,
    IReadOnlyList<AnimationNarrationRevision> Narrations,
    IReadOnlyList<AnimationProjectAsset> Assets,
    IReadOnlyList<AnimationFontFile> Fonts,
    Guid? RevisionId = null,
    string? DocumentSha256 = null,
    string? ManifestSha256 = null,
    IReadOnlyList<AnimationMusicTrack>? Tracks = null)
{
    /// <summary>Tracks of the track catalog; empty when the catalog is absent or unreadable.</summary>
    public IReadOnlyList<AnimationMusicTrack> MusicTracks => Tracks ?? [];

    /// <summary>
    /// Why the catalog has no track to offer (not on this machine, or invalid), already in words for the user. It becomes
    /// the hint of <c>audio.music.track_not_found</c>; null when the catalog was read.
    /// </summary>
    public string? MusicCatalogNotice { get; init; }
}

/// <summary>
/// A track of <c>clipforge.track-catalog</c> v1 as the Core sees it: its id (the file name without
/// extension), whether it may be mixed (<see cref="Available"/>: audio file present and a licence note
/// on disk, the same rule as the vertical-ad Skill) and its measured duration, when the catalog has one.
/// The API reads the catalog; the Core never touches the disk.
/// </summary>
public sealed record AnimationMusicTrack(string TrackId, bool Available, double? DurationSeconds);

/// <summary>
/// A transcript revision as the Core sees it. <see cref="TranscriptSnapshot.ContentHash"/>
/// is compared with <c>audio.narration.transcriptContentHash</c>, and the word list (indexes
/// 0..n-1 in order) is the temporal authority for scenes timed by words.
/// </summary>
public sealed record AnimationTranscriptRevision(Guid TranscriptRevisionId, TranscriptSnapshot Snapshot);

/// <summary>
/// A narration revision with the transcript revision produced from its audio. The duration is
/// used only for the <c>audio.narration.trailing_cut</c> warning.
/// </summary>
/// <remarks>
/// <see cref="TranscriptRevisionId"/> is null while the narration audio has not been transcribed
/// yet; the validator then reports <c>audio.narration.transcript_missing</c> instead of pointing
/// the document at a transcript that does not exist.
/// </remarks>
public sealed record AnimationNarrationRevision(Guid NarrationRevisionId, Guid? TranscriptRevisionId, double DurationSeconds);

/// <summary>An asset of the project store; <see cref="Kind"/> is <c>image</c>, <c>video</c>, <c>audio</c> or <c>lottie</c>.</summary>
public sealed record AnimationProjectAsset(Guid AssetId, string Kind);

/// <summary>A font file found on disk; <see cref="File"/> uses the manifest's repository-relative path.</summary>
public sealed record AnimationFontFile(string File, string Sha256);
