using System.Text.Json.Serialization;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Narration;

/// <summary>Local, immutable model identity and worker output contract shared with the isolated TTS provider.</summary>
public interface INarrationWorker
{
    Task<IReadOnlyList<NarrationModel>> GetCatalogAsync(CancellationToken ct);

    /// <summary>The catalog for a screen: answers soon even when the weights were never verified. A model still being
    /// verified has <see cref="NarrationModel.Checking"/> and no usable voice. Never the source of a profile or a render.</summary>
    Task<IReadOnlyList<NarrationModel>> PeekCatalogAsync(CancellationToken ct) => GetCatalogAsync(ct);

    Task<NarrationAudioMeasurement> RenderAsync(NarrationVoiceProfileDocument profile, string text, string outputPath, CancellationToken ct);

    /// <summary>
    /// Renders every paragraph of a job that needs new audio, in order, and reports each finished one to
    /// <paramref name="onRendered"/> with the running count. The default renders one paragraph at a time (Kokoro); the
    /// GPU engines (Qwen3-TTS, VoxCPM2) override it to load their model once per job instead of once per paragraph.
    /// </summary>
    async Task<IReadOnlyList<NarrationAudioMeasurement>> RenderBatchAsync(NarrationVoiceProfileDocument profile,
        IReadOnlyList<NarrationRenderItem> items, Action<int>? onRendered, CancellationToken ct)
    {
        var results = new List<NarrationAudioMeasurement>(items.Count);
        foreach (var item in items)
        {
            ct.ThrowIfCancellationRequested();
            results.Add(await RenderAsync(profile, item.Text, item.OutputPath, ct));
            onRendered?.Invoke(results.Count);
        }
        return results;
    }

    /// <summary>Concatenates with the paragraph pauses and normalizes. <paramref name="finishing"/> is null for Kokoro.</summary>
    Task<NarrationAudioMeasurement> AssembleAsync(IReadOnlyList<NarrationAssemblyPart> segments, NarrationFinishing? finishing,
        string outputPath, CancellationToken ct);
}

/// <param name="Languages">Profile languages the model's voices speak; null when the provider does not say.</param>
/// <param name="UnavailableVoices">Voices of this model that exist but cannot be used now, with the reason (for example
/// the cloned voice without a configured reference). Kept apart from <paramref name="Voices"/> so a profile can never
/// select them and the API can explain why.</param>
/// <param name="DefaultVoices">Profile language → voice of this model that is the configured default for that language.</param>
/// <param name="SupportsSeed">GPU engines: profiles take a generation seed (Kokoro: null, no seed and free speed).</param>
/// <param name="SupportsStyle">Whether profiles of this model take a style instruction (built-in and designed GPU voices).</param>
/// <param name="Checking">True only in <c>GET /api/narration-models?wait=false</c>, while the weights are being verified
/// for the first time: every voice is in <paramref name="UnavailableVoices"/> and <paramref name="VoicesSha256"/> is empty.</param>
public sealed record NarrationModel(
    string Id, string Version, string Provider, string ModelSha256, string VoicesSha256, IReadOnlyList<string> Voices,
    IReadOnlyList<string>? Languages = null, IReadOnlyDictionary<string, string>? UnavailableVoices = null,
    IReadOnlyDictionary<string, string>? DefaultVoices = null, bool? SupportsSeed = null, bool? SupportsStyle = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? Checking = null);

/// <summary>Immutable synthesis identity of a profile. Its JSON is part of every segment's input hash.</summary>
/// <param name="Seed">GPU engines only: base generation seed, recorded at profile creation (default 1). Revision N renders new
/// paragraphs with <c>Seed + N - 1</c>, so a forced regeneration is a new, reproducible take.</param>
/// <param name="Style">GPU built-in and designed voices only (not clones): delivery instruction applied to every paragraph.</param>
/// <remarks>Seed and Style are omitted from the JSON when null, so Kokoro profiles and their segment hashes keep the
/// exact bytes they had before these fields existed and stay reusable.</remarks>
public sealed record NarrationVoiceProfileDocument(
    string ModelId, string ModelVersion, string ModelSha256, string VoicesSha256, string Voice, decimal Speed, string Language,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Seed = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Style = null);
public sealed record NarrationAssemblyPart(string Path, int PauseAfterMilliseconds);
public sealed record NarrationAudioMeasurement(long Frames, int SampleRate, decimal? LoudnessLufs, decimal? TruePeakDb);
/// <summary>One paragraph to synthesize. <paramref name="Seed"/> is null for engines without a seed (Kokoro).</summary>
public sealed record NarrationRenderItem(string Text, string OutputPath, int? Seed);
/// <summary>
/// Master finishing of GPU-engine narrations: room tone seeded with <paramref name="Seed"/> and, when configured, a breath
/// sample at paragraph cuts. Level and breath file come from the worker configuration (Narration:Gpu).
/// </summary>
public sealed record NarrationFinishing(int Seed);

/// <summary>
/// New voice profile. <c>ModelId</c> and <c>Voice</c> go together; leaving both out picks the configured default voice
/// of <c>Language</c> (Narration:DefaultVoices).
/// </summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record CreateNarrationProfileRequest(
    Guid ExpectedScriptRevisionId, string? ModelId, string? Voice, decimal Speed, string? Language = null, ProductionActor? Actor = null,
    int? Seed = null, string? Style = null);

