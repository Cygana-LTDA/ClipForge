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
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (InvalidOperationException ex) { return Results.BadRequest(new { error = ex.Message }); }
        });

        endpoints.MapPost("/api/projects", async (HttpRequest request, AppPaths paths, MediaService media,
            IDbContextFactory<AppDbContext> factory, IConfiguration config, CancellationToken ct) =>
        {
            if (!request.HasFormContentType) return Results.BadRequest(new { error = "Envie o vídeo como multipart/form-data." });
            var form = await request.ReadFormAsync(ct);
            var file = form.Files.GetFile("file");
            if (file is null || file.Length == 0) return Results.BadRequest(new { error = "Selecione um vídeo." });
            if (!bool.TryParse(form["authorizationConfirmed"], out var authorized) || !authorized)
                return Results.BadRequest(new { error = "Confirme que possui autorização para usar o conteúdo." });

            var extension = Path.GetExtension(file.FileName).ToLowerInvariant();
            if (!ProjectValidation.AllowedExtensions.Contains(extension))
                return Results.BadRequest(new { error = "Formato inválido. Use MP4, MOV ou MKV." });
            var maxBytes = config.GetValue<long?>("Storage:MaxUploadBytes") ?? 10L * 1024 * 1024 * 1024;
            if (file.Length > maxBytes) return Results.BadRequest(new { error = "O arquivo excede o limite configurado." });

            var id = Guid.NewGuid();
            var folder = paths.Project(id);
            Directory.CreateDirectory(folder);
            var sourcePath = Path.Combine(folder, "source" + extension);
            try
            {
                await using (var stream = new FileStream(sourcePath, FileMode.CreateNew, FileAccess.Write, FileShare.None, 1024 * 1024, true))
                    await file.CopyToAsync(stream, ct);
                var probe = await media.ProbeAsync(sourcePath, ct);
                if (!probe.HasVideo) throw new InvalidOperationException("O arquivo não contém uma trilha de vídeo válida.");

                var projectName = string.IsNullOrWhiteSpace(form["name"]) ? Path.GetFileNameWithoutExtension(file.FileName) : form["name"].ToString().Trim();
                if (AppPaths.IsReservedProjectClipsName(projectName))
                    throw new InvalidOperationException("'Originais' é reservado para vídeos-fonte; escolha outro nome para o projeto.");
                var project = new Project
                {
                    Id = id,
                    Name = projectName,
                    OriginalFileName = Path.GetFileName(file.FileName),
                    SourcePath = sourcePath,
                    DurationSeconds = probe.DurationSeconds,
                    Width = probe.Width,
                    Height = probe.Height,
                    Fps = probe.Fps,
                    VideoCodec = probe.VideoCodec,
                    AudioCodec = probe.AudioCodec,
                    HasAudio = probe.HasAudio,
                    FileSizeBytes = file.Length,
                    OriginalCreator = form["originalCreator"].ToString().Trim(),
                    SourceReference = form["sourceReference"].ToString().Trim(),
                    AuthorizationType = form["authorizationType"].ToString().Trim(),
                    AuthorizationNotes = form["authorizationNotes"].ToString().Trim()
                };
                await using var db = await factory.CreateDbContextAsync(ct);
                db.Projects.Add(project); await db.SaveChangesAsync(ct);
                return Results.Created($"/api/projects/{id}", ProjectDto.From(project));
            }
            catch (Exception ex)
            {
                if (File.Exists(sourcePath)) File.Delete(sourcePath);
                return Results.BadRequest(new { error = ex.Message });
            }
        }).DisableAntiforgery();

        endpoints.MapGet("/api/projects", async (IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var incompleteDownloads = db.Jobs.Where(j => j.Kind == JobKinds.Download && j.Status != JobStatus.Completed && j.ProjectId != null).Select(j => j.ProjectId!.Value);
            return Results.Ok((await db.Projects.AsNoTracking().Include(p => p.Clips).Where(p => !incompleteDownloads.Contains(p.Id)).ToListAsync(ct)).OrderByDescending(p => p.CreatedAt).Select(ProjectDto.From));
        });

        endpoints.MapGet("/api/projects/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var project = await db.Projects.AsNoTracking().Include(p => p.Clips).FirstOrDefaultAsync(p => p.Id == id, ct);
            return project is null ? Results.NotFound() : Results.Ok(ProjectDetailsDto.From(project));
        });

        endpoints.MapDelete("/api/projects/{id:guid}", async (Guid id, ProjectDeletionService projects, CancellationToken ct) =>
        {
            try { return Results.Ok(await projects.DeleteAsync(id, ct)); }
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (InvalidOperationException exception) { return Results.Conflict(new { error = exception.Message }); }
        });

        endpoints.MapGet("/api/projects/{id:guid}/video", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var path = await db.Projects.Where(p => p.Id == id).Select(p => p.SourcePath).FirstOrDefaultAsync(ct);
            return path is null || !File.Exists(path) ? Results.NotFound() : Results.File(path, VideoContentType(path), enableRangeProcessing: true);
        });

        endpoints.MapPost("/api/projects/{id:guid}/transcribe", async (Guid id, IDbContextFactory<AppDbContext> factory, JobQueue queue, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var project = await db.Projects.FindAsync([id], ct);
            if (project is null) return Results.NotFound();
            if (!project.HasAudio) return Results.BadRequest(new { error = "Este vídeo não possui áudio." });
            var active = await db.Jobs.FirstOrDefaultAsync(j => j.ProjectId == id && j.Kind == JobKinds.Transcribe && (j.Status == JobStatus.Queued || j.Status == JobStatus.Running), ct);
            if (active is not null) return Results.Accepted($"/api/jobs/{active.Id}", JobDto.From(active));
            var job = Job.Create(JobKinds.Transcribe, projectId: id); db.Jobs.Add(job); await db.SaveChangesAsync(ct); queue.Enqueue(job.Id);
            return Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
        });

        endpoints.MapGet("/api/projects/{id:guid}/transcript", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var project = await db.Projects.AsNoTracking().FirstOrDefaultAsync(p => p.Id == id, ct);
            if (project?.TranscriptJsonPath is null || !File.Exists(project.TranscriptJsonPath)) return Results.NotFound();
            return Results.File(project.TranscriptJsonPath, "application/json");
        });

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
        });

        return endpoints;
    }

    private static string VideoContentType(string path) => Path.GetExtension(path).ToLowerInvariant() switch { ".mov" => "video/quicktime", ".mkv" => "video/x-matroska", _ => "video/mp4" };
}
