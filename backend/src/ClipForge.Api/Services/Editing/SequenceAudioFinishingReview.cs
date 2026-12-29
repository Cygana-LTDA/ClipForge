using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewService
{
    /// <summary>The reports whose sounds and videos are listed by <see cref="ReadAudioFinishingArtifactsAsync"/>.</summary>
    private abstract class AudioFinishingSteps : ReviewSteps
    {
        internal override async Task<bool> IsWholeAsync(SequenceReviewService service, SequenceReviewReceipt receipt, Stream file, CancellationToken ct)
        {
            var artifacts = await ReadAudioFinishingArtifactsAsync(file, receipt, ct);
            foreach (var artifact in artifacts.Values)
                await using (await service.OpenAudioFinishingFileAsync(receipt, artifact, ct)) { }
            return true;
        }
    }

    /// <summary>The loudness of an exported file, and a copy of it at the volume that was asked.</summary>
    private sealed class AudioLevelSteps : AudioFinishingSteps
    {
        internal override async Task ProcessAsync(ReviewRun run)
        {
            var (service, spec, ct) = (run.Service, run.Spec, run.Ct);
            var export = await service.FindExportAsync(run.ProjectId, run.RevisionId, spec.AudioLevel!.ExportJobId, ct);
            var exportPath = service.ArtifactPath(export);
            await using var movie = await VerifiedFile.OpenAsync(exportPath, export.Artifact.Bytes, export.Artifact.Sha256,
                "O MP4 de exportação está ausente ou alterado.", ct);
            // The confirmed export already binds all render dependencies. Measurement must
            // follow those bytes even when the original media is no longer online.
            var heard = Found.In(run.Uses, spec, new SequenceRenderPlan(run.Document, new Dictionary<Guid, EditDocument>()), null, pieces: false);
            var inputs = export.Inputs with { Recipe = Recipe(run.Uses, run.Document, heard),
                ReferenceSha256 = export.Signature, ReferenceArtifactSha256 = export.Artifact.Sha256,
                ToolsSha256 = Hash(Tools(run.Uses, heard, await run.Renderer.ToolIdentityAsync(ct), null)) };
            await run.PublishAsync(inputs, async () =>
            {
                var report = await run.Renderer.ReviewAudioLevelAsync(spec, run.Document, run.RevisionId,
                    run.Signature, export, exportPath, run.Scratch, run.Publish, run.ProgressAsync, ct, heard.Music);
                movie.Position = 0;
                if (await HashAsync(movie, ct) != export.Artifact.Sha256)
                    throw new SequenceMediaException("O MP4 de exportação foi alterado durante a leitura.");
                return await run.WriteReportAsync(SequenceReviewRenderer.AudioLevelManifest, report);
            });
        }

        internal override Task<(string Name, string Type)> MakeAsync(ReviewRun run) => throw new NotSupportedException("Esta conferência lê o MP4 exportado, e não o original.");
    }

    /// <summary>A silence as it is and made shorter, heard on both sides. The silence comes from a perception already made.</summary>
    private sealed class PauseSteps : AudioFinishingSteps
    {
        private SequencePausePlan plan = null!;
        private SequenceRenderPlan proposed = null!;
        private SequenceReviewReceipt perception = null!;

        internal override async Task<SequenceReviewReceipt?> PrepareAsync(ReviewRun run)
        {
            var (pause, document) = (run.Spec.Pause!, run.Document);
            (var report, perception) = await run.Service.LoadPerceptionAsync(run.ProjectId, run.RevisionId, pause.PerceptionJobId, run.Ct);
            var alert = FindAlert(report, pause.AlertId);
            var segment = SequencePause.SelectSegment(document, report, alert);
            var transcript = await run.Service.Sequences.LoadPinnedWordsAsync(run.Db, document.Source, segment.Transcript!, run.Ct);
            var assembly = run.Assembly();
            plan = SequencePause.Plan(document, assembly, report, alert, pause, transcript, run.RevisionId);
            proposed = run.Plan with { Document = SequenceAssembler.Project(document, document.Name, SequenceAssembler.Apply(assembly, plan.Operations, true,
                new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), run.Ct)) };
            return perception;
        }

        // The pause has its own window.
        internal override (long From, long To, string? Track, string? Item) VoiceWindow(ReviewRun run) => (0, run.Document.DurationFrames, null, null);

        internal override async Task<(string Name, string Type)> MakeAsync(ReviewRun run)
        {
            // The same numbers on both sides: a cut in a pause is not a change of treatment.
            if (run.Found.Voice) proposed = await run.CleanAsync(proposed with { VoiceLevels = run.Plan.VoiceLevels }, 0, proposed.Document.DurationFrames, null, null);
            return await run.WriteReportAsync(SequencePause.Manifest, await run.Renderer.ComparePauseAsync(run.Plan, proposed, run.Spec, plan, perception,
                run.RevisionId, run.Signature, run.Source, run.Scratch, run.Publish, run.ProgressAsync, run.Ct));
        }
    }

    private async Task<SequenceReviewReceipt> FindExportAsync(Guid projectId, Guid revisionId, Guid jobId, CancellationToken ct)
    {
        var job = await ReadAsync(projectId, revisionId, jobId, ct);
        return job.Result is { Spec.Mode: "export", Artifact.Name: "sequencia.mp4", Artifact.ContentType: "video/mp4" } receipt
            ? receipt : throw new SequenceConflictException("Escolha um MP4 de exportação confirmado desta revisão.");
    }

    internal async Task<(FileStream Stream, SequenceReviewArtifact Artifact)> OpenAudioFinishingAsync(Guid projectId,
        Guid revisionId, Guid jobId, string mode, string side, CancellationToken ct)
    {
        var (stream, receipt) = await OpenAsync(projectId, revisionId, jobId, ct);
        await using (stream)
        {
            if (receipt.Spec.Mode != mode)
                throw new KeyNotFoundException("A execução não contém o tipo de revisão de áudio solicitado.");
            var artifacts = await ReadAudioFinishingArtifactsAsync(stream, receipt, ct);
            if (!artifacts.TryGetValue(side, out var artifact))
                throw new KeyNotFoundException("Esta revisão não contém a saída de áudio solicitada.");
            return (await OpenAudioFinishingFileAsync(receipt, artifact, ct), artifact);
        }
    }

    private static async Task<Dictionary<string, SequenceReviewArtifact>> ReadAudioFinishingArtifactsAsync(Stream stream,
        SequenceReviewReceipt receipt, CancellationToken ct)
    {
        const string invalid = "O manifesto da revisão de áudio está inválido.";
        try
        {
            if (receipt.Spec.AudioLevel is { } level)
            {
                var report = await JsonSerializer.DeserializeAsync<SequenceAudioLevelReport>(stream, SequenceReviewJson.Options, ct);
                if (report is not { Schema: SequenceReviewRenderer.AudioLevelSchema, Version: 1 } ||
                    report.RevisionId != receipt.RevisionId || report.Signature != receipt.Signature ||
                    report.ExportJobId != level.ExportJobId || report.Adjustment != level.Adjustment || report.Profile != level.Profile ||
                    report.ExportSha256 != receipt.Inputs.ReferenceArtifactSha256 || report.SampleRate != SequenceRenderPlan.SampleRate ||
                    report.StartSample != receipt.Spec.StartFrame * SequenceRenderPlan.SamplesPerFrame ||
                    report.EndSample != receipt.Spec.EndFrame * SequenceRenderPlan.SamplesPerFrame)
                    throw new SequenceMediaException(invalid);
                if (level.Adjustment == "measure") return [];
                return new()
                {
                    ["before"] = Require(report.BeforeWave, SequenceReviewRenderer.LevelBeforeWave, "audio/wav"),
                    ["after"] = Require(report.AfterWave, SequenceReviewRenderer.LevelAfterWave, "audio/wav"),
                    ["mp4"] = Require(report.AdjustedMovie, SequenceReviewRenderer.LevelMovie, "video/mp4")
                };
            }
            if (receipt.Spec.Pause is not { } pause) throw new SequenceMediaException(invalid);
            var cut = await JsonSerializer.DeserializeAsync<SequencePauseReport>(stream, SequenceReviewJson.Options, ct);
            if (cut is not { Schema: SequencePause.Schema, Version: 1 } ||
                cut.RevisionId != receipt.RevisionId || cut.Signature != receipt.Signature ||
                cut.PerceptionJobId != pause.PerceptionJobId || cut.PerceptionSignature != receipt.Inputs.ReferenceSha256 ||
                cut.AlertId != pause.AlertId || cut.MarginFrames != pause.MarginFrames)
                throw new SequenceMediaException(invalid);
            return new()
            {
                ["before"] = Require(cut.Before, SequencePause.Before, "audio/wav"),
                ["after"] = Require(cut.After, SequencePause.After, "audio/wav")
            };
        }
        catch (JsonException) { throw new SequenceMediaException(invalid); }

        static SequenceReviewArtifact Require(SequenceReviewArtifact? artifact, string name, string type) =>
            artifact?.Name == name && artifact.ContentType == type
                ? artifact : throw new SequenceMediaException(invalid);
    }

    private Task<FileStream> OpenAudioFinishingFileAsync(SequenceReviewReceipt receipt, SequenceReviewArtifact artifact,
        CancellationToken ct) => VerifiedFile.OpenAsync(Path.Combine(ResultFolder(receipt.ProjectId, receipt.OwnerJobId), artifact.Name),
            artifact.Bytes, artifact.Sha256, "A saída de áudio está ausente ou alterada. Solicite uma nova execução.", ct);
}
