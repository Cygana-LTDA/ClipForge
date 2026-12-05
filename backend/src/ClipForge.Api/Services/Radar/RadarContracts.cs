
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

namespace ClipForge.Api.Services.Radar;

public sealed record RadarResearch(
    string Contract, int Version, Guid Id, string Mode, DateTimeOffset ResearchedAt, string Region,
    string Language, string Scope, string Summary, IReadOnlyList<RadarEvidence> Evidence,
    IReadOnlyList<RadarIdea> Ideas, IReadOnlyList<RadarCapture> Captures);

public sealed record RadarEvidence(
    string Id, string Platform, string Url, string Window, DateTimeOffset CheckedAt, string Query,
    string Status, string? Observed = null, string? Limitation = null, string? Capture = null);

public sealed record RadarIdea(
    string Key, string Theme, IReadOnlyList<string> EvidenceIds, string Audience, string VideoIdea,
    string Title, string Hook, string Format, string Difficulty, string Urgency, RadarScore Score,
    string Rationale, string? Script = null, string? Thumbnail = null);

public sealed record RadarScore(int Demand, int Momentum, int Fit, int Differentiation, int Feasibility)
{
    [JsonIgnore]
    public int Total => Demand + Momentum + Fit + Differentiation + Feasibility;
}

public sealed record RadarCapture(string Name, string Kind, byte[] Content);
public sealed record RadarScriptRef(string Key, string Title);
public sealed record RadarCaptureInfo(string Name, string Kind, string Sha256);
public sealed record RadarStatusUpdate(string ExpectedStatus, string Status);
public sealed record RadarRun(
    Guid Id, string Mode, DateTimeOffset ResearchedAt, string Region, string Language, string Scope,
    string Summary, IReadOnlyList<RadarEvidence> Evidence, IReadOnlyList<RadarCaptureInfo> Captures, IReadOnlyList<RadarScriptRef> Scripts, int IdeaCount);
public sealed record RadarIdeaRevision(Guid RunId, DateTimeOffset ResearchedAt, string Theme, int Score);
public sealed record RadarIdeaEntry(
    string Key, string Mode, Guid RunId, DateTimeOffset ResearchedAt, string Status, string Priority,
    int Score, RadarIdea Idea, IReadOnlyList<RadarEvidence> Evidence, IReadOnlyList<RadarIdeaRevision> History);
public sealed record RadarWorkspace(IReadOnlyList<RadarIdeaEntry> Ideas, IReadOnlyList<RadarRun> Runs);
public sealed record RadarImportItem(string Key, string Theme, string Effect);
public sealed record RadarImportResult(Guid Id, string Mode, string Sha256, bool AlreadyImported,
    IReadOnlyList<RadarImportItem> Ideas, int EvidenceCount, int CaptureCount);

internal static partial class RadarContract
{
    internal const string Name = "clipforge.radar-research";
    internal const string InitialStatus = "suggested";
    internal const int MaxImportBytes = 4 * 1024 * 1024;

