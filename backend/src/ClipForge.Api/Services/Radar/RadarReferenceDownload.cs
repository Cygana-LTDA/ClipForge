using ClipForge.Api.Data;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services.Radar;

/// <summary>The download of one reference of the Radar (<see cref="JobKinds.DownloadReference"/>). It cleans after itself, so the queue has nothing to clean.</summary>
public sealed class RadarReferenceDownload(AppPaths paths, MediaService media, YoutubeDownloadService youtube, DownloadProgressStore downloadProgress,
    ILogger<RadarReferenceDownload> logger)
{
    internal JobDefinition Definition => new(JobKinds.DownloadReference, JobLane.Downloads, RunAsync) { KeepsOutcome = true, ProjectsAsync = JobProjects.None };

    private async Task RunAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var payload = await RadarReferencePayload.ReadAsync(paths, job.Id, ct);
        var file = payload.MediaPath(paths);
        var isAudio = payload.Format == DownloadFormats.Audio;
        downloadProgress.Set(job.Id, new("starting", 1, null, null, null, null));
        try
        {
            var timer = PipelineTimings.Start();
            var source = isAudio
                ? await youtube.DownloadAudioToFileAsync(payload.Url, file, job.Id, status => downloadProgress.Set(job.Id, status), ct)
                : await youtube.DownloadToFileAsync(payload.Url, payload.Quality!, file, status => downloadProgress.Set(job.Id, status), ct,
                    stagingKey: $"reference-{job.Id:N}");
            PipelineTimings.Record(job, "download", timer.Elapsed);
            timer = PipelineTimings.Start();
            var probe = await media.ProbeAsync(source, ct);
            if (probe.DurationSeconds <= 0 || (isAudio ? probe.HasVideo || !probe.HasAudio || probe.AudioCodec != "mp3" : !probe.HasVideo))
                throw new InvalidDataException("O arquivo recebido não corresponde ao formato de referência solicitado.");
            PipelineTimings.Record(job, "validation", timer.Elapsed);
        }
        catch
        {
            try
            {
                File.Delete(file);
                if (!isAudio) File.Delete(Path.ChangeExtension(file, ".info.json"));
            }
            catch (IOException error) { logger.LogWarning(error, "Não foi possível limpar a referência incompleta {JobId}", job.Id); }
            throw;
        }
    }
}
