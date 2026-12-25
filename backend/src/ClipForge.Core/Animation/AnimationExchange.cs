using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>
/// Versioned exchange with GPT/Claude (F6, <c>docs/index.html#animacao-intercambio</c>): the API exports a
/// <c>clipforge.animation-package</c> and the author answers with a <c>clipforge.animation-import</c> that carries only
/// a <c>clipforge.animation-document</c> (its <c>data[]</c> holds the series with their sources) and the
/// <see cref="AnimationImportBasis"/> copied unchanged from the package. There is no runtime AI call: the file is the
/// boundary.
/// </summary>
public static class AnimationExchangeContracts
{
    public const string PackageContract = "clipforge.animation-package";
    public const int PackageVersion = 1;
    public const string ImportContract = "clipforge.animation-import";
    public const int ImportVersion = 1;

    /// <summary>
    /// The envelope adds <c>contract</c>, <c>version</c> and <c>basis</c> around a document of up to 2 MiB; 64 KiB of
    /// headroom keeps the largest valid document importable. The document itself is still limited by its own contract.
    /// </summary>
    public const int MaxImportBytes = AnimationStrictJson.MaxBytes + 64 * 1024;
}

/// <summary>Stable codes of the import envelope and of its basis checks (document issues keep their own codes).</summary>
public static class AnimationImportCodes
{
    public const string ContractUnsupported = "import.contract_unsupported";
    public const string VersionUnsupported = "import.version_unsupported";
    /// <summary><c>basis.projectId</c> names another project: the file was exported for a different piece.</summary>
    public const string ProjectMismatch = "import.project_mismatch";
    /// <summary>The project's current revision moved since the export (409: export a new package).</summary>
    public const string RevisionStale = "import.revision_stale";
    /// <summary>The manifest was rebuilt since the export: the catalog the author read may differ (409).</summary>
    public const string ManifestChanged = "import.manifest_changed";
    /// <summary><c>document.brand</c> differs from <c>basis.brand</c>, the brand whose guide the package carried.</summary>
    public const string BrandMismatch = "import.brand_mismatch";
    /// <summary>
    /// <c>document.audio.narration</c> differs from <c>basis.narration</c>: the words the author timed against belong
    /// to another narration or transcript revision (or the package had none).
    /// </summary>
    public const string NarrationMismatch = "import.narration_mismatch";
    /// <summary><c>document.width</c> × <c>height</c> is another video format than the project's, which never changes.</summary>
    public const string FormatMismatch = "import.format_mismatch";
}

/// <summary>The narration and the immutable transcript revision whose word indexes the package exported.</summary>
public sealed record AnimationImportNarration(Guid NarrationRevisionId, Guid TranscriptRevisionId, string TranscriptContentHash);

/// <summary>
/// What a package was built from. The import must carry it unchanged; the API compares it with the project's state
/// before anything is written, so a document authored against another project, revision, catalog, brand or
/// transcript is refused instead of being stored.
/// </summary>
public sealed record AnimationImportBasis(
    Guid ProjectId,
    Guid? ExpectedCurrentRevisionId,
    string ManifestSha256,
    string Brand,
    AnimationImportNarration? Narration);

/// <summary>
/// A parsed import. <see cref="Document"/> is the exact UTF-8 text of the <c>document</c> member as written in the
/// file: it becomes the revision bytes, so <see cref="DocumentSha256"/> is the future <c>documentSha256</c>.
/// <see cref="ImportSha256"/> (SHA-256 of the whole file as received) identifies the request for idempotency.
/// </summary>
public sealed record AnimationImportEnvelope(
    AnimationImportBasis Basis,
    byte[] Document,
    string DocumentSha256,
    string ImportSha256,
    AnimationDeclaredAudio Declared);

/// <summary>
/// The brand, narration and video format the document declares, read leniently (null when absent, of the wrong type or a
/// size of no format) only to compare them with the basis and the project; the document validator reports malformed values with their own codes.
/// </summary>
public sealed record AnimationDeclaredAudio(
    string? Brand,
    bool HasAudio,
    bool HasNarration,
    string? NarrationRevisionId,
    string? TranscriptRevisionId,
    string? TranscriptContentHash,
    FrameFormat? Format = null);

