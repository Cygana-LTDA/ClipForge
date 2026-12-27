using System.Text.Json.Serialization;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Api.Services.VerticalAds;

/// <summary>Configuration block <c>VerticalAds</c>. Relative paths are resolved against the repository root.</summary>
public sealed record VerticalAdOptions
{
    public string WorkspaceRoot { get; init; } = "artifacts/vertical-ad";
    /// <summary>The program that builds the ads: its scripts live in <c>scripts/&lt;subject&gt;/</c>.</summary>
    public string ProgramRoot { get; init; } = "verticalad";
    /// <summary>The brand kits, content of the Skill (the same folder as <c>module_home.BRANDS_DIR</c>). They do not move: the manifest
    /// of the animation cites their fonts (docs/index.html#kits-de-marca).</summary>
    internal const string Brands = "skills/clipforge-vertical-ad/brands";
    public string BrandsRoot { get; init; } = Brands;
    public string TrackCatalog { get; init; } = "Clips/_trilhas/catalogo.json";
    public int MusicTimeoutMinutes { get; init; } = 30;
}

/// <summary>An HTTP-mappable failure. <see cref="Errors"/> carries contract errors when a workspace document is invalid.</summary>
public sealed class VerticalAdRequestException(int statusCode, string code, string message, IReadOnlyList<VerticalAdContractError>? errors = null)
    : Exception(message)
{
    public int StatusCode { get; } = statusCode;
    public string Code { get; } = code;
    public IReadOnlyList<VerticalAdContractError> Errors { get; } = errors ?? [];
}

public sealed record VerticalAdListeningSummary(bool Available, int Total, int Pending, string? Error);

public sealed record VerticalAdSummary(
    string Slug,
    string? Title,
    string? Brand,
    int? Version,
    string? OutputPath,
    bool OutputExists,
    bool HasStems,
    bool HasSpeakerMap,
    bool HasPreview,
    VerticalAdListeningSummary Listening,
    string? Error);

public sealed record VerticalAdFrameDto(double Scale, int CropX, int CropY, double[] Face)
{
    public static VerticalAdFrameDto From(VerticalAdFrame frame) => new(frame.Scale, frame.CropX, frame.CropY, [frame.FaceX, frame.FaceY]);
}

/// <summary>
/// <see cref="Verified"/> = false: the app deliberately did not probe the path (UNC or device path), so
/// <see cref="Exists"/> is false without meaning "missing"; <see cref="UnverifiedReason"/> says why.
/// </summary>
public sealed record VerticalAdSourceDto(string Id, string File, bool Exists, string Tonemap, bool Verified, string? UnverifiedReason);

public sealed record VerticalAdTakeDto(
    string Id,
    string Source,
    double Start,
    double End,
    double Zoom,
    string? Text,
    VerticalAdFrameDto Frame,
    VerticalAdFrameOverride? FrameOverride,
    double Out,
    double OutEnd);

public sealed record VerticalAdMusicDto(string File, string License, double? Bpm, double? DropAt, string? DropOn);

public sealed record VerticalAdOutputDto(string Path, bool Exists);

public sealed record VerticalAdTimelineDto(int Fps, double Intro, double EndCard, double Total, int Frames);

public sealed record VerticalAdStemsDto(
    string Video,
    string Voice,
    string Sfx,
    int Fps,
    int Frames,
    double Total,
    VerticalAdStemsMix Mix,
    string Output,
    DateTimeOffset CreatedAt,
    bool VideoExists);

public sealed record VerticalAdDecisionView(string Decision, string? Caption, DateTimeOffset DecidedAt, bool Stale);

public sealed record VerticalAdListeningItemDto(
    string Id,
    string Kind,
    string? Take,
    double Start,
    double End,
    string? Expected,
    string? Heard,
    string? Note,
    bool Resolved,
    bool Pending,
    VerticalAdDecisionView? Decision);

public sealed record VerticalAdListeningDto(
    bool Available,
    DateTimeOffset? CreatedAt,
    int Total,
    int Pending,
    IReadOnlyList<VerticalAdListeningItemDto> Items,
    string? Error);

