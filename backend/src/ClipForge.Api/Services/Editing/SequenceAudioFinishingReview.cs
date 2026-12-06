using System.Text.Json;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewService
{
    private async Task<SequenceReviewReceipt> FindExportAsync(Guid projectId, Guid revisionId, Guid jobId, CancellationToken ct)
    {
        var job = await ReadAsync(projectId, revisionId, jobId, ct);
        return job.Result is { Spec.Mode: "export", Artifact.Name: "sequencia.mp4", Artifact.ContentType: "video/mp4" } receipt
            ? receipt : throw new SequenceConflictException("Escolha um MP4 de exportação confirmado desta revisão.");
    }

    private static async Task<(string Name, string Type)> WriteReportAsync<T>(string folder, string name, T report, CancellationToken ct)
    {
        await File.WriteAllTextAsync(Path.Combine(folder, name), SequenceReviewJson.Write(report), ct);
        return (name, "application/json");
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
        CancellationToken ct) => OpenVerifiedFileAsync(Path.Combine(ResultFolder(receipt.ProjectId, receipt.OwnerJobId), artifact.Name),
            artifact.Bytes, artifact.Sha256, "A saída de áudio está ausente ou alterada. Solicite uma nova execução.", ct);
}
