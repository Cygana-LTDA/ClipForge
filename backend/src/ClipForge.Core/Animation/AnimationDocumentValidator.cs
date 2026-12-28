using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Animation;

/// <summary>
/// Validates <c>clipforge.animation-document</c> text (v2, and v1 for read compatibility) against a
/// context and resolves the composition. Normative rules, codes and suppression:
/// <c>docs/index.html#animacao-validacao</c>. The result must match the TypeScript validator on every
/// fixture in <c>animation/fixtures/</c>.
/// </summary>
public static class AnimationDocumentValidator
{
    /// <summary>Upper bound of the document, in UTF-8 bytes after an optional BOM (2 MiB).</summary>
    public const int MaxDocumentBytes = AnimationStrictJson.MaxBytes;
    public const int MaxLayersPerScene = 32;
    public const int MaxDataSeries = 32;
    public const int MinDataPoints = 2;
    /// <summary>Of a source with <c>origin</c>: the result of a calculation, or a fact of a document, is one number.</summary>
    public const int MinDataPointsWithOrigin = 1;
    public const int MaxSourceNoteLength = 500;
    public const int MaxDataPoints = 2000;
    /// <summary>Reading-speed warning threshold, in visible words per second.</summary>
    public const int MaxReadingWordsPerSecond = 10;

    /// <summary>
    /// Validates the document text. <see cref="AnimationComposition.DocumentSha256"/> is the hash
    /// of the UTF-8 encoding of <paramref name="documentJson"/>; when the revision is identified by
    /// the bytes received, prefer <see cref="Validate(ReadOnlyMemory{byte}, AnimationValidationContext)"/>.
    /// </summary>
    public static AnimationValidationResult Validate(string documentJson, AnimationValidationContext context)
    {
        ArgumentNullException.ThrowIfNull(documentJson);
        var bytes = AnimationStrictJson.TryEncode(documentJson);
        if (bytes is null)
        {
            var sink = new AnimationIssueSink();
            sink.Error(AnimationIssueCodes.JsonInvalid, "", "O texto contém UTF-16 inválido (surrogate isolado).",
                hint: "Salve o documento em UTF-8 válido.");
            return new(false, sink.Items, null);
        }

        return Validate(bytes, context);
    }

    /// <summary>
    /// Validates the document bytes exactly as received; a leading UTF-8 BOM is ignored for
    /// parsing but is part of <see cref="AnimationComposition.DocumentSha256"/>, which is the
    /// SHA-256 of these bytes (the API stores them without reformatting).
    /// </summary>
    public static AnimationValidationResult Validate(ReadOnlyMemory<byte> documentUtf8, AnimationValidationContext context)
    {
        ArgumentNullException.ThrowIfNull(context);
        var sink = new AnimationIssueSink();
        var sha256 = Convert.ToHexStringLower(SHA256.HashData(documentUtf8.Span));
        using var document = AnimationStrictJson.Parse(documentUtf8, sink);
        if (document is null)
        {
            return new(false, sink.Items, null);
        }

        var composition = new AnimationDocumentValidation(context, sink, sha256).Run(document.RootElement);
        var valid = sink.ErrorCount == 0;
        return new(valid, sink.Items, valid ? composition : null);
    }
}

/// <summary>One validation run. Fields hold what later checks depend on, so dependent checks can be suppressed.</summary>
internal sealed partial class AnimationDocumentValidation
{
    private static readonly string[] RootFields = ["contract", "version", "width", "height", "fps", "brand", "destination", "audio", "data", "scenes"];
    private static readonly string[] FirstVersionRootFields = [.. RootFields.Where(field => field != "destination")];
    private static readonly string[] AudioFields = ["narration", "music", "sonify"];
    private static readonly string[] FirstVersionNarrationFields = ["narrationRevisionId", "transcriptRevisionId", "transcriptContentHash"];
    private static readonly string[] NarrationFields = [.. FirstVersionNarrationFields, "captionFixes"];
    private static readonly string[] SeriesFields = ["id", "label", "unit", "curve", "points", "source"];
    private static readonly string[] SourceFields = ["publisher", "title", "url", "accessedAt"];
    private static readonly string[] OriginSourceFields = ["publisher", "title", "origin", "note", "accessedAt"];
    private static readonly string[] Curves = ["linear", "step"];

