using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>The transcription of a project (<see cref="JobKinds.Transcribe"/>): the sound, Whisper and the new revision.</summary>
public sealed class TranscriptionJobRunner(AppPaths paths, TranscriptService transcripts, TranscriptRevisionService transcriptRevisions,
    ITranscriptSnapshotReader snapshots, TranscriptionAudioCache audioCache, DownloadProgressStore downloadProgress, IConfiguration configuration, ILogger<TranscriptionJobRunner> logger)
{
    private static readonly JobLane Lane = new("transcriptions", options => options.TranscriptionWorkers);

    internal JobDefinition Definition => new(JobKinds.Transcribe, Lane, RunAsync)
    {
        Demand = new(JobWeight.Speech, "whisper-api"),
        ProjectsAsync = RecordedJobProjects.Find,
        TurnAsync = (_, job, _) =>
        {
            var model = TranscriptionOrder.Of(job).Retake?.Model ?? TranscriptService.DefaultWhisperFrom(configuration).Model;
            return Task.FromResult(new JobTurn(RamMiB: WhisperSelection.RamMiB(model), MemoryLabel: model));
        },
    };

    internal async Task<WhisperSelection> SelectionAsync(AppDbContext db, Project project, TranscriptionOrder order, CancellationToken ct)
    {
        var whole = transcripts.DefaultWhisper with { Recording = true, Names = order.Names };
        if (order.Retake is not { } retake) return whole;
        var row = await db.TranscriptRevisions.AsNoTracking().FirstOrDefaultAsync(item => item.Id == retake.RevisionId && item.ProjectId == project.Id, ct)
            ?? throw new InvalidOperationException("A transcrição em que os trechos entrariam não existe mais.");
        if (!row.IsCurrent) throw new InvalidOperationException("A transcrição do projeto mudou depois deste pedido. Confira a atual e peça os trechos de novo.");
        // The words that stay are copied from this file: it must still be the one that was recorded.
        await snapshots.ReadAsync(AnalysisExchangeService.Source(row), ct);
        // With 4 windows at once the medium model fits in what RamMiB reserves; with 8 it takes 3.5 GB, for the same words.
        return whole with { Model = retake.Model, LocalOnly = true, MostWindows = 4, Retake = new(row.JsonPath, retake.Pieces) };
    }

    private async Task RunAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var project = await db.Projects.FindAsync([job.ProjectId!.Value], ct) ?? throw new InvalidOperationException(NotFoundSentences.NoProject);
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
            var whisper = await SelectionAsync(db, project, TranscriptionOrder.Of(job), ct);
            var result = await transcripts.TranscribeAsync(cachedAudio.AudioPath, output, ct, progress =>
            {
                var overall = progress.Stage switch
                {
                    "loading_model" => 25,
                    "finalizing" => 95,
                    _ => 25 + progress.Percent * 0.68
                };
                downloadProgress.Set(job.Id, new(progress.Stage, Math.Clamp(overall, 25, 95), null, null, null, progress.EtaSeconds));
            }, whisper);
            PipelineTimings.Record(job, "transcription", transcriptionTimer.Elapsed);
            downloadProgress.Set(job.Id, new("finalizing", 96, null, null, null, null));
            var validationTimer = PipelineTimings.Start();
            var revision = await transcriptRevisions.InspectAsync(project, revisionId, result.Json, result.Srt, true, ct);
            PipelineTimings.Record(job, "transcript_validation", validationTimer.Elapsed);
            job.Progress = 95;
            await TranscriptRevisionService.PromoteAsync(db, project, revision, ct);
            promoted = true;
        }
        catch (ProcessFailedException error) when (error.Result.ExitCode == WhisperSelection.ModelNotInstalled)
        {
            var missing = transcripts.DefaultWhisper with { Model = TranscriptionOrder.Of(job).Retake?.Model ?? transcripts.DefaultWhisper.Model };
            throw new InvalidOperationException(missing.NotInstalled("o ClipForge não baixa um modelo sem você pedir"), error);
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
