using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SequenceReviewRequest(
    [property: JsonRequired] string Schema, [property: JsonRequired] int Version,
    [property: JsonRequired] Guid RequestId, [property: JsonRequired] string Mode,
    long? StartFrame, long? EndFrame, int? BoardCount, string? TrackId, string? ItemId, Guid? ReferenceRevisionId,
    SequenceReelsProfile? TextProfile = null, SequenceReframeRegion? ReframeRegion = null,
    SequenceAudioLevelRequest? AudioLevel = null, SequencePauseRequest? Pause = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? FollowPerson = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] PersonFramingOptions? PersonFraming = null)
{
    public const string Contract = "clipforge.sequence-review";
    public const int MaxPreviewFrames = 900;
    public const int MaxBoardFrames = 12;
    internal const string TextLegibilityMode = "text-legibility";
    internal const string ReframingMode = "reframing";
    internal const string AudioRecoveryMode = "audio-recovery";
    internal const string AudioLevelMode = "audio-level";
    internal const string PauseMode = "pause-cut";
    internal const string VoiceComparisonMode = "voice-comparison";
    internal static readonly string[] Modes = [.. SequenceReviewUses.All.Select(uses => uses.Mode)];
    internal static readonly JsonSerializerOptions RequestJson = new(JsonSerializerDefaults.Web)
    {
        AllowDuplicateProperties = false,
        NumberHandling = JsonNumberHandling.Strict
    };

    internal static SequenceReviewRequest Parse(JsonElement input)
    {
        try { return input.Deserialize<SequenceReviewRequest>(RequestJson) ?? throw new JsonException(); }
        catch (JsonException error)
        {
            // The path is of the request itself, and is empty for a missing or repeated field.
            var field = error.Path is { Length: > 2 } path && path.StartsWith("$.", StringComparison.Ordinal) ? path[2..] : null;
            throw new ArgumentException(field is null ? ApiError.WhatIsWrong(error) ?? "O pedido de revisão tem campos inválidos ou repetidos."
                : $"O pedido de revisão tem campos inválidos ou repetidos. Confira «{field}».");
        }
    }

    internal SequenceReviewSpec Resolve(SequenceDocument document, long? referenceLength, SequenceAudioDeliveryProfile? localProfile = null)
    {
        if (Schema != Contract || Version != 1 || RequestId == Guid.Empty)
            throw new ArgumentException("Informe clipforge.sequence-review v1 e um requestId válido.");
        if (!Modes.Contains(Mode, StringComparer.Ordinal))
            throw new ArgumentException("Modo de revisão desconhecido.");
        if (Mode == "export" && SequenceHorizontal.TooLong(document.Format, document.DurationFrames) is { } tooLong) throw new ArgumentException(tooLong);
        if ((Mode == AudioLevelMode) != (AudioLevel is not null) || (Mode == PauseMode) != (Pause is not null))
            throw new ArgumentException("Informe os parâmetros de áudio correspondentes ao modo de revisão.");
        // The loudness chosen with the clip (docs/index.html#montagem-clipe) comes before the machine's own profile. It only fills
        // an omitted profile, so a request that sends one still says everything.
        var audioLevel = AudioLevel is { Profile: null } && document.Assembly?.Loudness is { } chosen
            ? (AudioLevel with { Limiter = AudioLevel.Limiter || chosen.Limiter && AudioLevel.Adjustment == "normalize" })
                .Resolve(new(chosen.TargetLufs, chosen.ToleranceLufs, chosen.MaxTruePeakDbtp))
            : AudioLevel?.Resolve(localProfile ?? SequenceAudioDeliveryProfile.For(document.Format));
        Pause?.Validate();
        if (Mode == PauseMode && (StartFrame is not null || EndFrame is not null))
            throw new ArgumentException("A janela de escuta é definida pelas bordas da pausa.");
        if (TextProfile is not null && Mode != TextLegibilityMode)
            throw new ArgumentException("O perfil de texto só se aplica à revisão de legibilidade.");
        var profile = Mode == TextLegibilityMode ? TextProfile ?? SequenceReelsProfile.For(document.Geometry) : null;
        profile?.Validate(document.Geometry);
        if (ReframeRegion is not null && (Mode is not (ReframingMode or SequenceMaskReview.FollowMode) || ItemId is null || !ReframeRegion.IsValid))
            throw new ArgumentException("Uma região de interesse válida exige o modo reenquadramento ou seguir rosto (mask-follow) e um item de vídeo.");
        if (FollowPerson == true && Mode != ReframingMode)
            throw new ArgumentException("Seguir a pessoa exige o modo reenquadramento.");
        var framing = SequenceHorizontalPerson.Require(document.Format, Mode == ReframingMode, FollowPerson == true, PersonFraming);
        if (document.DurationFrames <= 0)
            throw new SequenceMediaException("A sequência vazia não tem quadros para revisar.");
        if ((Mode != "comparison" && ReferenceRevisionId is not null) || ReferenceRevisionId == Guid.Empty)
            throw new ArgumentException("Escolha uma revisão de referência somente para a comparação.");
        if ((Mode != "board" && BoardCount is not null) || BoardCount is < 2 or > MaxBoardFrames)
            throw new ArgumentException("A prancha aceita de 2 a 12 quadros.");
        if (ItemId is not null && TrackId is null)
            throw new ArgumentException("Informe a faixa do item isolado.");
        if (TrackId is not null)
        {
            if (Mode is "export" or "qc" or "comparison" or "perception" or TextLegibilityMode or AudioLevelMode or PauseMode)
                throw new ArgumentException("O modo selecionado usa a composição inteira.");
            var track = document.Tracks.SingleOrDefault(t => t.Id == TrackId)
                ?? throw new ArgumentException("A faixa isolada não pertence à revisão.");
            if (ItemId is not null && !track.Items.Any(item => item.Id == ItemId))
                throw new ArgumentException("O item isolado não pertence à faixa.");
            if (Mode is ("audio" or AudioRecoveryMode or VoiceComparisonMode) && track.Kind != "audio" &&
                !(Mode == "audio" && track.Kind == SequenceMusic.TrackKind))
                throw new ArgumentException("Selecione a mixagem ou uma faixa de áudio.");
            if (Mode == ReframingMode && (track.Kind != "video" || track.Id == SequenceBroll.TrackId))
                throw new ArgumentException("Selecione um item ou uma faixa de vídeo do original para o reenquadramento.");
        }
        var alone = Mode == SequenceColorPreview.SourceMode || SequenceMaskReview.Is(Mode) ? document.Tracks.Where(track => track.Id == TrackId && track.Kind == "video" && track.Id != SequenceBroll.TrackId)
            .SelectMany(track => track.Items).SingleOrDefault(item => item.Id == ItemId && item.Source is not null)
            ?? throw new ArgumentException(Mode == SequenceColorPreview.SourceMode ? "Selecione um item de vídeo do original para a prévia de cor." : "Selecione um item de vídeo do original para a máscara de cor.") : null;
        if (Mode == "export" && (StartFrame is not null || EndFrame is not null))
            throw new ArgumentException("A exportação usa a sequência inteira.");
        var start = StartFrame ?? alone?.Start ?? 0;
        var duration = alone?.End ?? Math.Min(document.DurationFrames, referenceLength ?? long.MaxValue);
        if (start < alone?.Start) throw new ArgumentException("A janela começa antes do trecho.");
        if (start < 0 || start >= duration)
            throw new ArgumentException("O quadro inicial está fora da janela disponível.");
        if (Mode is ("frame" or "comparison") && EndFrame is not null)
            throw new ArgumentException("Informe apenas o quadro inicial para uma imagem.");
        var limited = Mode is "audio" or "segment" or "perception" or AudioRecoveryMode or TextLegibilityMode or ReframingMode or AudioLevelMode or
            VoiceComparisonMode or SequenceColorPreview.SourceMode;
        var end = Mode switch
        {
            "frame" or "comparison" => start + 1,
            _ when limited => EndFrame ?? start + Math.Min(duration - start, MaxPreviewFrames),
            _ => EndFrame ?? duration
        };
        if (end <= start || end > duration)
            throw new ArgumentException("O fim exclusivo deve ficar depois do início e dentro da revisão.");
        if (limited && end - start > MaxPreviewFrames)
            throw new ArgumentException("Este modo de revisão aceita até 900 quadros por pedido.");
        if (Mode == SequenceMaskReview.FollowMode && end - start > GradeMasks.MaxMovingFrames)
            throw new ArgumentException($"Seguir o rosto aceita até {GradeMasks.MaxMovingFrames / 1800} minutos por pedido, que é o que uma janela pode se mover. Divida o trecho ou informe startFrame e endFrame.");
        if (Mode == VoiceComparisonMode && !new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>())
                .Voices(start, end, TrackId, ItemId).Any())
            throw new ArgumentException("Nenhum som desta janela tem tratamento de voz. Ligue o tratamento em um trecho ou na faixa antes de comparar.");
        var count = (int)Math.Min(end - start, BoardCount ?? 6);
        var frames = Mode == "board" && count > 1
            ? Enumerable.Range(0, count).Select(index => start + index * (end - start - 1) / (count - 1)).ToArray()
            : Mode is "board" or "frame" or "comparison" ? [start] : Array.Empty<long>();
        return new(Mode, start, end, frames, TrackId, ItemId, ReferenceRevisionId, profile, ReframeRegion, audioLevel, Pause, FollowPerson == true ? true : null, framing);
    }
}

