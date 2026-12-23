using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed class TranscriptRevisionService(
    IDbContextFactory<AppDbContext> factory,
    IConfiguration configuration,
    ILogger<TranscriptRevisionService> logger)
{
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    public async Task<TranscriptRevision> InspectAsync(
        Project project,
        Guid revisionId,
        string jsonPath,
        string srtPath,
        bool requireWordAnalysisCompatible,
        CancellationToken ct)
    {
        if (!File.Exists(jsonPath) || !File.Exists(srtPath))
            throw new InvalidOperationException("A revisão de transcrição não contém JSON e SRT completos.");

        TranscriptDocument document;
        await using (var stream = File.OpenRead(jsonPath))
        {
            document = await JsonSerializer.DeserializeAsync<TranscriptDocument>(stream, JsonOptions, ct)
                ?? throw new InvalidOperationException("O JSON da transcrição está vazio ou inválido.");
        }

        if (document.Segments is null || !double.IsFinite(document.Duration) || document.Duration < 0)
            throw new InvalidOperationException("O JSON da transcrição não possui duração e segmentos válidos.");

        var words = document.Segments.SelectMany(segment => segment.Words ?? []).ToArray();
        var incompatibility = GetWordAnalysisIncompatibility(document, words, project.DurationSeconds);
        if (requireWordAnalysisCompatible && incompatibility is not null)
            throw new InvalidOperationException($"A nova transcrição não pode ser analisada por palavra: {incompatibility}");

        var processing = document.Processing;
        var model = processing?.Model ?? configuration["Worker:WhisperModel"];
        var configurationJson = processing is not null
            ? JsonSerializer.Serialize(processing)
            : JsonSerializer.Serialize(new
            {
                model,
                language = configuration["Worker:Language"],
                device = "cpu",
                computeType = "int8",
                cpuThreads = configuration.GetValue<int?>("Worker:CpuThreads"),
                batchSize = configuration.GetValue<int?>("Worker:BatchSize")
            });

        return new TranscriptRevision
        {
            Id = revisionId,
            ProjectId = project.Id,
            SchemaVersion = 1,
            ContentHash = await HashFileAsync(jsonPath, ct),
            SourceFingerprint = await FingerprintSourceAsync(project, ct),
            JsonPath = jsonPath,
            SrtPath = srtPath,
            Language = document.Language,
            DurationSeconds = document.Duration,
            WordCount = words.Length,
            Model = model,
            ModelConfigurationJson = configurationJson,
            IsWordAnalysisCompatible = incompatibility is null,
            IncompatibilityReason = incompatibility,
            CreatedAt = DateTimeOffset.UtcNow
        };
    }

    public static async Task PromoteAsync(
        AppDbContext db,
        Project project,
        TranscriptRevision revision,
        CancellationToken ct)
    {
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        var previous = await db.TranscriptRevisions
            .Where(item => item.ProjectId == project.Id && item.IsCurrent)
            .ToListAsync(ct);
        foreach (var item in previous) item.IsCurrent = false;

        revision.IsCurrent = true;
        db.TranscriptRevisions.Add(revision);
        project.TranscriptJsonPath = revision.JsonPath;
        project.TranscriptSrtPath = revision.SrtPath;
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
    }

    public async Task BackfillExistingAsync(CancellationToken ct)
    {
        await using var lookup = await factory.CreateDbContextAsync(ct);
        var projectIds = await lookup.Projects
            .Where(project => project.TranscriptJsonPath != null && project.TranscriptSrtPath != null &&
                !project.TranscriptRevisions.Any())
            .Select(project => project.Id)
            .ToListAsync(ct);

        foreach (var projectId in projectIds)
        {
            try
            {
                await using var db = await factory.CreateDbContextAsync(ct);
                var project = await db.Projects.FindAsync([projectId], ct)
                    ?? throw new InvalidOperationException("Projeto legado não encontrado durante a importação.");
                var revision = await InspectAsync(project, Guid.NewGuid(), project.TranscriptJsonPath!, project.TranscriptSrtPath!, false, ct);
                await PromoteAsync(db, project, revision, ct);
                logger.LogInformation("Revisão inicial criada para o projeto {ProjectId} sem executar Whisper", project.Id);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                logger.LogWarning(ex, "Não foi possível importar a transcrição legada do projeto {ProjectId}", projectId);
            }
        }
    }

    internal static string? GetWordAnalysisIncompatibility(
        TranscriptDocument document,
        IReadOnlyList<TranscriptWord> words,
        double projectDuration)
    {
        if (!document.WordTimestamps || words.Count == 0)
            return "Transcrição legada sem timestamps por palavra.";

        var maximumDuration = Math.Max(document.Duration, projectDuration) + 1;
        double previousStart = -1;
        for (var index = 0; index < words.Count; index++)
        {
            var word = words[index];
            if (string.IsNullOrWhiteSpace(word.Text))
                return $"A palavra {index} não possui texto utilizável.";
            if (!double.IsFinite(word.Start) || !double.IsFinite(word.End))
                return $"A palavra {index} possui timestamp não finito (início {word.Start:R}, fim {word.End:R}).";
            if (word.Start < 0 || word.End < word.Start)
                return $"A palavra {index} possui intervalo inválido (início {word.Start:R}, fim {word.End:R}).";
            if (word.End > maximumDuration)
                return $"A palavra {index} termina fora da duração do vídeo (fim {word.End:R}, limite {maximumDuration:R}).";
            if (word.Start + TranscriptTimingContract.TimestampToleranceSeconds < previousStart)
                return $"As palavras estão fora de ordem na posição {index} (início {word.Start:R}, início anterior {previousStart:R}).";
            previousStart = word.Start;
        }
        return null;
    }

    private static async Task<string> HashFileAsync(string path, CancellationToken ct)
    {
        await using var stream = File.OpenRead(path);
        return Convert.ToHexString(await SHA256.HashDataAsync(stream, ct)).ToLowerInvariant();
    }

    private static async Task<string> FingerprintSourceAsync(Project project, CancellationToken ct)
    {
        // The file may hold only kept pieces; a transcript always belongs to the original.
        if (Sources.KeptSource.Of(project) is { } kept) return kept.Source.Sha256;
        if (File.Exists(project.SourcePath)) return await HashFileAsync(project.SourcePath, ct);
        var fallback = Encoding.UTF8.GetBytes($"{project.Id:N}|{project.FileSizeBytes}|{project.DurationSeconds:R}|{project.SourcePath}");
        return Convert.ToHexString(SHA256.HashData(fallback)).ToLowerInvariant();
    }
}
