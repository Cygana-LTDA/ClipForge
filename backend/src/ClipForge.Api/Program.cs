using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.AspNetCore.Http.Features;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.UseUrls(builder.Configuration["Urls"] ?? "http://127.0.0.1:5187");
var maxUploadBytes = builder.Configuration.GetValue<long?>("Storage:MaxUploadBytes") ?? 10L * 1024 * 1024 * 1024;
builder.WebHost.ConfigureKestrel(options => options.Limits.MaxRequestBodySize = maxUploadBytes);
builder.Services.Configure<FormOptions>(options => options.MultipartBodyLengthLimit = maxUploadBytes);
var dataRoot = Path.GetFullPath(Path.Combine(builder.Environment.ContentRootPath, builder.Configuration["Storage:DataRoot"] ?? "../../../data"));
Directory.CreateDirectory(dataRoot);

builder.Services.Configure<StorageOptions>(builder.Configuration.GetSection("Storage"));
builder.Services.AddSingleton(new AppPaths(dataRoot));
builder.Services.AddDbContextFactory<AppDbContext>(o => o.UseSqlite($"Data Source={Path.Combine(dataRoot, "database", "clipforge.db")}"));
builder.Services.AddSingleton<ProcessRunner>();
builder.Services.AddSingleton<IExternalProcessRunner>(sp => sp.GetRequiredService<ProcessRunner>());
builder.Services.AddSingleton<MediaService>();
builder.Services.AddSingleton<TranscriptService>();
builder.Services.AddSingleton<TranscriptRevisionService>();
builder.Services.AddSingleton<YoutubeDownloadService>();
builder.Services.AddSingleton<DownloadProgressStore>();
builder.Services.AddSingleton<DownloadCoordinator>();
builder.Services.AddSingleton<JobQueue>();
builder.Services.AddHostedService(sp => sp.GetRequiredService<JobQueue>());
builder.Services.AddProblemDetails();
builder.Services.AddOpenApi();
builder.Services.AddCors(o => o.AddDefaultPolicy(p => p
    .SetIsOriginAllowed(origin => Uri.TryCreate(origin, UriKind.Absolute, out var uri) &&
        (uri.Host == "localhost" || uri.Host == "127.0.0.1"))
    .AllowAnyHeader().AllowAnyMethod()));

var app = builder.Build();
app.UseExceptionHandler();
app.UseCors();
if (app.Environment.IsDevelopment()) app.MapOpenApi();

await using (var scope = app.Services.CreateAsyncScope())
{
    var db = await scope.ServiceProvider.GetRequiredService<IDbContextFactory<AppDbContext>>().CreateDbContextAsync();
    Directory.CreateDirectory(Path.GetDirectoryName(db.Database.GetDbConnection().DataSource)!);
    await db.Database.MigrateAsync();
    await scope.ServiceProvider.GetRequiredService<TranscriptRevisionService>().BackfillExistingAsync(default);
}

app.MapGet("/api/health", () => Results.Ok(new { status = "ok" }));

app.MapGet("/api/downloads/dependencies", async (YoutubeDownloadService youtube, CancellationToken ct) =>
    Results.Ok(await youtube.CheckDependenciesAsync(ct)));