/// <summary>
/// What one mode of review uses, said only here (docs/index.html#api-revisao-sequencia). From it come the modes a request may ask for, what
/// the job prepares, the label that says whether a kept result still serves, and what the estimates of time and memory take the mode for. A mode
/// without a row is refused, and a row that leaves a question out does not compile. Changing any answer but <c>Weighed</c> changes the label of
/// what was already made in that mode, which is then made again.
/// </summary>
/// <param name="Recipe">How the result is made. Its number goes up when the same document would give another result.</param>
/// <param name="Picture">Draws the composition: images, graphics, colour, masks and the person, of both versions in a comparison. The modes that read
/// one segment of the original do have a picture, but nothing of the composition is read for it.</param>
/// <param name="Voice">Renders the sound of the document, with the treatment of the voice.</param>
/// <param name="Music">Has the music in its sound. The ones that look for problems in the voice go without it.</param>
/// <param name="Reference">Shows another version beside this one.</param>
/// <param name="Detector">Looks for faces and people in the original.</param>
/// <param name="Person">Cuts the person out even when no grade asks for it.</param>
/// <param name="Measure">A measure of the report that the recipe does not say, because it is shared with a mode whose result did not change.</param>
/// <param name="Weighed"><see cref="SequenceReviewMemory"/> calculates the memory it takes. The others reserve the row of their kind.</param>
internal sealed record SequenceReviewUses(string Mode, string Recipe, bool Picture, bool Voice, bool Music, bool Reference, bool Detector, bool Person, string? Measure, bool Weighed)
{
    // The order is the one the contract shows.
    internal static readonly SequenceReviewUses[] All =
    [
        new("frame", SequenceReviewRenderer.Recipe, Picture: true, Voice: false, Music: false, Reference: false, Detector: false, Person: false, Measure: null, Weighed: true),
        new("segment", SequenceReviewRenderer.Recipe, Picture: true, Voice: true, Music: true, Reference: false, Detector: false, Person: false, Measure: null, Weighed: true),
        new("board", SequenceReviewRenderer.Recipe, Picture: true, Voice: false, Music: false, Reference: false, Detector: false, Person: false, Measure: null, Weighed: true),
        new("audio", SequenceReviewRenderer.Recipe, Picture: false, Voice: true, Music: true, Reference: false, Detector: false, Person: false, Measure: null, Weighed: false),
        new("comparison", SequenceReviewRenderer.Recipe, Picture: true, Voice: false, Music: false, Reference: true, Detector: false, Person: false, Measure: null, Weighed: true),
        new("qc", SequenceReviewRenderer.Recipe, Picture: true, Voice: true, Music: true, Reference: false, Detector: false, Person: false, SequenceCaptionContrast.Recipe, Weighed: true),
        new("export", SequenceReviewRenderer.Recipe, Picture: true, Voice: true, Music: true, Reference: false, Detector: false, Person: false, Measure: null, Weighed: true),
        new("perception", SequenceReviewRenderer.PerceptionRecipe, Picture: true, Voice: true, Music: false, Reference: false, Detector: false, Person: false, Measure: null, Weighed: false),
        new(SequenceReviewRequest.AudioRecoveryMode, SequenceReviewRenderer.AudioRecoveryRecipe, Picture: false, Voice: true, Music: false, Reference: false, Detector: false, Person: false, Measure: null, Weighed: false),
        new(SequenceReviewRequest.TextLegibilityMode, SequenceReviewRenderer.TextLegibilityRecipe, Picture: false, Voice: false, Music: false, Reference: false, Detector: false, Person: false, Measure: null, Weighed: false),
        new(SequenceReviewRequest.ReframingMode, SequenceReviewRenderer.ReframingRecipe, Picture: true, Voice: false, Music: false, Reference: false, Detector: true, Person: false, Measure: null, Weighed: false),
        // Reads the exported file, whose own label already says the treatment of the voice. The music counts because it changes how the adjusted copy is encoded.
        new(SequenceReviewRequest.AudioLevelMode, SequenceReviewRenderer.AudioLevelRecipe, Picture: false, Voice: false, Music: true, Reference: false, Detector: false, Person: false, Measure: null, Weighed: false),
        new(SequenceReviewRequest.PauseMode, SequencePause.Recipe, Picture: false, Voice: true, Music: true, Reference: false, Detector: false, Person: false, Measure: null, Weighed: false),
        new(SequenceReviewRequest.VoiceComparisonMode, SequenceReviewRenderer.VoiceComparisonRecipe, Picture: false, Voice: true, Music: false, Reference: false, Detector: false, Person: false, Measure: null, Weighed: false),
        new(SequenceColorPreview.SourceMode, SequenceColorPreview.SourceRecipe, Picture: false, Voice: false, Music: false, Reference: false, Detector: false, Person: false, Measure: null, Weighed: true),
        new(SequenceMaskReview.FollowMode, SequenceMaskReview.FollowRecipe, Picture: false, Voice: false, Music: false, Reference: false, Detector: true, Person: false, Measure: null, Weighed: false),
        new(SequenceMaskReview.PersonMode, SequenceMaskReview.PersonReportRecipe, Picture: false, Voice: false, Music: false, Reference: false, Detector: false, Person: true, Measure: null, Weighed: true),
    ];

