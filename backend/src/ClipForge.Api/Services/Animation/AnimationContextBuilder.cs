using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core.Animation;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Animation;

/// <summary>The WAV of a narration revision, as the renderer receives it.</summary>
public sealed record AnimationNarrationAudio(string Path, string Sha256, double DurationSeconds);

/// <summary>A narration revision found in the local store and the transcript revision linked to its audio.</summary>
public sealed record AnimationNarrationLookup(AnimationNarrationRevision Revision, AnimationNarrationAudio Audio);

/// <summary>Resolves the narration and transcript revisions an animation document references.</summary>
public interface IAnimationNarrationSource
{
    /// <param name="declaredTranscriptRevisionId">The transcript the document names; preferred when it is linked to the narration.</param>
    Task<AnimationNarrationLookup?> FindNarrationAsync(Guid narrationRevisionId, Guid? declaredTranscriptRevisionId, CancellationToken ct);
    Task<AnimationTranscriptRevision?> FindTranscriptAsync(Guid transcriptRevisionId, CancellationToken ct);
}

/// <summary>
/// Narrations come from the narration module (<c>NarrationRevisions</c>, WAV stored by SHA-256) and transcripts from
/// <c>TranscriptRevisions</c>. A transcript revision belongs to a narration when it was produced from that exact
/// audio: its <c>SourceFingerprint</c> (SHA-256 of the transcribed source) equals the narration's
/// <c>AudioSha256</c>, the same rule the editing sequence uses to pin transcripts to a source.
/// </summary>
/// <remarks>
/// Since F4 the narration module transcribes every published revision automatically (<c>NarrationTranscripts</c>,
/// one immutable transcript per narration revision, <c>SourceSha256</c> = the WAV's SHA-256). Both tables are read with
/// the same rule: the link is derived from the hashes, never from the document; the document only chooses among
/// transcripts that already transcribe that audio (the newest one is the default when it names another).
/// </remarks>
public sealed class AnimationNarrationSource(
    IDbContextFactory<AppDbContext> factory, AppPaths paths, ITranscriptSnapshotReader snapshots) : IAnimationNarrationSource
{
    public async Task<AnimationNarrationLookup?> FindNarrationAsync(Guid narrationRevisionId, Guid? declaredTranscriptRevisionId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var revision = await db.Set<NarrationRevision>().AsNoTracking()
            .Where(row => row.Id == narrationRevisionId)
            .Select(row => new { row.AudioSha256, row.Frames, row.SampleRate })
            .FirstOrDefaultAsync(ct);
        if (revision is null || revision.SampleRate <= 0 || !AnimationFormats.IsSha256(revision.AudioSha256)) return null;
        var sha = revision.AudioSha256;
        var transcripts = await db.TranscriptRevisions.AsNoTracking()
            .Where(row => row.SourceFingerprint.ToLower() == sha)
            .Select(row => new { row.Id, row.CreatedAt })
            .ToListAsync(ct);
        transcripts.AddRange(await db.Set<NarrationTranscript>().AsNoTracking()
            .Where(row => row.SourceSha256 == sha)
            .Select(row => new { row.Id, row.CreatedAt })
            .ToListAsync(ct));
        // DateTimeOffset ordering is done on the client: SQLite cannot translate it.
        // null when the audio has not been transcribed yet: the Core reports audio.narration.transcript_missing.
        Guid? linked = transcripts.Any(row => row.Id == declaredTranscriptRevisionId)
            ? declaredTranscriptRevisionId!.Value
            : transcripts.OrderByDescending(row => row.CreatedAt).ThenBy(row => row.Id).Select(row => (Guid?)row.Id).FirstOrDefault();
        // Same storage rule as NarrationService.ArtifactPath: production/narration/audio/<sha256>.wav.
        var audio = paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "narration", "audio", sha + ".wav"));
        return new(new(narrationRevisionId, linked, revision.Frames / (double)revision.SampleRate),
            new(audio, sha, revision.Frames / (double)revision.SampleRate));
    }

    public async Task<AnimationTranscriptRevision?> FindTranscriptAsync(Guid transcriptRevisionId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var row = await db.TranscriptRevisions.AsNoTracking().FirstOrDefaultAsync(item => item.Id == transcriptRevisionId, ct);
        var narration = row is null
            ? await db.Set<NarrationTranscript>().AsNoTracking().FirstOrDefaultAsync(item => item.Id == transcriptRevisionId, ct)
            : null;
        if (row is null && narration is null) return null;
        try
        {
            var source = row is not null
                ? new TranscriptRevisionSource(row.SchemaVersion, row.JsonPath, row.DurationSeconds, row.WordCount,
                    row.IsWordAnalysisCompatible, row.IncompatibilityReason, row.ContentHash)
                : Narration.NarrationService.TranscriptSourceFor(paths, narration!);
            // The reader verifies the registered content hash, so the snapshot is the immutable revision.
            var snapshot = await snapshots.ReadAsync(source, ct);
            return new(transcriptRevisionId, snapshot);
        }
        catch (Exception error) when (error is TranscriptValidationException or InvalidOperationException)
        {
            return null; // unreadable or altered on disk: the Core reports audio.narration.transcript_not_found.
        }
    }
}