    private readonly AnimationValidationContext context;
    private readonly AnimationIssueSink sink;
    private readonly AnimationFieldReader reader;
    private readonly string documentSha256;

    /// <summary>Version as written (1 or 2); decides which audio members exist and the composition shape.</summary>
    private int documentVersion = AnimationComposition.CurrentVersion;
    /// <summary>Format as written, or the nearest one when the size is refused, so the other errors still make sense.</summary>
    private FrameFormat format = FrameFormat.Default;
    private string? brandId;
    private AnimationBrand? brand;
    private string? destination;

    private NarrationState narrationState = NarrationState.Absent;
    private AnimationNarrationReference? narrationReference;
    private AnimationNarrationRevision? narrationRevision;
    private TranscriptSnapshot? transcript;

    private readonly List<(string Path, string? Id, AnimationDataSeries? Series)> dataSeries = [];
    private IReadOnlySet<string>? dataIds = new HashSet<string>(StringComparer.Ordinal);

    private AnimationPropEnvironment environment = new();

    public AnimationDocumentValidation(AnimationValidationContext context, AnimationIssueSink sink, string documentSha256)
    {
        this.context = context;
        this.sink = sink;
        reader = new AnimationFieldReader(sink);
        this.documentSha256 = documentSha256;
    }

    /// <summary>Narration with any error makes word-timed scenes unresolvable, without cascading errors.</summary>
    private enum NarrationState
    {
        Absent,
        Error,
        Ok,
    }

    public AnimationComposition? Run(JsonElement root)
    {
        if (root.ValueKind != JsonValueKind.Object)
        {
            reader.TypeError("", "object", root, "A raiz do documento precisa ser um objeto JSON.");
            return null;
        }

        // A wrong contract or version ends validation with a single error: nothing else is meaningful.
        if (!CheckContractAndVersion(root))
        {
            return null;
        }

        reader.CheckUnknown(root, "", documentVersion == AnimationComposition.FirstVersion ? FirstVersionRootFields : RootFields,
            "Remova a propriedade. A API atribui revisionId e a data de criação; o documento não os declara.");
        ReadFormat(root);
        ReadBrand(root);
        if (documentVersion != AnimationComposition.FirstVersion)
        {
            destination = ReadOptionalEnum(root, "destination", "", AnimationComposition.Destinations);
            if (destination == AnimationComposition.Ad && format != FrameFormat.Vertical)
            {
                sink.Error(AnimationIssueCodes.ConstraintSizeUnsupported, "/destination",
                    "destination \"ad\" só existe na vertical: a área livre de anúncio foi medida em telas de celular em pé.",
                    expected: JsonValue.Create(SizeText(FrameFormat.Vertical)), actual: JsonValue.Create(SizeText(format)),
                    hint: "Tire destination do documento horizontal, ou faça o anúncio em 1080 × 1920.");
            }
        }

        ReadAudio(root);
        ReadData(root);

        environment = new AnimationPropEnvironment
        {
            BrandColors = brand?.Colors,
            BrandSurfaces = brand?.Surfaces,
            Assets = context.Assets
                .GroupBy(asset => asset.AssetId)
                .ToDictionary(group => group.Key, group => group.First().Kind),
            DataIds = dataIds,
            DocumentVersion = documentVersion,
        };

        ReadScenes(root);
        CheckSonifyScenes();
        return Resolve();
    }