    /// <summary>Works on the sound alone, of the document or of the exported file.</summary>
    internal bool SoundOnly => !Picture && (Voice || Music);

    /// <summary>Null for a mode that this version does not know, as in a job kept by another one.</summary>
    internal static SequenceReviewUses? Find(string mode) => All.SingleOrDefault(uses => uses.Mode == mode);
    internal static SequenceReviewUses Of(string mode) => Find(mode) ?? throw new ArgumentException("Modo de revisão desconhecido.");
}

public sealed record SequenceReviewSpec(string Mode, long StartFrame, long EndFrame, IReadOnlyList<long> Frames,
    string? TrackId, string? ItemId, Guid? ReferenceRevisionId,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequenceReelsProfile? TextProfile = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequenceReframeRegion? ReframeRegion = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequenceAudioLevelSpec? AudioLevel = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequencePauseRequest? Pause = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? FollowPerson = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] PersonFramingOptions? PersonFraming = null);

public sealed record SequenceReviewInputs(string Recipe, string RevisionSha256, string SourceSha256,
    IReadOnlyList<SequenceDependency> Cuts, IReadOnlyList<SequenceDependency> Transcripts,
    string? ReferenceSha256, string ToolsSha256, string? FontsSha256,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? ReferenceArtifactSha256 = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<SequenceVisualDependency>? VisualAssets = null);
public sealed record SequenceDependency(Guid Id, string Sha256);
public sealed record SequenceVisualDependency(string Id, string Sha256);
public sealed record SequenceReviewArtifact(string Name, string ContentType, long Bytes, string Sha256);
public sealed record SequenceReviewReceipt(string Schema, int Version, Guid ProjectId, Guid RevisionId, Guid OwnerJobId,
    string Signature, SequenceReviewInputs Inputs, SequenceReviewSpec Spec, SequenceReviewArtifact Artifact);
public sealed record SequenceReviewJob(Guid Id, Guid RevisionId, string Status, int Progress, string? Error,
    SequenceReviewSpec Spec, SequenceReviewReceipt? Result, bool Reused, string? CacheStatus);

internal static class SequenceReviewJson
{
    internal static readonly JsonSerializerOptions Options = new(JsonSerializerDefaults.Web);
    internal static string Write<T>(T value) => JsonSerializer.Serialize(value, Options);
    internal static T Read<T>(string value) =>
        JsonSerializer.Deserialize<T>(value, Options) ?? throw new InvalidDataException("Registro de revisão de mídia inválido.");
}
