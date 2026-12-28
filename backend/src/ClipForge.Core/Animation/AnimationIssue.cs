using System.Text.Json.Nodes;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Animation;

/// <summary>
/// One validation finding for an animation document or manifest. The first author of these
/// documents is an agent, so <see cref="Code"/> is stable, <see cref="Path"/> is an RFC 6901
/// pointer into the document as written (<c>""</c> is the root; for a missing field, the pointer
/// where it should be) and the message is Portuguese and actionable. The catalog of codes is in
/// <c>docs/index.html#animacao-validacao</c>; the C# and TypeScript validators must emit the same
/// <c>(severity, code, path)</c> set for every fixture in <c>animation/fixtures/</c>.
/// </summary>
public sealed record AnimationIssue(
    string Severity,
    string Code,
    string Path,
    string Message,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] JsonNode? Expected = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] JsonNode? Actual = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Hint = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Frame = null)
{
    public const string ErrorSeverity = "error";
    public const string WarningSeverity = "warning";

    [JsonIgnore] public bool IsError => Severity == ErrorSeverity;
}

/// <summary>
/// Result of <see cref="AnimationDocumentValidator.Validate(string, AnimationValidationContext)"/>.
/// <see cref="Valid"/> is false when any issue is an error; the composition exists only when valid.
/// Warnings never block saving a revision.
/// </summary>
public sealed record AnimationValidationResult(
    bool Valid,
    IReadOnlyList<AnimationIssue> Issues,
    AnimationComposition? Composition);

/// <summary>Result of <see cref="AnimationManifestParser.Parse(string)"/>; the manifest exists only when valid.</summary>
public sealed record AnimationManifestParseResult(
    bool Valid,
    IReadOnlyList<AnimationIssue> Issues,
    AnimationManifest? Manifest);

/// <summary>Stable issue codes. Renaming one is a contract change for every agent that reads them.</summary>
public static class AnimationIssueCodes
{
    public const string JsonInvalid = "json.invalid";
    public const string JsonDuplicateKey = "json.duplicate_key";

    public const string SchemaType = "schema.type";
    public const string SchemaRequired = "schema.required";
    public const string SchemaUnknownProperty = "schema.unknown_property";
    public const string SchemaStringLength = "schema.string_length";
    public const string SchemaRange = "schema.range";
    public const string SchemaFormat = "schema.format";
    public const string SchemaEnum = "schema.enum";
    public const string SchemaArrayLength = "schema.array_length";
    public const string SchemaDuplicate = "schema.duplicate";
    public const string NumberNotFinite = "number.not_finite";

    public const string DocumentContractUnsupported = "document.contract_unsupported";
    public const string DocumentVersionUnsupported = "document.version_unsupported";
    public const string DocumentFormatUnsupported = "document.format_unsupported";
    public const string DocumentDurationExceeded = "document.duration_exceeded";
    public const string DocumentDurationOverReels = "document.duration_over_reels";

    public const string BrandNotFound = "brand.not_found";
    public const string BrandFontMissing = "brand.font_missing";

    public const string SceneKindFieldMismatch = "scene.kind_field_mismatch";
    public const string TimingMissing = "scene.timing.missing";
    public const string TimingAmbiguous = "scene.timing.ambiguous";
    public const string TimingIncomplete = "scene.timing.incomplete";
    public const string TimingRequiresNarration = "scene.timing.requires_narration";
    public const string TimingWordOutOfRange = "scene.timing.word_out_of_range";
    public const string TimingWordRangeInverted = "scene.timing.word_range_inverted";
    public const string TimingWordsOutOfOrder = "scene.timing.words_out_of_order";
    public const string TimingStartsAfterFirstWord = "scene.timing.starts_after_first_word";
    public const string DurationRuleViolation = "duration_rule.violation";

    /// <summary>"Narração não cabe na cena" (F4): an interior cut lands inside a word (docs/index.html#animacao-validacao).</summary>
    public const string SceneNarrationDoesNotFit = "scene.narration.does_not_fit";

    public const string TemplateNotFound = "template.not_found";
    public const string TemplateVersionNotFound = "template.version_not_found";
    public const string ElementNotFound = "element.not_found";
    public const string ElementVersionNotFound = "element.version_not_found";
    public const string ConstraintSizeUnsupported = "constraint.size_unsupported";

    public const string LayerFramesInverted = "layer.frames_inverted";
    public const string LayerOutsideScene = "layer.outside_scene";

    public const string PropsUnknown = "props.unknown";
    public const string PropsRequired = "props.required";
    public const string PropsType = "props.type";
    public const string PropsTextTooLong = "props.text.too_long";
    public const string PropsTextTooShort = "props.text.too_short";
    public const string PropsTextTooManyLines = "props.text.too_many_lines";
    public const string PropsTextInvalidChar = "props.text.invalid_char";
    public const string PropsRichTextMarkup = "props.rich_text.markup";
    public const string PropsRichTextTooManyKeywords = "props.rich_text.too_many_keywords";
    public const string PropsNumberOutOfRange = "props.number.out_of_range";
    public const string PropsIntegerNotInteger = "props.integer.not_integer";
    public const string PropsEnumInvalid = "props.enum.invalid";
    public const string PropsColorInvalid = "props.color.invalid";
    public const string PropsColorUnknownToken = "props.color.unknown_token";
    public const string PropsAssetNotFound = "props.asset.not_found";
    public const string PropsAssetKindNotAllowed = "props.asset.kind_not_allowed";
    public const string PropsDataRefNotFound = "props.data_ref.not_found";
    public const string PropsLayerRefNotFound = "props.layer_ref.not_found";
    public const string PropsLayerRefCycle = "props.layer_ref.cycle";
    public const string PropsLayerRefGround = "props.layer_ref.ground";
    public const string PropsLayerRefInterval = "props.layer_ref.interval";
    public const string PropsLayerRefOwner = "props.layer_ref.owner";
    public const string PropsSquashUnsupported = "props.squash.unsupported";
    public const string PropsListLength = "props.list.length";