    private bool CheckContractAndVersion(JsonElement root)
    {
        if (!root.TryGetProperty("contract", out var contract))
        {
            sink.Error(AnimationIssueCodes.SchemaRequired, "/contract", "O campo obrigatório \"contract\" está ausente.",
                expected: JsonValue.Create(AnimationComposition.ContractName),
                hint: $"Comece o documento com \"contract\": \"{AnimationComposition.ContractName}\", \"version\": {AnimationComposition.CurrentVersion}.");
            return false;
        }

        if (!reader.TryString(contract, "/contract", out var contractName))
        {
            return false;
        }

        if (contractName != AnimationComposition.ContractName)
        {
            sink.Error(AnimationIssueCodes.DocumentContractUnsupported, "/contract",
                $"O contrato \"{contractName}\" não é aceito por este validador.",
                expected: JsonValue.Create(AnimationComposition.ContractName), actual: JsonValue.Create(contractName),
                hint: "Documentos do Carrossel em vídeo (clipforge.motion-document) usam outro editor.");
            return false;
        }

        if (!root.TryGetProperty("version", out var version))
        {
            sink.Error(AnimationIssueCodes.SchemaRequired, "/version", "O campo obrigatório \"version\" está ausente.",
                expected: JsonValue.Create(AnimationComposition.CurrentVersion));
            return false;
        }

        if (version.ValueKind != JsonValueKind.Number)
        {
            reader.TypeError("/version", "integer", version, "version precisa ser o número 2 (ou 1, nos documentos antigos).");
            return false;
        }

        // v1 stays readable: revisions saved before v2 validate and render exactly as before.
        var finite = AnimationStrictJson.TryGetFinite(version, out var versionNumber);
        if (!finite || !AnimationComposition.IsSupportedVersion(versionNumber))
        {
            sink.Error(AnimationIssueCodes.DocumentVersionUnsupported, "/version",
                $"A versão {version.GetRawText()} não é suportada; existem as versões 1 e 2.",
                expected: new JsonArray(AnimationComposition.FirstVersion, AnimationComposition.CurrentVersion),
                actual: finite ? JsonValue.Create(versionNumber) : JsonValue.Create(version.GetRawText()),
                hint: "Documentos novos usam a versão 2.");
            return false;
        }

        documentVersion = (int)versionNumber;
        return true;
    }

    private void ReadFormat(JsonElement root)
    {
        var width = ReadFormatField(root, "width");
        var height = ReadFormatField(root, "height");
        var fps = ReadFormatField(root, "fps");
        // The document is in the format with more of its two measures, the vertical when they tie (All starts with it and
        // MaxBy keeps the first), and only the measure that differs is an error. Twin of checkSize in
        // animation/src/validate/document.ts.
        format = AnimationComposition.FormatsOf(documentVersion).MaxBy(item => (width == item.Width ? 1 : 0) + (height == item.Height ? 1 : 0))!;
        CheckFormatField("width", width, format.Width);
        CheckFormatField("height", height, format.Height);
        CheckFormatField("fps", fps, format.Fps);
    }

    /// <summary>The measure as written; null when it is missing or is no integer, which already has its own error.</summary>
    private double? ReadFormatField(JsonElement root, string name) =>
        reader.TryGetRequired(root, name, "", out var element, hint: $"O documento é {AcceptedSizes()}, a 30 fps.") &&
        reader.TryIntegerValue(element, "/" + name, out var value) ? value : null;

    private void CheckFormatField(string name, double? value, int required)
    {
        if (value is { } written && written != required)
        {
            sink.Error(AnimationIssueCodes.DocumentFormatUnsupported, "/" + name,
                $"{name} = {AnimationFieldReader.Num(written)} não é aceito: o documento v{documentVersion} é {AcceptedSizes()}, a 30 fps.",
                expected: JsonValue.Create(required), actual: JsonValue.Create(written),
                hint: "O rascunho menor é uma escala do render, não do documento: mantenha o tamanho cheio e 30.");
        }
    }

    private string AcceptedSizes() => string.Join(" ou ", AnimationComposition.FormatsOf(documentVersion).Select(SizeText));

    private static string SizeText(FrameFormat format) => $"{format.Width} × {format.Height}";

