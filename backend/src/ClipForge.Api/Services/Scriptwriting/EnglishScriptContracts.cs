using System.Text.Json.Serialization;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;

namespace ClipForge.Api.Services.Scriptwriting;

/// <summary>
/// <c>clipforge.script-import</c>. v2 (F4) lets the document declare <c>language</c> <c>en</c> or <c>pt-BR</c>; v1 stays
/// accepted and still means English only. Either way the script language must be the approved brief's language.
/// </summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EnglishScriptImport(
    string Contract, int Version, Guid ProductionProjectId, Guid BriefRevisionId, Guid ResearchRevisionId,
    [property: JsonRequired] Guid? ExpectedRevisionId, EnglishScriptDocument Document, ProductionActor? Actor = null)
{
    public const string ContractName = "clipforge.script-import";
    public const int CurrentVersion = 2;
    /// <summary>English-only version, still accepted for imports produced before pt-BR scripts existed.</summary>
    public const int EnglishOnlyVersion = 1;
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EnglishScriptDocument(string Title, string Language, IReadOnlyList<EnglishScriptSection> Sections,
    IReadOnlyList<EnglishScriptPronunciation> Glossary,
    // Left out when absent: scripts saved before free structures existed keep their document hash.
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Structure = null)
{
    /// <summary>
    /// Any number of blocks in any order. A document without <c>structure</c> keeps the original hook, development, payoff
    /// and conclusion sequence, which is what every script saved before this field means.
    /// </summary>
    public const string FreeStructure = "free";
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EnglishScriptSection(Guid Id, string Title, string Kind, IReadOnlyList<EnglishScriptParagraph> Paragraphs);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EnglishScriptParagraph(Guid Id, string Text, string Kind, IReadOnlyList<Guid> ClaimIds,
    [property: JsonRequired] int PauseAfterMilliseconds);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EnglishScriptPronunciation(string Term, string Pronunciation, string? Note = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ReviewEnglishScriptRequest(string? Decision, bool Confirmed, string? Reason = null, ProductionActor? Actor = null);

/// <summary>
/// <c>clipforge.script-package</c>. English productions keep exporting v1, byte for byte as before; a pt-BR production
/// exports v2, whose brief declares <c>pt-BR</c> and whose duration model is the pt-BR narration baseline. The package
/// version tells the scriptwriter which <c>clipforge.script-import</c> version and language to answer with.
/// </summary>
public sealed record EnglishScriptPackage(Guid ProductionProjectId, Guid BriefRevisionId, Guid ResearchRevisionId,
    Guid? ExpectedRevisionId, ProductionBrief Brief, ResearchDossierRevisionDetail ApprovedResearch,
    VideoPlanProductionSource? WorkingDraft, EnglishScriptRevisionDetail? CurrentScript, EnglishScriptDurationModel DurationModel)
{
    public string Contract => "clipforge.script-package";
    public int Version => Brief.Language == ProductionLanguages.English ? 1 : 2;
}

public sealed record EnglishScriptDurationModel(decimal WordsPerMinute, string Baseline, decimal TolerancePercent);

public sealed record EnglishScriptDuration(int WordCount, int PauseMilliseconds, int EstimatedMilliseconds,
    decimal WordsPerMinute, string Baseline, decimal TolerancePercent);

public sealed record EnglishScriptReviewDetail(string Decision, string? Reason, DateTimeOffset ReviewedAt);
public sealed record EnglishScriptRevisionDetail(Guid Id, int Number, Guid BriefRevisionId, Guid ResearchRevisionId,
    DateTimeOffset CreatedAt, EnglishScriptDocument Document, string DocumentSha256, EnglishScriptDuration Duration,
    EnglishScriptReviewDetail? Review);

public sealed record EnglishScriptRevisionSummary(Guid Id, int Number, Guid BriefRevisionId, Guid ResearchRevisionId,
    DateTimeOffset CreatedAt, string Title, string DocumentSha256, EnglishScriptDuration Duration, EnglishScriptReviewDetail? Review);

public sealed record EnglishScriptCapabilities(bool CanImport, bool CanReview);
public sealed record EnglishScriptHumanGate(string Kind, Guid RevisionId);
public sealed record EnglishScriptState(Guid ProductionProjectId, Guid BriefRevisionId, Guid? ResearchRevisionId,
    Guid? CurrentRevisionId, Guid? ApprovedRevisionId, Guid? EffectiveApprovedRevisionId,
    EnglishScriptCapabilities Capabilities, EnglishScriptHumanGate? PendingHumanGate,
    EnglishScriptRevisionDetail? CurrentRevision, IReadOnlyList<EnglishScriptRevisionSummary> Revisions,
    IReadOnlyList<EnglishScriptAudit> Audit, IReadOnlyList<string> Blockers,
    EnglishScriptVoiceDuration? VoiceDuration = null);

/// <summary>
/// The current revision timed by the voice of the latest narration profile. The estimate stored in the revision is not
/// rewritten: it keeps the rhythm it was imported with.
/// </summary>
/// <param name="Measured">False when this voice has no measured rhythm: the estimate uses the default one of the language.</param>
public sealed record EnglishScriptVoiceDuration(string ModelId, string Voice, decimal Speed, bool Measured, EnglishScriptDuration Duration);

public sealed record EnglishScriptAudit(string Action, Guid RevisionId, string RequestId, string? AgentRunId, string? Skill,
    string? SkillVersion, DateTimeOffset CreatedAt, bool? Confirmed, string? Reason);

public sealed record EnglishScriptImportPreview(Guid ProductionProjectId, Guid? ExpectedRevisionId, Guid BriefRevisionId,
    Guid ResearchRevisionId, int NextRevisionNumber, EnglishScriptDuration Duration, string DocumentSha256);

public sealed record EnglishScriptMutation(EnglishScriptRevisionDetail Revision, bool Replayed);
