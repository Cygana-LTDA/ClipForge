using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Services.Radar;

public sealed record RadarReferenceRequest(Guid Id, RadarReferenceSelection?[]? Items);
public sealed record RadarReferenceSelection(string EvidenceId, string Format, bool AuthorizationConfirmed,
    string AuthorizationType, string? Quality = null, string? AuthorizationNotes = null);
public sealed record RadarReferenceSource(string Id, string Platform, string Url, string Query);
public sealed record RadarReferenceItemDto(int Index, RadarReferenceSource Source, string Format, JobDto? Job, string? FileName);
public sealed record RadarReferenceBatchDto(Guid Id, DateTimeOffset CreatedAt, RadarReferenceItemDto[] Items);
public sealed record RadarReferenceWorkspace(RadarReferenceSource[] Sources, RadarReferenceBatchDto[] Batches);

/// <summary>Enqueues explicitly authorized media references without importing them to the project library.</summary>
public sealed class RadarReferenceService(RadarStore radar, AppPaths paths, IDbContextFactory<AppDbContext> factory,
    JobQueue jobs, DownloadProgressStore progress, IOptions<StorageOptions> storage, ILogger<RadarReferenceService> logger, TimeProvider? clock = null) : IHostedService
{
    private readonly FolderTurn gate = new(Path.Combine(RadarReferencePayload.Root(paths), "writing.lock"), () => new RadarConflictException(RadarConflictException.Busy)) { Clock = clock ?? TimeProvider.System };

    private sealed record Item(RadarReferenceSource Source, string Format, string? Quality, string AuthorizationType,
        string? AuthorizationNotes, Guid JobId);
    private sealed record Manifest(Guid Id, Guid RunId, DateTimeOffset CreatedAt, string RequestHash, Item[] Items);

    public async Task<RadarReferenceWorkspace?> GetAsync(Guid runId, CancellationToken ct)
    {
        var run = await radar.FindRunAsync(runId, ct);
        if (run is null) return null;

        var batches = new List<RadarReferenceBatchDto>();
        foreach (var path in Manifests(runId).OrderByDescending(File.GetCreationTimeUtc).Take(20))
        {
            if (await ReadAsync<Manifest>(path, ct) is { } saved)
                batches.Add(await ToDtoAsync(saved, ct));
        }
        return new(Sources(run), batches.OrderByDescending(batch => batch.CreatedAt).ToArray());
    }

    public async Task<RadarReferenceBatchDto> CreateAsync(Guid runId, RadarReferenceRequest request, CancellationToken ct)
    {
        if (request.Id == Guid.Empty || request.Items is not { Length: >= 1 and <= DownloadBatchService.MaximumItems })
            throw new InvalidDataException($"Selecione 1 a {DownloadBatchService.MaximumItems} referências e informe o ID do lote.");
        var run = await radar.FindRunAsync(runId, ct) ?? throw new KeyNotFoundException("Pesquisa não encontrada.");
        var sources = Sources(run).ToDictionary(source => source.Id, StringComparer.Ordinal);
        var items = request.Items.Select(selection => Validate(selection, sources)).ToArray();
        if (items.Select(item => item.Source.Url).Distinct(StringComparer.Ordinal).Count() != items.Length)
            throw new InvalidDataException("Selecione cada link apenas uma vez neste lote.");
        var fingerprint = Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(request.Items)));
        using (await gate.TakeAsync(ct))
        {
            var path = ManifestPath(runId, request.Id);
            var saved = await ReadAsync<Manifest>(path, ct);
            if (saved is not null && saved.RequestHash != fingerprint)
                throw new RadarConflictException("Este ID já pertence a outra seleção.");

            if (saved is null)
            {
                EnsureFreeSpace();
                saved = new(request.Id, runId, DateTimeOffset.UtcNow, fingerprint, items);
                await WriteAsync(BriefingPath(runId, saved.Id), Encoding.UTF8.GetBytes(BuildBriefing(run, saved)), ct);
                await SaveManifestAsync(saved, ct);
            }
            // A manifest exposes the complete authorized request; missing job rows are recovered on restart or replay.
            await EnsureJobsAsync(saved, ct);
            return await ToDtoAsync(saved, ct);
        }
    }

    public async Task<RadarReferenceBatchDto?> RetryAsync(Guid runId, Guid batchId, int index, CancellationToken ct)
    {
        using (await gate.TakeToReadAsync(ct))
        {
            var saved = await ReadAsync<Manifest>(ManifestPath(runId, batchId), ct);
            if (saved is null || index < 0 || index >= saved.Items.Length) return null;
            var item = saved.Items[index];
            await using var db = await factory.CreateDbContextAsync(ct);
            var job = await db.Jobs.AsNoTracking().SingleOrDefaultAsync(job => job.Id == item.JobId, ct);
            var status = job?.Status;
            if (status is JobStatus.Failed or JobStatus.Cancelled)
            {
                EnsureFreeSpace();
                saved.Items[index] = item with { JobId = Guid.NewGuid() };
                await SaveManifestAsync(saved, ct);
            }
            // Both would write the same file of the batch.
            else if (status == JobStatus.Running && !job!.StillServes())
                throw new RadarConflictException("O download anterior desta referência ainda está parando. Espere alguns segundos e peça de novo.");
            else if (status is not null && status is not (JobStatus.Queued or JobStatus.Running))
                throw new RadarConflictException("Só é possível repetir referências que falharam ou foram canceladas.");
            await EnsureJobsAsync(saved, ct);
            return await ToDtoAsync(saved, ct);
        }
    }

    public async Task<(string Path, string Name, string Mime)?> MediaAsync(Guid runId, Guid batchId, int index, CancellationToken ct)
    {
        var saved = await ReadAsync<Manifest>(ManifestPath(runId, batchId), ct);
        if (saved is null || index < 0 || index >= saved.Items.Length) return null;
        var item = saved.Items[index];
        await using var db = await factory.CreateDbContextAsync(ct);
        if (!await db.Jobs.AnyAsync(job => job.Id == item.JobId && job.Status == JobStatus.Completed, ct)) return null;
        var payload = new RadarReferencePayload(runId, batchId, index, item.Source.Url, item.Format, item.Quality);
        var file = payload.MediaPath(paths);
        return File.Exists(file) ? (file, Path.GetFileName(file), item.Format == DownloadFormats.Audio ? "audio/mpeg" : "video/mp4") : null;
    }

    public string BriefingPath(Guid runId, Guid batchId) => Path.Combine(RadarReferencePayload.BatchDirectory(paths, runId, batchId), "briefing.md");
    public string ManifestPath(Guid runId, Guid batchId) => Path.Combine(RadarReferencePayload.BatchDirectory(paths, runId, batchId), "manifesto.json");

    public async Task StartAsync(CancellationToken ct)
    {
        // Two programs that open together would make the same missing job twice, and the second would not open. One turn for all: the API waits for this to open.
        try { using (await gate.TakeToReadAsync(ct)) await RecoverAsync(ct); }
        catch (RadarConflictException ex) { logger.LogWarning(ex, "Os lotes de referências do Radar não foram recuperados nesta abertura"); }
    }

    private async Task RecoverAsync(CancellationToken ct)
    {
        foreach (var file in Manifests())
        {
            try
            {
                if (await ReadAsync<Manifest>(file, ct) is { } manifest &&
                    file == ManifestPath(manifest.RunId, manifest.Id))
                    await EnsureJobsAsync(manifest, ct);
            }
            catch (Exception ex) when (ex is IOException or JsonException)
            {
                logger.LogWarning(ex, "Não foi possível recuperar um lote de referências do Radar");
            }
        }
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;

    private IEnumerable<string> Manifests(Guid? runId = null)
    {
        var root = RadarReferencePayload.Root(paths);
        if (runId is { } id) root = Path.Combine(root, id.ToString("N"));
        return Directory.Exists(root) ? Directory.EnumerateFiles(root, "manifesto.json", SearchOption.AllDirectories) : [];
    }

    private async Task EnsureJobsAsync(Manifest saved, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var ids = saved.Items.Select(item => item.JobId).ToArray();
        var existing = await db.Jobs.Where(job => ids.Contains(job.Id)).Select(job => new { job.Id, job.Status }).ToListAsync(ct);
        for (var index = 0; index < saved.Items.Length; index++)
        {
            var item = saved.Items[index];
            if (existing.Any(job => job.Id == item.JobId)) continue;
            var payload = new RadarReferencePayload(saved.RunId, saved.Id, index, item.Source.Url, item.Format, item.Quality);
            await WriteAsync(RadarReferencePayload.RequestPath(paths, item.JobId), JsonSerializer.SerializeToUtf8Bytes(payload), ct);
            db.Jobs.Add(new Job { Id = item.JobId, Kind = JobKinds.DownloadReference });
        }
        await db.SaveChangesAsync(ct);
        foreach (var id in ids.Where(id => !existing.Any(job => job.Id == id && job.Status != JobStatus.Queued))) jobs.Enqueue(id);
    }

    private async Task<RadarReferenceBatchDto> ToDtoAsync(Manifest saved, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var ids = saved.Items.Select(item => item.JobId).ToArray();
        var rows = await db.Jobs.AsNoTracking().Where(job => ids.Contains(job.Id)).ToDictionaryAsync(job => job.Id, ct);
        return new(saved.Id, saved.CreatedAt, saved.Items.Select((item, index) =>
        {
            var name = new RadarReferencePayload(saved.RunId, saved.Id, index, item.Source.Url, item.Format, item.Quality).FileName;
            var job = rows.GetValueOrDefault(item.JobId);
            return new RadarReferenceItemDto(index, item.Source, item.Format, job is null ? null : JobDto.From(job, progress.Get(job.Id)),
                job?.Status == JobStatus.Completed ? name : null);
        }).ToArray());
    }

    private static RadarReferenceSource[] Sources(RadarResearch run) => run.Evidence
        .Where(item => (item.Status is "observed" or "limited") && !string.IsNullOrWhiteSpace(item.Observed) &&
            YoutubeDownloadService.ProviderFor(item.Url) == item.Platform)
        .Select(item => new RadarReferenceSource(item.Id, item.Platform, item.Url, item.Query))
        .ToArray();

    private static Item Validate(RadarReferenceSelection? selection, Dictionary<string, RadarReferenceSource> sources)
    {
        if (selection?.EvidenceId is null || !sources.TryGetValue(selection.EvidenceId, out var source))
            throw new InvalidDataException("Selecione um link direto de vídeo registrado nesta pesquisa.");
        if (!selection.AuthorizationConfirmed || string.IsNullOrWhiteSpace(selection.AuthorizationType) ||
            selection.AuthorizationType.Length > 120 || selection.AuthorizationNotes?.Length > 1000)
            throw new InvalidDataException("Confirme o direito de baixar cada referência selecionada e informe o tipo de autorização.");
        if (selection.Format is not (DownloadFormats.Audio or DownloadFormats.Video) ||
            (selection.Format == DownloadFormats.Video && !DownloadQualities.All.Contains(selection.Quality ?? "")))
            throw new InvalidDataException("Escolha MP3 ou uma qualidade válida para MP4.");
        return new(source, selection.Format, selection.Format == DownloadFormats.Video ? selection.Quality : null,
            selection.AuthorizationType.Trim(), selection.AuthorizationNotes?.Trim(), Guid.NewGuid());
    }

    private void EnsureFreeSpace()
    {
        var root = Path.GetPathRoot(paths.Root) ?? throw new InvalidDataException("Unidade de armazenamento inválida.");
        if (new DriveInfo(root).AvailableFreeSpace < storage.Value.MinimumFreeSpaceBytes)
            throw new InvalidDataException("Espaço livre insuficiente para os downloads autorizados.");
    }

    private Task SaveManifestAsync(Manifest manifest, CancellationToken ct) =>
        WriteAsync(ManifestPath(manifest.RunId, manifest.Id), JsonSerializer.SerializeToUtf8Bytes(manifest, RadarContract.Json), ct);

    private static string BuildBriefing(RadarResearch research, Manifest manifest)
    {
        var text = new StringBuilder("# Briefing de referências do Radar\n\n");
        text.AppendLine($"Rodada: {research.Id} · {research.Mode} · {research.ResearchedAt:O}");
        text.AppendLine($"Recorte: {research.Scope}");
        text.AppendLine();
        text.AppendLine(research.Summary);
        for (var index = 0; index < manifest.Items.Length; index++)
        {
            var item = manifest.Items[index];
            var evidence = research.Evidence.First(evidence => evidence.Id == item.Source.Id);
            var file = new RadarReferencePayload(research.Id, manifest.Id, index, item.Source.Url, item.Format, item.Quality).FileName;
            text.AppendLine();
            text.AppendLine($"## {index + 1}. {item.Source.Platform} · {item.Source.Query}");
            text.AppendLine();
            text.AppendLine($"- Vídeo: <{item.Source.Url}>");
            text.AppendLine($"- Evidência: {evidence.Id} · {evidence.Window} · {evidence.CheckedAt:O}");
            text.AppendLine($"- Observação: {evidence.Observed}");
            if (!string.IsNullOrWhiteSpace(evidence.Limitation)) text.AppendLine($"- Limitação: {evidence.Limitation}");
            foreach (var idea in research.Ideas.Where(idea => idea.EvidenceIds.Contains(evidence.Id)))
                text.AppendLine($"- Ideia {idea.Title}: {idea.Rationale}");
            text.AppendLine($"- Autorização registrada: {item.AuthorizationType}" +
                (string.IsNullOrWhiteSpace(item.AuthorizationNotes) ? "." : $" · {item.AuthorizationNotes}"));
            text.AppendLine($"- Arquivo solicitado: {file}");
        }
        return text.ToString();
    }

    private static async Task<T?> ReadAsync<T>(string path, CancellationToken ct)
    {
        try
        {
            await using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete);
            return await JsonSerializer.DeserializeAsync<T>(stream, RadarContract.Json, ct);
        }
        catch (Exception ex) when (ex is FileNotFoundException or DirectoryNotFoundException) { return default; }
    }

    private static async Task WriteAsync(string path, byte[] bytes, CancellationToken ct)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var temporary = $"{path}.{Guid.NewGuid():N}.tmp";
        try
        {
            await File.WriteAllBytesAsync(temporary, bytes, ct);
            File.Move(temporary, path, overwrite: true);
        }
        finally { File.Delete(temporary); }
    }
}