public sealed record VerticalAdDetail(
    string Slug,
    string Title,
    string Brand,
    int Version,
    int Fps,
    string Language,
    string WorkPath,
    VerticalAdFrameDto Frame,
    IReadOnlyList<VerticalAdSourceDto> Sources,
    IReadOnlyList<VerticalAdTakeDto> Takes,
    VerticalAdMusicDto? Music,
    IReadOnlyDictionary<string, string> Colors,
    VerticalAdOutputDto Output,
    VerticalAdStemsDto? Stems,
    string? StemsError,
    VerticalAdListeningDto Listening,
    bool HasSpeakerMap,
    bool HasPreview,
    VerticalAdTimelineDto Timeline);

/// <summary>One speakers.json found in the workspace. <see cref="Id"/> is its folder relative to the slug folder ("." = the slug folder).</summary>
public sealed record VerticalAdSpeakerMapRef(string Id, string Path, DateTimeOffset ModifiedAt, int? SourceVersion, string? Error);

public sealed record VerticalAdSpeakerPhraseDto(
    string Speaker,
    double Start,
    double End,
    string Text,
    double Db,
    string? GazeStrip,
    string? GazeStripUrl);

/// <summary>Speaker map normalized to the v1 shape; <see cref="SourceVersion"/> = 0 marks a legacy file.</summary>
public sealed record VerticalAdSpeakerMapDto(
    string Schema,
    int Version,
    int SourceVersion,
    string MapId,
    string Path,
    string Source,
    string? Language,
    double Threshold,
    double? FloorDb,
    bool? Split,
    SpeakerFace? Face,
    IReadOnlyList<SpeakerWord> Words,
    IReadOnlyList<VerticalAdSpeakerPhraseDto> Phrases,
    IReadOnlyList<SpeakerRegion> Regions,
    IReadOnlyList<VerticalAdSpeakerMapRef> Maps);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record VerticalAdDecisionRequest(string? Decision, string? Caption = null);

public sealed record VerticalAdDecisionDto(
    string ItemId,
    string Decision,
    string? Caption,
    string? Expected,
    string? Heard,
    DateTimeOffset DecidedAt,
    string RequestId,
    bool Replayed);

public sealed record VerticalAdTrackDto(
    string Id,
    string File,
    string? Title,
    string? Author,
    string? SourceUrl,
    string? LicenseNote,
    bool? ContentIdFree,
    double? Duration,
    double? Bpm,
    double? DropAt,
    DateTimeOffset? MeasuredAt,
    bool FileExists,
    bool LicenseNoteExists,
    bool Applicable,
    string? DropOn);

public sealed record VerticalAdTrackCatalogDto(string Schema, int Version, string Path, IReadOnlyList<VerticalAdTrackDto> Tracks);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record VerticalAdMusicJobRequest(string? TrackId, string? DropOn = null, double? DropAt = null, string? OutputName = null);

/// <param name="DropOn">The anchor of the request; null leaves the choice to the defaults of music.py.</param>
/// <param name="AppliedDropOn">The anchor that will receive the drop, already checked against this edit.</param>
/// <param name="AppliedDropOnSource">Who chose it (<see cref="ClipForge.Core.VerticalAds.VerticalAdDropAnchor"/>).</param>
public sealed record VerticalAdMusicJobPreview(
    bool DryRun,
    string Slug,
    VerticalAdTrackDto Track,
    string? DropOn,
    double? DropAt,
    string OutputName,
    string OutputPath,
    string VideoSource,
    string AppliedDropOn,
    string AppliedDropOnSource);

public sealed record VerticalAdMusicOutputDto(
    string Path,
    bool Exists,
    double? Lufs,
    double? TruePeak,
    string? Sha256,
    long? Bytes,
    DateTimeOffset RegisteredAt,
    string VideoUrl);

public sealed record VerticalAdMusicJobDto(
    Guid JobId,
    string Slug,
    string Status,
    int Progress,
    string? ErrorMessage,
    string TrackId,
    string? DropOn,
    double? DropAt,
    string OutputName,
    string OutputPath,
    VerticalAdMusicOutputDto? Output,
    DateTimeOffset CreatedAt,
    DateTimeOffset? StartedAt,
    DateTimeOffset? CompletedAt)
{
    /// <summary>For a queued job that waits for the machine: why, in one sentence for the person. Only the list fills it.</summary>
    public string? WaitReason { get; init; }
}
