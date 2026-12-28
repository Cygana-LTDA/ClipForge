using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;
using ClipForge.Core;
using ClipForge.Core.Animation;

namespace ClipForge.Api.Services.Animation;

/// <summary>
/// Body of <c>POST /api/animation/projects/{id}/package</c>. <see cref="Brief"/> is the story intent the user wrote
/// (optional, passed to the author unchanged); <see cref="NarrationRevisionId"/> chooses the narration whose immutable
/// transcript words the package carries.
/// </summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record AnimationPackageRequest(
    [property: JsonRequired] string Language,
    string? Brief = null,
    Guid? NarrationRevisionId = null,
    Guid? TranscriptRevisionId = null,
    string? Brand = null);

/// <summary>The package could not be built from what the request named (unknown brand, narration not transcribed...).</summary>
public sealed class AnimationPackageRefusedException(string code, string message) : Exception(message)
{
    public string Code { get; } = code;
}

/// <summary>
/// The import did not pass. <see cref="Issues"/> holds the envelope, basis and document issues (document paths prefixed
/// with <c>/document</c>); <see cref="Stale"/> means the project or the manifest moved since the export (409).
/// </summary>
public sealed class AnimationImportRefusedException(string message, IReadOnlyList<AnimationIssue> issues, bool stale) : Exception(message)
{
    public IReadOnlyList<AnimationIssue> Issues { get; } = issues;
    public bool Stale { get; } = stale;
}

/// <summary>What an import preview reports; nothing is written.</summary>
public sealed record AnimationImportPreview(bool Valid, bool Stale, string? ImportSha256, string? DocumentSha256, string ManifestSha256,
    Guid? CurrentRevisionId, int NextRevisionNumber, bool AlreadyApplied, IReadOnlyList<AnimationIssue> Issues, AnimationComposition? Composition);

