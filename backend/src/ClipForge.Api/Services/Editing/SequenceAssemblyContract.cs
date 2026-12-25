using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

public sealed record AssemblyRequest(string Contract, int Version, Guid RequestId, Guid ExpectedCurrentRevisionId,
    string Name, IReadOnlyList<AssemblyOperation> Operations);

public sealed record AssemblyChangeSet<T>(T[] Added, T[] Removed, T[] Changed);
public sealed record AssemblyDiff(int FromVersion, int ToVersion, long BeforeFrames, long AfterFrames,
    AssemblyChangeSet<Guid> Segments, AssemblyChangeSet<string> Tracks);
public sealed record AssemblyCaptionPreview(int OperationIndex, long StartFrame, long EndFrame);
public sealed record AssemblyZoomPreview(int OperationIndex, ZoomFrames Frames);
public sealed record AssemblyResult(SequenceRevisionInfo? Revision, SequenceDocument Document, AssemblyDiff Diff,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<AssemblyZoomPreview>? ZoomPreviews = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<AssemblyCaptionPreview>? CaptionPreviews = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<SequenceTextWarning>? Warnings = null);
public sealed record AssemblyTranscriptInfo(Guid Id, string ContentHash, int WordCount, bool IsCurrent);
public sealed record AssemblyWords(AssemblyTranscriptInfo Transcript, int StartIndex, IReadOnlyList<AssemblyWord> Words);

