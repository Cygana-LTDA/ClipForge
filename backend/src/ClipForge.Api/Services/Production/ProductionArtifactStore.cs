using System.Security.Cryptography;
using System.Text.Json;

namespace ClipForge.Api.Services.Production;

public sealed class ProductionArtifactStore(AppPaths paths)
{
    private sealed record BriefArtifact(string Contract, int Version, ProductionBrief Brief);

    internal async Task<string> StoreBriefAsync(ProductionBrief brief, CancellationToken ct)
    {
        // clipforge.production-brief v2 only adds language pt-BR. English briefs keep being written as v1, so their bytes
        // (and the content-addressed artifact path) are exactly what they were before v2 existed.
        var version = brief.Language == ProductionLanguages.English ? 1 : 2;
        var content = JsonSerializer.SerializeToUtf8Bytes(new BriefArtifact("clipforge.production-brief", version, brief),
            ProductionJson.Options);
        var hash = GetHash(content);
        var fullPath = paths.SafeUnderRoot(Path.Combine(paths.Root, RelativePath(hash)));
        if (File.Exists(fullPath))
        {
            var stored = await File.ReadAllBytesAsync(fullPath, ct);
            if (!content.AsSpan().SequenceEqual(stored))
                throw new IOException("O artefato narrativo não corresponde ao hash gravado no caminho.");
            return hash;
        }

        Directory.CreateDirectory(Path.GetDirectoryName(fullPath)!);
        var temporaryPath = $"{fullPath}.{Guid.NewGuid():N}.tmp";
        var ownsTemporaryFile = false;
        try
        {
            await using (var stream = new FileStream(temporaryPath, FileMode.CreateNew, FileAccess.Write, FileShare.None,
                bufferSize: 4096, options: FileOptions.Asynchronous | FileOptions.WriteThrough))
            {
                ownsTemporaryFile = true;
                await stream.WriteAsync(content, ct);
            }

            // Publish complete bytes before committing a database reference. An interrupted commit may leave a
            // complete unreferenced blob, which the next retry can safely reuse by hash.
            File.Move(temporaryPath, fullPath);
            ownsTemporaryFile = false;
        }
        finally
        {
            if (ownsTemporaryFile)
                File.Delete(temporaryPath);
        }

        return hash;
    }

    internal static string RelativePath(string hash) => $"production/brief-artifacts/{hash}.json";
    internal static string GetHash(byte[] content) => Convert.ToHexStringLower(SHA256.HashData(content));
}
