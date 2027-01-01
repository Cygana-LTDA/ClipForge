using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>
/// The video that the browser sends (<c>POST /api/projects</c>). With a <c>requestId</c>, which becomes the id of the project, asking again gives the
/// project that the first time made, as <see cref="Sources.LocalSourceImporter"/> does. So the folder of a request may already hold the original of
/// another one, equal to it: each writes to a file of its own, and deletes only what it made.
/// </summary>
internal static class ProjectUpload
{
    // Looking for the project, giving the original its name and writing the row are one step: two equal requests at once make one project.
    private static readonly SemaphoreSlim Placing = new(1, 1);

    /// <summary>The disk may fill in the temporary folder of the system, where a big form is kept while it is read, or here, in the write and in the move.</summary>
    internal static async Task<IResult> ReceiveAsync(HttpRequest request, AppPaths paths, MediaService media, IDbContextFactory<AppDbContext> factory,
        IConfiguration config, CancellationToken ct)
    {
        try { return await MakeAsync(request, paths, media, factory, config, ct); }
        catch (IOException error) when (FullDisk.Stopped(error))
        {
            // A browser that is still sending some gigabytes loses the connection before it reads an early answer, and shows a failure of the network.
            await request.Body.CopyToAsync(Stream.Null, ct);
            return ApiError.Result(StatusCodes.Status422UnprocessableEntity, "disk_full", "Falta espaço em disco para receber este vídeo. Libere espaço e envie de novo.");
        }
    }