public static class SequenceAssemblyContract
{
    public const string Name = "clipforge.sequence-operations";
    public const int Version = 1;
    internal const int MaxWordPage = 200;
    internal static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        AllowOutOfOrderMetadataProperties = true,
        PropertyNameCaseInsensitive = false,
        NumberHandling = JsonNumberHandling.Strict
    };

    // Read from the record, so a part added in Core is announced without a second list.
    private static readonly string[] VoiceParts = typeof(VoiceFinish).GetProperties().Where(part => part.PropertyType == typeof(int?))
        .Select(part => JsonNamingPolicy.CamelCase.ConvertName(part.Name)).ToArray();

    public static object Capabilities(SequenceAudioDeliveryProfile? localAudioProfile = null, bool cleanerInstalled = false,
        SequenceAudioDeliveryProfile? horizontalAudioProfile = null) => new
    {
        contract = Name, version = Version, documentVersions = new[] { 1, SequenceAssembler.Version, SequenceAssembler.FinishVersion, SequenceBroll.DocumentVersion,
            SequenceGraphics.DocumentVersion, SequenceFormat.DocumentVersion },
        // What the horizontal still refuses is read from the lists that refuse it, so the two never disagree.
        formats = new { names = FrameFormat.All.Select(format => format.Name), chosenBy = "first-revision", horizontalMaxFrames = FrameFormat.Horizontal.MaxFrames, refusedInHorizontal = new
        {
            operations = SequenceHorizontal.Gaps.SelectMany(gaps => gaps.Operations.Keys), reviews = SequenceHorizontal.Gaps.SelectMany(gaps => gaps.Reviews.Keys),
            montage = SequenceHorizontal.Gaps.SelectMany(gaps => gaps.Montage),
            // The sentence of each refusal, by the same names, for the screen to show it instead of writing its own.
            reasons = SequenceHorizontal.Gaps.SelectMany(gaps => gaps.Operations.Concat(gaps.Reviews)).ToDictionary(item => item.Key, item => SequenceHorizontal.Refusal(item.Value))
        },
            // The picture, the text and the volume of each screen. The blocks further down are those of the vertical.
            screens = new Dictionary<string, object>
            {
                [FrameFormat.Vertical.Name] = Screen(SequenceGeometry.Vertical, SequenceFinishing.VideoPresets, localAudioProfile ?? SequenceAudioDeliveryProfile.Default),
                [FrameFormat.Horizontal.Name] = Screen(SequenceGeometry.Horizontal, SequenceHorizontalPicture.VideoPresets, horizontalAudioProfile ?? SequenceAudioDeliveryProfile.Horizontal)
            },
            original = new { fits = new[] { "fill", "fit" }, backgrounds = new[] { "blur", "black" } }
        },
        operations = new Dictionary<string, string[]>
        {
            ["split"] = ["segmentId", "newSegmentId", "atFrame"],
            ["trim"] = ["segmentId", "gap", "fromFrame + toFrame | words"],
            ["move"] = ["segmentId", "atFrame"],
            ["insert"] = ["newSegmentId", "editRevisionId", "atFrame", "placement", "words?"],
            ["delete"] = ["segmentId", "gap"],
            ["add-track"] = ["trackId", "kind", "name"],
            ["route"] = ["segmentId", "kind", "trackId"],
            ["fade"] = ["segmentId", "kind", "inFrames", "outFrames"],
            ["captions"] = ["segmentId", "enabled"],
            ["put-caption"] = ["segmentId", "cueId", "text", "fromFrame + toFrame?"],
            ["fast-fade"] = ["segmentId | null", "fast | null"],
            ["layout-caption"] = ["segmentId", "cueId", "text?", "position?", "clearPosition?"],
            ["delete-caption"] = ["segmentId", "cueId"], ["undo"] = [],
            ["word-captions"] = ["segmentId", "transcriptRevisionId", "contentHash", "maxWords", "startWordIndex + endWordIndex?", "position?", "texts?"],
            ["finish-video"] = ["segmentId", "settings", "preserveClock?"], ["finish-audio"] = ["segmentId", "settings", "preserveClock?"],
            ["zoom"] = ["segmentId", "preset", "atFrame | word", "region", "factor", "rampFrames", "returnFrame?", "curve?"],
            ["finish-text"] = ["segmentId", "settings"], ["mix-track"] = ["trackId", "settings"],
            ["put-broll"] = ["id", "assetId", "startFrame", "endFrame", "creditsConfirmed", "picture?"], ["delete-broll"] = ["id"],
            ["put-graphics"] = ["id", "animationProjectId", "animationRevisionId", "fromFrame", "toFrame", "startFrame", "opacity?"],
            ["delete-graphics"] = ["id"],
            ["put-title"] = ["id", "text", "startFrame", "endFrame", "style", "lineColors?", "fadeInFrames?", "fadeOutFrames?", "keys?"],
            ["delete-title"] = ["id"],
            ["put-music"] = ["assetId", "startFrame", "endFrame", "gainDb", "fromSeconds?", "fadeInFrames?", "fadeOutFrames?", "duckDb?", "loop?"],
            ["delete-music"] = []
        },
        montage = SequenceMontageContract.Capabilities,
        gaps = new[] { "keep", "close" }, placements = new[] { "gap", "ripple" },
        avKinds = new[] { "video", "audio" },
        wordRange = new[] { "transcriptRevisionId", "contentHash", "startWordIndex", "endWordIndex" },
        frameRate = new { numerator = 30, denominator = 1 }, audioSampleRate = 48000,
        maxOperations = SequenceAssembler.MaxOperations, maxSegments = SequenceAssembler.MaxSegments,
        maxTracksPerKind = SequenceAssembler.MaxTracksPerKind, maxFrame = SequenceAssembler.MaxFrame,
        maxCuesPerSegment = SequenceAssembler.MaxCues, maxCueText = SequenceAssembler.MaxCueText, maxWordPage = MaxWordPage,
        broll = new { SequenceBroll.TrackId, SequenceBroll.MaxItems, maxBytes = VisualAssets.VisualAssetStorage.MaximumBytes },
        graphics = new { SequenceGraphics.TrackId, kind = SequenceGraphics.TrackKind, SequenceGraphics.MaxItems,
            overlayProfile = Core.Animation.AnimationRenderProfiles.Overlay, fps = 30 },
        music = new { SequenceMusic.TrackId, kind = SequenceMusic.TrackKind, SequenceMusic.MinGainDb, SequenceMusic.MaxGainDb,
            SequenceMusic.MinDuckDb, SequenceMusic.MaxDuckDb, formats = SequenceMusicAssets.Formats, maxBytes = VisualAssets.VisualAssetStorage.MaximumBytes },
        review = new { contract = SequenceReviewRequest.Contract, version = 1, modes = SequenceReviewRequest.Modes,
            maxPreviewFrames = SequenceReviewRequest.MaxPreviewFrames },
        audioLevel = new { profile = localAudioProfile ?? SequenceAudioDeliveryProfile.Default,
            profiles = SequenceAudioDeliveryProfile.Presets, limiter = "normalize",
            adjustments = new[] { "measure", "gain", "normalize" }, minGainDb = -24, maxGainDb = 24 },
        pauseCut = new { SequencePauseRequest.DefaultMarginFrames, SequencePauseRequest.MinMarginFrames,
            SequencePauseRequest.MaxMarginFrames },
        textLegibility = new { profile = SequenceReelsProfile.Default, SequenceTextLegibility.MaxCaptions },
        zoom = new { SequenceZoom.Presets, word = new[] { "transcriptRevisionId", "contentHash", "index" },
            region = new[] { "x", "y", "width", "height" }, previewFrames = 3 },
        finishing = new { SequenceFinishing.Video, SequenceFinishing.Audio, SequenceFinishing.Title, timedTitle = SequenceTitles.Motion,
            SequenceFinishing.Curves, SequenceFinishing.Transitions, SequenceFinishing.Fonts, heavyFonts = new SequenceFonts().HeavyFonts(),
            SequenceFinishing.MaxKeys, SequenceFinishing.MaxTransition, SequenceFinishing.MaxAnimatedTitle,
            SequenceFinishing.VideoPresets, SequenceFinishing.TextPresets, SequenceFinishing.MixPresets,
            voice = new { parts = VoiceParts, SequenceVoice.MinStrength, SequenceVoice.MaxStrength, SequenceVoice.Presets,
                // The cleaner takes the place of the reduction, and is a program that a machine may not have.
                cleaner = new { part = "clean", replaces = "noise", installed = cleanerInstalled } },
            wordCaptions = new { SequenceWordCaptions.MaxWordsPerBlock, maxHighlightScale = SequenceWordCaptions.MaxScale,
                box = new { maxRadius = SequenceWordCaptions.MaxBoxRadius, maxPadding = SequenceWordCaptions.MaxBoxPadding,
                    maxBorder = SequenceWordCaptions.MaxBoxBorder, SequenceWordCaptions.MaxMoveFrames, SequenceWordCaptions.MaxOvershoot,
                    SequenceWordCaptions.MinEnterScale } },
            maxTimedTitles = SequenceTitles.MaxItems, maxTitleFade = SequenceTitles.MaxFade,
            // The curves with a rhythm, where they are taken: they are written like the simple ones, in the same field.
            motion = new { curves = SequenceCurves.Shapes, maxFrames = SequenceCurves.MaxMovingFrames, live = SequenceLive.Parameters,
                video = SequenceFinishing.Video.Keys, framing = true, zoom = true, title = true },
            framing = new { SequenceFraming.MaxPoints, SequenceFraming.MinSize, SequenceFraming.MinAspect,
                SequenceFraming.MaxAspect, SequenceFraming.CanvasAspect } }
    };

    private static object Screen(SequenceGeometry screen, IReadOnlyDictionary<string, VideoFinish> videoPresets, SequenceAudioDeliveryProfile audioLevel) =>
        new { screen.Width, screen.Height, canvasAspect = screen.Aspect, screen.Video, videoPresets,
            screen.TextPresets, screen.Title, screen.TimedTitle, textLegibility = SequenceReelsProfile.For(screen), audioLevel };

    /// <summary>The fields of a finish that are not in the JSON. Once read, an absent one looks like the default of the vertical.</summary>
    private static string[]? Unsaid(JsonElement operation)
    {
        if (!operation.TryGetProperty("settings", out var settings) || settings.ValueKind != JsonValueKind.Object) return null;
        var missing = new[] { SetVideoFinish.FitField, SetVideoFinish.BackgroundField }.Where(name => !settings.TryGetProperty(name, out _)).ToList();
        if (settings.TryGetProperty("framing", out var framing) && framing.ValueKind == JsonValueKind.Object && !framing.TryGetProperty("aspect", out _))
            missing.Add(SetVideoFinish.AspectField);
        return missing.Count == 0 ? null : missing.ToArray();
    }

    public static AssemblyRequest Parse(JsonElement payload)
    {
        Envelope envelope;
        try
        {
            RequireUniqueProperties(payload, recurse: false);
            envelope = payload.Deserialize<Envelope>(Json) ?? throw new JsonException();
        }
        catch (JsonException) { throw new ArgumentException("Envelope de operações inválido."); }
        if (envelope.Contract != Name || envelope.Version != Version || envelope.RequestId == Guid.Empty ||
            envelope.ExpectedCurrentRevisionId == Guid.Empty || string.IsNullOrWhiteSpace(envelope.Name) ||
            envelope.Name.Length > 120 || envelope.Operations is not { Length: >= 1 and <= SequenceAssembler.MaxOperations })
            throw new ArgumentException("Informe contrato, versão, UUID do pedido, revisão atual esperada, nome e um lote válido.");

        var operations = new AssemblyOperation[envelope.Operations.Length];
        for (var i = 0; i < operations.Length; i++)
        {
            try
            {
                var operation = envelope.Operations[i];
                RequireUniqueProperties(operation);
                operations[i] = operation.Deserialize<AssemblyOperation>(Json) ?? throw new JsonException();
                if (operations[i] is SetVideoFinish finish) operations[i] = finish with { Unsaid = Unsaid(operation) };
            }
            catch (JsonException)
            {
                throw new AssemblyOperationException(i, SequenceTitleMotion.Refusal(envelope.Operations[i]) ?? "Operação desconhecida ou com campos inválidos, repetidos ou ausentes.");
            }
            if (operations.Length != 1 && operations[i] is UndoAssembly)
                throw new AssemblyOperationException(i, "Desfazer precisa ser a única operação do pedido.");
        }
        return new(envelope.Contract, envelope.Version, envelope.RequestId, envelope.ExpectedCurrentRevisionId, envelope.Name, operations);
    }

    private static void RequireUniqueProperties(JsonElement value, bool recurse = true)
    {
        if (value.ValueKind == JsonValueKind.Object)
        {
            var properties = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in value.EnumerateObject())
            {
                if (!properties.Add(property.Name)) throw new JsonException();
                if (recurse) RequireUniqueProperties(property.Value);
            }
        }
        else if (recurse && value.ValueKind == JsonValueKind.Array)
            foreach (var element in value.EnumerateArray()) RequireUniqueProperties(element);
    }

    private sealed record Envelope(string Contract, int Version, Guid RequestId, Guid ExpectedCurrentRevisionId,
        string Name, JsonElement[] Operations);
}
