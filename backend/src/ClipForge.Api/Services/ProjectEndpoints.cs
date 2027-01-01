using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>The projects: the video that comes in, its transcript and what is running for it.</summary>
public static class ProjectEndpoints
{
    public static IEndpointRouteBuilder MapProjectEndpoints(this IEndpointRouteBuilder endpoints)
    {
        endpoints.MapGet("/api/projects/{id:guid}/waveform", async (Guid id, WaveformService waveforms, CancellationToken ct) =>
        {
            try { return Results.File(await waveforms.GetOrCreateAsync(id, ct), "image/png"); }
            catch (KeyNotFoundException) { return ApiError.ProjectNotFound(); }
            catch (InvalidOperationException ex) { return ApiError.Invalid(ex.Message, "waveform_unavailable"); }
        })
            .WithSummary("Devolve a imagem da onda do áudio do original, desenhada na primeira vez.");

        endpoints.MapPost("/api/projects", (HttpRequest request, AppPaths paths, MediaService media, IDbContextFactory<AppDbContext> factory,
            IConfiguration config, CancellationToken ct) => ProjectUpload.ReceiveAsync(request, paths, media, factory, config, ct))
            .WithSummary("Cria um projeto com um vídeo enviado pelo navegador. Para um arquivo deste computador, use /api/projects/local, que não copia.").DisableAntiforgery();

        endpoints.MapGet("/api/projects", async (IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var incompleteDownloads = db.Jobs.Where(j => j.Kind == JobKinds.Download && j.Status != JobStatus.Completed && j.ProjectId != null).Select(j => j.ProjectId!.Value);
            return Results.Ok((await db.Projects.AsNoTracking().Include(p => p.Clips).Where(p => !incompleteDownloads.Contains(p.Id)).ToListAsync(ct)).OrderByDescending(p => p.CreatedAt).Select(ProjectDto.From));
        })
            .WithSummary("Lista os projetos de vídeo gravado ou baixado, com os cortes. Não inclui produções, animações nem carrosséis.");

        endpoints.MapGet("/api/projects/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var project = await db.Projects.AsNoTracking().Include(p => p.Clips).FirstOrDefaultAsync(p => p.Id == id, ct);
            return project is null ? ApiError.ProjectNotFound() : Results.Ok(ProjectDetailsDto.From(project));
        })
            .WithSummary("Lê um projeto de vídeo: medidas do original, autorização, nomes para a transcrição e cortes.");

        endpoints.MapDelete("/api/projects/{id:guid}", async (Guid id, ProjectDeletionService projects, CancellationToken ct) =>
        {
            try { return Results.Ok(await projects.DeleteAsync(id, ct)); }
            catch (KeyNotFoundException) { return ApiError.ProjectNotFound(); }
            catch (InvalidOperationException exception) { return ApiError.Conflict("project_busy", exception.Message); }
        })
            .WithSummary("Apaga o projeto com cortes, renders, transcrição e o vídeo que o ClipForge guardou. Não tem volta. Um vídeo local do usuário fica.");

        endpoints.MapGet("/api/projects/{id:guid}/video", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var path = await db.Projects.Where(p => p.Id == id).Select(p => p.SourcePath).FirstOrDefaultAsync(ct);
            if (path is null) return ApiError.ProjectNotFound();
            return File.Exists(path) ? Results.File(path, VideoContentType(path), enableRangeProcessing: true)
                : ApiError.NotFound("source_video_not_found", "O vídeo deste projeto não está mais no lugar em que estava.");
        })
            .WithSummary("Toca o vídeo original do projeto.");

        endpoints.MapPost("/api/projects/{id:guid}/transcribe", async (Guid id, TranscribeRequest? request, TranscriptionRequests transcriptions, JobQueue queue, CancellationToken ct) =>
        {
            try
            {
                var (job, created) = await transcriptions.RequestAsync(id, request, ct);
                if (created) queue.Enqueue(job.Id);
                return Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
            }
            catch (KeyNotFoundException) { return ApiError.ProjectNotFound(); }
            catch (ArgumentException ex) { return ApiError.Invalid(ex.Message); }
            catch (TranscriptionBusyException ex) { return ApiError.Conflict("transcription_in_progress", ex.Message); }
        })
            .WithSummary("Pede a transcrição do vídeo inteiro ou só de alguns trechos, com os nomes que o Whisper costuma errar.");

        endpoints.MapGet("/api/projects/{id:guid}/transcript", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var project = await db.Projects.AsNoTracking().FirstOrDefaultAsync(p => p.Id == id, ct);
            if (project is null) return ApiError.ProjectNotFound();
            if (project.TranscriptJsonPath is null || !File.Exists(project.TranscriptJsonPath)) return ApiError.NotFound("transcript_not_found", "Este projeto ainda não tem transcrição.");
            return Results.File(project.TranscriptJsonPath, "application/json");
        })
            .WithSummary("Devolve a transcrição atual do projeto, em JSON.");

        endpoints.MapGet("/api/projects/{id:guid}/jobs/active", async (Guid id, IDbContextFactory<AppDbContext> factory,
            DownloadProgressStore progress, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var jobs = await db.Jobs.AsNoTracking()
                .Where(item => item.ProjectId == id && (item.Status == JobStatus.Queued || item.Status == JobStatus.Running))
                .ToListAsync(ct);
            var job = jobs.MaxBy(item => item.CreatedAt);
            JobDto? result = job is null ? null : JobDto.From(job, progress.Get(job.Id));
            return Results.Ok(new { job = result });
        })
            .WithSummary("Lê o trabalho mais novo do projeto que está na fila ou rodando. Sem nenhum, job vem nulo.");

        return endpoints;
    }

    private static string VideoContentType(string path) => Path.GetExtension(path).ToLowerInvariant() switch { ".mov" => "video/quicktime", ".mkv" => "video/x-matroska", _ => "video/mp4" };
}