app.MapPost("/api/downloads/metadata", async (YoutubeMetadataRequest input, YoutubeDownloadService youtube, CancellationToken ct) =>
{
    try { return Results.Ok(await youtube.GetMetadataAsync(input.Url, ct)); }
    catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapPost("/api/downloads", async (YoutubeDownloadRequest input, YoutubeDownloadService youtube, DownloadCoordinator coordinator,
    AppPaths paths, IDbContextFactory<AppDbContext> factory, JobQueue queue, CancellationToken ct) =>
{
    if (!input.AuthorizationConfirmed) return Results.BadRequest(new { error = "Confirme que possui autorização para usar o conteúdo." });
    if (string.IsNullOrWhiteSpace(input.AuthorizationType)) return Results.BadRequest(new { error = "Informe o tipo de autorização." });
    if (!DownloadQualities.All.Contains(input.Quality)) return Results.BadRequest(new { error = "Qualidade de download inválida." });
    YoutubeVideoMetadata metadata;
    try { metadata = await youtube.GetMetadataAsync(input.Url, ct); }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }

    await coordinator.Gate.WaitAsync(ct);
    try
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var canonicalUrl = string.IsNullOrWhiteSpace(metadata.WebpageUrl) ? input.Url : metadata.WebpageUrl;
        var existing = await db.Projects.AsNoTracking().FirstOrDefaultAsync(p => p.SourceReference == canonicalUrl, ct);
        if (existing is not null)
        {
            var active = await db.Jobs.AsNoTracking().FirstOrDefaultAsync(j => j.ProjectId == existing.Id && j.Kind == JobKinds.Download &&
                (j.Status == JobStatus.Queued || j.Status == JobStatus.Running), ct);
            if (active is not null) return Results.Accepted($"/api/jobs/{active.Id}", JobDto.From(active));
            if (File.Exists(existing.SourcePath)) return Results.Conflict(new { error = "Este vídeo já foi importado.", projectId = existing.Id });
        }

        var id = Guid.NewGuid();
        var folder = paths.Project(id); Directory.CreateDirectory(folder);
        var project = new Project
        {
            Id = id, Name = metadata.Title, OriginalFileName = $"{metadata.Id}.mp4", SourcePath = Path.Combine(folder, "source.mp4"),
            DurationSeconds = metadata.DurationSeconds, OriginalCreator = metadata.Uploader ?? "",
            SourceReference = canonicalUrl, AuthorizationType = input.AuthorizationType.Trim(), AuthorizationNotes = input.AuthorizationNotes?.Trim() ?? ""
        };
        var job = Job.Create(JobKinds.Download, projectId: id);
        var requestPath = Path.Combine(folder, "download-request.json");
        await File.WriteAllTextAsync(requestPath, JsonSerializer.Serialize(new DownloadJobPayload(canonicalUrl, input.Quality, metadata.Id)), ct);
        try
        {
            db.Projects.Add(project); db.Jobs.Add(job); await db.SaveChangesAsync(ct); queue.Enqueue(job.Id);
            return Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
        }
        catch
        {
            try { Directory.Delete(folder, true); } catch { }
            throw;
        }
    }
    finally { coordinator.Gate.Release(); }
});

app.MapPost("/api/projects", async (HttpRequest request, AppPaths paths, MediaService media,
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

        var project = new Project
        {
            Id = id, Name = string.IsNullOrWhiteSpace(form["name"]) ? Path.GetFileNameWithoutExtension(file.FileName) : form["name"].ToString().Trim(),
            OriginalFileName = Path.GetFileName(file.FileName), SourcePath = sourcePath,
            DurationSeconds = probe.DurationSeconds, Width = probe.Width, Height = probe.Height,
            Fps = probe.Fps, VideoCodec = probe.VideoCodec, AudioCodec = probe.AudioCodec,
            HasAudio = probe.HasAudio, FileSizeBytes = file.Length,
            OriginalCreator = form["originalCreator"].ToString().Trim(), SourceReference = form["sourceReference"].ToString().Trim(),
            AuthorizationType = form["authorizationType"].ToString().Trim(), AuthorizationNotes = form["authorizationNotes"].ToString().Trim()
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

app.MapGet("/api/projects", async (IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var incompleteDownloads = db.Jobs.Where(j => j.Kind == JobKinds.Download && j.Status != JobStatus.Completed && j.ProjectId != null).Select(j => j.ProjectId!.Value);
    return Results.Ok((await db.Projects.AsNoTracking().Where(p => !incompleteDownloads.Contains(p.Id)).ToListAsync(ct)).OrderByDescending(p => p.CreatedAt).Select(ProjectDto.From));
});

app.MapGet("/api/projects/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var project = await db.Projects.AsNoTracking().Include(p => p.Clips).FirstOrDefaultAsync(p => p.Id == id, ct);
    return project is null ? Results.NotFound() : Results.Ok(ProjectDetailsDto.From(project));
});

app.MapGet("/api/projects/{id:guid}/video", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var path = await db.Projects.Where(p => p.Id == id).Select(p => p.SourcePath).FirstOrDefaultAsync(ct);
    return path is null || !File.Exists(path) ? Results.NotFound() : Results.File(path, VideoContentType(path), enableRangeProcessing: true);
});

app.MapPost("/api/projects/{id:guid}/transcribe", async (Guid id, IDbContextFactory<AppDbContext> factory, JobQueue queue, CancellationToken ct) =>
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

app.MapGet("/api/projects/{id:guid}/transcript", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var project = await db.Projects.AsNoTracking().FirstOrDefaultAsync(p => p.Id == id, ct);
    if (project?.TranscriptJsonPath is null || !File.Exists(project.TranscriptJsonPath)) return Results.NotFound();
    return Results.File(project.TranscriptJsonPath, "application/json");
});

app.MapPost("/api/projects/{id:guid}/clips", async (Guid id, CreateClipRequest input, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var project = await db.Projects.FindAsync([id], ct);
    if (project is null) return Results.NotFound();
    var error = ProjectValidation.ValidateInterval(input.StartSeconds, input.EndSeconds, project.DurationSeconds);
    if (error is not null) return Results.BadRequest(new { error });
    var clip = new Clip { Id = Guid.NewGuid(), ProjectId = id, Title = string.IsNullOrWhiteSpace(input.Title) ? "Novo corte" : input.Title.Trim(), StartSeconds = input.StartSeconds, EndSeconds = input.EndSeconds, SubtitlesEnabled = input.SubtitlesEnabled };
    db.Clips.Add(clip); await db.SaveChangesAsync(ct);
    return Results.Created($"/api/clips/{clip.Id}", ClipDto.From(clip));
});

app.MapGet("/api/projects/{id:guid}/clips", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    return Results.Ok((await db.Clips.AsNoTracking().Where(c => c.ProjectId == id).ToListAsync(ct)).OrderByDescending(c => c.CreatedAt).Select(ClipDto.From));
});