    private void ReadBrand(JsonElement root)
    {
        if (!reader.TryGetRequired(root, "brand", "", out var element, hint: "Use o id de uma marca do manifesto, como \"pixel\".") ||
            !reader.TryText(element, "/brand", 1, AnimationFormats.SlugMaxLength, out var id))
        {
            return;
        }

        if (!AnimationFormats.IsSlug(id))
        {
            sink.Error(AnimationIssueCodes.SchemaFormat, "/brand", $"\"{id}\" não é um slug de marca.",
                actual: JsonValue.Create(id), hint: "Use minúsculas, dígitos e hífens, como \"pixel\".");
            return;
        }

        brandId = id;
        brand = context.Manifest.FindBrand(id);
        if (brand is null)
        {
            sink.Error(AnimationIssueCodes.BrandNotFound, "/brand", $"A marca \"{id}\" não existe no manifesto.",
                expected: AnimationFieldReader.Strings(context.Manifest.Brands.Select(item => item.Id)), actual: JsonValue.Create(id),
                hint: "Use uma das marcas de expected.");
            return;
        }

        // No font fallback: a missing or different font file fails here, before any render.
        foreach (var file in brand.Fonts.DistinctBy(font => font.File))
        {
            var present = context.Fonts.Any(font =>
                string.Equals(font.File, file.File, StringComparison.Ordinal) &&
                string.Equals(font.Sha256, file.Sha256, StringComparison.OrdinalIgnoreCase));
            if (!present)
            {
                sink.Error(AnimationIssueCodes.BrandFontMissing, "/brand",
                    $"A fonte \"{file.Family}\" da marca \"{id}\" não está disponível com o hash do manifesto.",
                    expected: JsonValue.Create(file.Sha256), actual: JsonValue.Create(file.File),
                    hint: "Não há fonte substituta. Restaure o arquivo do kit da marca ou escolha outra marca.");
            }
        }
    }

    private void ReadAudio(JsonElement root)
    {
        if (!root.TryGetProperty("audio", out var audio))
        {
            narrationState = NarrationState.Absent;
            return;
        }

        // From here a malformed audio leaves the narration in error, which makes word-timed scenes
        // unresolvable without errors of their own (they would only repeat the audio error).
        narrationState = NarrationState.Error;
        if (!reader.RequireObject(audio, "/audio", "audio"))
        {
            return;
        }

        if (documentVersion == AnimationComposition.FirstVersion)
        {
            // v1 (read compatibility): audio is exactly { narration }. An unknown sibling (music,
            // sonify) is reported but does not invalidate the narration.
            reader.CheckUnknown(audio, "/audio", ["narration"],
                "Na v1, audio só aceita narration; music e sonify existem a partir da versão 2 do documento.");
            if (!reader.TryGetRequired(audio, "narration", "/audio", out var narration,
                    hint: "Sem narração, remova audio inteiro e use timing por durationFrames."))
            {
                return;
            }

            ReadNarration(narration, "/audio/narration");
            return;
        }

        // v2: narration, music and sonify are all optional and independent; an error in one does not
        // suppress the checks of the others.
        reader.CheckUnknown(audio, "/audio", AudioFields, "audio aceita narration, music e sonify.");
        if (audio.TryGetProperty("narration", out var v2Narration))
        {
            ReadNarration(v2Narration, "/audio/narration");
        }
        else
        {
            narrationState = NarrationState.Absent;
        }

        if (audio.TryGetProperty("music", out var music))
        {
            ReadMusic(music, "/audio/music");
        }

        if (audio.TryGetProperty("sonify", out var sonify))
        {
            ReadSonify(sonify, "/audio/sonify");
        }
    }