/// <summary>
/// The GPT/Claude exchange of the animation engine (F6, <c>docs/index.html#animacao-intercambio</c>): exports
/// <c>clipforge.animation-package</c> v1 and admits <c>clipforge.animation-import</c> v1 as a new immutable revision.
/// </summary>
/// <remarks>
/// The package hands the author everything needed and nothing it may change: brief, format and limits, the brand and its
/// guide, the catalog (templates and elements of the manifest, as served), the project's assets and the music tracks,
/// the current document, and the transcript words with their indexes (the temporal authority; the seconds are read-only
/// context). The import is validated with the same context and validator as <c>POST /revisions</c>, plus the basis
/// checks of the Core (<see cref="AnimationImport"/>), before anything is written; it is idempotent by the SHA-256 of
/// the file (<see cref="AnimationStore.SaveImportAsync"/>). No AI provider is called at runtime: the file is the boundary.
/// </remarks>
public sealed class AnimationExchange(AnimationStore store, AnimationTools tools, AnimationContextBuilder contexts,
    IAnimationNarrationSource narrations, AnimationAssetStore? assets = null, IAnimationTrackSource? tracks = null)
{
    public const int MaxBriefLength = 20_000;
    public static readonly IReadOnlyList<string> Languages = ["pt-BR", "en"];

    // Relaxed escaping keeps the pt-BR prose readable for the author; the file is a download, never embedded in HTML.
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        WriteIndented = true,
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };

    /// <summary>Builds the package. Deterministic: the same project state and request give the same bytes.</summary>
    public async Task<byte[]> ExportPackageAsync(Guid projectId, AnimationPackageRequest request, CancellationToken ct)
    {
        if (!Languages.Contains(request.Language))
            throw new ArgumentException("language precisa ser pt-BR ou en.");
        if (request.Brief is { Length: > MaxBriefLength })
            throw new ArgumentException($"brief tem até {MaxBriefLength} caracteres.");
        if (request.TranscriptRevisionId is not null && request.NarrationRevisionId is null)
            throw new ArgumentException("transcriptRevisionId só existe junto de narrationRevisionId.");

        var project = await store.RequireProjectAsync(projectId, ct);
        var manifest = tools.GetManifest();
        var guides = tools.GetBrandGuides();
        JsonNode? currentDocument = null;
        AnimationRevision? current = null;
        if (project.CurrentRevisionId is { } currentId)
        {
            current = await store.RequireRevisionAsync(projectId, currentId, ct);
            currentDocument = ParseJson(await store.ReadDocumentAsync(projectId, currentId, ct));
        }

        var brandId = request.Brand
            ?? (currentDocument?["brand"] is JsonValue value && value.TryGetValue<string>(out var written) ? written : null)
            ?? (manifest.Manifest.Brands.Count == 1 ? manifest.Manifest.Brands[0].Id : null)
            ?? throw new ArgumentException("Informe brand: o manifesto tem mais de uma marca e o projeto ainda não tem documento.");
        var brand = manifest.Manifest.FindBrand(brandId)
            ?? throw new AnimationPackageRefusedException("animation.package_brand_not_found", $"A marca \"{brandId}\" não está no manifesto.");

        var (narration, words) = await NarrationAsync(request, ct);
        var basis = new AnimationImportBasis(projectId, project.CurrentRevisionId, manifest.Sha256, brand.Id, narration);
        var catalog = ParseJson(manifest.Bytes).AsObject();
        var english = request.Language == "en";
        // Without a revision nothing settled the format: that package is the vertical one, which also offers the horizontal.
        var settled = await store.SettledFormatAsync(project, ct);
        var horizontal = settled == FrameFormat.Horizontal;

        var package = new JsonObject
        {
            ["contract"] = AnimationExchangeContracts.PackageContract,
            ["version"] = AnimationExchangeContracts.PackageVersion,
            ["language"] = request.Language,
            ["basis"] = BasisNode(basis),
            ["expectedImport"] = new JsonObject
            {
                ["contract"] = AnimationExchangeContracts.ImportContract,
                ["version"] = AnimationExchangeContracts.ImportVersion,
                ["basis"] = "<copie basis sem alterar | copy basis unchanged>",
                ["document"] = $"<{AnimationComposition.ContractName} v{AnimationComposition.CurrentVersion}>",
            },
            ["instructions"] = new JsonArray(Instructions(english, narration is not null, settled).Select(line => (JsonNode?)line).ToArray()),
            ["project"] = new JsonObject
            {
                ["id"] = projectId.ToString("D"),
                ["name"] = project.Name,
                ["currentRevisionId"] = project.CurrentRevisionId?.ToString("D"),
                ["revisionCount"] = project.RevisionCount,
            },
            ["brief"] = request.Brief,
            ["format"] = horizontal ? HorizontalFormatNode() : new JsonObject
            {
                ["documentContract"] = AnimationComposition.ContractName,
                ["documentVersion"] = AnimationComposition.CurrentVersion,
                ["acceptedDocumentVersions"] = new JsonArray(AnimationComposition.FirstVersion, AnimationComposition.CurrentVersion),
                ["width"] = AnimationComposition.RequiredWidth,
                ["height"] = AnimationComposition.RequiredHeight,
                ["fps"] = AnimationComposition.RequiredFps,
                ["maxDurationFrames"] = AnimationComposition.MaxDurationFrames,
                ["reelsWarningFrames"] = AnimationComposition.ReelsDurationFrames,
                // The measures above are the vertical, the default. The horizontal is a choice of the brief, and only for
                // entries that list its size in constraints.sizes.
                ["horizontal"] = new JsonObject
                {
                    ["width"] = FrameFormat.Horizontal.Width,
                    ["height"] = FrameFormat.Horizontal.Height,
                    ["maxDurationFrames"] = FrameFormat.Horizontal.MaxFrames,
                    ["maxScenes"] = AnimationComposition.MaxScenes(FrameFormat.Horizontal),
                    ["textArea"] = AreaNode(FrameFormat.Horizontal.TextArea!),
                    ["captionArea"] = AreaNode(FrameFormat.Horizontal.CaptionArea!),
                },
            },
            ["limits"] = new JsonObject
            {
                ["maxDocumentBytes"] = AnimationDocumentValidator.MaxDocumentBytes,
                ["maxScenes"] = AnimationComposition.MaxScenes(horizontal ? FrameFormat.Horizontal : FrameFormat.Vertical),
                ["maxLayersPerScene"] = AnimationDocumentValidator.MaxLayersPerScene,
                ["maxDataSeries"] = AnimationDocumentValidator.MaxDataSeries,
                ["minDataPoints"] = AnimationDocumentValidator.MinDataPoints,
                ["minDataPointsWithOrigin"] = AnimationDocumentValidator.MinDataPointsWithOrigin,
                ["maxDataPoints"] = AnimationDocumentValidator.MaxDataPoints,
                ["maxReadingWordsPerSecond"] = AnimationDocumentValidator.MaxReadingWordsPerSecond,
                ["sceneTransitions"] = Names(AnimationTransition.Kinds),
                ["sceneTransition"] = new JsonObject
                {
                    ["minFrames"] = AnimationTransition.MinFrames,
                    ["maxFrames"] = AnimationTransition.MaxFrames,
                    ["curves"] = Names(AnimationTransition.Curves),
                    ["directions"] = Names(AnimationTransition.Directions),
                    ["directedKinds"] = Names(AnimationTransition.DirectedKinds),
                },
                ["lintCodes"] = new JsonArray(AnimationLint.Codes.Select(code => (JsonNode?)code).ToArray()),
            },
            ["brand"] = new JsonObject
            {
                ["id"] = brand.Id,
                ["name"] = brand.Name,
                ["colors"] = new JsonObject(brand.Colors.Select(pair => KeyValuePair.Create(pair.Key, (JsonNode?)pair.Value))),
                ["fonts"] = new JsonArray(brand.Fonts.Select(font => (JsonNode?)new JsonObject
                {
                    ["token"] = font.Token, ["family"] = font.Family,
                    ["weight"] = new JsonObject { ["min"] = font.Weight.Min, ["max"] = font.Weight.Max }, ["style"] = font.Style,
                }).ToArray()),
                // Read before animating (F6): tone, do/don't, pacing and when to use each token and template.
                ["guide"] = guides.Guides.TryGetValue(brand.Id, out var guide) ? guide.DeepClone() : null,
            },
            ["catalog"] = new JsonObject
            {
                ["manifestSha256"] = manifest.Sha256,
                ["templates"] = catalog["templates"]!.DeepClone(),
                ["elements"] = catalog["elements"]!.DeepClone(),
            },
            ["assets"] = await AssetsAsync(projectId, ct),
            ["tracks"] = await TracksAsync(ct),
            ["narration"] = narration is null ? null : NarrationNode(narration, words!),
            ["currentRevision"] = current is null ? null : new JsonObject
            {
                ["id"] = current.Id.ToString("D"),
                ["number"] = current.Number,
                ["documentSha256"] = current.DocumentSha256,
                ["document"] = currentDocument,
            },
            ["references"] = new JsonArray(
                "docs/index.html#animacao-intercambio", "docs/index.html#animacao-documento", "docs/index.html#animacao-validacao",
                "skills/clipforge-animation-engine/references/document-contract.md", "skills/clipforge-animation-engine/references/api.md"),
        };
        return JsonSerializer.SerializeToUtf8Bytes(package, Json);
    }

    /// <summary>Validates an import against the project without writing anything.</summary>
    public async Task<AnimationImportPreview> PreviewAsync(Guid projectId, byte[] file, CancellationToken ct)
    {
        var project = await store.RequireProjectAsync(projectId, ct);
        var manifest = tools.GetManifest();
        var parsed = AnimationImport.Parse(file);
        if (!parsed.Valid || parsed.Envelope is not { } envelope)
            return new(false, false, null, null, manifest.Sha256, project.CurrentRevisionId, project.RevisionCount + 1, false, parsed.Issues, null);
        var applied = await store.FindImportAsync(projectId, envelope.ImportSha256, ct) is not null;
        var (result, _) = await ValidateAsync(project, envelope, null, ct);
        return new(result.Valid, result.Stale, envelope.ImportSha256, envelope.DocumentSha256, manifest.Sha256, project.CurrentRevisionId,
            project.RevisionCount + 1, applied, result.Issues, result.Composition);
    }

    /// <summary>
    /// Applies an import: a new immutable revision that becomes current. The same file again returns the same revision
    /// (<c>Replayed</c>), even after the pointer or the manifest moved; anything invalid is refused with every issue.
    /// </summary>
    public async Task<AnimationImportSaveResult> ApplyAsync(Guid projectId, byte[] file, CancellationToken ct)
    {
        var parsed = AnimationImport.Parse(file);
        if (!parsed.Valid || parsed.Envelope is not { } envelope)
            throw new AnimationImportRefusedException("A importação não é um clipforge.animation-import v1 válido; nada foi gravado.", parsed.Issues, false);
        var project = await store.RequireProjectAsync(projectId, ct);
        // A replay is answered before validation: the revision was validated when it was created, and the basis it
        // was checked against may legitimately be stale now (the import itself moved the pointer).
        if (await store.FindImportAsync(projectId, envelope.ImportSha256, ct) is { } receipt)
            return new(project, await store.RequireRevisionAsync(projectId, receipt.RevisionId, ct), false, true, null);

        var revisionId = Guid.NewGuid();
        var (result, built) = await ValidateAsync(project, envelope, revisionId, ct);
        if (!result.Valid)
        {
            // An interrupted earlier apply of this same file (pointer moved, receipt not written) is not stale: the
            // store returns the current revision when its bytes are these.
            if (result.Stale && OnlyStale(result) && await SameAsCurrentAsync(project, built, ct) is { } same)
                return await store.SaveImportAsync(projectId, envelope.ImportSha256, project.CurrentRevisionId, same, envelope.Document, built,
                    result.Document, ct);
            // Same code as POST /revisions. A stale package goes first: its format may be the old project's.
            if (!result.Stale && result.Issues.Any(issue => issue.Code == AnimationImportCodes.FormatMismatch))
                throw new AnimationFormatFixedException(FrameFormat.Get(project.Format), envelope.Declared.Format!, result.Issues);
            throw new AnimationImportRefusedException(result.Stale
                ? "O projeto ou o manifesto mudou depois da exportação do pacote; nada foi gravado."
                : "A importação não passou na validação; nada foi gravado.", result.Issues, result.Stale);
        }
        return await store.SaveImportAsync(projectId, envelope.ImportSha256, envelope.Basis.ExpectedCurrentRevisionId, revisionId,
            envelope.Document, built, result.Document, ct);
    }

    private async Task<(AnimationImportResult Result, AnimationBuiltContext Built)> ValidateAsync(AnimationProject project,
        AnimationImportEnvelope envelope, Guid? revisionId, CancellationToken ct)
    {
        // The same context POST /revisions builds: manifest, fonts, narration and transcript, tracks and the project's assets.
        var built = await contexts.BuildAsync(envelope.Document, revisionId, project.Id, ct);
        var expected = new AnimationImportExpectation(project.Id, project.CurrentRevisionId, built.Manifest.Sha256,
            await store.SettledFormatAsync(project, ct));
        return (AnimationImport.Validate(envelope, expected, built.Context), built);
    }

    private static bool OnlyStale(AnimationImportResult result) =>
        result.Issues.Where(issue => issue.IsError).All(issue => issue.Code == AnimationImportCodes.RevisionStale);

    private async Task<Guid?> SameAsCurrentAsync(AnimationProject project, AnimationBuiltContext built, CancellationToken ct)
    {
        if (project.CurrentRevisionId is not { } currentId) return null;
        var current = await store.RequireRevisionAsync(project.Id, currentId, ct);
        return current.DocumentSha256 == built.DocumentSha256 && current.ManifestSha256 == built.Manifest.Sha256 ? currentId : null;
    }

    private async Task<(AnimationImportNarration? Narration, AnimationTranscriptRevision? Words)> NarrationAsync(AnimationPackageRequest request,
        CancellationToken ct)
    {
        if (request.NarrationRevisionId is not { } narrationId) return (null, null);
        var lookup = await narrations.FindNarrationAsync(narrationId, request.TranscriptRevisionId, ct)
            ?? throw new AnimationPackageRefusedException("animation.package_narration_not_found", "Revisão de narração não encontrada.");
        // Same order as the document checks (audio.narration.*): the package never carries words the import would refuse.
        if (lookup.Revision.TranscriptRevisionId is not { } transcriptId)
            throw new AnimationPackageRefusedException("animation.package_transcript_missing",
                "O áudio desta narração ainda não foi transcrito; espere o job narration_transcribe e exporte de novo.");
        if (request.TranscriptRevisionId is { } declared && declared != transcriptId)
            throw new AnimationPackageRefusedException("animation.package_transcript_mismatch",
                "A transcrição informada não foi feita sobre o áudio desta narração.");
        var transcript = await narrations.FindTranscriptAsync(transcriptId, ct)
            ?? throw new AnimationPackageRefusedException("animation.package_transcript_not_found", "A revisão de transcrição não foi encontrada ou não confere com o hash.");
        if (!transcript.Snapshot.IsWordAnalysisCompatible || transcript.Snapshot.Words.Count == 0)
            throw new AnimationPackageRefusedException("animation.package_transcript_incompatible",
                "A transcrição não tem palavras com tempo; não serve de autoridade temporal.");
        return (new(narrationId, transcriptId, transcript.Snapshot.ContentHash.ToLowerInvariant()), transcript);
    }

    /// <summary>Stored documents keep the bytes as received, so a leading UTF-8 BOM may be there.</summary>
    private static JsonArray Names(IEnumerable<string> values) => new(values.Select(value => (JsonNode?)value).ToArray());

    private static JsonNode ParseJson(byte[] bytes)
    {
        ReadOnlySpan<byte> span = bytes;
        if (span.StartsWith((ReadOnlySpan<byte>)[0xEF, 0xBB, 0xBF])) span = span[3..];
        return JsonNode.Parse(span) ?? throw new InvalidDataException("JSON vazio.");
    }

    private static JsonObject BasisNode(AnimationImportBasis basis) => new()
    {
        ["projectId"] = basis.ProjectId.ToString("D"),
        ["expectedCurrentRevisionId"] = basis.ExpectedCurrentRevisionId?.ToString("D"),
        ["manifestSha256"] = basis.ManifestSha256,
        ["brand"] = basis.Brand,
        ["narration"] = basis.Narration is { } narration ? new JsonObject
        {
            ["narrationRevisionId"] = narration.NarrationRevisionId.ToString("D"),
            ["transcriptRevisionId"] = narration.TranscriptRevisionId.ToString("D"),
            ["transcriptContentHash"] = narration.TranscriptContentHash,
        } : null,
    };

    private static JsonObject NarrationNode(AnimationImportNarration narration, AnimationTranscriptRevision transcript)
    {
        var snapshot = transcript.Snapshot;
        return new JsonObject
        {
            ["narrationRevisionId"] = narration.NarrationRevisionId.ToString("D"),
            ["transcriptRevisionId"] = narration.TranscriptRevisionId.ToString("D"),
            ["transcriptContentHash"] = narration.TranscriptContentHash,
            ["language"] = snapshot.Language,
            ["durationSeconds"] = snapshot.DurationSeconds,
            ["wordCount"] = snapshot.Words.Count,
            // Indexes are the temporal authority; the seconds are context for planning and must not appear in the document.
            ["words"] = new JsonArray(snapshot.Words.Select(word => (JsonNode?)new JsonObject
            {
                ["index"] = word.Index, ["text"] = word.Text, ["startSeconds"] = word.StartSeconds, ["endSeconds"] = word.EndSeconds,
            }).ToArray()),
        };
    }

    private async Task<JsonArray> AssetsAsync(Guid projectId, CancellationToken ct)
    {
        if (assets is null) return [];
        return new JsonArray((await assets.ListAsync(projectId, ct)).Select(asset =>
        {
            var item = new JsonObject
            {
                ["assetId"] = asset.AssetId.ToString("D"),
                ["kind"] = asset.Kind,
                ["fileName"] = asset.FileName,
                ["mediaType"] = asset.MediaType,
                ["video"] = asset.Video is { } video ? new JsonObject
                {
                    ["width"] = video.Width, ["height"] = video.Height, ["durationSeconds"] = video.DurationSeconds,
                } : null,
            };
            // Only on a Lottie, so a package without one keeps its bytes.
            if (asset.Lottie is { } lottie)
                item["lottie"] = new JsonObject { ["width"] = lottie.Width, ["height"] = lottie.Height, ["durationSeconds"] = lottie.Frames / lottie.FrameRate };
            return (JsonNode?)item;
        }).ToArray());
    }

    private async Task<JsonArray> TracksAsync(CancellationToken ct)
    {
        if (tracks is null) return [];
        return new JsonArray((await tracks.ListAsync(ct)).Tracks.OrderBy(item => item.Track.TrackId, StringComparer.Ordinal)
            .Select(item => (JsonNode?)new JsonObject
            {
                ["trackId"] = item.Track.TrackId, ["available"] = item.Track.Available, ["durationSeconds"] = item.Track.DurationSeconds,
            }).ToArray());
    }

    /// <summary>The measures of a horizontal project: its own at the top, and no other format to choose.</summary>
    private static JsonObject HorizontalFormatNode() => new()
    {
        ["documentContract"] = AnimationComposition.ContractName,
        ["documentVersion"] = AnimationComposition.CurrentVersion,
        ["acceptedDocumentVersions"] = new JsonArray(AnimationComposition.FirstVersion, AnimationComposition.CurrentVersion),
        ["name"] = FrameFormat.Horizontal.Name,
        ["width"] = FrameFormat.Horizontal.Width,
        ["height"] = FrameFormat.Horizontal.Height,
        ["fps"] = FrameFormat.Horizontal.Fps,
        ["maxDurationFrames"] = FrameFormat.Horizontal.MaxFrames,
        ["textArea"] = AreaNode(FrameFormat.Horizontal.TextArea!),
        ["captionArea"] = AreaNode(FrameFormat.Horizontal.CaptionArea!),
    };

    private static JsonObject AreaNode(FrameArea area) => new()
    {
        ["left"] = area.Left, ["top"] = area.Top, ["right"] = area.Right, ["bottom"] = area.Bottom,
    };

    /// <summary>Authoring instructions in the package language (pt-BR and English are both supported).</summary>
    private static IEnumerable<string> Instructions(bool english, bool narrated, FrameFormat? settled)
    {
        var horizontal = settled == FrameFormat.Horizontal;
        var import = AnimationExchangeContracts.ImportContract;
        var document = AnimationComposition.ContractName;
        if (english)
        {
            yield return $"Answer with ONE JSON file, {import} v1: {{ \"contract\", \"version\": 1, \"basis\", \"document\" }}. Copy basis unchanged; document is a {document} v2. Nothing else: no comments, no markdown.";
            yield return "Read brand.guide before animating: tone, do/don't, pacing, and when to use each color, font and motion token and each template. Colors and fonts only by the brand tokens.";
            yield return "Use only templates, elements, versions and props listed in catalog (props schema, durationRule, constraints.alpha). Anything outside it is refused; the API never repairs a document.";
            yield return "Timing: timing.durationFrames (30 frames = 1 s) or timing.wordStart/wordEnd with indexes of narration.words. Never write seconds or timestamps: the transcript revision is the temporal authority and the seconds in narration.words are read-only context. With words, timing.tailFrames (optional) holds the scene that many frames after its last word, never past the first word of the next scene.";
            yield return narrated
                ? "document.audio.narration must carry the three fields of basis.narration unchanged. Only captionFixes may join them: [{ \"word\": index, \"text\": \"...\" }] or { \"word\": index, \"hide\": true } changes what the caption writes for a word, never its time. Plan one scene per stretch of speech with wordStart/wordEnd; a cut must not split a word."
                : "This package has no narration: do not declare audio.narration and time every scene with durationFrames.";
            yield return "Every number on screen comes from a series in document.data[] with a real source you checked (source.publisher, source.url, source.accessedAt). A document that is not online or your own arithmetic uses source.origin (\"document\" or \"calculation\") and source.note (which document, or the arithmetic) instead of source.url, and may have a single point. Never invent data, sources or quotes; unchecked data is marked PLACEHOLDER in the label and the source.";
            yield return "Hook: text or the main element on frame 0 and the promise within 3 s. Give each scene a new UUID and a unique, descriptive name; keep the ids and names of currentRevision for the scenes you keep, so adjustments can be asked by scene name.";
            yield return "asset props only take an assetId from assets; audio.music.trackId only an available track from tracks.";
            yield return horizontal
                ? "The piece is horizontal (format.width × format.height) and stays so: another size is refused. Use only entries whose constraints.sizes list 1920 × 1080, with the durationRule and prop limits of their formats.horizontal where it has them, and no destination. Text stays inside format.textArea; format.captionArea is for captions."
                : settled is not null
                ? "The piece is vertical (format.width × format.height) and its format is fixed: another size is refused, even if the brief asks for it. Use only entries whose constraints.sizes list 1080 × 1920."
                : "The piece is vertical (format.width × format.height) unless the brief asks for horizontal; then use format.horizontal, only entries whose constraints.sizes list 1920 × 1080, with the durationRule and prop limits of their formats.horizontal where it has them, and no destination.";
            yield return "Respect format and limits. After the import, the same validation as a saved revision runs, then the browser layout lint (safe area, minimum text size, contrast).";
            yield return "Do not change basis: another project, current revision, manifest, brand or narration makes the import be refused; export a new package instead.";
            yield return "Approving or rendering a piece never authorizes publishing it.";
            yield break;
        }
        yield return $"Responda com UM arquivo JSON, {import} v1: {{ \"contract\", \"version\": 1, \"basis\", \"document\" }}. Copie basis sem alterar; document é um {document} v2. Nada além disso: sem comentários, sem markdown.";
        yield return "Leia brand.guide antes de animar: tom, faça/não faça, ritmo e quando usar cada token de cor, fonte e movimento e cada template. Cores e fontes só pelos tokens da marca.";
        yield return "Use só templates, elementos, versões e props listados em catalog (schema das props, durationRule, constraints.alpha). O que estiver fora é recusado; a API nunca conserta um documento.";
        yield return "Tempo: timing.durationFrames (30 quadros = 1 s) ou timing.wordStart/wordEnd com índices de narration.words. Nunca escreva segundos nem timestamps: a revisão de transcrição é a autoridade temporal e os segundos de narration.words são só contexto, de leitura. Com palavras, timing.tailFrames (opcional) segura a cena por esses quadros depois da última palavra, sem passar da primeira palavra da cena seguinte.";
        yield return narrated
            ? "document.audio.narration precisa trazer os três campos de basis.narration sem mudança. Só captionFixes pode ir junto: [{ \"word\": índice, \"text\": \"...\" }] ou { \"word\": índice, \"hide\": true } muda o que a legenda escreve numa palavra, nunca o tempo dela. Planeje uma cena por trecho da fala com wordStart/wordEnd; um corte não pode partir uma palavra."
            : "Este pacote não tem narração: não declare audio.narration e dê a cada cena durationFrames.";
        yield return "Todo número na tela vem de uma série em document.data[] com fonte real que você consultou (source.publisher, source.url, source.accessedAt). Documento fora da internet ou conta própria usa source.origin (\"document\" ou \"calculation\") e source.note (qual documento, ou a conta) no lugar de source.url, e pode ter um ponto só. Nunca invente dado, fonte ou citação; dado não conferido leva PLACEHOLDER no rótulo e na fonte.";
        yield return "Gancho: texto ou o elemento principal no quadro 0 e a proposta em até 3 s. Dê a cada cena um UUID novo e um name único e descritivo; mantenha os ids e nomes de currentRevision nas cenas que continuarem, para os ajustes serem pedidos pelo nome da cena.";
        yield return "Props asset só aceitam um assetId de assets; audio.music.trackId só uma faixa disponível de tracks.";
        yield return horizontal
            ? "A peça é horizontal (format.width × format.height) e continua assim: outro tamanho é recusado. Use só entradas que tenham 1920 × 1080 em constraints.sizes, com a durationRule e os limites das props de formats.horizontal quando ela os tiver, e sem destination. O texto fica dentro de format.textArea; format.captionArea é das legendas."
            : settled is not null
            ? "A peça é vertical (format.width × format.height) e o formato é fixo: outro tamanho é recusado, mesmo que o brief peça. Use só entradas que tenham 1080 × 1920 em constraints.sizes."
            : "A peça é vertical (format.width × format.height), salvo se o brief pedir horizontal; aí use format.horizontal, só entradas que tenham 1920 × 1080 em constraints.sizes, com a durationRule e os limites das props de formats.horizontal quando ela os tiver, e sem destination.";
        yield return "Respeite format e limits. Depois da importação roda a mesma validação de uma revisão salva e, em seguida, o lint de layout no navegador (área segura, texto mínimo, contraste).";
        yield return "Não altere basis: outro projeto, revisão atual, manifesto, marca ou narração fazem a importação ser recusada; exporte um pacote novo.";
        yield return "Aprovar ou renderizar uma peça nunca autoriza publicá-la.";
    }
}