app.MapPost("/api/clips/{id:guid}/render", async (Guid id, IDbContextFactory<AppDbContext> factory, JobQueue queue, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var clip = await db.Clips.FindAsync([id], ct); if (clip is null) return Results.NotFound();
    var active = await db.Jobs.FirstOrDefaultAsync(j => j.ClipId == id && j.Kind == JobKinds.Render && (j.Status == JobStatus.Queued || j.Status == JobStatus.Running), ct);
    if (active is not null) return Results.Accepted($"/api/jobs/{active.Id}", JobDto.From(active));
    var job = Job.Create(JobKinds.Render, clip.ProjectId, id); db.Jobs.Add(job); clip.Status = "queued"; await db.SaveChangesAsync(ct); queue.Enqueue(job.Id);
    return Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
});

app.MapGet("/api/clips/{id:guid}/download", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var clip = await db.Clips.AsNoTracking().FirstOrDefaultAsync(c => c.Id == id, ct);
    return clip?.OutputPath is null || !File.Exists(clip.OutputPath) ? Results.NotFound() : Results.File(clip.OutputPath, "video/mp4", $"{SanitizeFileName(clip.Title)}.mp4", enableRangeProcessing: true);
});

app.MapGet("/api/clips/{id:guid}/preview", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var path = await db.Clips.Where(c => c.Id == id).Select(c => c.OutputPath).FirstOrDefaultAsync(ct);
    return path is null || !File.Exists(path) ? Results.NotFound() : Results.File(path, "video/mp4", enableRangeProcessing: true);
});

app.MapGet("/api/jobs/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, DownloadProgressStore progress, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct); var job = await db.Jobs.AsNoTracking().FirstOrDefaultAsync(j => j.Id == id, ct);
    return job is null ? Results.NotFound() : Results.Ok(JobDto.From(job, progress.Get(job.Id)));
});

app.MapPost("/api/jobs/{id:guid}/cancel", async (Guid id, JobQueue queue, DownloadProgressStore progress, CancellationToken ct) =>
{
    var job = await queue.CancelAsync(id, ct);
    return job is null ? Results.NotFound() : Results.Accepted($"/api/jobs/{id}", JobDto.From(job, progress.Get(id)));
});

app.Run();

static string SanitizeFileName(string value) => string.Concat(value.Select(c => Path.GetInvalidFileNameChars().Contains(c) ? '_' : c));
static string VideoContentType(string path) => Path.GetExtension(path).ToLowerInvariant() switch { ".mov" => "video/quicktime", ".mkv" => "video/x-matroska", _ => "video/mp4" };
public partial class Program { }