    private void ReadNarration(JsonElement narration, string path)
    {
        if (!reader.RequireObject(narration, path, "audio.narration"))
        {
            return;
        }

        var errors = sink.ErrorCount;
        var first = documentVersion == AnimationComposition.FirstVersion;
        reader.CheckUnknown(narration, path, first ? FirstVersionNarrationFields : NarrationFields);
        if (!first)
        {
            ReadCaptionFixes(narration, path);
        }

        var narrationId = ReadUuid(narration, "narrationRevisionId", path);
        var transcriptId = ReadUuid(narration, "transcriptRevisionId", path);
        string? hash = null;
        var hashPath = path + "/transcriptContentHash";
        if (reader.TryGetRequired(narration, "transcriptContentHash", path, out var hashElement) &&
            reader.TryString(hashElement, hashPath, out var hashText))
        {
            if (AnimationFormats.IsSha256(hashText))
            {
                hash = hashText;
            }
            else
            {
                sink.Error(AnimationIssueCodes.SchemaFormat, hashPath, "transcriptContentHash precisa ser SHA-256 em hexadecimal minúsculo.",
                    actual: JsonValue.Create(hashText), hint: "Copie o contentHash da revisão de transcrição (64 caracteres 0-9a-f).");
            }
        }

        if (sink.ErrorCount != errors || narrationId is null || transcriptId is null || hash is null)
        {
            return;
        }

        var narrationGuid = Guid.Parse(narrationId);
        var transcriptGuid = Guid.Parse(transcriptId);
        var revision = context.Narrations.FirstOrDefault(item => item.NarrationRevisionId == narrationGuid);
        if (revision is null)
        {
            sink.Error(AnimationIssueCodes.NarrationNotFound, path + "/narrationRevisionId",
                $"A narração {narrationId} não existe neste projeto.", actual: JsonValue.Create(narrationId),
                hint: "Use o narrationRevisionId de uma revisão de narração do projeto.");
            return;
        }

        // Order (same in the TypeScript validator): not_found, transcript_missing, transcript_mismatch,
        // transcript_not_found, transcript_hash_mismatch, transcript_incompatible. A narration without a
        // transcript of its own audio has no linked id to compare with, so "missing" comes before "mismatch".
        if (revision.TranscriptRevisionId is not { } linkedTranscript)
        {
            sink.Error(AnimationIssueCodes.NarrationTranscriptMissing, path + "/transcriptRevisionId",
                "A narração ainda não tem uma revisão de transcrição do próprio áudio.", actual: JsonValue.Create(transcriptId),
                hint: "Transcreva o WAV da narração (o tempo vem da transcrição do áudio gerado) ou use timing por durationFrames.");
            return;
        }

        if (linkedTranscript != transcriptGuid)
        {
            sink.Error(AnimationIssueCodes.NarrationTranscriptMismatch, path + "/transcriptRevisionId",
                "A transcrição informada não é a vinculada a esta narração.",
                expected: JsonValue.Create(linkedTranscript.ToString("D")), actual: JsonValue.Create(transcriptId),
                hint: "Use o transcriptRevisionId de expected: o tempo vem da transcrição do áudio desta narração.");
            return;
        }

        var revisionTranscript = context.Transcripts.FirstOrDefault(item => item.TranscriptRevisionId == transcriptGuid);
        if (revisionTranscript is null)
        {
            sink.Error(AnimationIssueCodes.NarrationTranscriptNotFound, path + "/transcriptRevisionId",
                $"A revisão de transcrição {transcriptId} não está disponível.", actual: JsonValue.Create(transcriptId),
                hint: "Transcreva o áudio da narração antes de usar timing por palavras.");
            return;
        }

        if (!string.Equals(revisionTranscript.Snapshot.ContentHash, hash, StringComparison.OrdinalIgnoreCase))
        {
            sink.Error(AnimationIssueCodes.NarrationTranscriptHashMismatch, path + "/transcriptContentHash",
                "O hash não é o registrado na revisão de transcrição.",
                expected: JsonValue.Create(revisionTranscript.Snapshot.ContentHash.ToLowerInvariant()), actual: JsonValue.Create(hash),
                hint: "Os índices de palavras só valem para a revisão exata; releia a transcrição e confira os índices.");
            return;
        }

        if (!revisionTranscript.Snapshot.IsWordAnalysisCompatible || revisionTranscript.Snapshot.Words.Count == 0)
        {
            sink.Error(AnimationIssueCodes.NarrationTranscriptIncompatible, path + "/transcriptRevisionId",
                "A transcrição não tem palavras com tempo: " +
                (revisionTranscript.Snapshot.IncompatibilityReason ?? "revisão incompatível com análise por palavra").TrimEnd('.') + ".",
                actual: JsonValue.Create(transcriptId),
                hint: "Gere uma nova transcrição com timestamps por palavra.");
            return;
        }

        narrationState = NarrationState.Ok;
        narrationReference = new(narrationId, transcriptId, hash);
        narrationRevision = revision;
        transcript = revisionTranscript.Snapshot;
        CheckCaptionFixRange();
    }

