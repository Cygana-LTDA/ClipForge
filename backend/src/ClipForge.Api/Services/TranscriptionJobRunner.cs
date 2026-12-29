using ClipForge.Api.Data;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

/// <summary>The transcription of a project (<see cref="JobKinds.Transcribe"/>): the sound, Whisper and the new revision.</summary>
public sealed class TranscriptionJobRunner(AppPaths paths, TranscriptService transcripts, TranscriptRevisionService transcriptRevisions,
    TranscriptionAudioCache audioCache, DownloadProgressStore downloadProgress, IConfiguration configuration, ILogger<TranscriptionJobRunner> logger)
{
    private static readonly JobLane Lane = new("transcriptions", options => options.TranscriptionWorkers);

    internal JobDefinition Definition => new(JobKinds.Transcribe, Lane, RunAsync)
    {
        Demand = new(JobWeight.Speech, "whisper-api"),
        TurnAsync = (_, _, _) => Task.FromResult(new JobTurn(MemoryLabel: TranscriptService.DefaultWhisperFrom(configuration).Model)),
    };

    private async Task RunAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var project = await db.Projects.FindAsync([job.ProjectId!.Value], ct) ?? throw new InvalidOperationException("Projeto não encontrado.");
        var revisionId = Guid.NewGuid();
        var folder = paths.Project(project.Id);
        var output = Path.Combine(folder, "transcript", "revisions", revisionId.ToString("N"));
        var promoted = false;
        try
        {
            downloadProgress.Set(job.Id, new("extracting_audio", 5, null, null, null, null));
            var cachedAudio = await audioCache.GetOrCreateAsync(project, ct);
            PipelineTimings.Record(job, "source_fingerprint", cachedAudio.FingerprintDuration, cachedAudio.SourceFingerprint);
            PipelineTimings.Record(job, "audio_extraction", cachedAudio.ExtractionDuration,
                cachedAudio.Reused ? "cache_hit" : "cache_miss");
            PipelineTimings.Record(job, "audio_cache_validation", cachedAudio.ValidationDuration, cachedAudio.SourceFingerprint);
            job.Progress = 25;
            await db.SaveChangesAsync(ct);
            downloadProgress.Set(job.Id, new("loading_model", 25, null, null, null, null));
            var transcriptionTimer = PipelineTimings.Start();
            var result = await transcripts.TranscribeAsync(cachedAudio.AudioPath, output, ct, progress =>
            {
                var overall = progress.Stage switch
                {
                    "loading_model" => 25,
                    "finalizing" => 95,
                    _ => 25 + progress.Percent * 0.68
                };
                downloadProgress.Set(job.Id, new(progress.Stage, Math.Clamp(overall, 25, 95), null, null, null, progress.EtaSeconds));
            });
            PipelineTimings.Record(job, "transcription", transcriptionTimer.Elapsed);
            downloadProgress.Set(job.Id, new("finalizing", 96, null, null, null, null));
            var validationTimer = PipelineTimings.Start();
            var revision = await transcriptRevisions.InspectAsync(project, revisionId, result.Json, result.Srt, true, ct);
            PipelineTimings.Record(job, "transcript_validation", validationTimer.Elapsed);
            job.Progress = 95;
            await TranscriptRevisionService.PromoteAsync(db, project, revision, ct);
            promoted = true;
        }
        finally
        {
            if (!promoted && Directory.Exists(output))
            {
                try { Directory.Delete(output, true); }
                catch (Exception ex) { logger.LogWarning(ex, "Não foi possível limpar a revisão incompleta em {Folder}", output); }
            }
        }
    }
}
