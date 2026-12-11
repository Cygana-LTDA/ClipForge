using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Animation;

/// <summary>
/// Everything outside the document that validation needs, assembled by the API from the
/// database and the disk (the Core never reads them itself): the parsed manifest, the transcript
/// revisions that a narration may reference, the narration revisions, the assets of the project
/// and the font files present on disk with their hashes.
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
    string? ManifestSha256 = null);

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

/// <summary>An asset of the project store; <see cref="Kind"/> is <c>image</c>, <c>video</c> or <c>audio</c>.</summary>
public sealed record AnimationProjectAsset(Guid AssetId, string Kind);

/// <summary>A font file found on disk; <see cref="File"/> uses the manifest's repository-relative path.</summary>
public sealed record AnimationFontFile(string File, string Sha256);
