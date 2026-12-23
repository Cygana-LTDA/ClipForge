using System.Text.Json.Serialization;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;

namespace ClipForge.Api.Services.Publication;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record PublicationThumbnailProposal(Guid ParagraphId, string? Overlay, string Direction);

/// <summary>
/// A chapter starts with the scene of <paramref name="ParagraphId"/>. It carries no time: the start comes from the approved
/// video, so a chapter list written before the render cannot promise a wrong timestamp.
/// </summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record PublicationChapter(Guid ParagraphId, string Title);

public sealed record PublicationTimedChapter(Guid ParagraphId, string Title, int StartFrame, string Timestamp);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record PublicationEditorialDocument(
    string Language, IReadOnlyList<string> Titles, IReadOnlyList<string> Descriptions, IReadOnlyList<string> Keywords,
    IReadOnlyList<PublicationThumbnailProposal> Thumbnails,
    [property: JsonRequired] int SelectedTitle, [property: JsonRequired] int SelectedDescription,
    [property: JsonRequired] int SelectedThumbnail, string? Disclosure = null,
    // Left out when absent: the hash and the replay fingerprint of revisions saved before chapters existed must not change.
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<PublicationChapter>? Chapters = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record CreatePublicationRevisionRequest(
    Guid ExpectedScriptRevisionId, [property: JsonRequired] Guid? ExpectedRevisionId, PublicationEditorialDocument Document,
    ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record PublicationChecklist(
    [property: JsonRequired] bool Copyright, [property: JsonRequired] bool Factuality,
    [property: JsonRequired] bool Thumbnail, [property: JsonRequired] bool Metadata)
{
    [JsonIgnore]
    internal bool Complete => Copyright && Factuality && Thumbnail && Metadata;
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ReviewPublicationRevisionRequest(
    [property: JsonRequired] Guid? ExpectedOutputId, string Decision, bool Confirmed, PublicationChecklist Checklist,
    string? Reason = null, ProductionActor? Actor = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ExportPublicationPackageRequest(Guid ExpectedRevisionId, Guid ExpectedOutputId, ProductionActor? Actor = null);

public sealed record PublicationReviewDetail(Guid? OutputId, string Decision, PublicationChecklist Checklist, string? Reason,
    DateTimeOffset ReviewedAt);
public sealed record PublicationRevisionSummary(Guid Id, Guid ScriptRevisionId, int Number, string DocumentSha256, DateTimeOffset CreatedAt,
    PublicationReviewDetail? Review);
public sealed record PublicationRevisionDetail(Guid Id, Guid ScriptRevisionId, int Number, PublicationEditorialDocument Document,
    string DocumentSha256, DateTimeOffset CreatedAt, PublicationReviewDetail? Review);
public sealed record PublicationProposals(Guid ScriptRevisionId, Guid ResearchRevisionId, PublicationEditorialDocument Document,
    IReadOnlyList<ResearchSource> Sources, IReadOnlyList<PublicationVisualCredit> Credits,
    IReadOnlyList<PublicationScriptParagraph> Paragraphs);
/// <param name="Excerpt">The beginning of the paragraph, only to recognise it in a list.</param>
public sealed record PublicationScriptParagraph(Guid ParagraphId, string SectionTitle, string Excerpt);
public sealed record PublicationOutput(Guid Id, Guid TimelineRevisionId, Guid ScriptRevisionId, string VideoSha256);
public sealed record PublicationPackageSummary(Guid Id, Guid RevisionId, Guid OutputId, Guid TimelineRevisionId,
    string ArchiveSha256, long ArchiveLength, DateTimeOffset CreatedAt);
public sealed record PublicationPackageDetail(PublicationPackageSummary Package, PublicationPackageManifest Manifest);
public sealed record PublicationAudit(string Action, Guid RevisionId, Guid? PackageId, string RequestId, string? AgentRunId, string? Skill,
    string? SkillVersion, bool? Confirmed, string? Reason, DateTimeOffset CreatedAt);
public sealed record PublicationCapabilities(bool CanPrepareMetadata, bool CanReview, bool CanApprove, bool CanExport);
public sealed record PublicationState(Guid ProductionProjectId, Guid? ScriptRevisionId, PublicationRevisionDetail? CurrentRevision,
    PublicationOutput? CurrentApprovedOutput, IReadOnlyList<PublicationRevisionSummary> Revisions,
    IReadOnlyList<PublicationPackageSummary> Packages, IReadOnlyList<PublicationAudit> Audit, PublicationCapabilities Capabilities,
    IReadOnlyList<string> Blockers, IReadOnlyList<PublicationTimedChapter> Chapters, IReadOnlyList<string> Warnings);

public sealed record PublicationRevisionPreview(Guid ProductionProjectId, Guid ScriptRevisionId, Guid? ExpectedRevisionId,
    int NextRevisionNumber, string DocumentSha256);
public sealed record PublicationRevisionMutation(PublicationRevisionDetail Revision, bool Replayed);
public sealed record PublicationPackageMutation(PublicationPackageSummary Package, bool Replayed);
public sealed record PublicationPackagePreview(Guid ProductionProjectId, Guid RevisionId, Guid OutputId, Guid TimelineRevisionId,
    string VideoSha256, IReadOnlyList<string> Entries);
public sealed record PublicationVisualCredit(Guid AssetId, Guid SelectionId, Guid ParagraphId, string Title, string Provider,
    string Creator, string? SourceUrl, string License, string? LicenseUrl, DateOnly AccessedAt, string Sha256,
    string Authorization, string? Restrictions, IReadOnlyList<string> ReviewFlags, string? SelectionReason);
public sealed record PublicationMusicCredit(Guid AssetId, string Title, string Creator, string License, string Sha256,
    string Authorization, string? SourceUrl);
public sealed record PublicationProvenance(Guid BriefRevisionId, Guid ResearchRevisionId, Guid ScriptRevisionId,
    Guid NarrationRevisionId, Guid TimelineRevisionId, Guid OutputId, ResearchDossierDocument Research,
    IReadOnlyList<PublicationVisualCredit> Credits, PublicationMusicCredit? Music, string? Disclosure);

public sealed record PublicationManifestEntry(string Path, string MediaType, long Bytes, string Sha256);
public sealed record PublicationPackageManifest(Guid ProductionProjectId, Guid RevisionId, string EditorialDocumentSha256,
    Guid BriefRevisionId, Guid ResearchRevisionId, Guid ScriptRevisionId, Guid NarrationRevisionId, Guid TimelineRevisionId, Guid OutputId,
    string TimelineDocumentSha256, int Width, int Height, int FramesPerSecond, long DurationFrames,
    int ThumbnailFrame, Guid ThumbnailParagraphId, DateTimeOffset VideoReviewedAt, PublicationReviewDetail EditorialReview,
    IReadOnlyList<PublicationManifestEntry> Files)
{
    public string Contract => "clipforge.publication-package";
    public int Version => 1;
    public string Destination => "manual_upload";
}
