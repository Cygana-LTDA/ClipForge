using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.VisualAssets;

internal static partial class VisualAssetValidation
{
    private static readonly HashSet<string> Stopwords = new(StringComparer.OrdinalIgnoreCase)
    {
        "about", "after", "again", "also", "because", "before", "between", "could", "does", "every", "from", "have", "here",
        "into", "just", "like", "look", "more", "most", "only", "over", "some", "such", "than", "that", "their", "them",
        "then", "there", "these", "they", "this", "those", "through", "very", "what", "when", "where", "which", "while",
        "with", "would", "your",
    };

    public const string Pexels = "pexels";
    public const string Pixabay = "pixabay";
    public const string Local = "local";
    public const string PexelsSite = "https://www.pexels.com/";
    public const string PixabaySite = "https://pixabay.com/";

    public static void ConfirmAcquisition(bool authorized, string? authorization, ProductionActor? actor, string? restrictions,
        IReadOnlyList<string>? flags)
    {
        if (!authorized)
            throw Error(400, "authorization_required", "Confirme a autorização do arquivo com authorized=true.");
        ProductionProjectService.ValidateActor(actor);
        RequireText(authorization, 1000, "autorização de uso");
        OptionalText(restrictions, 1000, "restrições de uso");
        if (flags is not null && (flags.Count > 3 || flags.Any(flag => flag is not ("brand" or "identifiable_person" or "sensitive"))
            || flags.Distinct().Count() != flags.Count))
            throw Error(400, "invalid_review_flags", "Use alertas distintos dentre brand, identifiable_person e sensitive.");
    }

    public static void ValidateLocal(LocalVisualAssetInput input, DateTimeOffset now)
    {
        ConfirmAcquisition(input.Authorized, input.Authorization, input.Actor, input.Restrictions, input.ReviewFlags);
        RequireText(input.Title, 200, "título");
        RequireText(input.Creator, 200, "autor ou responsável");
        RequireText(input.License, 300, "licença ou autorização");
        if (input.AccessedAt == default || input.AccessedAt > DateOnly.FromDateTime(now.UtcDateTime))
            throw Error(400, "invalid_asset_date", "Informe uma data de consulta válida, sem data futura.");
        foreach (var url in new[] { input.SourceUrl, input.LicenseUrl })
            if (url is not null && !HttpUri(url, out _))
                throw Error(400, "invalid_asset_url", "Endereços de origem e licença precisam ser HTTP(S) sem credenciais.");
    }

    public static bool HttpUri(string? value, out Uri? uri)
    {
        uri = null;
        return value is { Length: > 0 and <= 2048 } && !value.Any(character => char.IsWhiteSpace(character) || char.IsControl(character))
            && Uri.TryCreate(value, UriKind.Absolute, out uri) && uri.Scheme is "http" or "https" &&
            uri.Host.Length > 0 && uri.UserInfo.Length == 0;
    }

    public static string Orientation(int width, int height) => width == height ? "square" : width > height ? "landscape" : "portrait";

    public static IReadOnlyList<string> Keywords(string section, string paragraph) =>
        KeywordPattern().Matches(paragraph + " " + section)
            .Select(match => match.Value.ToLowerInvariant())
            .Where(word => !Stopwords.Contains(word)).Distinct(StringComparer.Ordinal).Take(6).ToArray();

    public static string Fingerprint(object payload) =>
        ProductionArtifactStore.GetHash(JsonSerializer.SerializeToUtf8Bytes(payload, ProductionJson.Options));

    public static void RequireKey(string key)
    {
        if (!ProductionProjectService.IsIdentifier(key))
            throw Error(400, "invalid_idempotency_key", "Informe um único Idempotency-Key válido de até 128 caracteres.");
    }

    private static void OptionalText(string? value, int max, string field)
    {
        if (value is not null)
            RequireText(value, max, field);
    }

    private static void RequireText(string? value, int max, string field)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > max ||
            value.Any(character => char.IsControl(character) && character is not ('\n' or '\r' or '\t')))
            throw Error(400, "invalid_asset_provenance", $"Informe {field} com até {max} caracteres de texto.");
    }

    public static ProductionRequestException Error(int status, string code, string message) => new(status, code, message);

    [GeneratedRegex(@"[A-Za-z]{4,30}", RegexOptions.CultureInvariant)]
    private static partial Regex KeywordPattern();
}