    internal static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        RespectNullableAnnotations = true,
        RespectRequiredConstructorParameters = true,
        WriteIndented = true,
        Converters = { new RadarDateTimeJsonConverter() },
    };

    internal static bool IsMode(string value) => value is "lotus" or "clipes" or "canal-dark";
    internal static bool IsStatus(string value) => value is InitialStatus or "planned" or "in-production" or "done" or "archived";
    internal static bool IsKey(string value) => KeyPattern().IsMatch(value);
    internal static string Priority(int score) => score >= 75 ? "high" : score >= 50 ? "medium" : "low";

    [GeneratedRegex(@"\A[a-z0-9]+(?:-[a-z0-9]+)*\z", RegexOptions.CultureInvariant)]
    private static partial Regex KeyPattern();

    [GeneratedRegex(@"\A[a-z0-9][a-z0-9_-]{0,69}\.(csv|tsv|txt|json)\z", RegexOptions.CultureInvariant)]
    private static partial Regex CapturePattern();

    internal static RadarResearch Read(byte[] bytes)
    {
        var run = JsonSerializer.Deserialize<RadarResearch>(bytes, Json)
            ?? throw Invalid("Envie um objeto JSON de pesquisa.");
        Require(run.Contract == Name && run.Version == 1, "Use clipforge.radar-research v1.");
        Require(run.Id != Guid.Empty && run.ResearchedAt != default && IsMode(run.Mode),
            "Informe ID, data da pesquisa e modo válidos.");
        RequiredText(run.Region, "região", 50);
        RequiredText(run.Language, "idioma", 50);
        RequiredText(run.Scope, "recorte da pesquisa", 2000);
        RequiredText(run.Summary, "resumo editorial", 8000);
        Require(run.Evidence.Count is >= 1 and <= 80 && run.Ideas.Count <= 50 && run.Captures.Count <= 16,
            "O pacote aceita 1 a 80 consultas, até 50 ideias e até 16 arquivos brutos.");

        var captures = new HashSet<string>(StringComparer.Ordinal);
        foreach (var capture in run.Captures)
        {
            Require(capture is not null, "Arquivo bruto ausente.");
            Require(CapturePattern().IsMatch(capture.Name) && captures.Add(capture.Name),
                "Use nomes únicos de arquivos brutos, em minúsculas, com extensão csv, tsv, txt ou json.");
            Require(capture.Kind is "official-export" or "browser-excerpt", "Tipo de arquivo bruto inválido.");
            Require(capture.Content.Length is > 0 and <= 1024 * 1024, "Cada arquivo bruto deve ter de 1 byte a 1 MiB.");
        }

        var evidenceIds = new HashSet<string>(StringComparer.Ordinal);
        var usableEvidence = new HashSet<string>(StringComparer.Ordinal);
        foreach (var evidence in run.Evidence)
        {
            Require(evidence is not null, "Consulta ausente.");
            ValidateKey(evidence.Id, "ID da consulta");
            Require(evidenceIds.Add(evidence.Id), $"Consulta repetida: {evidence.Id}.");
            Require(evidence.Platform is "google-trends" or "youtube" or "tiktok" or "instagram" or "reddit" or "twitch",
                $"Plataforma inválida em {evidence.Id}.");
            Require(evidence.Window is "24h" or "7d" or "30d" or "live" or "other", $"Janela inválida em {evidence.Id}.");
            Require(evidence.CheckedAt != default && evidence.CheckedAt <= run.ResearchedAt,
                $"A consulta {evidence.Id} precisa de uma data de acesso anterior ou igual à conclusão da pesquisa.");
            Require(evidence.Url.Length <= 2048 && Uri.TryCreate(evidence.Url, UriKind.Absolute, out var url)
                && url.Scheme == Uri.UriSchemeHttps && url.IsDefaultPort && url.UserInfo.Length == 0 && IsSource(evidence.Platform, url),
                $"Use um link HTTPS da plataforma informada em {evidence.Id}.");
            RequiredText(evidence.Query, $"consulta {evidence.Id}", 1000);
            Require(evidence.Status is "observed" or "limited" or "blocked" or "unavailable" or "login-required" or "not-checked",
                $"Estado inválido em {evidence.Id}.");
            if (evidence.Status != "observed")
                RequiredText(evidence.Limitation, $"limitação de {evidence.Id}", 3000);
            if (evidence.Observed is not null || evidence.Status == "observed")
            {
                Require(evidence.Status is "observed" or "limited", $"A consulta {evidence.Id} está indisponível e não pode declarar dados.");
                RequiredText(evidence.Observed, $"observação de {evidence.Id}", 6000);
                usableEvidence.Add(evidence.Id);
            }
            if (evidence.Capture is not null)
                Require(captures.Contains(evidence.Capture), $"Arquivo bruto desconhecido em {evidence.Id}.");
        }

        var keys = new HashSet<string>(StringComparer.Ordinal);
        foreach (var idea in run.Ideas)
        {
            Require(idea is not null, "Ideia ausente.");
            ValidateKey(idea.Key, "chave da ideia");
            Require(keys.Add(idea.Key), $"Ideia repetida no pacote: {idea.Key}.");
            RequiredText(idea.Theme, "tema", 200);
            RequiredText(idea.Audience, "público", 1000);
            RequiredText(idea.VideoIdea, "ideia de vídeo", 3000);
            RequiredText(idea.Title, "título", 200);
            RequiredText(idea.Hook, "gancho", 1000);
            RequiredText(idea.Format, "formato", 1000);
            RequiredText(idea.Rationale, "justificativa", 4000);
            if (idea.Thumbnail is not null) RequiredText(idea.Thumbnail, "conceito de thumbnail", 1000);
            if (idea.Script is not null) RequiredText(idea.Script, "roteiro", 16000);
            Require(idea.Difficulty is "low" or "medium" or "high", $"Dificuldade inválida em {idea.Key}.");
            Require(idea.Urgency is "today" or "this-week" or "evergreen", $"Urgência inválida em {idea.Key}.");
            Require(idea.Score.Demand is >= 0 and <= 30 && idea.Score.Momentum is >= 0 and <= 25
                && idea.Score.Fit is >= 0 and <= 20 && idea.Score.Differentiation is >= 0 and <= 15
                && idea.Score.Feasibility is >= 0 and <= 10, $"Pontos fora dos limites em {idea.Key}.");
            Require(idea.EvidenceIds.Count > 0 && idea.EvidenceIds.Distinct().Count() == idea.EvidenceIds.Count
                && idea.EvidenceIds.All(id => id is not null && usableEvidence.Contains(id)),
                $"A ideia {idea.Key} precisa apontar para observações registradas nesta pesquisa.");
        }
        return run;
    }

    private static bool IsSource(string platform, Uri url)
    {
        var host = url.IdnHost;
        bool On(string domain) => host == domain || host.EndsWith("." + domain, StringComparison.Ordinal);
        return platform switch
        {
            "google-trends" => host is "trends.google.com" or "trends.google.com.br",
            "youtube" => On("youtube.com") || On("youtu.be"),
            "tiktok" => On("tiktok.com"),
            "instagram" => On("instagram.com"),
            "reddit" => On("reddit.com"),
            "twitch" => On("twitch.tv"),
            _ => false,
        };
    }

    private static void ValidateKey(string value, string field) =>
        Require(value.Length <= 100 && IsKey(value), $"Use uma chave ASCII em minúsculas para {field}.");

    private static void RequiredText(string? value, string field, int max) =>
        Require(!string.IsNullOrWhiteSpace(value) && value.Length <= max, $"Informe {field} com até {max} caracteres.");

    private static InvalidDataException Invalid(string message) => new(message);

    private static void Require([System.Diagnostics.CodeAnalysis.DoesNotReturnIf(false)] bool condition, string message)
    {
        if (!condition) throw Invalid(message);
    }
}