    private string? ReadUuid(JsonElement obj, string name, string path, string? hint = null)
    {
        var fieldPath = AnimationJsonPointer.Append(path, name);
        if (!reader.TryGetRequired(obj, name, path, out var element, hint) || !reader.TryString(element, fieldPath, out var text))
        {
            return null;
        }

        if (AnimationFormats.IsUuid(text))
        {
            return text;
        }

        sink.Error(AnimationIssueCodes.SchemaFormat, fieldPath, $"\"{text}\" não é um UUID válido e não nulo.",
            actual: JsonValue.Create(text),
            hint: "Use um UUID no formato 8-4-4-4-12 em hexadecimal, diferente de 00000000-0000-0000-0000-000000000000.");
        return null;
    }

    private void ReadData(JsonElement root)
    {
        if (!root.TryGetProperty("data", out var data))
        {
            return;
        }

        if (!reader.RequireArray(data, "/data", "data"))
        {
            // dataRef lookups depend on data[]; a malformed data suppresses them.
            dataIds = null;
            return;
        }

        var count = data.GetArrayLength();
        if (count > AnimationDocumentValidator.MaxDataSeries)
        {
            sink.Error(AnimationIssueCodes.SchemaArrayLength, "/data",
                $"data tem {count} séries; o máximo é {AnimationDocumentValidator.MaxDataSeries}.",
                expected: AnimationFieldReader.Range(0, AnimationDocumentValidator.MaxDataSeries), actual: JsonValue.Create(count));
        }

        var ids = new HashSet<string>(StringComparer.Ordinal);
        var index = 0;
        foreach (var item in data.EnumerateArray())
        {
            var path = AnimationJsonPointer.Append("/data", index++);
            var (id, series) = ReadSeries(item, path);
            // The first occurrence of a repeated id is the one dataRef resolves to.
            if (id is not null && !ids.Add(id))
            {
                sink.Error(AnimationIssueCodes.SchemaDuplicate, path + "/id", $"A série \"{id}\" já foi declarada antes.",
                    actual: JsonValue.Create(id), hint: "Cada série precisa de um id único; renomeie ou remova a repetida.");
            }

            dataSeries.Add((path, id, series));
        }

        dataIds = ids;
    }

    private (string? Id, AnimationDataSeries? Series) ReadSeries(JsonElement item, string path)
    {
        if (!reader.RequireObject(item, path, "A série"))
        {
            return (null, null);
        }

        var errors = sink.ErrorCount;
        reader.CheckUnknown(item, path, SeriesFields);

        string? id = null;
        if (reader.TryGetRequired(item, "id", path, out var idElement) &&
            reader.TryText(idElement, path + "/id", 1, AnimationFormats.SlugMaxLength, out var idText))
        {
            if (AnimationFormats.IsSlug(idText))
            {
                id = idText;
            }
            else
            {
                sink.Error(AnimationIssueCodes.SchemaFormat, path + "/id", $"\"{idText}\" não é um slug.",
                    actual: JsonValue.Create(idText), hint: "Use minúsculas, dígitos e hífens, como \"ocean-heat\".");
            }
        }

        string? label = null;
        if (reader.TryGetRequired(item, "label", path, out var labelElement) &&
            reader.TryText(labelElement, path + "/label", 1, 80, out var labelText))
        {
            label = labelText;
        }

        string? unit = null;
        if (item.TryGetProperty("unit", out var unitElement) && reader.TryText(unitElement, path + "/unit", 0, 24, out var unitText))
        {
            unit = unitText;
        }

        var curve = "linear";
        if (item.TryGetProperty("curve", out var curveElement) && reader.TryString(curveElement, path + "/curve", out var curveText))
        {
            if (Curves.Contains(curveText))
            {
                curve = curveText;
            }
            else
            {
                sink.Error(AnimationIssueCodes.SchemaEnum, path + "/curve", $"A curva \"{curveText}\" não existe.",
                    expected: AnimationFieldReader.Strings(Curves), actual: JsonValue.Create(curveText),
                    hint: "Use \"linear\" (padrão) ou \"step\".");
            }
        }

        var points = ReadPoints(item, path);
        var source = ReadSource(item, path);
        var series = sink.ErrorCount == errors && id is not null && label is not null && points is not null && source is not null
            ? new AnimationDataSeries(id, label, unit, curve, points, source)
            : null;
        return (id, series);
    }