/// <param name="RegenerateParagraphIds">Say again, with the seed of the new revision. Needs a current revision of the same script and voice.</param>
/// <param name="Seeds">Say with this seed. Also in the first narration of a script.</param>
/// <param name="Takes">Use a take that exists. Needs a current revision, like a regeneration.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EnqueueNarrationRequest(
    Guid ScriptRevisionId, Guid ProfileId, [property: JsonRequired] Guid? ExpectedRevisionId,
    IReadOnlyList<Guid>? RegenerateParagraphIds = null, ProductionActor? Actor = null,
    IReadOnlyList<NarrationSeedChoice>? Seeds = null, IReadOnlyList<NarrationTakeChoice>? Takes = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ReviewNarrationRequest(string? Decision, bool Confirmed, string? Reason = null, ProductionActor? Actor = null);

public sealed record NarrationVoiceProfile(Guid Id, int Number, DateTimeOffset CreatedAt, NarrationVoiceProfileDocument Document);
public sealed record NarrationReview(string Decision, string? Reason, DateTimeOffset ReviewedAt, Guid? InheritedFromSegmentId = null);
public sealed record NarrationSegmentDetail(
    Guid Id, Guid ParagraphId, int Number, string Text, int PauseAfterMilliseconds, string InputSha256, string AudioSha256,
    int DurationMilliseconds, bool Reused, NarrationReview? Review,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Seed = null);
public record NarrationRevisionSummary(
    Guid Id, int Number, Guid ScriptRevisionId, Guid ProfileId, DateTimeOffset CreatedAt,
    int DurationMilliseconds, decimal LoudnessLufs, decimal TruePeakDb, string AudioSha256, NarrationReview? Review);
public sealed record NarrationRevisionDetail : NarrationRevisionSummary
{
    public IReadOnlyList<NarrationSegmentDetail> Segments { get; }
    /// <summary>Whisper transcript of the master WAV (the temporal authority of animation scenes and captions).</summary>
    public NarrationTranscriptStatus Transcript { get; }
    internal NarrationRevisionDetail(NarrationRevisionSummary summary, IReadOnlyList<NarrationSegmentDetail> segments,
        NarrationTranscriptStatus transcript) : base(summary)
        => (Segments, Transcript) = (segments, transcript);
}

/// <summary>
/// Transcription state of a narration revision. <paramref name="Status"/> is <c>completed</c> (with
/// <paramref name="TranscriptRevisionId"/>, the id an animation document names in <c>audio.narration.transcript</c>),
/// the status of the latest transcription job (<c>queued</c>, <c>running</c>, <c>failed</c>, <c>cancelled</c>), or
/// <c>missing</c> for revisions published before automatic transcription.
/// </summary>
/// <param name="SpeechChecked">Of a completed transcript: whether a pass without the script as a hint heard the voice (<see cref="NarrationSpeechCheck"/>).</param>
public sealed record NarrationTranscriptStatus(
    string Status, Guid? TranscriptRevisionId, Guid? JobId, string? Language, string? Model, int? WordCount, string? ErrorMessage,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? SpeechChecked = null);
/// <summary>One word of a narration transcript: index and times are authoritative; the script text is not.</summary>
public sealed record NarrationTranscriptWord(int Index, string Text, double StartSeconds, double EndSeconds, double Probability);
/// <param name="Refused">Whisper passes whose output failed the validation before this one, with the reason.</param>
/// <param name="SpeechCheck">What the voice said, by a pass without a hint: <paramref name="Words"/> may have been written from the script.</param>
public sealed record NarrationTranscriptDetail(
    Guid Id, Guid NarrationRevisionId, string AudioSha256, string Language, string Model, int DurationMilliseconds,
    DateTimeOffset CreatedAt, IReadOnlyList<NarrationTranscriptWord> Words,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<RefusedTranscription>? Refused = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] NarrationSpeechCheck? SpeechCheck = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record TranscribeNarrationRequest(ProductionActor? Actor = null);

public sealed record NarrationJobDetail(
    Guid Id, string Status, int Progress, string? ErrorMessage, DateTimeOffset CreatedAt, DateTimeOffset? CompletedAt,
    Guid ScriptRevisionId, Guid ProfileId, Guid? ResultRevisionId);
public sealed record NarrationCapabilities(bool CanCreateProfile, bool CanGenerate, bool CanReviewSegments, bool CanReview, bool CanReject);
public sealed record NarrationAudit(
    string Action, string RequestId, Guid? RevisionId, Guid? SegmentId, Guid? JobId, Guid? ProfileId, DateTimeOffset CreatedAt,
    string? AgentRunId, string? Skill, string? SkillVersion, bool? Confirmed, string? Reason);
public sealed record NarrationState(
    Guid ProductionProjectId, Guid? ScriptRevisionId, Guid? CurrentRevisionId, Guid? ApprovedRevisionId, Guid? EffectiveApprovedRevisionId,
    NarrationRevisionDetail? CurrentRevision, IReadOnlyList<NarrationRevisionSummary> Revisions, IReadOnlyList<NarrationVoiceProfile> Profiles,
    IReadOnlyList<NarrationJobDetail> Jobs, NarrationCapabilities Capabilities, IReadOnlyList<string> Blockers, IReadOnlyList<NarrationAudit> Audit);
public sealed record NarrationJobPreview(
    Guid ScriptRevisionId, Guid ProfileId, Guid? ExpectedRevisionId, int ParagraphCount, int RequestedRegenerationCount,
    int EstimatedReusedCount, int EstimatedRenderCount);
public sealed record NarrationAudioFile(string Path, string Sha256);
