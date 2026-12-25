using ClipForge.Api.Services;

namespace ClipForge.Api.Models;

public sealed class Project
{
    public Guid Id { get; set; }
    public string Name { get; set; } = "";
    public string OriginalFileName { get; set; } = "";
    public string SourcePath { get; set; } = "";
    public double DurationSeconds { get; set; }
    public int Width { get; set; }
    public int Height { get; set; }
    public double Fps { get; set; }
    public string VideoCodec { get; set; } = "";
    public string? AudioCodec { get; set; }
    public bool HasAudio { get; set; }
    public long FileSizeBytes { get; set; }
    public string OriginalCreator { get; set; } = "";
    public string SourceReference { get; set; } = "";
    public string? ExternalProvider { get; set; }
    public string? ExternalMediaId { get; set; }
    public string AuthorizationType { get; set; } = "";
    public string AuthorizationNotes { get; set; } = "";
    public string? TranscriptJsonPath { get; set; }
    public string? TranscriptSrtPath { get; set; }
    /// <summary>The source is a file of the user, read where it is. ClipForge never writes, moves or deletes it.</summary>
    public bool SourceIsExternal { get; set; }
    /// <summary>Set when the original was released: <see cref="SourcePath"/> now holds only the kept pieces.</summary>
    public string? KeptSourceJson { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public List<Clip> Clips { get; set; } = [];
    public List<TranscriptRevision> TranscriptRevisions { get; set; } = [];
    public List<AnalysisRun> AnalysisRuns { get; set; } = [];
}

public sealed class Creator
{
    public Guid Id { get; set; }
    public string Name { get; set; } = "";
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public List<MonitoredChannel> Channels { get; set; } = [];
}

public sealed class MonitoredChannel
{
    public Guid Id { get; set; }
    public Guid CreatorId { get; set; }
    public Creator Creator { get; set; } = null!;
    public string Provider { get; set; } = MediaProviders.Youtube;
    public string ExternalChannelId { get; set; } = "";
    public string CanonicalUrl { get; set; } = "";
    public string Name { get; set; } = "";
    public bool IsActive { get; set; } = true;
    public int PollIntervalMinutes { get; set; } = 45;
    public bool IncludeShorts { get; set; }
    public int MinimumDurationSeconds { get; set; }
    public DateTimeOffset NextPollAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? LastAttemptAt { get; set; }
    public DateTimeOffset? LastSuccessAt { get; set; }
    public DateTimeOffset? LastReconciledAt { get; set; }
    public string? LastError { get; set; }
    public int ConsecutiveFailures { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public List<DiscoveredMedia> Media { get; set; } = [];
    public List<DiscoveryPoll> Polls { get; set; } = [];
}

public sealed class DiscoveredMedia
{
    public Guid Id { get; set; }
    public Guid MonitoredChannelId { get; set; }
    public MonitoredChannel MonitoredChannel { get; set; } = null!;
    public string Provider { get; set; } = MediaProviders.Youtube;
    public string ExternalMediaId { get; set; } = "";
    public string Url { get; set; } = "";
    public string Title { get; set; } = "";
    public string? ThumbnailUrl { get; set; }
    public double? DurationSeconds { get; set; }
    public DateTimeOffset? PublishedAt { get; set; }
    public string MediaType { get; set; } = DiscoveredMediaTypes.Unknown;
    public string LiveStatus { get; set; } = "unknown";
    public string EditorialState { get; set; } = DiscoveryStates.Discovered;
    public int Priority { get; set; }
    public string PriorityReason { get; set; } = "";
    public DateTimeOffset FirstDiscoveredAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset LastSeenAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? DecidedAt { get; set; }
    public Guid? ProjectId { get; set; }
    public Project? Project { get; set; }
    public Guid? LastJobId { get; set; }
    public Job? LastJob { get; set; }
}

public sealed class DiscoveryPoll
{
    public Guid Id { get; set; }
    public Guid MonitoredChannelId { get; set; }
    public MonitoredChannel MonitoredChannel { get; set; } = null!;
    public string Source { get; set; } = "";
    public string Status { get; set; } = "running";
    public DateTimeOffset StartedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? CompletedAt { get; set; }
    public int ItemsFound { get; set; }
    public int ItemsAdded { get; set; }
    public int ItemsUpdated { get; set; }
    public string? ErrorMessage { get; set; }
}

public sealed class TranscriptRevision
{
    public Guid Id { get; set; }
    public Guid ProjectId { get; set; }
    public Project Project { get; set; } = null!;
    public int SchemaVersion { get; set; } = 1;
    public string ContentHash { get; set; } = "";
    public string SourceFingerprint { get; set; } = "";
    public string JsonPath { get; set; } = "";
    public string SrtPath { get; set; } = "";
    public string? Language { get; set; }
    public double DurationSeconds { get; set; }
    public int WordCount { get; set; }
    public string? Model { get; set; }
    public string ModelConfigurationJson { get; set; } = "{}";
    public bool IsCurrent { get; set; }
    public bool IsWordAnalysisCompatible { get; set; }
    public string? IncompatibilityReason { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public List<AnalysisRun> AnalysisRuns { get; set; } = [];
}

public sealed class AnalysisRun
{
    public Guid Id { get; set; }
    public Guid ProjectId { get; set; }
    public Project Project { get; set; } = null!;
    public Guid TranscriptRevisionId { get; set; }
    public TranscriptRevision TranscriptRevision { get; set; } = null!;
    public string Status { get; set; } = AnalysisStatuses.Queued;
    public string Provider { get; set; } = "";
    public string Model { get; set; } = "";
    public string PromptVersion { get; set; } = "";
    public string RubricVersion { get; set; } = "";
    public int CandidateSchemaVersion { get; set; }
    public string ContentType { get; set; } = "auto";
    public string EffectiveContentType { get; set; } = "generic";
    public string ContentTypeSource { get; set; } = "automatic_suggestion";
    public string RankingPolicyVersion { get; set; } = "";
    public string RankingRubricVersion { get; set; } = "";
    public string ObjectiveSignalVersion { get; set; } = "";
    public string RankingPolicyFingerprint { get; set; } = "";
    public string AudioSignalStatus { get; set; } = AudioSignalStatuses.Pending;
    public string? AudioSignalError { get; set; }
    public string ConfigurationJson { get; set; } = "{}";
    public int RequestedCandidateCount { get; set; }
    public string TranscriptFingerprint { get; set; } = "";
    public string PromptFingerprint { get; set; } = "";
    public string ModelFingerprint { get; set; } = "";
    public string ChunkingFingerprint { get; set; } = "";
    public string ConfigurationFingerprint { get; set; } = "";
    public string AnalysisFingerprint { get; set; } = "";
    public string RawResponsePolicy { get; set; } = AnalysisRetentionPolicies.DiscardRawResponses;
    public string? ErrorMessage { get; set; }
    public string StageTimingsJson { get; set; } = "{}";
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? StartedAt { get; set; }
    public DateTimeOffset? CompletedAt { get; set; }
    public DateTimeOffset UpdatedAt { get; set; } = DateTimeOffset.UtcNow;
    public List<AnalysisChunk> Chunks { get; set; } = [];
    public List<ClipCandidate> Candidates { get; set; } = [];
}

public sealed class AnalysisChunk
{
    public Guid Id { get; set; }
    public Guid AnalysisRunId { get; set; }
    public AnalysisRun AnalysisRun { get; set; } = null!;
    public int WindowIndex { get; set; }
    public int StartWordIndex { get; set; }
    public int EndWordIndex { get; set; }
    public string Status { get; set; } = AnalysisChunkStatuses.Pending;
    public int Attempts { get; set; }
    public string Checksum { get; set; } = "";
    public int CandidateCount { get; set; }
    public string? ValidationErrorsJson { get; set; }
    public string? ErrorMessage { get; set; }
    public long TotalDurationNanoseconds { get; set; }
    public long LoadDurationNanoseconds { get; set; }
    public long PromptEvalDurationNanoseconds { get; set; }
    public long EvalDurationNanoseconds { get; set; }
    public int PromptTokens { get; set; }
    public int CachedPromptTokens { get; set; }
    public int OutputTokens { get; set; }
    public List<AnalysisInferenceAttempt> InferenceAttempts { get; set; } = [];
    public DateTimeOffset? StartedAt { get; set; }
    public DateTimeOffset? CompletedAt { get; set; }
}

public sealed class AnalysisInferenceAttempt
{
    public Guid Id { get; set; }
    public Guid AnalysisChunkId { get; set; }
    public AnalysisChunk AnalysisChunk { get; set; } = null!;
    public int Attempt { get; set; }
    public string Kind { get; set; } = "initial";
    public string? DoneReason { get; set; }
    public long TotalDurationNanoseconds { get; set; }
    public long LoadDurationNanoseconds { get; set; }
    public long PromptEvalDurationNanoseconds { get; set; }
    public long EvalDurationNanoseconds { get; set; }
    public long OverheadDurationNanoseconds { get; set; }
    public int PromptTokens { get; set; }
    public int CachedPromptTokens { get; set; }
    public int UncachedPromptTokens { get; set; }
    public int OutputTokens { get; set; }
    public double? CacheHitRatio { get; set; }
    public double? PrefillTokensPerSecond { get; set; }
    public double? DecodeTokensPerSecond { get; set; }
    public double? DecodeMillisecondsPerToken { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class ClipCandidate
{
    public Guid Id { get; set; }
    public Guid AnalysisRunId { get; set; }
    public AnalysisRun AnalysisRun { get; set; } = null!;
    public Guid TranscriptRevisionId { get; set; }
    public TranscriptRevision TranscriptRevision { get; set; } = null!;
    public int SourceChunkIndex { get; set; }
    public int SourceCandidateIndex { get; set; }
    public int StartWordIndex { get; set; }
    public int EndWordIndex { get; set; }
    public double StartSeconds { get; set; }
    public double EndSeconds { get; set; }
    public string Title { get; set; } = "";
    public string Hook { get; set; } = "";
    public string Justification { get; set; } = "";
    public string NarrativeRecipe { get; set; } = "other";
    public string NarrativeElementsJson { get; set; } = "{}";
    public string EvidenceJson { get; set; } = "[]";
    public double? EditorialScore { get; set; }
    public int? RankingPosition { get; set; }
    public string RankingState { get; set; } = CandidateRankingStates.Pending;
    public string RankingExplanationJson { get; set; } = "{}";
    public string RankingPolicyVersion { get; set; } = "";
    public string RankingPolicyFingerprint { get; set; } = "";
    public double HookStrengthScore { get; set; }
    public double SelfContainmentScore { get; set; }
    public double PayoffScore { get; set; }
    public double ClarityScore { get; set; }
    public double ValueScore { get; set; }
    public double PacingScore { get; set; }
    public double ContentFitScore { get; set; }
    public string ObjectiveSignalsJson { get; set; } = "{}";
    public int SpokenWordCount { get; set; }
    public double SpeechCoverageRatio { get; set; }
    public Guid? DeduplicationGroupId { get; set; }
    public string DeduplicationState { get; set; } = CandidateDeduplicationStates.Kept;
    public string? DeduplicationReason { get; set; }
    public string ReviewState { get; set; } = CandidateReviewStates.Pending;
    public Guid? PromotedClipId { get; set; }
    public Clip? PromotedClip { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public List<CandidateReviewEvent> ReviewEvents { get; set; } = [];
    public List<EditorialQualityEvaluation> QualityEvaluations { get; set; } = [];
}

public sealed class CandidateReviewEvent
{
    public Guid Id { get; set; }
    public Guid ClipCandidateId { get; set; }
    public ClipCandidate ClipCandidate { get; set; } = null!;
    public string PreviousState { get; set; } = CandidateReviewStates.Pending;
    public string NewState { get; set; } = CandidateReviewStates.Pending;
    public int PreviousStartWordIndex { get; set; }
    public int PreviousEndWordIndex { get; set; }
    public int NewStartWordIndex { get; set; }
    public int NewEndWordIndex { get; set; }
    public double PreviousStartSeconds { get; set; }
    public double PreviousEndSeconds { get; set; }
    public double NewStartSeconds { get; set; }
    public double NewEndSeconds { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class EditorialQualityEvaluation
{
    public Guid Id { get; set; }
    public Guid ClipCandidateId { get; set; }
    public ClipCandidate ClipCandidate { get; set; } = null!;
    public int SchemaVersion { get; set; } = 1;
    public string Cohort { get; set; } = "p3-pilot-v1";
    public string Evaluator { get; set; } = "human";
    public int CompletenessScore { get; set; }
    public int HookStrengthScore { get; set; }
    public int PayoffScore { get; set; }
    public int BoundaryScore { get; set; }
    public string RedundancyState { get; set; } = EditorialRedundancyStates.Distinct;
    public Guid? RedundantWithCandidateId { get; set; }
    public string ReasonCodesJson { get; set; } = "[]";
    public string? Notes { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class Clip
{
    public Guid Id { get; set; }
    public Guid ProjectId { get; set; }
    public Project Project { get; set; } = null!;
    public int SequenceNumber { get; set; }
    public string Title { get; set; } = "";
    public string Description { get; set; } = "";
    public string CaptionStyle { get; set; } = CaptionStyles.Karaoke;
    public string CaptionStyleOptionsJson { get; set; } = "{}";
    /// <summary>Null keeps the classic look (<see cref="ClipAppearance"/>).</summary>
    public string? AppearanceJson { get; set; }
    public string? ProductionKey { get; set; }
    public double StartSeconds { get; set; }
    public double EndSeconds { get; set; }
    public bool SubtitlesEnabled { get; set; }
    public string Status { get; set; } = "draft";
    public string? OutputPath { get; set; }
    public string? ErrorMessage { get; set; }
    public Guid? CurrentEditRevisionId { get; set; }
    public EditRevision? CurrentEditRevision { get; set; }
    public List<EditRevision> EditRevisions { get; set; } = [];
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class EditRevision
{
    public Guid Id { get; set; }
    public Guid ClipId { get; set; }
    public Clip Clip { get; set; } = null!;
    public Guid? ParentRevisionId { get; set; }
    public EditRevision? ParentRevision { get; set; }
    public int RevisionNumber { get; set; }
    public int DocumentSchemaVersion { get; set; } = 1;
    public string DocumentJson { get; set; } = "{}";
    /// <summary>Who wrote it, <c>editor</c> or <c>api</c>. Null in revisions written before the client was recorded.</summary>
    public string? Client { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class PerformanceImportBatch
{
    public Guid Id { get; set; }
    public string Provider { get; set; } = "";
    public string AccountReference { get; set; } = "";
    public string AuthorizationReference { get; set; } = "";
    public string Fingerprint { get; set; } = "";
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public List<ClipPerformanceObservation> Observations { get; set; } = [];
}

public sealed class ClipPerformanceObservation
{
    public Guid Id { get; set; }
    public Guid PerformanceImportBatchId { get; set; }
    public PerformanceImportBatch PerformanceImportBatch { get; set; } = null!;
    public Guid ClipId { get; set; }
    public Clip Clip { get; set; } = null!;
    public string? CampaignId { get; set; }
    public string? AssetId { get; set; }
    public DateTimeOffset ObservedAt { get; set; }
    public long Views { get; set; }
    public long Impressions { get; set; }
    public long Clicks { get; set; }
    public long Likes { get; set; }
    public long Comments { get; set; }
    public long Shares { get; set; }
    public double? WatchTimeSeconds { get; set; }
    public decimal? Spend { get; set; }
    public string? Currency { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

/// <summary>One request to keep pieces of an original. <see cref="ManifestJson"/> appears when they are written and checked.</summary>
public sealed class SourceRetention
{
    public Guid Id { get; set; }
    public Guid ProjectId { get; set; }
    public Guid JobId { get; set; }
    public string RequestJson { get; set; } = "";
    public string? ManifestJson { get; set; }
    public string SourcePath { get; set; } = "";
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? ReleasedAt { get; set; }
}

public sealed class Job
{
    public Guid Id { get; set; }
    public string Kind { get; set; } = "";
    public string Status { get; set; } = JobStatus.Queued;
    public Guid? ProjectId { get; set; }
    public Guid? ClipId { get; set; }
    public Guid? AnalysisRunId { get; set; }
    public Guid? EditRevisionId { get; set; }
    public int Progress { get; set; }
    public string? ErrorMessage { get; set; }
    public string StageTimingsJson { get; set; } = "{}";
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? StartedAt { get; set; }
    public DateTimeOffset? CompletedAt { get; set; }
    public static Job Create(string kind, Guid? projectId = null, Guid? clipId = null, Guid? analysisRunId = null) => new() { Id = Guid.NewGuid(), Kind = kind, ProjectId = projectId, ClipId = clipId, AnalysisRunId = analysisRunId };
}

public static class JobStatus { public const string Queued = "queued"; public const string Running = "running"; public const string Completed = "completed"; public const string Failed = "failed"; public const string Cancelled = "cancelled"; }
public static class JobKinds
{
    public const string Transcribe = "transcribe";
    public const string Narrate = "narrate";
    // Whisper over a narration revision's WAV (F4 "Tempo"); queued by the narration job, shares the speech reservation.
    public const string NarrationTranscribe = "narration_transcribe";
    // Voice test without a production (docs/index.html#narracao-teste) and its optional Whisper pass: same queue and
    // resources as the two above, under names of their own so no list shows a test as a narration.
    public const string NarrationTest = "narration_test";
    public const string NarrationTestTranscribe = "narration_test_transcribe";
    public const string Render = "render";
    public const string NarrativeRender = "narrative_render";
    public const string Download = "download";
    public const string DownloadAudio = "download_audio";
    public const string DownloadReference = "download_reference";
    // Remix of an already rendered vertical ad with another licensed track (music.py apply); light-to-medium FFmpeg work.
    public const string VerticalAdMusic = "vertical_ad_music";
    public const string MotionRender = "motion_render";
    // Animation engine render (draft or delivery MP4); takes every HeavyWorkGate slot (docs/index.html#animacao-backend).
    public const string AnimationRender = "animation_render";
    // Layout lint of an animation revision asked on its own; one browser, a smaller turn than a render (docs/index.html#animacao-lint).
    public const string AnimationLint = "animation_lint";
    public const string SequenceReview = "sequence_review";
    // Copies the used stretches of a long original into a smaller file (docs/index.html#fonte-trechos).
    public const string SourcePieces = "source_pieces";
    // Kept only to recognize and terminate persisted jobs created before local selection was removed.
    public const string Analyze = "analyze";

    public static bool IsDownload(string kind) => kind is Download or DownloadAudio or DownloadReference;
}
public static class AnalysisStatuses { public const string Queued = "queued"; public const string Running = "running"; public const string Completed = "completed"; public const string CompletedWithErrors = "completed_with_errors"; public const string Failed = "failed"; public const string Cancelled = "cancelled"; }
public static class AnalysisChunkStatuses { public const string Pending = "pending"; public const string Running = "running"; public const string Completed = "completed"; public const string Failed = "failed"; }
public static class CandidateReviewStates { public const string Pending = "pending"; public const string Approved = "approved"; public const string Rejected = "rejected"; }
public static class CandidateDeduplicationStates { public const string Kept = "kept"; public const string Suppressed = "suppressed"; }
public static class CandidateRankingStates { public const string Pending = "pending"; public const string Selected = "selected"; public const string Rejected = "rejected"; public const string NotSelected = "not_selected"; public const string Suppressed = "suppressed"; }
public static class EditorialRedundancyStates { public const string Distinct = "distinct"; public const string Redundant = "redundant"; public const string Uncertain = "uncertain"; }
public static class AudioSignalStatuses { public const string Pending = "pending"; public const string Completed = "completed"; public const string Unavailable = "unavailable"; public const string Failed = "failed_optional"; }
public static class AnalysisRetentionPolicies { public const string DiscardRawResponses = "discard_raw_after_validation"; }

public static class MediaProviders
{
    public const string Youtube = "youtube";
    public const string Twitch = "twitch";
    public const string TikTok = "tiktok";
    public const string Instagram = "instagram";
    public const string Vimeo = "vimeo";
    public const string Dailymotion = "dailymotion";
}
public static class DiscoveryStates { public const string Discovered = "discovered"; public const string Approved = "approved"; public const string Ignored = "ignored"; }
public static class DiscoveredMediaTypes { public const string Video = "video"; public const string Short = "short"; public const string Live = "live"; public const string Replay = "replay"; public const string Unknown = "unknown"; }
public static class DiscoveryOrdering
{
    public static IOrderedEnumerable<DiscoveredMedia> Order(IEnumerable<DiscoveredMedia> media) => media
        .OrderByDescending(item => item.Priority)
        .ThenByDescending(item => item.PublishedAt ?? item.FirstDiscoveredAt);
}

public sealed record CaptionStyleOptions(string? FontName = null, string? TextColor = null, string? HighlightColor = null, int? FontSize = null, string? Position = null);
public sealed record CreateClipRequest(string? Title, double StartSeconds, double EndSeconds, bool SubtitlesEnabled = true,
    string CaptionStyle = CaptionStyles.Karaoke, CaptionStyleOptions? CaptionStyleOptions = null, ClipAppearance? Appearance = null);
public sealed record CreateClipBatchRequest(IReadOnlyList<CreateClipRequest> Clips, string? RequestId = null);
public sealed record YoutubeMetadataRequest(string Url);
public static class DownloadFormats
{
    public const string Video = "video";
    public const string Audio = "audio";
}

public sealed record YoutubeDownloadRequest(string Url, string? Quality, bool AuthorizationConfirmed, string AuthorizationType, string? AuthorizationNotes,
    string Format = DownloadFormats.Video, double? StartSeconds = null, double? EndSeconds = null);
public sealed record ChannelPreviewRequest(string Url, bool IncludeShorts = false, int Limit = 30);
public sealed record CreateMonitoredChannelRequest(string Url, string? CreatorName, bool IncludeShorts = false, int PollIntervalMinutes = 45, int MinimumDurationSeconds = 0);
public sealed record UpdateMonitoredChannelRequest(bool IsActive, bool IncludeShorts, int PollIntervalMinutes, int MinimumDurationSeconds);
public sealed record DecideDiscoveryRequest(string State);
public sealed record ApproveDiscoveryRequest(string Quality, bool AuthorizationConfirmed, string AuthorizationType, string AuthorizationNotes);
public sealed record UpdateCandidateReviewRequest(string State, double StartSeconds, double EndSeconds,
    bool SubtitlesEnabled = true, string CaptionStyle = CaptionStyles.Karaoke, CaptionStyleOptions? CaptionStyleOptions = null,
    ClipAppearance? Appearance = null);
public sealed record PromoteCandidateRequest(bool SubtitlesEnabled = true, string CaptionStyle = CaptionStyles.Karaoke,
    CaptionStyleOptions? CaptionStyleOptions = null, ClipAppearance? Appearance = null);
public sealed record SubmitEditorialQualityEvaluationRequest(
    int SchemaVersion,
    string Cohort,
    string Evaluator,
    int CompletenessScore,
    int HookStrengthScore,
    int PayoffScore,
    int BoundaryScore,
    string RedundancyState,
    Guid? RedundantWithCandidateId,
    IReadOnlyList<string> ReasonCodes,
    string? Notes);
public sealed record ProjectDto(Guid Id, string Name, string OriginalFileName, double DurationSeconds, int Width, int Height, double Fps, string VideoCodec, string? AudioCodec, bool HasAudio, long FileSizeBytes, bool HasTranscript, DateTimeOffset CreatedAt, IEnumerable<ClipDto> Clips)
{
    public static ProjectDto From(Project p) => new(p.Id, p.Name, p.OriginalFileName, p.DurationSeconds, p.Width, p.Height, p.Fps, p.VideoCodec, p.AudioCodec, p.HasAudio, p.FileSizeBytes, p.TranscriptJsonPath is not null, p.CreatedAt, p.Clips.OrderByDescending(c => c.CreatedAt).Select(ClipDto.From));
}
public sealed record ProjectDetailsDto(Guid Id, string Name, string OriginalFileName, double DurationSeconds, int Width, int Height, double Fps, string VideoCodec, string? AudioCodec, bool HasAudio, long FileSizeBytes, bool HasTranscript, DateTimeOffset CreatedAt, string OriginalCreator, string SourceReference, string AuthorizationType, string AuthorizationNotes, IEnumerable<ClipDto> Clips)
{
    public static ProjectDetailsDto From(Project p) => new(p.Id, p.Name, p.OriginalFileName, p.DurationSeconds, p.Width, p.Height, p.Fps, p.VideoCodec, p.AudioCodec, p.HasAudio, p.FileSizeBytes, p.TranscriptJsonPath is not null, p.CreatedAt, p.OriginalCreator, p.SourceReference, p.AuthorizationType, p.AuthorizationNotes, p.Clips.OrderByDescending(c => c.CreatedAt).Select(ClipDto.From));
}
public sealed record ClipDto(Guid Id, Guid ProjectId, int SequenceNumber, string Title, string Description, double StartSeconds, double EndSeconds,
    bool SubtitlesEnabled, string CaptionStyle, CaptionStyleOptions CaptionStyleOptions, string Status, bool HasOutput, string? ErrorMessage, DateTimeOffset CreatedAt,
    ClipAppearance? Appearance = null)
{
    public static ClipDto From(Clip c) => new(c.Id, c.ProjectId, c.SequenceNumber, c.Title, c.Description, c.StartSeconds, c.EndSeconds,
        c.SubtitlesEnabled, c.CaptionStyle, CaptionStyles.ParseOptions(c.CaptionStyleOptionsJson), c.Status, c.OutputPath is not null, c.ErrorMessage, c.CreatedAt,
        ClipAppearance.Parse(c.AppearanceJson));
}
public sealed record JobDto(Guid Id, string Kind, string Status, Guid? ProjectId, Guid? ClipId, Guid? AnalysisRunId, int Progress, string? ErrorMessage, DateTimeOffset CreatedAt, DateTimeOffset? StartedAt, DateTimeOffset? CompletedAt,
    string? Stage = null, long? DownloadedBytes = null, long? TotalBytes = null, double? SpeedBytesPerSecond = null, int? EtaSeconds = null,
    DateTimeOffset? ActivityAt = null, IReadOnlyDictionary<string, PipelineStageTiming>? Timings = null,
    // Only GET /api/jobs/{id} fills it (JobWaitReasons): the reason lives in the scheduler's files, not in the job row.
    string? WaitReason = null)
{
    public static JobDto From(Job j, DownloadProgress? download = null) => new(j.Id, j.Kind, j.Status, j.ProjectId, j.ClipId, j.AnalysisRunId,
        download is null ? j.Progress : (int)Math.Round(download.Percent), j.ErrorMessage, j.CreatedAt, j.StartedAt, j.CompletedAt,
        download?.Stage, download?.DownloadedBytes, download?.TotalBytes, download?.SpeedBytesPerSecond, download?.EtaSeconds, download?.ActivityAt,
        PipelineTimings.Read(j.StageTimingsJson));
}

public sealed record ChannelPreviewDto(string Provider, string ExternalChannelId, string CanonicalUrl, string Name, IReadOnlyList<DiscoveredMediaPreviewDto> Items, IReadOnlyList<string> Warnings);
public sealed record DiscoveredMediaPreviewDto(string ExternalMediaId, string Url, string Title, string? ThumbnailUrl, double? DurationSeconds, DateTimeOffset? PublishedAt, string MediaType, string LiveStatus);
public sealed record MonitoredChannelDto(Guid Id, Guid CreatorId, string CreatorName, string Provider, string ExternalChannelId, string CanonicalUrl, string Name,
    bool IsActive, int PollIntervalMinutes, bool IncludeShorts, int MinimumDurationSeconds, DateTimeOffset NextPollAt, DateTimeOffset? LastAttemptAt,
    DateTimeOffset? LastSuccessAt, string? LastError, int ConsecutiveFailures)
{
    public static MonitoredChannelDto From(MonitoredChannel channel) => new(channel.Id, channel.CreatorId, channel.Creator.Name, channel.Provider,
        channel.ExternalChannelId, channel.CanonicalUrl, channel.Name, channel.IsActive, channel.PollIntervalMinutes, channel.IncludeShorts,
        channel.MinimumDurationSeconds, channel.NextPollAt, channel.LastAttemptAt, channel.LastSuccessAt, channel.LastError, channel.ConsecutiveFailures);
}
public sealed record DiscoveredMediaDto(Guid Id, Guid MonitoredChannelId, string ChannelName, string Provider, string ExternalMediaId, string Url, string Title,
    string? ThumbnailUrl, double? DurationSeconds, DateTimeOffset? PublishedAt, string MediaType, string LiveStatus, string EditorialState, int Priority,
    string PriorityReason, DateTimeOffset FirstDiscoveredAt, DateTimeOffset LastSeenAt, Guid? ProjectId, Guid? LastJobId, string? DownloadStatus)
{
    public static DiscoveredMediaDto From(DiscoveredMedia media) => new(media.Id, media.MonitoredChannelId, media.MonitoredChannel.Name, media.Provider,
        media.ExternalMediaId, media.Url, media.Title, media.ThumbnailUrl, media.DurationSeconds, media.PublishedAt, media.MediaType, media.LiveStatus,
        media.EditorialState, media.Priority, media.PriorityReason, media.FirstDiscoveredAt, media.LastSeenAt, media.ProjectId, media.LastJobId, media.LastJob?.Status);
}