/// <summary>
/// The project's state the import is compared with, read by the API at import time. <see cref="Format"/> is null while
/// no revision settled it: the first document may then be of either.
/// </summary>
public sealed record AnimationImportExpectation(Guid ProjectId, Guid? CurrentRevisionId, string ManifestSha256, FrameFormat? Format = null);

public sealed record AnimationImportParseResult(bool Valid, IReadOnlyList<AnimationIssue> Issues, AnimationImportEnvelope? Envelope);

/// <summary>
/// Result of <see cref="AnimationImport.Validate"/>: basis and document issues together (document paths prefixed with
/// <c>/document</c>). <see cref="Document"/> is the document validation alone, as <c>POST /revisions</c> would store it
/// (its warnings keep their document paths). <see cref="Composition"/> exists only when <see cref="Valid"/>.
/// </summary>
public sealed record AnimationImportResult(bool Valid, IReadOnlyList<AnimationIssue> Issues, AnimationValidationResult Document)
{
    public AnimationComposition? Composition => Valid ? Document.Composition : null;

    /// <summary>True when the only way out is a new package (the project or the catalog moved): the API answers 409.</summary>
    public bool Stale => Issues.Any(issue => issue.IsError && issue.Code is AnimationImportCodes.RevisionStale or AnimationImportCodes.ManifestChanged);
}

/// <summary>
/// Parses and checks <c>clipforge.animation-import</c> v1. Pure: the API supplies the project's state and the same
/// <see cref="AnimationValidationContext"/> it uses to save a revision, so an import is admitted by exactly the rules
/// of <c>POST /revisions</c> plus the basis checks. Nothing is repaired.
/// </summary>
public static class AnimationImport
{
    private static readonly string[] RootFields = ["contract", "version", "basis", "document"];
    private static readonly string[] BasisFields = ["projectId", "expectedCurrentRevisionId", "manifestSha256", "brand", "narration"];
    private static readonly string[] NarrationFields = ["narrationRevisionId", "transcriptRevisionId", "transcriptContentHash"];

    /// <summary>
    /// Reads the envelope. A wrong contract or version ends with one error; otherwise every envelope problem is
    /// reported at once. The document member is only required to be an object here: its content is the document
    /// validator's job.
    /// </summary>
    public static AnimationImportParseResult Parse(ReadOnlyMemory<byte> importUtf8)
    {
        var sink = new AnimationIssueSink();
        var reader = new AnimationFieldReader(sink);
        var importSha = Convert.ToHexStringLower(SHA256.HashData(importUtf8.Span));
        using var parsed = AnimationStrictJson.Parse(importUtf8, sink, AnimationExchangeContracts.MaxImportBytes);
        if (parsed is null) return new(false, sink.Items, null);
        var root = parsed.RootElement;
        if (!reader.RequireObject(root, "", "A raiz da importação")) return new(false, sink.Items, null);
        if (!CheckContract(root, sink, reader)) return new(false, sink.Items, null);

        reader.CheckUnknown(root, "", RootFields,
            "Remova a propriedade. A importação tem só contract, version, basis (copiado do pacote) e document.");
        AnimationImportBasis? basis = null;
        if (reader.TryGetRequired(root, "basis", "", out var basisElement, hint: "Copie basis do pacote sem alterar."))
            basis = ReadBasis(basisElement, reader);

        byte[]? document = null;
        AnimationDeclaredAudio? declared = null;
        if (reader.TryGetRequired(root, "document", "", out var documentElement,
                hint: "Ponha o clipforge.animation-document em document.") &&
            reader.RequireObject(documentElement, "/document", "document"))
        {
            // The raw text of the member, byte for byte: the revision keeps the author's formatting, as POST /revisions does.
            document = Encoding.UTF8.GetBytes(documentElement.GetRawText());
            declared = ReadDeclared(documentElement);
        }

        if (sink.ErrorCount > 0 || basis is null || document is null || declared is null) return new(false, sink.Items, null);
        var envelope = new AnimationImportEnvelope(basis, document, Convert.ToHexStringLower(SHA256.HashData(document)), importSha, declared);
        return new(true, sink.Items, envelope);
    }