    private List<AnimationDataPoint>? ReadPoints(JsonElement item, string path)
    {
        var pointsPath = path + "/points";
        if (!reader.TryGetRequired(item, "points", path, out var points, hint: "Informe de 2 a 2000 pares [x, y].") ||
            !reader.RequireArray(points, pointsPath, "points"))
        {
            return null;
        }

        var count = points.GetArrayLength();
        var least = HasOrigin(item) ? AnimationDocumentValidator.MinDataPointsWithOrigin : AnimationDocumentValidator.MinDataPoints;
        if (count < least || count > AnimationDocumentValidator.MaxDataPoints)
        {
            sink.Error(AnimationIssueCodes.SchemaArrayLength, pointsPath,
                $"A série tem {count} ponto(s); o aceito é de {least} a {AnimationDocumentValidator.MaxDataPoints}.",
                expected: AnimationFieldReader.Range(least, AnimationDocumentValidator.MaxDataPoints),
                actual: JsonValue.Create(count));
        }

        var result = new List<AnimationDataPoint>(count);
        double? previousX = null;
        var index = 0;
        foreach (var point in points.EnumerateArray())
        {
            var pointPath = AnimationJsonPointer.Append(pointsPath, index++);
            if (!reader.RequireArray(point, pointPath, "O ponto"))
            {
                continue;
            }

            if (point.GetArrayLength() != 2)
            {
                sink.Error(AnimationIssueCodes.SchemaArrayLength, pointPath,
                    $"O ponto tem {point.GetArrayLength()} valor(es); um ponto é o par [x, y].",
                    expected: JsonValue.Create(2), actual: JsonValue.Create(point.GetArrayLength()));
                continue;
            }

            // A malformed point is left out of the x comparison, which uses the previous well-formed point.
            var xOk = reader.TryNumber(point[0], pointPath + "/0", out var x);
            var yOk = reader.TryNumber(point[1], pointPath + "/1", out var y);
            if (!xOk || !yOk)
            {
                continue;
            }

            if (previousX is { } before && x <= before)
            {
                sink.Error(AnimationIssueCodes.DataXNotIncreasing, pointPath + "/0",
                    $"x = {AnimationFieldReader.Num(x)} não é maior que o x do ponto anterior ({AnimationFieldReader.Num(before)}).",
                    expected: new JsonObject { ["greaterThan"] = before }, actual: JsonValue.Create(x),
                    hint: "Ordene os pontos por x crescente e remova x repetidos; o dado nunca é ajustado pelo validador.");
            }

            previousX = x;
            result.Add(new(x, y));
        }

        return result;
    }

    /// <summary>Whether the series says, with a word this version knows, that its source is not a web page.</summary>
    private bool HasOrigin(JsonElement item) =>
        documentVersion != AnimationComposition.FirstVersion &&
        item.TryGetProperty("source", out var source) && source.ValueKind == JsonValueKind.Object &&
        source.TryGetProperty("origin", out var origin) && origin.ValueKind == JsonValueKind.String &&
        AnimationDataSource.Origins.Contains(origin.GetString());

