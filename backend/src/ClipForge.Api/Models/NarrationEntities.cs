namespace ClipForge.Api.Models;

internal sealed class NarrationProfile
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public int Number { get; init; }
    public required string DocumentJson { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}

internal sealed class NarrationWork
{
    public Guid JobId { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid ScriptRevisionId { get; init; }
    public Guid ProfileId { get; init; }
    public Guid? ExpectedRevisionId { get; init; }
    public required string RegenerateParagraphIdsJson { get; init; }
    /// <summary>Seeds and takes chosen by paragraph; null when the request chose none, as in every job from before they existed.</summary>
    public string? ChoicesJson { get; init; }
    public Guid? ResultRevisionId { get; set; }
    public Job Job { get; init; } = null!;
}

internal sealed class NarrationRevision
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid ScriptRevisionId { get; init; }
    public Guid ProfileId { get; init; }
    public int Number { get; init; }
    public required string AudioSha256 { get; init; }
    public long Frames { get; init; }
    public int SampleRate { get; init; }
    public decimal LoudnessLufs { get; init; }
    public decimal TruePeakDb { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
    public List<NarrationSegment> Segments { get; init; } = [];
    public NarrationRevisionReview? Review { get; init; }
}

internal sealed class NarrationSegment
{
    public Guid Id { get; init; }
    public Guid NarrationRevisionId { get; init; }
    public Guid ParagraphId { get; init; }
    public int Number { get; init; }
    public required string Text { get; init; }
    public int PauseAfterMilliseconds { get; init; }
    public required string InputSha256 { get; init; }
    public required string AudioSha256 { get; init; }
    public long Frames { get; init; }
    public int SampleRate { get; init; }
    public bool Reused { get; init; }
    /// <summary>Generation seed of this audio; null without one and in segments from before it was saved.</summary>
    public int? Seed { get; init; }
    public NarrationSegmentReview? Review { get; init; }
}

internal sealed class NarrationSegmentReview
{
    public Guid SegmentId { get; init; }
    public required string Decision { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset ReviewedAt { get; init; }
    public Guid? InheritedFromSegmentId { get; init; }
}

internal sealed class NarrationRevisionReview
{
    public Guid NarrationRevisionId { get; init; }
    public required string Decision { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset ReviewedAt { get; init; }
}

/// <summary>
/// Persisted command of a Whisper pass over a narration revision's master WAV (F4 "Tempo", docs/index.html#animacao-audio
/// and #animacao-voz). The narration job creates it in the transaction that publishes the revision, so the transcription is queued
/// exactly once per published revision and runs only after the TTS process exited.
/// </summary>
internal sealed class NarrationTranscriptionWork
{
    public Guid JobId { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid NarrationRevisionId { get; init; }
    public Guid? ResultTranscriptId { get; set; }
    public Job Job { get; init; } = null!;
}

/// <summary>
/// Immutable transcript revision of one narration revision's master WAV (at most one per narration revision). Its word
/// indexes and times are the temporal authority for animation scenes and captions; the script text only measures WER.
/// Same schema as <see cref="TranscriptRevision"/> (worker/transcription/transcribe.py output, schema 1), kept in its
/// own table because a transcript revision belongs to an imported media project and a narration has none.
/// </summary>
internal sealed class NarrationTranscript
{
    public Guid Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid NarrationRevisionId { get; init; }
    /// <summary>SHA-256 of the transcribed WAV: the revision's <c>AudioSha256</c>.</summary>
    public required string SourceSha256 { get; init; }
    public int SchemaVersion { get; init; } = 1;
    /// <summary>SHA-256 of transcript.json; readers refuse a file that no longer matches.</summary>
    public required string ContentHash { get; init; }
    /// <summary>Paths relative to the data root.</summary>
    public required string JsonPath { get; init; }
    public required string SrtPath { get; init; }
    /// <summary>Language Whisper was told to transcribe (<c>en</c> or <c>pt</c>).</summary>
    public required string Language { get; init; }
    public required string Model { get; init; }
    public required string ModelConfigurationJson { get; init; }
    public double DurationSeconds { get; init; }
    public int WordCount { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}

/// <summary>
/// A voice test (docs/index.html#narracao-teste). Deliberately unrelated to productions, profiles and revisions: a
/// timeline or a transcript can only point to a <see cref="NarrationRevision"/>, so no foreign key can reach a test.
/// </summary>
internal sealed class NarrationTest
{
    public Guid Id { get; init; }
    public int Number { get; init; }
    /// <summary>Always <c>test</c> (check constraint): the row says what it is outside this code too.</summary>
    public required string Kind { get; init; }
    public Guid JobId { get; init; }
    public Guid? TranscriptionJobId { get; set; }
    /// <summary><c>clipforge.narration-test</c>.</summary>
    public required string DocumentJson { get; init; }
    public string? ResultJson { get; set; }
    public string? TranscriptJson { get; set; }
    public required string IdempotencyKey { get; init; }
    public required string Fingerprint { get; init; }
    public required string RequestId { get; init; }
    public string? AgentRunId { get; init; }
    public string? Skill { get; init; }
    public string? SkillVersion { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
    public Job Job { get; init; } = null!;
    public Job? TranscriptionJob { get; init; }
}

internal sealed class NarrationOperation
{
    public long Id { get; init; }
    public Guid ProductionProjectId { get; init; }
    public Guid? RevisionId { get; init; }
    public Guid? SegmentId { get; init; }
    public Guid? JobId { get; init; }
    public Guid? ProfileId { get; init; }
    public required string IdempotencyKey { get; init; }
    public required string Fingerprint { get; init; }
    public required string Action { get; init; }
    public required string RequestId { get; init; }
    public string? AgentRunId { get; init; }
    public string? Skill { get; init; }
    public string? SkillVersion { get; init; }
    public bool? Confirmed { get; init; }
    public string? Reason { get; init; }
    public DateTimeOffset CreatedAt { get; init; }
}