/// <summary>
/// A validation context and what rendering needs beyond it: the narration WAV and the audio file of the
/// <c>audio.music</c> track (null when the document has none or the track is not usable; validation reports it).
/// </summary>
public sealed record AnimationBuiltContext(
    AnimationValidationContext Context,
    AnimationManifestSnapshot Manifest,
    string DocumentSha256,
    AnimationNarrationAudio? NarrationAudio,
    string? MusicFile = null)
{
    /// <summary>
    /// The project's assets with their files (F5 asset store), empty when the context was built without a project
    /// (<c>/validate</c> without <c>projectId</c>) or without an asset store. An init property so the positional shape
    /// stays unchanged for existing callers.
    /// </summary>
    public IReadOnlyList<AnimationAssetFile> ProjectAssets { get; init; } = [];

    /// <summary>The project's assets folder (<c>allowedRoots</c> of a render input that uses an asset); null without a project.</summary>
    public string? AssetsRoot { get; init; }
}

/// <summary>
/// Assembles <see cref="AnimationValidationContext"/> for the Core: the current manifest, the brand font files on
/// disk, the narration and transcript revisions the document references, the project's assets (asset store, when a
/// project is known: every <c>asset</c> prop is checked against its ids and kinds) and, when
/// the document names a music track, the tracks of the track catalog. The identity (revision id, SHA-256 of the
/// received bytes, manifest SHA-256) is always passed explicitly.
/// </summary>
/// <remarks>Without a track source (tests, or an API without the vertical-ad services) the catalog is empty; without an asset
/// store, or without a project, the context has no assets (an <c>asset</c> prop then reports <c>props.asset.not_found</c>).</remarks>
public sealed class AnimationContextBuilder(AnimationTools tools, IAnimationNarrationSource narrations, IAnimationTrackSource? tracks = null,
    AnimationAssetStore? assets = null)
{
    public Task<AnimationBuiltContext> BuildAsync(ReadOnlyMemory<byte> document, Guid? revisionId, CancellationToken ct) =>
        BuildAsync(document, revisionId, null, ct);

    /// <param name="projectId">The project whose assets the document may reference; null validates without assets.</param>
    public async Task<AnimationBuiltContext> BuildAsync(ReadOnlyMemory<byte> document, Guid? revisionId, Guid? projectId, CancellationToken ct)
    {
        var manifest = tools.GetManifest();
        var sha = Convert.ToHexStringLower(SHA256.HashData(document.Span));
        var transcripts = new List<AnimationTranscriptRevision>();
        var narrationRevisions = new List<AnimationNarrationRevision>();
        AnimationNarrationAudio? audio = null;
        var references = ReadAudioReferences(document);
        if (references is { Narration: { } id } reference)
        {
            var transcriptId = reference.Transcript;
            var lookup = await narrations.FindNarrationAsync(id, transcriptId, ct);
            if (lookup is not null)
            {
                narrationRevisions.Add(lookup.Revision);
                audio = lookup.Audio;
            }
            if (transcriptId is { } transcript && await narrations.FindTranscriptAsync(transcript, ct) is { } snapshot)
                transcripts.Add(snapshot);
        }
        // The catalog is read only for documents that name a track (v1 documents never do).
        var listing = new AnimationTrackListing([], [], null);
        if (references?.Track is not null && tracks is not null)
            listing = await tracks.ListAsync(ct);
        var musicFile = listing.Tracks.FirstOrDefault(item => item.Track.Available && item.Track.TrackId == references?.Track)?.Path;
        IReadOnlyList<AnimationAssetFile> projectAssets = projectId is { } project && assets is not null ? await assets.FilesAsync(project, ct) : [];
        var context = new AnimationValidationContext(manifest.Manifest, transcripts, narrationRevisions,
            projectAssets.Select(file => new AnimationProjectAsset(file.Asset.AssetId, file.Asset.Kind)).ToArray(), tools.FontFiles(manifest.Manifest),
            revisionId, sha, manifest.Sha256, listing.Tracks.Select(item => item.Track).ToArray())
        {
            MusicCatalogNotice = listing.Notice,
        };
        return new(context, manifest, sha, audio, musicFile)
        {
            ProjectAssets = projectAssets,
            AssetsRoot = projectId is { } owner && assets is not null ? assets.AssetsRoot(owner) : null,
        };
    }

    /// <summary>
    /// Reads the <c>audio.narration</c> ids and <c>audio.music.trackId</c> only to look them up. This is not validation:
    /// a malformed document is still sent to the Core, which reports it with the right code and path.
    /// </summary>
    private static (Guid? Narration, Guid? Transcript, string? Track)? ReadAudioReferences(ReadOnlyMemory<byte> document)
    {
        if (document.Length > AnimationDocumentValidator.MaxDocumentBytes + 3) return null;
        try
        {
            var span = document.Span;
            if (span.StartsWith((ReadOnlySpan<byte>)[0xEF, 0xBB, 0xBF])) span = span[3..];
            var reader = new Utf8JsonReader(span, new JsonReaderOptions { MaxDepth = 64 });
            using var parsed = JsonDocument.ParseValue(ref reader);
            if (parsed.RootElement.ValueKind != JsonValueKind.Object ||
                !parsed.RootElement.TryGetProperty("audio", out var audio) || audio.ValueKind != JsonValueKind.Object)
                return null;
            static Guid? Id(JsonElement parent, string name) =>
                parent.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String && Guid.TryParse(value.GetString(), out var id)
                    ? id : null;
            var hasNarration = audio.TryGetProperty("narration", out var narration) && narration.ValueKind == JsonValueKind.Object;
            var track = audio.TryGetProperty("music", out var music) && music.ValueKind == JsonValueKind.Object &&
                music.TryGetProperty("trackId", out var trackValue) && trackValue.ValueKind == JsonValueKind.String
                    ? trackValue.GetString() : null;
            return (hasNarration ? Id(narration, "narrationRevisionId") : null, hasNarration ? Id(narration, "transcriptRevisionId") : null, track);
        }
        catch (JsonException) { return null; }
    }
}