    private static async Task<IResult> MakeAsync(HttpRequest request, AppPaths paths, MediaService media, IDbContextFactory<AppDbContext> factory,
        IConfiguration config, CancellationToken ct)
    {
        if (!request.HasFormContentType) return ApiError.Invalid("Envie o vídeo como multipart/form-data.", "invalid_content_type");
        IFormCollection form;
        try { form = await request.ReadFormAsync(ct); }
        catch (InvalidDataException) { return ApiError.Invalid("O formulário enviado está incompleto ou passa do limite.", "invalid_form"); }
        var file = form.Files.GetFile("file");
        if (file is null || file.Length == 0) return ApiError.Invalid("Selecione um vídeo.", "missing_file");
        if (!bool.TryParse(form["authorizationConfirmed"], out var authorized) || !authorized)
            return ApiError.Invalid("Confirme que possui autorização para usar o conteúdo.", "authorization_required");
        var extension = Path.GetExtension(file.FileName).ToLowerInvariant();
        if (!ProjectValidation.AllowedExtensions.Contains(extension)) return ApiError.Invalid("Formato inválido. Use MP4, MOV ou MKV.", "invalid_video_format");
        var maxBytes = config.GetValue<long?>("Storage:MaxUploadBytes") ?? 10L * 1024 * 1024 * 1024;
        if (file.Length > maxBytes) return ApiError.Invalid("O arquivo excede o limite configurado.", "request_too_large");
        var name = string.IsNullOrWhiteSpace(form["name"]) ? Path.GetFileNameWithoutExtension(file.FileName) : form["name"].ToString().Trim();
        if (AppPaths.IsReservedProjectClipsName(name))
            return ApiError.Invalid("«Originais» é reservado para vídeos-fonte; escolha outro nome para o projeto.", "reserved_name");
        var id = Guid.NewGuid();
        if (form["requestId"].ToString() is { Length: > 0 } asked && (!Guid.TryParse(asked, out id) || id == Guid.Empty))
            return ApiError.Invalid("requestId: envie um UUID novo para cada vídeo.", "invalid_request_id");

        if (await FindAsync(factory, id, ct) is { } known) return await AgainAsync(known, file, ct);
        // Beside the folders of the projects: on the same disk, so it takes its place in one move, and out of a folder that may be of another request.
        var arriving = paths.SafeUnderRoot(Path.Combine(paths.Root, "projects", $"envio-{Guid.NewGuid():N}.parcial"));
        try
        {
            await using (var stream = new FileStream(arriving, FileMode.CreateNew, FileAccess.Write, FileShare.None, 1024 * 1024, true))
                await file.CopyToAsync(stream, ct);
            MediaProbe probe;
            try { probe = await media.ProbeAsync(arriving, ct); }
            catch (ProcessFailedException) { return ApiError.Invalid("O ffprobe não conseguiu ler este arquivo como vídeo.", "invalid_video"); }
            if (!probe.HasVideo) return ApiError.Invalid("O arquivo não contém uma trilha de vídeo válida.", "invalid_video");
            var project = new Project
            {
                Id = id,
                Name = name,
                OriginalFileName = Path.GetFileName(file.FileName),
                SourcePath = Path.Combine(paths.Project(id), "source" + extension),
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
            return await PlaceAsync(factory, project, arriving, ct) is { } first ? await AgainAsync(first, file, ct)
                : Results.Created($"/api/projects/{id}", ProjectDto.From(project));
        }
        finally { File.Delete(arriving); }
    }

    /// <summary>The original under its name and the row of the project, or neither. Null, or the project that an equal request made meanwhile.</summary>
    private static async Task<Project?> PlaceAsync(IDbContextFactory<AppDbContext> factory, Project project, string arriving, CancellationToken ct)
    {
        await Placing.WaitAsync(ct);
        try
        {
            if (await FindAsync(factory, project.Id, ct) is { } first) return first;
            var folder = Path.GetDirectoryName(project.SourcePath)!;
            var known = Directory.Exists(folder);
            Directory.CreateDirectory(folder);
            // Without a project, a file here is what a stop between the move and the row left: nobody owns it, and the move does not write over it.
            var left = File.Exists(project.SourcePath) && await SameBytesAsync(project.SourcePath, File.OpenRead(arriving), ct);
            if (!left) File.Move(arriving, project.SourcePath);
            try
            {
                await using var db = await factory.CreateDbContextAsync(ct);
                db.Projects.Add(project);
                // Not cancelled half way: a row that was written must not lose its file.
                await db.SaveChangesAsync(CancellationToken.None);
            }
            catch when (!left)
            {
                File.Delete(project.SourcePath);
                if (!known) Directory.Delete(folder);
                throw;
            }
            return null;
        }
        finally { Placing.Release(); }
    }

    private static async Task<Project?> FindAsync(IDbContextFactory<AppDbContext> factory, Guid id, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        return await db.Projects.AsNoTracking().Include(row => row.Clips).SingleOrDefaultAsync(row => row.Id == id, ct);
    }

    private static async Task<IResult> AgainAsync(Project known, IFormFile file, CancellationToken ct)
    {
        // A released original left only its pieces, so the name is what there is to compare.
        var same = known.KeptSourceJson is not null || !File.Exists(known.SourcePath) ? known.OriginalFileName == Path.GetFileName(file.FileName)
            : known.FileSizeBytes == file.Length && await SameBytesAsync(known.SourcePath, file.OpenReadStream(), ct);
        return same ? Results.Ok(ProjectDto.From(known)) : ApiError.Conflict("request_id_in_use", "Este requestId já criou um projeto com outro arquivo.");
    }

    private static async Task<bool> SameBytesAsync(string path, Stream other, CancellationToken ct)
    {
        await using var second = other;
        await using var first = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete, 1, true);
        if (first.Length != second.Length) return false;
        var (left, right) = (new byte[1024 * 1024], new byte[1024 * 1024]);
        int read;
        while ((read = await first.ReadAtLeastAsync(left, left.Length, throwOnEndOfStream: false, ct)) > 0)
            if (await second.ReadAtLeastAsync(right.AsMemory(0, read), read, throwOnEndOfStream: false, ct) != read || !left.AsSpan(0, read).SequenceEqual(right.AsSpan(0, read))) return false;
        return true;
    }
}