    private AnimationDataSource? ReadSource(JsonElement item, string path)
    {
        var sourcePath = path + "/source";
        if (!reader.TryGetRequired(item, "source", path, out var source,
                hint: "Toda série precisa de fonte: { publisher, url, accessedAt } e title opcional; sem página, { publisher, origin, note, accessedAt }.") ||
            !reader.RequireObject(source, sourcePath, "source"))
        {
            return null;
        }

        var errors = sink.ErrorCount;
        // An unreadable origin leaves nobody knowing which fields it wants: only the origin is an error then.
        var hasOrigin = HasOrigin(item);
        var wrongOrigin = !hasOrigin && documentVersion != AnimationComposition.FirstVersion && source.TryGetProperty("origin", out _);
        reader.CheckUnknown(source, sourcePath, wrongOrigin ? [.. SourceFields, "origin", "note"] : hasOrigin ? OriginSourceFields : SourceFields,
            documentVersion == AnimationComposition.FirstVersion ? null
                : "Página da internet: url. Documento ou conta própria: origin e note, sem url.");
        string? publisher = null;
        if (reader.TryGetRequired(source, "publisher", sourcePath, out var publisherElement, hint: "Informe quem publicou o dado.") &&
            reader.TryText(publisherElement, sourcePath + "/publisher", 1, 120, out var publisherText))
        {
            publisher = publisherText;
        }

        string? title = null;
        if (source.TryGetProperty("title", out var titleElement) &&
            reader.TryText(titleElement, sourcePath + "/title", 0, 200, out var titleText))
        {
            title = titleText;
        }

        string? origin = null;
        string? note = null;
        if (hasOrigin)
        {
            origin = source.GetProperty("origin").GetString();
            if (reader.TryGetRequired(source, "note", sourcePath, out var noteElement,
                    hint: "Diga qual é o documento e onde ele está, ou mostre a conta.") &&
                reader.TryText(noteElement, sourcePath + "/note", 1, AnimationDocumentValidator.MaxSourceNoteLength, out var noteText))
            {
                note = noteText;
            }
        }
        else if (wrongOrigin && reader.TryString(source.GetProperty("origin"), sourcePath + "/origin", out var originText))
        {
            sink.Error(AnimationIssueCodes.SchemaEnum, sourcePath + "/origin", $"A origem \"{originText}\" não existe.",
                expected: AnimationFieldReader.Strings(AnimationDataSource.Origins), actual: JsonValue.Create(originText),
                hint: "Use \"document\" (documento fora da internet) ou \"calculation\" (conta própria); página da internet não leva origin.");
        }

        string? url = null;
        if (!hasOrigin && !wrongOrigin && reader.TryGetRequired(source, "url", sourcePath, out var urlElement) &&
            reader.TryString(urlElement, sourcePath + "/url", out var urlText))
        {
            if (urlText.Length > AnimationFormats.UrlMaxLength)
            {
                sink.Error(AnimationIssueCodes.SchemaStringLength, sourcePath + "/url",
                    $"A URL tem {urlText.Length} caracteres; o máximo é {AnimationFormats.UrlMaxLength}.",
                    expected: AnimationFieldReader.Range(1, AnimationFormats.UrlMaxLength), actual: JsonValue.Create(urlText.Length));
            }
            else if (!AnimationFormats.IsHttpUrl(urlText))
            {
                sink.Error(AnimationIssueCodes.SchemaFormat, sourcePath + "/url", $"\"{urlText}\" não é uma URL http ou https absoluta.",
                    actual: JsonValue.Create(urlText), hint: "Use a URL completa da página da fonte, começando com https://, sem espaços.");
            }
            else
            {
                url = urlText;
            }
        }

        string? accessedAt = null;
        if (reader.TryGetRequired(source, "accessedAt", sourcePath, out var dateElement) &&
            reader.TryString(dateElement, sourcePath + "/accessedAt", out var dateText))
        {
            if (AnimationFormats.IsCalendarDate(dateText))
            {
                accessedAt = dateText;
            }
            else
            {
                sink.Error(AnimationIssueCodes.SchemaFormat, sourcePath + "/accessedAt", $"\"{dateText}\" não é uma data AAAA-MM-DD válida.",
                    actual: JsonValue.Create(dateText), hint: "Use a data de acesso no formato 2026-12-10; o dia precisa existir no calendário.");
            }
        }

        return sink.ErrorCount == errors && publisher is not null && (url ?? note) is not null && accessedAt is not null
            ? new(publisher, title, url, accessedAt, origin, note)
            : null;
    }
}
