using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Services.VisualAssets;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>Project-scoped catalog for local uploads. Immutable blobs share the visual asset store.</summary>
public sealed class SequenceBrollAssets(IDbContextFactory<AppDbContext> factory, AppPaths paths, VisualAssetStorage storage,
    TimeProvider clock)
{
    internal const string Contract = "clipforge.sequence-broll-asset";
    private sealed record Entry(string Schema, int Version, SequenceBrollMedia Media, SequenceBrollCredit Credit);

    internal async Task<SequenceBrollAsset> ImportAsync(Guid projectId, HttpRequest request, CancellationToken ct)
    {
        await RequireProjectAsync(projectId, ct);
        var (input, file) = await VisualAssetEndpoints.ReadLocalUploadAsync(request, ct);
        VisualAssetValidation.ValidateLocal(input, clock.GetUtcNow());
        await using var content = file.OpenReadStream();
        using var staged = await storage.StageAsync(content, ct);
        if (staged.Media.Kind == "video" && staged.Media.VideoDurationSeconds is not >= (1d / 30 - .000001))
            throw new ArgumentException("O MP4 precisa ter duração de vídeo mensurável e pelo menos um quadro a 30 fps.");
        var asset = new Entry(Contract, 1,
            new(staged.Sha256, staged.Media.Extension, staged.ByteLength, staged.Media.Width, staged.Media.Height, staged.Media.VideoDurationSeconds),
            new(input.Title!, input.Creator!, input.License!, input.Authorization!, input.AccessedAt,
                input.SourceUrl, input.LicenseUrl, input.Restrictions, input.ReviewFlags ?? []));
        var bytes = JsonSerializer.SerializeToUtf8Bytes(asset, SequenceReviewJson.Options);
        var id = Convert.ToHexStringLower(SHA256.HashData(bytes));
        var target = CatalogPath(projectId, id);
        Directory.CreateDirectory(Path.GetDirectoryName(target)!);
        var temporary = $"{target}.{Guid.NewGuid():N}.tmp";
        try
        {
            await storage.PublishAsync(staged, ct);
            await File.WriteAllBytesAsync(temporary, bytes, ct);
            ct.ThrowIfCancellationRequested();
            // Publish the complete record only after its blob exists. Concurrent and interrupted
            // uploads recover the same identity independently of the browser's filename or request.
            try { File.Move(temporary, target); }
            catch (IOException) when (File.Exists(target))
            {
                if (!(await File.ReadAllBytesAsync(target, ct)).AsSpan().SequenceEqual(bytes))
                    throw new SequenceMediaException("O registro local do B-roll foi alterado.");
            }
        }
        finally { File.Delete(temporary); }
        return new(id, asset.Media, asset.Credit);
    }

    internal async Task<IReadOnlyList<SequenceBrollAsset>> ListAsync(Guid projectId, CancellationToken ct)
    {
        await RequireProjectAsync(projectId, ct);
        var folder = CatalogFolder(projectId);
        if (!Directory.Exists(folder)) return [];
        var assets = new List<SequenceBrollAsset>();
        foreach (var file in Directory.EnumerateFiles(folder, "*.json"))
        {
            var id = Path.GetFileNameWithoutExtension(file);
            if (ValidId(id)) assets.Add(await GetAsync(projectId, id, ct));
        }
        return assets.OrderBy(asset => asset.Credit.Title, StringComparer.OrdinalIgnoreCase).ThenBy(asset => asset.Id).ToArray();
    }

    internal async Task<SequenceBrollAsset> GetAsync(Guid projectId, string id, CancellationToken ct)
    {
        if (!ValidId(id))
            throw new ArgumentException("Informe o identificador SHA-256 do asset.");
        try
        {
            var bytes = await File.ReadAllBytesAsync(CatalogPath(projectId, id), ct);
            if (Convert.ToHexStringLower(SHA256.HashData(bytes)) != id ||
                JsonSerializer.Deserialize<Entry>(bytes, SequenceReviewJson.Options) is not { Schema: Contract, Version: 1 } entry)
                throw new SequenceMediaException("O registro local do B-roll diverge do hash vinculado.");
            return new(id, entry.Media, entry.Credit);
        }
        catch (Exception error) when (error is FileNotFoundException or DirectoryNotFoundException)
        {
            throw new KeyNotFoundException("Asset de B-roll não encontrado no catálogo deste projeto.");
        }
    }

    internal async Task<(FileStream Stream, string ContentType)> OpenContentAsync(Guid projectId, string id, CancellationToken ct)
    {
        await RequireProjectAsync(projectId, ct);
        var asset = await GetAsync(projectId, id, ct);
        return (await OpenVerifiedAsync(asset.Media, ct), VisualAssetStorage.ContentType(asset.Media.Extension));
    }

    internal async Task<SequenceBrollInputs> VerifyAsync(IEnumerable<SequenceBrollPlacement> placements, CancellationToken ct)
    {
        var inputs = new SequenceBrollInputs();
        try
        {
            foreach (var media in placements.Select(item => item.Asset.Media).DistinctBy(media => media.Sha256))
                inputs.Add(media, await OpenVerifiedAsync(media, ct));
            return inputs;
        }
        catch
        {
            await inputs.DisposeAsync();
            throw;
        }
    }

    private async Task<FileStream> OpenVerifiedAsync(SequenceBrollMedia media, CancellationToken ct)
    {
        FileStream? stream = null;
        try
        {
            stream = File.OpenRead(storage.PathFor(media.Sha256, media.Extension));
            if (stream.Length != media.Bytes || Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct)) != media.Sha256)
                throw new InvalidDataException();
            stream.Position = 0;
            return stream;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or InvalidOperationException or InvalidDataException)
        {
            if (stream is not null) await stream.DisposeAsync();
            throw new SequenceMediaException("O arquivo do B-roll está indisponível ou diverge do SHA-256 fixado.");
        }
        catch
        {
            if (stream is not null) await stream.DisposeAsync();
            throw;
        }
    }

    private async Task RequireProjectAsync(Guid projectId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        if (!await db.Projects.AnyAsync(project => project.Id == projectId, ct))
            throw new KeyNotFoundException(NotFoundSentences.NoProject);
    }

    private static bool ValidId(string? id) => id is { Length: 64 } && id.All(char.IsAsciiHexDigitLower);
    private string CatalogFolder(Guid projectId) => paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-broll"));
    private string CatalogPath(Guid projectId, string id) => Path.Combine(CatalogFolder(projectId), $"{id}.json");
}

internal sealed class SequenceBrollInputs : IAsyncDisposable
{
    private readonly Dictionary<string, (SequenceBrollMedia Media, FileStream Stream)> files = new(StringComparer.Ordinal);
    internal string PathFor(SequenceBrollMedia media) => files[media.Sha256].Stream.Name;
    internal void Add(SequenceBrollMedia media, FileStream stream) => files.Add(media.Sha256, (media, stream));

    internal async Task RecheckAsync(CancellationToken ct)
    {
        // Reopen the actual decoder path to detect replacement even on filesystems
        // where another process can rename a file while a read handle remains open.
        foreach (var (media, original) in files.Values)
        {
            await using var stream = File.OpenRead(original.Name);
            if (stream.Length != media.Bytes || Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct)) != media.Sha256)
                throw new SequenceMediaException("O arquivo do B-roll mudou durante a leitura.");
        }
    }

    public async ValueTask DisposeAsync()
    {
        foreach (var (_, stream) in files.Values) await stream.DisposeAsync();
    }
}
