using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Sources;

/// <param name="RequestId">Becomes the id of the project, so repeating the request never makes a second one.</param>
public sealed record LocalSourceRequest(Guid RequestId, string? Path, string? Name, bool AuthorizationConfirmed, string? AuthorizationType,
    string? AuthorizationNotes, string? OriginalCreator, string? SourceReference);

/// <summary>Makes a project from a video that is already on this computer, reading it where it is (docs/index.html#fonte-local).</summary>
public sealed class LocalSourceImporter(IDbContextFactory<AppDbContext> factory, AppPaths paths, MediaService media)
{
    public async Task<(ProjectDto Project, bool Created)> ImportAsync(LocalSourceRequest input, CancellationToken ct)
    {
        if (input.RequestId == Guid.Empty) throw new ArgumentException("requestId: envie um UUID novo para cada vídeo.");
        if (!input.AuthorizationConfirmed) throw new ArgumentException("Confirme que possui autorização para usar o conteúdo.");
        var path = CheckPath(input.Path);
        await using var db = await factory.CreateDbContextAsync(ct);
        if (await db.Projects.AsNoTracking().Include(row => row.Clips).SingleOrDefaultAsync(row => row.Id == input.RequestId, ct) is { } known)
            // A later release moves the path, but the project is still the one this request made.
            return known.KeptSourceJson is not null || string.Equals(known.SourcePath, path, StringComparison.OrdinalIgnoreCase) ? (ProjectDto.From(known), false)
                : throw new SequenceConflictException("Este requestId já criou um projeto com outro arquivo.");
        if (!File.Exists(path)) throw new KeyNotFoundException("Arquivo não encontrado neste computador. Confira o caminho completo.");
        MediaProbe probe;
        try { probe = await media.ProbeAsync(path, ct); }
        catch (ProcessFailedException) { throw new SequenceMediaException("O ffprobe não conseguiu ler este arquivo como vídeo."); }
        if (!probe.HasVideo) throw new SequenceMediaException("O arquivo não contém uma trilha de vídeo válida.");
        var name = string.IsNullOrWhiteSpace(input.Name) ? Path.GetFileNameWithoutExtension(path) : input.Name.Trim();
        if (name.Length > 200) throw new ArgumentException("name: use até 200 caracteres.");
        if (AppPaths.IsReservedProjectClipsName(name)) throw new ArgumentException("name: «Originais» é reservado para vídeos-fonte. Escolha outro nome.");
        var project = new Project
        {
            Id = input.RequestId, Name = name, OriginalFileName = Path.GetFileName(path), SourcePath = path, SourceIsExternal = true,
            DurationSeconds = probe.DurationSeconds, Width = probe.Width, Height = probe.Height, Fps = probe.Fps, VideoCodec = probe.VideoCodec,
            AudioCodec = probe.AudioCodec, HasAudio = probe.HasAudio, FileSizeBytes = new FileInfo(path).Length,
            OriginalCreator = input.OriginalCreator?.Trim() ?? "", SourceReference = input.SourceReference?.Trim() ?? "",
            AuthorizationType = input.AuthorizationType?.Trim() ?? "", AuthorizationNotes = input.AuthorizationNotes?.Trim() ?? ""
        };
        Directory.CreateDirectory(paths.Project(project.Id));
        db.Projects.Add(project);
        await db.SaveChangesAsync(ct);
        return (ProjectDto.From(project), true);
    }

    private string CheckPath(string? value)
    {
        var text = value?.Trim().Trim('"') ?? "";
        if (!Path.IsPathFullyQualified(text)) throw new ArgumentException(@"path: envie o caminho completo do arquivo, como D:\Lives\gravacao.mkv.");
        // «\\server\share», «\\?\» and «\\.\» reach other machines and devices; a second colon opens a hidden stream of a file.
        if (text.StartsWith(@"\\", StringComparison.Ordinal) || text.StartsWith("//", StringComparison.Ordinal) || text.IndexOf(':', 2) >= 0)
            throw new ArgumentException("path: use um arquivo de uma unidade deste computador.");
        var full = Path.GetFullPath(text);
        if (!ProjectValidation.AllowedExtensions.Contains(Path.GetExtension(full))) throw new ArgumentException("path: formato inválido. Use MP4, MOV ou MKV.");
        // ClipForge deletes what is inside its data folder together with the project that owns it.
        if (full.StartsWith(paths.Root.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("path: este arquivo está dentro da pasta de dados do ClipForge. Use o arquivo de origem.");
        return full;
    }
}
