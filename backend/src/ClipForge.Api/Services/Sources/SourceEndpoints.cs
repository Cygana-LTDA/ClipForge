using System.Globalization;
using ClipForge.Api.Data;
using ClipForge.Api.Services.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Sources;

public static class SourceEndpoints
{
    /// <summary>Where the video of a project comes from and what is kept of it (docs/index.html#api-fonte).</summary>
    public static void MapSources(this WebApplication app)
    {
        app.MapPost("/api/projects/local", (LocalSourceRequest input, LocalSourceImporter importer, CancellationToken ct) => RunAsync(async () =>
        {
            var (project, created) = await importer.ImportAsync(input, ct);
            return created ? Results.Created($"/api/projects/{project.Id}", project) : Results.Ok(project);
        }));
        var pieces = app.MapGroup("/api/projects/{projectId:guid}/source-pieces");
        pieces.MapGet("", (Guid projectId, SourcePiecesService service, CancellationToken ct) =>
            RunAsync(async () => Results.Ok(await service.StateAsync(projectId, ct))));
        pieces.MapPost("", (Guid projectId, KeepSourceRequest input, SourcePiecesService service, CancellationToken ct) => RunAsync(async () =>
        {
            var state = await service.KeepAsync(projectId, input, ct);
            return Results.Accepted($"/api/jobs/{state.Retention!.JobId}", state);
        }));
        pieces.MapPost("/{retentionId:guid}/release", (Guid projectId, Guid retentionId, ReleaseSourceRequest input, SourcePiecesService service, CancellationToken ct) =>
            RunAsync(async () => Results.Ok(await service.ReleaseAsync(projectId, retentionId, input, ct))));
        app.MapGet("/api/projects/{projectId:guid}/source-frame", (Guid projectId, decimal seconds, IDbContextFactory<AppDbContext> factory,
            IExternalProcessRunner runner, CancellationToken ct) => RunAsync(async () => Results.File(await FrameAsync(projectId, seconds, factory, runner, ct), "image/jpeg")));
        app.MapGet("/api/projects/{projectId:guid}/source-shots", (Guid projectId, decimal from, decimal to, string? aspect, SourceShots shots, CancellationToken ct) =>
            RunAsync(async () => Results.Ok(await shots.ReadAsync(projectId, from, to, aspect, ct))));
    }

    // A still for the browsers that cannot play the container or the codec of the original.
    private static readonly SemaphoreSlim FrameSlot = new(1, 1);

    private static async Task<byte[]> FrameAsync(Guid projectId, decimal seconds, IDbContextFactory<AppDbContext> factory, IExternalProcessRunner runner, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == projectId, ct) ?? throw new KeyNotFoundException("Projeto não encontrado.");
        if (seconds < 0 || seconds > (decimal)project.DurationSeconds) throw new ArgumentException("seconds: use um instante dentro do vídeo.");
        KeptSource.Of(project)?.Require(seconds, seconds);
        var output = Path.Combine(Path.GetTempPath(), $"clipforge-frame-{Guid.NewGuid():N}.jpg");
        await FrameSlot.WaitAsync(ct);
        try
        {
            await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file",
                "-ss", seconds.ToString("0.###", CultureInfo.InvariantCulture), "-i", project.SourcePath, "-frames:v", "1", "-an",
                "-vf", "scale=w='min(1280,iw)':h=-2", "-q:v", "4", output], ct, timeout: TimeSpan.FromMinutes(1));
            return await File.ReadAllBytesAsync(output, ct);
        }
        catch (Exception error) when (error is ProcessFailedException or FileNotFoundException)
        {
            throw new SequenceMediaException("Não foi possível ler este instante do vídeo original.");
        }
        finally
        {
            FrameSlot.Release();
            File.Delete(output);
        }
    }

    private static async Task<IResult> RunAsync(Func<Task<IResult>> operation)
    {
        try { return await operation(); }
        catch (ArgumentException error) { return Results.BadRequest(new { error = error.Message }); }
        catch (KeyNotFoundException error) { return Results.NotFound(new { error = error.Message }); }
        catch (SequenceConflictException error) { return Results.Conflict(new { error = error.Message }); }
        catch (SequenceMediaException error) { return Results.UnprocessableEntity(new { error = error.Message }); }
    }
}
