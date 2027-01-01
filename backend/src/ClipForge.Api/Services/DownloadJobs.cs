using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

/// <summary>The downloads that become a project (<see cref="JobKinds.Download"/>) or an MP3 (<see cref="JobKinds.DownloadAudio"/>).</summary>
public sealed class DownloadJobs(AppPaths paths, MediaService media, YoutubeDownloadService youtube, DownloadedVideoStorage downloadedVideos,
    DownloadProgressStore downloadProgress, ILogger<DownloadJobs> logger)
{
    internal JobDefinition Video => new(JobKinds.Download, JobLane.Downloads, RunVideoAsync)
        { KeepsOutcome = true, CleanupAsync = CleanupVideoAsync, ProjectsAsync = RecordedJobProjects.Find };

    internal JobDefinition Audio => new(JobKinds.DownloadAudio, JobLane.Downloads, RunAudioAsync)
        { KeepsOutcome = true, CleanupAsync = CleanupAudioAsync, ProjectsAsync = JobProjects.None };

    private async Task RunVideoAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var project = await db.Projects.FindAsync([job.ProjectId!.Value], ct) ?? throw new InvalidOperationException("Projeto de download não encontrado.");
        var folder = paths.Project(project.Id);
        var requestPath = Path.Combine(folder, "download-request.json");
        if (!File.Exists(requestPath)) throw new InvalidOperationException("Configuração do download não encontrada.");
        await using var requestStream = File.OpenRead(requestPath);
        var payload = await JsonSerializer.DeserializeAsync<DownloadJobPayload>(requestStream, cancellationToken: ct)
            ?? throw new InvalidOperationException("Configuração do download inválida.");
        downloadProgress.Set(job.Id, new("starting", 1, null, null, null, null));
        var destination = downloadedVideos.PathFor(payload.VideoId);
        var destinationExisted = File.Exists(destination);
        var downloadTimer = PipelineTimings.Start();
        var source = await youtube.DownloadToFileAsync(payload.Url, payload.Quality, destination,
            p => downloadProgress.Set(job.Id, p), ct, payload.LiveFromStart, section: payload.Section);
        PipelineTimings.Record(job, "download", downloadTimer.Elapsed, destinationExisted ? "existing_destination" : null);
        if (!destinationExisted) await File.WriteAllTextAsync(Path.Combine(folder, "download-created-source"), source, ct);
        var validationTimer = PipelineTimings.Start();
        var probe = await media.ProbeAsync(source, ct);
        if (!probe.HasVideo) throw new InvalidOperationException("O arquivo baixado não contém uma trilha de vídeo válida.");
        PipelineTimings.Record(job, "validation", validationTimer.Elapsed);
        project.SourcePath = source; project.OriginalFileName = $"{payload.VideoId}.mp4";
        project.DurationSeconds = probe.DurationSeconds; project.Width = probe.Width; project.Height = probe.Height;
        project.Fps = probe.Fps; project.VideoCodec = probe.VideoCodec; project.AudioCodec = probe.AudioCodec;
        project.HasAudio = probe.HasAudio; project.FileSizeBytes = new FileInfo(source).Length;
        job.Progress = 99;
    }

    private async Task RunAudioAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var payload = await AudioDownloadPayload.ReadAsync(paths, job.Id, ct)
            ?? throw new InvalidOperationException("Configuração do download de áudio não encontrada ou inválida.");
        downloadProgress.Set(job.Id, new("starting", 1, null, null, null, null));
        var timer = PipelineTimings.Start();
        var source = await youtube.DownloadAudioToFileAsync(payload.Url, AudioDownloadPayload.OutputPath(paths, job.Id),
            job.Id, progress => downloadProgress.Set(job.Id, progress), ct, payload.LiveFromStart);
        PipelineTimings.Record(job, "download", timer.Elapsed);

        timer = PipelineTimings.Start();
        var probe = await media.ProbeAsync(source, ct);
        if (probe.HasVideo || !probe.HasAudio || probe.AudioCodec != "mp3" || probe.DurationSeconds <= 0)
            throw new InvalidOperationException("O arquivo baixado não contém um MP3 de áudio válido.");
        PipelineTimings.Record(job, "validation", timer.Elapsed);
    }

    private Task CleanupAudioAsync(AppDbContext db, Job job, string status, string error, CancellationToken ct)
    {
        try { File.Delete(AudioDownloadPayload.OutputPath(paths, job.Id)); }
        catch (Exception ex) { logger.LogWarning(ex, "Não foi possível limpar o MP3 incompleto do job {JobId}", job.Id); }
        return Task.CompletedTask;
    }

    private async Task CleanupVideoAsync(AppDbContext db, Job job, string status, string error, CancellationToken ct)
    {
        if (job.ProjectId is null) return;
        var project = await db.Projects.FindAsync([job.ProjectId.Value], ct);
        if (project is not null && File.Exists(Path.Combine(paths.Project(job.ProjectId.Value), "download-created-source")))
        {
            try { downloadedVideos.DeleteIfManaged(project.SourcePath); }
            catch (Exception ex) { logger.LogWarning(ex, "Não foi possível limpar o vídeo incompleto em {Path}", project.SourcePath); }
        }
        if (project is not null) db.Projects.Remove(project);
        var folder = paths.Project(job.ProjectId.Value);
        if (Directory.Exists(folder))
        {
            try { Directory.Delete(folder, true); }
            catch (Exception ex) { logger.LogWarning(ex, "Não foi possível limpar o download incompleto em {Folder}", folder); }
        }
    }
}

// The default preserves compatibility with download-request.json files queued
// before live-from-start and interval support were introduced.
public sealed record DownloadJobPayload(string Url, string Quality, string VideoId, bool LiveFromStart = false, DownloadSection? Section = null);
