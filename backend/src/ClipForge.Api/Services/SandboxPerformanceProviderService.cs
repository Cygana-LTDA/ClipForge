using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Services;

public sealed record CreateSandboxPerformanceRequest(
    IReadOnlyList<Guid>? ClipIds,
    bool TestModeConfirmed,
    string? Scenario);

public sealed record SandboxPerformanceImportResult(
    Guid BatchId,
    int ObservationCount,
    bool AlreadyImported,
    string Provider,
    bool Synthetic);

public sealed class SandboxPerformanceProviderService(PerformanceImportService performance)
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private static readonly DateTimeOffset SyntheticEpoch = DateTimeOffset.Parse("2026-11-13T12:00:00Z");

    public async Task<SandboxPerformanceImportResult> GenerateAsync(
        CreateSandboxPerformanceRequest request,
        CancellationToken ct)
    {
        if (!request.TestModeConfirmed)
            throw new ArgumentException("Confirme explicitamente que estas métricas são sintéticas e exclusivas para teste.");

        var clipIds = request.ClipIds?.Where(id => id != Guid.Empty).Distinct().ToArray() ?? [];
        if (clipIds.Length is < 1 or > 20)
            throw new ArgumentException("Selecione entre 1 e 20 cortes para o teste sandbox.");

        var scenario = NormalizeScenario(request.Scenario);
        var observations = clipIds.Order().Select(clipId => CreateObservation(clipId, scenario)).ToArray();
        var document = new PerformanceImportDocument(
            PerformanceImportContract.Contract,
            PerformanceImportContract.SchemaVersion,
            new PerformanceImportSource(
                "sandbox-test",
                "local-sandbox",
                "user-confirmed-synthetic-test"),
            observations);

        var result = await performance.ImportAsync(JsonSerializer.Serialize(document, JsonOptions), ct);
        return new(
            result.Batch.Id,
            result.Batch.Observations.Count,
            result.AlreadyImported,
            "sandbox-test",
            true);
    }

    private static PerformanceObservationImport CreateObservation(Guid clipId, string scenario)
    {
        var digest = SHA256.HashData(Encoding.UTF8.GetBytes($"clipforge-sandbox-v1|{scenario}|{clipId:N}"));
        var views = 250L + BitConverter.ToUInt16(digest, 0) % 4_751L;
        var impressions = views + 100L + BitConverter.ToUInt16(digest, 2) % 7_001L;
        var clicks = Math.Min(views, 5L + BitConverter.ToUInt16(digest, 4) % 250L);
        var likes = Math.Min(views, 2L + BitConverter.ToUInt16(digest, 6) % 180L);
        var comments = Math.Min(likes, BitConverter.ToUInt16(digest, 8) % 35L);
        var shares = Math.Min(likes, BitConverter.ToUInt16(digest, 10) % 45L);
        var averageWatchSeconds = 4d + digest[12] % 27;

        return new PerformanceObservationImport(
            clipId,
            $"sandbox-{scenario}",
            clipId.ToString("N"),
            SyntheticEpoch.AddMinutes(BitConverter.ToUInt16(digest, 13) % 1_440),
            new PerformanceMetrics(
                views,
                impressions,
                clicks,
                likes,
                comments,
                shares,
                Math.Round(views * averageWatchSeconds, 2),
                null,
                null));
    }

    private static string NormalizeScenario(string? scenario)
    {
        var normalized = string.IsNullOrWhiteSpace(scenario) ? "baseline" : scenario.Trim().ToLowerInvariant();
        if (normalized.Length > 40 || normalized.Any(character => !char.IsLetterOrDigit(character) && character is not '-' and not '_'))
            throw new ArgumentException("O cenário sandbox aceita até 40 caracteres alfanuméricos, hífen ou sublinhado.");
        return normalized;
    }
}