    /// <summary>
    /// Compares the basis with the project and the document, then validates the document with
    /// <paramref name="context"/> (built for <see cref="AnimationImportEnvelope.Document"/>, with the project's assets).
    /// Basis and document problems are independent, so all of them are reported together.
    /// </summary>
    public static AnimationImportResult Validate(AnimationImportEnvelope envelope, AnimationImportExpectation expected,
        AnimationValidationContext context)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ArgumentNullException.ThrowIfNull(expected);
        ArgumentNullException.ThrowIfNull(context);
        var sink = new AnimationIssueSink();
        CheckBasis(envelope.Basis, expected, sink);
        CheckDeclared(envelope.Basis, envelope.Declared, sink);
        CheckFormat(expected.Format, envelope.Declared.Format, sink);
        var document = AnimationDocumentValidator.Validate(envelope.Document, context);
        var issues = sink.Items.Concat(document.Issues.Select(issue => issue with { Path = "/document" + issue.Path })).ToArray();
        var valid = sink.ErrorCount == 0 && document.Valid;
        return new(valid, issues, document);
    }

    private static bool CheckContract(JsonElement root, AnimationIssueSink sink, AnimationFieldReader reader)
    {
        if (!reader.TryGetRequired(root, "contract", "", out var contract,
                hint: $"Comece com \"contract\": \"{AnimationExchangeContracts.ImportContract}\", \"version\": {AnimationExchangeContracts.ImportVersion}.") ||
            !reader.TryString(contract, "/contract", out var name))
            return false;
        if (name != AnimationExchangeContracts.ImportContract)
        {
            sink.Error(AnimationImportCodes.ContractUnsupported, "/contract", $"O contrato \"{name}\" não é uma importação de animação.",
                expected: JsonValue.Create(AnimationExchangeContracts.ImportContract), actual: JsonValue.Create(name),
                hint: name == AnimationComposition.ContractName
                    ? "Envolva o documento: { contract, version, basis (do pacote), document }. Para gravar um documento cru, use POST …/revisions."
                    : "Responda ao pacote clipforge.animation-package com clipforge.animation-import v1.");
            return false;
        }
        if (!reader.TryGetRequired(root, "version", "", out var version)) return false;
        if (version.ValueKind != JsonValueKind.Number || !AnimationStrictJson.TryGetFinite(version, out var number) ||
            number != AnimationExchangeContracts.ImportVersion)
        {
            sink.Error(AnimationImportCodes.VersionUnsupported, "/version", $"A versão {version.GetRawText()} da importação não é suportada.",
                expected: JsonValue.Create(AnimationExchangeContracts.ImportVersion), actual: JsonValue.Create(version.GetRawText()),
                hint: "Use version 1, a versão pedida por expectedImport no pacote.");
            return false;
        }
        return true;
    }

    private static AnimationImportBasis? ReadBasis(JsonElement basis, AnimationFieldReader reader)
    {
        const string path = "/basis";
        if (!reader.RequireObject(basis, path, "basis")) return null;
        var errors = reader.Sink.ErrorCount;
        reader.CheckUnknown(basis, path, BasisFields, "basis vem pronto no pacote: copie sem acrescentar campos.");
        var project = RequiredUuid(basis, "projectId", path, reader);
        Guid? expected = null;
        if (reader.TryGetRequired(basis, "expectedCurrentRevisionId", path, out var expectedElement,
                hint: "Copie do pacote; null quando o projeto ainda não tinha revisão.") &&
            expectedElement.ValueKind != JsonValueKind.Null)
            expected = Uuid(expectedElement, path + "/expectedCurrentRevisionId", reader);
        var manifest = RequiredSha(basis, "manifestSha256", path, reader);
        string? brand = null;
        if (reader.TryGetRequired(basis, "brand", path, out var brandElement) && reader.TryString(brandElement, path + "/brand", out var brandText))
        {
            if (AnimationFormats.IsSlug(brandText) && brandText.Length <= AnimationFormats.SlugMaxLength) brand = brandText;
            else FormatError(reader, path + "/brand", "brand precisa ser o slug da marca do pacote.");
        }
        AnimationImportNarration? narration = null;
        if (reader.TryGetRequired(basis, "narration", path, out var narrationElement, hint: "Copie do pacote; null quando o pacote não tinha narração.") &&
            narrationElement.ValueKind != JsonValueKind.Null && reader.RequireObject(narrationElement, path + "/narration", "basis.narration"))
        {
            var narrationPath = path + "/narration";
            reader.CheckUnknown(narrationElement, narrationPath, NarrationFields);
            var narrationId = RequiredUuid(narrationElement, "narrationRevisionId", narrationPath, reader);
            var transcriptId = RequiredUuid(narrationElement, "transcriptRevisionId", narrationPath, reader);
            var hash = RequiredSha(narrationElement, "transcriptContentHash", narrationPath, reader);
            if (narrationId is { } n && transcriptId is { } t && hash is not null) narration = new(n, t, hash);
        }
        return reader.Sink.ErrorCount == errors && project is { } projectId && manifest is not null && brand is not null
            ? new(projectId, expected, manifest, brand, narration)
            : null;
    }

    private static AnimationDeclaredAudio ReadDeclared(JsonElement document)
    {
        static string? Text(JsonElement parent, string name) =>
            parent.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String ? value.GetString() : null;
        // As a double: the document validator takes 1080.0 as 1080.
        static int? Number(JsonElement parent, string name) =>
            parent.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out var number) &&
            number == (int)number ? (int)number : null;
        var brand = Text(document, "brand");
        var format = Number(document, "width") is { } width && Number(document, "height") is { } height ? FrameFormat.ForSize(width, height) : null;
        var hasAudio = document.TryGetProperty("audio", out var audio) && audio.ValueKind == JsonValueKind.Object;
        if (!hasAudio || !audio.TryGetProperty("narration", out var narration))
            return new(brand, hasAudio, false, null, null, null, format);
        return narration.ValueKind == JsonValueKind.Object
            ? new(brand, true, true, Text(narration, "narrationRevisionId"), Text(narration, "transcriptRevisionId"), Text(narration, "transcriptContentHash"), format)
            : new(brand, true, true, null, null, null, format);
    }

    private static void CheckBasis(AnimationImportBasis basis, AnimationImportExpectation expected, AnimationIssueSink sink)
    {
        if (basis.ProjectId != expected.ProjectId)
            sink.Error(AnimationImportCodes.ProjectMismatch, "/basis/projectId", "O pacote foi exportado para outro projeto de animação.",
                expected: JsonValue.Create(expected.ProjectId.ToString("D")), actual: JsonValue.Create(basis.ProjectId.ToString("D")),
                hint: "Importe no projeto de basis.projectId ou exporte o pacote deste projeto.");
        if (basis.ExpectedCurrentRevisionId != expected.CurrentRevisionId)
            sink.Error(AnimationImportCodes.RevisionStale, "/basis/expectedCurrentRevisionId",
                "A revisão atual do projeto mudou depois da exportação do pacote.",
                expected: expected.CurrentRevisionId is { } current ? JsonValue.Create(current.ToString("D")) : null,
                actual: basis.ExpectedCurrentRevisionId is { } declared ? JsonValue.Create(declared.ToString("D")) : null,
                hint: "Exporte um pacote novo (ele traz a revisão atual) e refaça o documento a partir dela.");
        if (basis.ManifestSha256 != expected.ManifestSha256)
            sink.Error(AnimationImportCodes.ManifestChanged, "/basis/manifestSha256",
                "O manifesto de templates e elementos mudou depois da exportação do pacote.",
                expected: JsonValue.Create(expected.ManifestSha256), actual: JsonValue.Create(basis.ManifestSha256),
                hint: "Exporte um pacote novo: o catálogo que o autor leu pode não ser mais o atual.");
    }

    /// <summary>Why a document of another format is refused; the same words for a saved revision and for an import.</summary>
    public static string FixedFormatMessage(FrameFormat project, FrameFormat document)
    {
        static string Name(FrameFormat format) => $"{format.Name} ({format.Width} × {format.Height})";
        return $"Esta animação é {Name(project)} e o documento está em {Name(document)}. O formato não muda depois da primeira revisão: para o outro, crie uma nova animação.";
    }

    private static void CheckFormat(FrameFormat? project, FrameFormat? document, AnimationIssueSink sink)
    {
        if (project is null || document is null || project == document) return;
        sink.Error(AnimationImportCodes.FormatMismatch, "/document/width", FixedFormatMessage(project, document),
            expected: SizeNode(project), actual: SizeNode(document),
            hint: $"Refaça o documento em {project.Width} × {project.Height}, com as medidas e os limites de format no pacote.");
    }

    private static JsonObject SizeNode(FrameFormat format) => new() { ["width"] = format.Width, ["height"] = format.Height };

    /// <summary>
    /// The document must use the brand and exactly the narration of the basis. Values of the wrong type are left to
    /// the document validator, which reports them with the document codes.
    /// </summary>
    private static void CheckDeclared(AnimationImportBasis basis, AnimationDeclaredAudio declared, AnimationIssueSink sink)
    {
        if (declared.Brand is { } brand && brand != basis.Brand)
            sink.Error(AnimationImportCodes.BrandMismatch, "/document/brand", $"O documento usa a marca \"{brand}\"; o pacote foi feito para \"{basis.Brand}\".",
                expected: JsonValue.Create(basis.Brand), actual: JsonValue.Create(brand),
                hint: "Use a marca de basis.brand, cujo guia o pacote trouxe, ou exporte um pacote para a outra marca.");

        const string narrationPath = "/document/audio/narration";
        if (basis.Narration is null)
        {
            if (declared.HasNarration)
                sink.Error(AnimationImportCodes.NarrationMismatch, narrationPath,
                    "O pacote não trouxe narração, mas o documento declara audio.narration.",
                    hint: "Remova audio.narration ou exporte um pacote com a narração (narrationRevisionId) para ter as palavras.");
            return;
        }
        if (!declared.HasNarration)
        {
            sink.Error(AnimationImportCodes.NarrationMismatch, narrationPath,
                "O pacote trouxe a narração, mas o documento não declara audio.narration.",
                expected: NarrationNode(basis.Narration),
                hint: "Copie basis.narration para document.audio.narration (os três campos).");
            return;
        }
        if (declared.NarrationRevisionId is { } narrationId && !SameUuid(narrationId, basis.Narration.NarrationRevisionId))
            Mismatch(sink, narrationPath + "/narrationRevisionId", basis.Narration.NarrationRevisionId.ToString("D"), narrationId);
        if (declared.TranscriptRevisionId is { } transcriptId && !SameUuid(transcriptId, basis.Narration.TranscriptRevisionId))
            Mismatch(sink, narrationPath + "/transcriptRevisionId", basis.Narration.TranscriptRevisionId.ToString("D"), transcriptId);
        if (declared.TranscriptContentHash is { } hash && hash != basis.Narration.TranscriptContentHash)
            Mismatch(sink, narrationPath + "/transcriptContentHash", basis.Narration.TranscriptContentHash, hash);
    }

    private static void Mismatch(AnimationIssueSink sink, string path, string expected, string actual) =>
        sink.Error(AnimationImportCodes.NarrationMismatch, path,
            "O documento aponta outra narração ou transcrição que a do pacote; os índices de palavras seriam de outro áudio.",
            expected: JsonValue.Create(expected), actual: JsonValue.Create(actual),
            hint: "Use exatamente basis.narration em document.audio.narration, ou exporte um pacote com a outra narração.");

    private static JsonObject NarrationNode(AnimationImportNarration narration) => new()
    {
        ["narrationRevisionId"] = narration.NarrationRevisionId.ToString("D"),
        ["transcriptRevisionId"] = narration.TranscriptRevisionId.ToString("D"),
        ["transcriptContentHash"] = narration.TranscriptContentHash,
    };

    // UUIDs compare case-insensitively everywhere in the animation contracts.
    private static bool SameUuid(string text, Guid expected) => Guid.TryParse(text, out var parsed) && parsed == expected;

    private static Guid? RequiredUuid(JsonElement parent, string name, string path, AnimationFieldReader reader) =>
        reader.TryGetRequired(parent, name, path, out var element) ? Uuid(element, path + "/" + name, reader) : null;

    private static Guid? Uuid(JsonElement element, string path, AnimationFieldReader reader)
    {
        if (!reader.TryString(element, path, out var text)) return null;
        if (AnimationFormats.IsUuid(text)) return Guid.Parse(text);
        FormatError(reader, path, "O valor precisa ser um UUID não nulo.");
        return null;
    }

    private static string? RequiredSha(JsonElement parent, string name, string path, AnimationFieldReader reader)
    {
        if (!reader.TryGetRequired(parent, name, path, out var element) || !reader.TryString(element, path + "/" + name, out var text)) return null;
        if (AnimationFormats.IsSha256(text)) return text;
        FormatError(reader, path + "/" + name, $"{name} precisa ser SHA-256 em hexadecimal minúsculo.");
        return null;
    }

    private static void FormatError(AnimationFieldReader reader, string path, string message) =>
        reader.Sink.Error(AnimationIssueCodes.SchemaFormat, path, message, hint: "Copie basis do pacote sem alterar.");
}