    /// <summary>A formula outside the closed TeX grammar (<see cref="AnimationTex"/>).</summary>
    public const string PropsTexInvalid = "props.tex.invalid";
    public const string PropsRouteCrossesBorder = "props.route.crosses_border";
    public const string PropsShotWithoutStart = "props.shots.start_missing";

    // Issues of a Lottie file (AnimationLottie), with the pointer inside that file: import refusal, never a document issue.
    public const string LottieStructureInvalid = "lottie.structure_invalid";
    public const string LottieVersionUnsupported = "lottie.version_unsupported";
    public const string LottieRangeInvalid = "lottie.range_invalid";
    public const string LottieExpression = "lottie.expression";
    public const string LottieFeatureUnsupported = "lottie.feature_unsupported";
    public const string LottieImageExternal = "lottie.image_external";
    public const string LottieFontNotEmbedded = "lottie.font_not_embedded";
    public const string LottieReferenceInvalid = "lottie.reference_invalid";
    public const string LottieLimitExceeded = "lottie.limit_exceeded";

    public const string DataXNotIncreasing = "data.x_not_increasing";
    public const string DataUnused = "data.unused";

    public const string NarrationNotFound = "audio.narration.not_found";
    public const string NarrationTranscriptMissing = "audio.narration.transcript_missing";
    public const string NarrationTranscriptMismatch = "audio.narration.transcript_mismatch";
    public const string NarrationTranscriptNotFound = "audio.narration.transcript_not_found";
    public const string NarrationTranscriptHashMismatch = "audio.narration.transcript_hash_mismatch";
    public const string NarrationTranscriptIncompatible = "audio.narration.transcript_incompatible";
    /// <summary>An entry of <c>captionFixes</c> without exactly one of <c>text</c> and <c>hide: true</c>.</summary>
    public const string NarrationCaptionFixAmbiguous = "audio.narration.caption_fix_ambiguous";
    public const string NarrationCaptionFixOutOfRange = "audio.narration.caption_fix_out_of_range";
    public const string NarrationWordsAfterEnd = "audio.narration.words_after_end";
    public const string NarrationTrailingCut = "audio.narration.trailing_cut";

    // v2 audio (docs/index.html#animacao-validacao, "Áudio da v2").
    public const string MusicTrackNotFound = "audio.music.track_not_found";
    public const string MusicTrackUnavailable = "audio.music.track_unavailable";
    public const string MusicStartAfterEnd = "audio.music.start_after_end";
    public const string MusicEndsEarly = "audio.music.ends_early";
    public const string SonifyFrequencyRangeInverted = "audio.sonify.frequency_range_inverted";
    public const string SonifyNoDataScenes = "audio.sonify.no_data_scenes";
    /// <summary>A <c>audio.sonify.scenes</c> item that names no DataSound scene, or one already named.</summary>
    public const string SonifySceneInvalid = "audio.sonify.scene_invalid";

    /// <summary>An intra-scene frame prop (AnimationSceneFrames) at or after the end of its scene: the thing never appears.</summary>
    public const string FrameBeyondScene = "template.frame_beyond_scene";

    /// <summary>A transition on the first scene, which has no scene to come from.</summary>
    public const string TransitionFirstScene = "transition.first_scene";
    /// <summary>A transition as long as its scene (or longer): the scene would never be seen alone.</summary>
    public const string TransitionTooLong = "transition.too_long";
    public const string TextReadingSpeed = "text.reading_speed";

    public const string ManifestContractUnsupported = "manifest.contract_unsupported";
    public const string ManifestVersionUnsupported = "manifest.version_unsupported";
    public const string ManifestDuplicateEntry = "manifest.duplicate_entry";
    public const string ManifestPropSchemaInvalid = "manifest.prop_schema_invalid";
    public const string ManifestDefaultInvalid = "manifest.default_invalid";
    public const string ManifestDurationRuleInvalid = "manifest.duration_rule_invalid";
    public const string ManifestBrandInvalid = "manifest.brand_invalid";
    public const string ManifestFormatInvalid = "manifest.format_invalid";
}

/// <summary>Collects issues in discovery order. Only the set of issues is contractual, not the order.</summary>
internal sealed class AnimationIssueSink
{
    private readonly List<AnimationIssue> items = [];

    public int ErrorCount { get; private set; }
    public IReadOnlyList<AnimationIssue> Items => items;

    public void Error(string code, string path, string message,
        JsonNode? expected = null, JsonNode? actual = null, string? hint = null)
    {
        items.Add(new(AnimationIssue.ErrorSeverity, code, path, message, expected, actual, hint));
        ErrorCount++;
    }

    public void Warning(string code, string path, string message,
        JsonNode? expected = null, JsonNode? actual = null, string? hint = null) =>
        items.Add(new(AnimationIssue.WarningSeverity, code, path, message, expected, actual, hint));
}
