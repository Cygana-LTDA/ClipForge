using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core;
using ClipForge.Core.Color;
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

    /// <param name="recording">The original of the project as it is shown. Null when it could not be read: the refusal still asks.</param>
    public static object Capabilities(SequenceAudioDeliveryProfile? localAudioProfile = null, bool cleanerInstalled = false,
        SequenceAudioDeliveryProfile? horizontalAudioProfile = null, PictureShape? recording = null) => new
    {
        contract = Name, version = Version, documentVersions = new[] { 1, SequenceAssembler.Version, SequenceAssembler.FinishVersion, SequenceBroll.DocumentVersion,
            SequenceGraphics.DocumentVersion, SequenceFormat.DocumentVersion },
        formats = new
        {
            names = FrameFormat.All.Select(format => format.Name), chosenBy = "first-revision", horizontalMaxFrames = FrameFormat.Horizontal.MaxFrames,
            // The picture, the text and the volume of each screen. The blocks further down are those of the vertical.
            screens = new Dictionary<string, object>
            {
                [FrameFormat.Vertical.Name] = Screen(SequenceGeometry.Vertical, SequenceFinishing.VideoPresets, localAudioProfile ?? SequenceAudioDeliveryProfile.Default),
                [FrameFormat.Horizontal.Name] = Screen(SequenceGeometry.Horizontal, SequenceHorizontalPicture.VideoPresets, horizontalAudioProfile ?? SequenceAudioDeliveryProfile.Horizontal)
            },
            original = new { fits = new[] { "fill", "fit" }, backgrounds = new[] { "blur", "black" },
                recording = recording is { } shape ? new { shape.Width, shape.Height, asks = SequenceHorizontalPicture.Asks(shape) } : null },
            personFraming = SequenceHorizontalPerson.Capabilities()
        },
        operations = new Dictionary<string, string[]>
        {
            ["split"] = ["segmentId", "newSegmentId", "atFrame"],
            ["trim"] = ["segmentId", "gap", "fromFrame + toFrame | words"],
            ["extend"] = ["segmentId", "startFrames", "endFrames", "placement"],
            ["move"] = ["segmentId", "atFrame"],
            ["insert"] = ["newSegmentId", "editRevisionId", "atFrame", "placement", "words?"],
            ["delete"] = ["segmentId", "gap"],
            ["add-track"] = ["trackId", "kind", "name"],
            ["route"] = ["segmentId", "kind", "trackId"],
            ["fade"] = ["segmentId", "kind", "inFrames", "outFrames"],
            ["captions"] = ["segmentId", "enabled"],
            ["put-caption"] = ["segmentId", "cueId", "text", "fromFrame + toFrame?"],
            ["fast-fade"] = ["segmentId | null", "fast | null"],
            ["grade-sequence"] = ["settings | null"],
            ["layout-caption"] = ["segmentId", "cueId", "text?", "position?", "clearPosition?"],
            ["delete-caption"] = ["segmentId", "cueId"], ["undo"] = [], ["redo"] = [],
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
            grade = Grading.Capabilities(), gradeMotion = new { maxFrames = SequenceFinishing.MaxGradeFrames },
            // Where a grade goes, and the routes around it. The ones that begin with /api belong to the computer; the others, to the project.
            gradeUse = new
            {
                segment = "finish-video.settings.grade", sequence = "grade-sequence.settings", notInSequence = new[] { "hdr", "log", "lut technical", "mask" }, notAnimated = new[] { "hdr", "log" },
                routes = new { source = "GET color/source", notices = "POST color/notices", tables = "POST color/table", cube = "POST color/cube", mask = "POST revisions/{revisionId}/segments/{segmentId}/color/mask", skinMask = "POST color/skin-mask", luts = "/api/color/luts", styles = "/api/color/styles" },
                // They only propose; accepting is a common finish-video, which comes ready in each answer.
                automatic = new
                {
                    auto = "POST revisions/{revisionId}/color/auto", match = "POST revisions/{revisionId}/color/match", skin = "POST revisions/{revisionId}/color/skin",
                    saves = false, statuses = ColorProposals.Statuses, subjects = ColorProposals.Subjects.Keys, maxSegments = SequenceAssembler.MaxSegments, maxRegions = ColorProposals.MaxRegions,
                    maxBytes = ColorEndpoints.ProposalBytes,
                    // The reference of match and skin may be a saved shot of another project, which is only read.
                    referenceElsewhere = new[] { "projectId", "revisionId", "notLog" },
                    useWhen = "O usuário pediu para corrigir a cor, igualar tomadas ou acertar a pele.",
                    avoidWhen = "Ninguém pediu cor, a cor é de propósito (noite, luz colorida, estilo), a gravação HDR ou Log ainda não foi convertida, ou as tomadas não têm nada em comum."
                },
                lut = new { maxBytes = CubeLut.MaxBytes, maxPoints = CubeLut.Max3D, metadata = new[] { "title", "creator", "license", "authorization", "authorized", "accessedAt", "role", "expects", "produces",
                    "sourceUrl?", "licenseUrl?", "restrictions?" } },
                cubeSizes = new[] { 17, 33, 65, 129 }, style = new { put = new[] { "name", "grade" }, maxName = ColorStyles.MaxName }
            },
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
        var problems = EnvelopeProblems(payload);
        if (problems.Length > 0) throw new ArgumentException($"Pedido de operações inválido. {string.Join(' ', problems)}");
        var envelope = payload.Deserialize<Envelope>(Json)!;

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
            // An operation without «op» has no type to be read into, and the reader says so with another kind of error.
            catch (Exception error) when (error is JsonException or NotSupportedException)
            {
                throw new AssemblyOperationException(i, SequenceTitleMotion.Refusal(envelope.Operations[i]) ?? "Operação desconhecida ou com campos inválidos, repetidos ou ausentes.");
            }
            if (operations.Length != 1 && operations[i] is UndoAssembly or RedoAssembly)
                throw new AssemblyOperationException(i, $"{(operations[i] is UndoAssembly ? "Desfazer" : "Refazer")} precisa ser a única operação do pedido.");
        }
        return new(envelope.Contract, envelope.Version, envelope.RequestId, envelope.ExpectedCurrentRevisionId, envelope.Name, operations);
    }

    /// <summary>What is wrong with the fields around the operations, one sentence for each. Empty means that they can be read.</summary>
    private static string[] EnvelopeProblems(JsonElement payload)
    {
        if (payload.ValueKind != JsonValueKind.Object) return ["Envie um objeto JSON."];
        var given = payload.EnumerateObject().Select(property => property.Name).ToArray();
        return given.GroupBy(name => name).Where(name => name.Count() > 1).Select(name => $"{name.Key}: campo repetido.")
            .Concat(given.Distinct().Where(name => !Fields.ContainsKey(name))
                .Select(name => $"{name}: campo desconhecido. Os campos são {string.Join(", ", Fields.Keys)}."))
            .Concat(Fields.Where(field => !payload.TryGetProperty(field.Key, out var value) || !field.Value.Valid(value))
                .Select(field => $"{field.Key}: {field.Value.Expected}.")).ToArray();
    }

    private static readonly Dictionary<string, (Func<JsonElement, bool> Valid, string Expected)> Fields = new()
    {
        ["contract"] = (value => value.ValueKind == JsonValueKind.String && value.GetString() == Name, $"use «{Name}»"),
        ["version"] = (value => value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out var version) && version == Version, $"use {Version}"),
        ["requestId"] = (IsId, "informe um UUID novo para o pedido"),
        ["expectedCurrentRevisionId"] = (IsId, "informe o UUID da versão atual da sequência"),
        ["name"] = (value => value.ValueKind == JsonValueKind.String && value.GetString() is { Length: <= 120 } name && !string.IsNullOrWhiteSpace(name),
            "informe um nome de até 120 caracteres"),
        ["operations"] = (value => value.ValueKind == JsonValueKind.Array && value.GetArrayLength() is >= 1 and <= SequenceAssembler.MaxOperations,
            $"informe uma lista de 1 a {SequenceAssembler.MaxOperations} operações")
    };

    private static bool IsId(JsonElement value) => value.ValueKind == JsonValueKind.String && value.TryGetGuid(out var id) && id != Guid.Empty;

    private static void RequireUniqueProperties(JsonElement value)
    {
        if (value.ValueKind == JsonValueKind.Object)
        {
            var properties = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in value.EnumerateObject())
            {
                if (!properties.Add(property.Name)) throw new JsonException();
                RequireUniqueProperties(property.Value);
            }
        }
        else if (value.ValueKind == JsonValueKind.Array)
            foreach (var element in value.EnumerateArray()) RequireUniqueProperties(element);
    }

    private sealed record Envelope(string Contract, int Version, Guid RequestId, Guid ExpectedCurrentRevisionId,
        string Name, JsonElement[] Operations);
}
