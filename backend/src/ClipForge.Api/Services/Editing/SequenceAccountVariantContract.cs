using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using ClipForge.Api.Services.Publication;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
internal sealed record SequenceVariantSource(Guid JobId, string Kind);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
internal sealed record SequenceVariantEditorial(string Account, string Audience, string Opening, string? CallToAction,
    string Title, string? Description, string? PostText, string Language, string? Author,
    IReadOnlyList<string> Credits, long? CoverFrame);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
internal sealed partial record SequenceVariantRequest(string Schema, int Version, Guid RequestId, SequenceVariantSource Source,
    SequenceVariantEditorial Editorial, IReadOnlyList<string> Embed, bool? Approved = null, string? PreviewSha256 = null)
{
    internal const string Contract = "clipforge.sequence-account-variant";
    internal const int ContractVersion = 1;
    internal const string ExportSource = "export";
    internal const string AdjustedSource = "adjusted-audio";
    internal const string MovieName = "video.mp4";
    internal const string CoverName = "thumbnail.png";
    internal const string ManifestName = "manifest.json";

    private static readonly JsonSerializerOptions InputOptions = new(SequenceReviewJson.Options)
    {
        AllowDuplicateProperties = false,
        PropertyNameCaseInsensitive = false,
        NumberHandling = JsonNumberHandling.Strict
    };

    internal static SequenceVariantRequest Parse(JsonElement json, bool confirm)
    {
        SequenceVariantRequest? request;
        try { request = json.Deserialize<SequenceVariantRequest>(InputOptions); }
        catch (JsonException) { throw new ArgumentException("O documento da variante contém campos inválidos, repetidos ou desconhecidos."); }
        if (request is null || request.Schema != Contract || request.Version != ContractVersion || request.RequestId == Guid.Empty ||
            request.Source is not { JobId: var jobId, Kind: ExportSource or AdjustedSource } || jobId == Guid.Empty ||
            request.Editorial is null || request.Embed is null)
            throw new ArgumentException("Informe contrato, versão, UUID, fonte, ficha e seleção de tags válidos.");
        if (confirm && (request.Approved != true || request.PreviewSha256 is not { } hash || !Sha256().IsMatch(hash)))
            throw new ArgumentException("Confirme a aprovação da revisão e do MP4 com o SHA-256 retornado na prévia.");
        if (!confirm && (request.Approved is not null || request.PreviewSha256 is not null))
            throw new ArgumentException("A aprovação e o SHA-256 da prévia pertencem ao pedido de exportação.");

        var editorial = request.Editorial;
        Text(editorial.Account, 120, "a conta");
        Text(editorial.Audience, 500, "o público", multiline: true);
        Text(editorial.Opening, 500, "a abertura", multiline: true);
        Text(editorial.Title, 160, "o título");
        if (editorial.Description is null && editorial.PostText is null)
            throw new ArgumentException("Informe a descrição ou o texto da postagem.");
        Optional(editorial.Description, 5000, "a descrição", multiline: true);
        Optional(editorial.PostText, 5000, "o texto da postagem", multiline: true);
        Optional(editorial.CallToAction, 500, "a chamada", multiline: true);
        Optional(editorial.Author, 160, "a autoria");
        if (editorial.Language is null || !LanguageTag().IsMatch(editorial.Language))
            throw new ArgumentException("Informe um código de idioma, como pt, pt-BR ou en-US.");
        if (editorial.Credits is not { Count: <= 12 })
            throw new ArgumentException("Informe uma lista de até 12 créditos.");
        foreach (var credit in editorial.Credits) Text(credit, 300, "cada crédito");
        if (editorial.CoverFrame < 0)
            throw new ArgumentException("Informe um quadro de capa a partir de zero.");
        if (request.Embed.Count > 5 || request.Embed.Distinct(StringComparer.Ordinal).Count() != request.Embed.Count)
            throw new ArgumentException("Selecione cada tag pública uma única vez.");
        request.PublicTags();
        return request with { Embed = request.Embed.Order(StringComparer.Ordinal).ToArray() };
    }

    internal Dictionary<string, string> PublicTags()
    {
        var values = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var key in Embed)
        {
            var value = key switch
            {
                "title" => Editorial.Title,
                "description" => Editorial.Description,
                "language" => Editorial.Language,
                "author" => Editorial.Author,
                "credits" when Editorial.Credits.Count > 0 => string.Join("\n", Editorial.Credits),
                "credits" => null,
                _ => throw new ArgumentException("As tags públicas aceitas são title, description, language, author e credits.")
            };
            if (value is null) throw new ArgumentException($"Preencha o campo da tag pública {key} na ficha.");
            values.Add(key, value);
        }
        return values;
    }

    private static void Text(string? text, int max, string field, bool multiline = false) =>
        EditorialField.Validate(text, max, field, multiline, message => new ArgumentException(message),
            allowTab: false, rejectDirectionalControls: true);

    private static void Optional(string? text, int max, string field, bool multiline = false)
    {
        if (text is not null) Text(text, max, field, multiline);
    }

    [GeneratedRegex(@"\A[0-9a-f]{64}\z", RegexOptions.CultureInvariant)]
    private static partial Regex Sha256();

    [GeneratedRegex(@"\A[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{1,8}){0,5}\z", RegexOptions.CultureInvariant)]
    private static partial Regex LanguageTag();
}

internal sealed record SequenceVariantApprovedMovie(Guid JobId, string Kind, string Signature, SequenceReviewArtifact Artifact,
    Guid? BaseExportJobId = null, string? BaseExportSha256 = null);
internal sealed record SequenceVariantPlan(string Schema, int Version, Guid ProjectId, Guid RevisionId, string RevisionSha256,
    Guid RequestId, SequenceVariantApprovedMovie Movie, SequenceVariantEditorial Editorial, IReadOnlyDictionary<string, string> Mp4Tags,
    long DurationFrames,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<SequenceBrollAsset>? BrollCredits = null)
{
    /// <summary>The size of the cover. It is the one of the revision, which the plan already names, so it stays out of the document.</summary>
    internal SequenceGeometry Screen { get; init; } = SequenceGeometry.Vertical;
}
internal sealed record SequenceVariantPreview(SequenceVariantPlan Plan, string PreviewSha256);
internal sealed record SequenceVariantApproval(bool Confirmed, DateTimeOffset ApprovedAt);
internal sealed record SequenceVariantStream(string Kind, string Codec, string Sha256);
internal sealed record SequenceVariantManifest(string Schema, int Version, Guid Id, SequenceVariantPlan Plan, string PreviewSha256,
    SequenceVariantApproval Approval, string VideoMode, IReadOnlyList<SequenceVariantStream> Streams,
    IReadOnlyList<PublicationManifestEntry> Files);
internal sealed record SequenceVariantResult(SequenceVariantManifest Manifest, string ManifestSha256, bool Replayed);