internal sealed record RadarReferencePayload(Guid RunId, Guid BatchId, int Index, string Url, string Format, string? Quality)
{
    internal string FileName => $"referencia-{Index + 1:D2}." + (Format == DownloadFormats.Audio ? "mp3" : "mp4");
    internal static string Root(AppPaths paths) => paths.SafeUnderRoot(Path.Combine(paths.Root, "radar", "referencias"));
    internal static string BatchDirectory(AppPaths paths, Guid runId, Guid batchId) => Path.Combine(Root(paths), runId.ToString("N"), batchId.ToString("N"));
    internal static string RequestPath(AppPaths paths, Guid jobId) => paths.SafeUnderRoot(Path.Combine(paths.Root, "radar", "jobs-referencias", $"{jobId:N}.json"));
    internal string MediaPath(AppPaths paths) => Path.Combine(BatchDirectory(paths, RunId, BatchId), FileName);

    internal static async Task<RadarReferencePayload> ReadAsync(AppPaths paths, Guid jobId, CancellationToken ct)
    {
        await using var stream = File.OpenRead(RequestPath(paths, jobId));
        return await JsonSerializer.DeserializeAsync<RadarReferencePayload>(stream, cancellationToken: ct)
            ?? throw new InvalidDataException("Solicitação de download de referência indisponível.");
    }
}
