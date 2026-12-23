using System.Collections.Concurrent;
using ClipForge.Api.Data;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed class WaveformService(
    IDbContextFactory<AppDbContext> factory,
    AppPaths paths,
    MediaService media)
{
    private readonly ConcurrentDictionary<Guid, SemaphoreSlim> _locks = new();

    public async Task<string> GetOrCreateAsync(Guid projectId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.AsNoTracking().FirstOrDefaultAsync(item => item.Id == projectId, ct)
            ?? throw new KeyNotFoundException("Projeto não encontrado.");
        if (!project.HasAudio) throw new InvalidOperationException("O projeto não possui áudio para gerar waveform.");
        var output = Path.Combine(paths.Project(projectId), "waveform.png");
        if (File.Exists(output)) return output;
        var gate = _locks.GetOrAdd(projectId, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(ct);
        try
        {
            if (!File.Exists(output) && Sources.KeptSource.Of(project) is not null)
                throw new InvalidOperationException("O original deste projeto foi liberado antes de a onda do áudio ser desenhada.");
            if (!File.Exists(output)) await media.GenerateWaveformAsync(project.SourcePath, output, ct);
            return output;
        }
        finally { gate.Release(); }
    }
}
