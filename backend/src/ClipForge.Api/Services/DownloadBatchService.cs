using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading.Channels;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record DownloadBatchRequest(Guid Id, DownloadBatchItemRequest?[]? Items);

public sealed record DownloadBatchItemRequest(string? Url, string? Format, string? Quality, bool AuthorizationConfirmed,
    string? AuthorizationType, string? AuthorizationNotes,
    // Left out when absent: the fingerprint of a batch saved before the intervals existed has to stay the same.
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? StartSeconds = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? EndSeconds = null);

public sealed record DownloadBatchItemDto(int Index, string Url, string Format, string? Quality, string Status,
    string? Error, Guid? ProjectId, JobDto? Job, bool CanRetry, double? StartSeconds = null, double? EndSeconds = null);

public sealed record DownloadBatchDto(Guid Id, DateTimeOffset CreatedAt, IReadOnlyList<DownloadBatchItemDto> Items);

public sealed record DownloadBatchSummary(Guid Id, DateTimeOffset CreatedAt, int ItemCount);

/// <summary>Persists the authorized row requests and their job IDs so a browser can reconnect after closing the dialog.</summary>
public sealed class DownloadBatchService(DownloadImportCoordinator imports, AppPaths paths, IDbContextFactory<AppDbContext> factory,
    DownloadProgressStore progress, ILogger<DownloadBatchService> logger, TimeProvider? clock = null) : BackgroundService
{
    public const int MaximumItems = 20;
    private const string Pending = "pending";
    private const string Rejected = "rejected";
    private const string Submitted = "submitted";
    private const string Existing = "existing";
    private readonly FolderTurn gate = new(paths.SafeUnderRoot(Path.Combine(paths.Root, "download-batches", "writing.lock")),
        () => new DownloadBatchConflictException("Outro ClipForge aberto está mexendo nos lotes de download. Espere alguns segundos e tente de novo. Se continuar, feche o outro.")) { Clock = clock ?? TimeProvider.System };
    private readonly Channel<Guid> intake = Channel.CreateUnbounded<Guid>(new UnboundedChannelOptions { SingleReader = true });
    private string Root => paths.SafeUnderRoot(Path.Combine(paths.Root, "download-batches"));

    private sealed record Item(string Url, string Format, string? Quality, string? AuthorizationType, string? AuthorizationNotes,
        string Status, string? Error = null, Guid? JobId = null, Guid? ProjectId = null, double? StartSeconds = null, double? EndSeconds = null);

    private sealed record Batch(Guid Id, DateTimeOffset CreatedAt, string Fingerprint, Item[] Items);

    public async Task<DownloadBatchDto> CreateAsync(DownloadBatchRequest request, CancellationToken ct)
    {
        if (request.Id == Guid.Empty || request.Items is not { Length: >= 1 and <= MaximumItems })
            throw new ArgumentException($"Informe um identificador e 1 a {MaximumItems} links por lote.");

        var fingerprint = Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(request.Items)));
        Batch batch;
        using (await gate.TakeAsync(ct))
        {
            var existing = await ReadAsync(request.Id, ct);
            if (existing is not null && existing.Fingerprint != fingerprint)
                throw new DownloadBatchConflictException("Este identificador já pertence a um lote diferente.");

            batch = existing ?? new(request.Id, DateTimeOffset.UtcNow, fingerprint, request.Items.Select(Validate).ToArray());
            if (existing is null) await WriteAsync(batch, ct);
        }

        if (batch.Items.Any(item => item.Status == Pending)) intake.Writer.TryWrite(batch.Id);
        return await ToDtoAsync(batch, ct);
    }

    public async Task<IReadOnlyList<DownloadBatchSummary>> ListAsync(CancellationToken ct)
    {
        var result = new List<DownloadBatchSummary>();
        if (!Directory.Exists(Root)) return result;

        foreach (var path in Directory.EnumerateFiles(Root, "*.json")
            .OrderByDescending(File.GetCreationTimeUtc).Take(30))
        {
            if (Guid.TryParseExact(Path.GetFileNameWithoutExtension(path), "N", out var id) && await ReadSnapshotAsync(id, ct) is { } batch)
                result.Add(new(batch.Id, batch.CreatedAt, batch.Items.Length));
        }
        return result.OrderByDescending(batch => batch.CreatedAt).ToArray();
    }

    public async Task<DownloadBatchDto?> GetAsync(Guid id, CancellationToken ct)
        => await ReadSnapshotAsync(id, ct) is { } batch ? await ToDtoAsync(batch, ct) : null;

    public async Task<bool> RetryAsync(Guid id, int index, CancellationToken ct)
    {
        using (await gate.TakeToReadAsync(ct))
        {
            var batch = await ReadAsync(id, ct);
            if (batch is null || index < 0 || index >= batch.Items.Length) return false;
            var item = batch.Items[index];
            if (item.Status == Pending) return true;
            if (item.Status == Submitted && item.JobId is { } jobId)
            {
                await using var db = await factory.CreateDbContextAsync(ct);
                var status = await db.Jobs.Where(job => job.Id == jobId).Select(job => job.Status).FirstOrDefaultAsync(ct);
                if (status is not (JobStatus.Cancelled or JobStatus.Failed))
                    throw new DownloadBatchConflictException("Só é possível repetir itens que falharam ou foram cancelados.");
            }
            else if (item.Status != JobStatus.Failed)
                throw new DownloadBatchConflictException("Só é possível repetir itens que falharam ou foram cancelados.");

            batch.Items[index] = item with { Status = Pending, Error = null, JobId = null, ProjectId = null };
            await WriteAsync(batch, ct);
        }
        intake.Writer.TryWrite(id);
        return true;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        // JobQueue also recovers its own jobs. A row interrupted between enqueue and receipt reuses that job
        // through the existing coordinator's media-identity deduplication.
        if (Directory.Exists(Root))
        {
            foreach (var path in Directory.EnumerateFiles(Root, "*.json"))
                if (Guid.TryParseExact(Path.GetFileNameWithoutExtension(path), "N", out var id)) intake.Writer.TryWrite(id);
        }

        await foreach (var id in intake.Reader.ReadAllAsync(stoppingToken))
        {
            try { await SubmitPendingAsync(id, stoppingToken); }
            catch (Exception ex) when (ex is not OperationCanceledException || !stoppingToken.IsCancellationRequested)
            {
                logger.LogError(ex, "Falha ao processar o lote {BatchId}", id);
            }
        }
    }

    private async Task SubmitPendingAsync(Guid id, CancellationToken ct)
    {
        var initial = await ReadInTurnAsync(id, ct);
        if (initial is null || initial.Items.All(item => item.Status != Pending)) return;
        for (var index = 0; index < initial.Items.Length; index++)
        {
            var snapshot = await ReadInTurnAsync(id, ct);
            if (snapshot?.Items[index] is not { Status: Pending } item) continue;
            var result = await SubmitItemAsync(item, ct);

            // The job already exists: giving up here would leave its row waiting until the program is opened again.
            using (await gate.TakeHoweverLongAsync(ct))
            {
                // Reload after resolving metadata so a simultaneous retry of another row is not overwritten.
                var latest = await ReadAsync(id, ct) ?? throw new InvalidOperationException("Lote indisponível.");
                latest.Items[index] = result;
                await WriteAsync(latest, ct);
            }
        }
    }

    private async Task<Batch?> ReadInTurnAsync(Guid id, CancellationToken ct)
    {
        using (await gate.TakeHoweverLongAsync(ct)) return await ReadAsync(id, ct);
    }

    private async Task<Item> SubmitItemAsync(Item item, CancellationToken ct)
    {
        try
        {
            if (item.Format == DownloadFormats.Audio)
            {
                var job = await imports.CreateAudioAsync(item.Url, item.AuthorizationType!, item.AuthorizationNotes, ct);
                return item with { Status = Submitted, JobId = job.Id };
            }

            var result = await imports.CreateAsync(item.Url, item.Quality!, item.AuthorizationType!, item.AuthorizationNotes, ct,
                item.StartSeconds, item.EndSeconds);
            return result.AlreadyImported
                ? item with { Status = Existing, ProjectId = result.Job.ProjectId }
                : item with { Status = Submitted, JobId = result.Job.Id, ProjectId = result.Job.ProjectId };
        }
        catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or ProcessFailedException)
        {
            return item with { Status = JobStatus.Failed, Error = ex.Message };
        }
        catch (Exception ex) when (ex is not OperationCanceledException || !ct.IsCancellationRequested)
        {
            logger.LogWarning(ex, "Falha ao enfileirar um item do lote");
            return item with { Status = JobStatus.Failed, Error = "Não foi possível consultar ou enfileirar este link. Tente novamente." };
        }
    }

    private async Task<DownloadBatchDto> ToDtoAsync(Batch batch, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var ids = batch.Items.Where(item => item.JobId.HasValue).Select(item => item.JobId!.Value).Distinct().ToArray();
        var jobs = ids.Length == 0
            ? new Dictionary<Guid, Job>()
            : await db.Jobs.AsNoTracking().Where(job => ids.Contains(job.Id)).ToDictionaryAsync(job => job.Id, ct);
        return new(batch.Id, batch.CreatedAt, batch.Items.Select((item, index) =>
        {
            var job = item.JobId is { } jobId ? jobs.GetValueOrDefault(jobId) : null;
            var status = job?.Status ?? item.Status;
            var error = job?.ErrorMessage ?? item.Error;
            if (job is null && item.Status == Submitted)
            {
                status = "unavailable";
                error = "O job deste item não está mais disponível.";
            }
            return new DownloadBatchItemDto(index, item.Url, item.Format, item.Quality, status, error,
                job?.ProjectId ?? item.ProjectId, job is null ? null : JobDto.From(job, progress.Get(job.Id)),
                status is JobStatus.Failed or JobStatus.Cancelled, item.StartSeconds, item.EndSeconds);
        }).ToArray());
    }

    private static Item Validate(DownloadBatchItemRequest? input)
    {
        var url = input?.Url?.Trim() ?? "";
        var format = input?.Format ?? "";
        var safeUrl = url.Length <= 2048 && Uri.TryCreate(url, UriKind.Absolute, out var uri) &&
            uri.IsDefaultPort && uri.UserInfo.Length == 0 && YoutubeDownloadService.IsSupportedVideoUrl(url);
        Item Reject(string reason) => new(safeUrl ? url : "", format is DownloadFormats.Audio or DownloadFormats.Video ? format : "",
            null, null, null, Rejected, reason);

        if (!safeUrl) return Reject("Informe um link de vídeo do YouTube, Twitch, TikTok ou Instagram.");
        if (input?.AuthorizationConfirmed != true || string.IsNullOrWhiteSpace(input.AuthorizationType))
            return Reject("Confirme a autorização para este link e informe o tipo de autorização.");
        if (input.AuthorizationType.Length > 120 || input.AuthorizationNotes?.Length > 1000)
            return Reject("Os dados de autorização ultrapassam o limite de tamanho.");
        if (format is not (DownloadFormats.Video or DownloadFormats.Audio))
            return Reject("Selecione vídeo ou áudio para este link.");
        if (format == DownloadFormats.Video && !DownloadQualities.All.Contains(input.Quality ?? ""))
            return Reject("Selecione uma qualidade de vídeo válida.");
        if (format == DownloadFormats.Audio && (input.StartSeconds is not null || input.EndSeconds is not null))
            return Reject("O intervalo só vale para vídeo. Para o áudio, baixe o arquivo inteiro.");
        try { DownloadSection.From(input.StartSeconds, input.EndSeconds, 0); }
        catch (ArgumentException error) { return Reject(error.Message); }

        return new(url, format, format == DownloadFormats.Video ? input.Quality : null,
            input.AuthorizationType.Trim(), input.AuthorizationNotes?.Trim(), Pending,
            StartSeconds: input.StartSeconds, EndSeconds: input.EndSeconds);
    }

    private string PathFor(Guid id) => Path.Combine(Root, id.ToString("N") + ".json");

    private async Task<Batch?> ReadSnapshotAsync(Guid id, CancellationToken ct)
    {
        // On Windows a reader can keep the old file open while its receipt is replaced.
        // Serialize snapshots with writes so a concurrent status poll cannot interrupt promotion.
        using (await gate.TakeToReadAsync(ct)) return await ReadAsync(id, ct);
    }

    private async Task<Batch?> ReadAsync(Guid id, CancellationToken ct)
    {
        try
        {
            await using var stream = new FileStream(PathFor(id), FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete, 4096, useAsync: true);
            return await JsonSerializer.DeserializeAsync<Batch>(stream, cancellationToken: ct);
        }
        catch (FileNotFoundException) { return null; }
        catch (DirectoryNotFoundException) { return null; }
    }

    private async Task WriteAsync(Batch batch, CancellationToken ct)
    {
        Directory.CreateDirectory(Root);
        var path = PathFor(batch.Id);
        var pending = $"{path}.{Guid.NewGuid():N}.tmp";
        try
        {
            await File.WriteAllBytesAsync(pending, JsonSerializer.SerializeToUtf8Bytes(batch), ct);
            File.Move(pending, path, overwrite: true);
        }
        finally { File.Delete(pending); }
    }
}

public sealed class DownloadBatchConflictException(string message) : Exception(message);
