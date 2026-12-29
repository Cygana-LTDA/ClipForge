using System.Text.Json;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewService
{
    /// <summary>A proposal of framing that follows a face, the person or the region of the request.</summary>
    private sealed class ReframingSteps : ReviewSteps
    {
        internal override bool KnowsTheRegion(SequenceReviewSpec spec) => spec.ReframeRegion is not null && spec.FollowPerson != true;

        // The evidence shows the whole composition, whatever was asked about.
        internal override SequenceReviewSpec PeopleWindow(SequenceReviewSpec spec) => spec with { TrackId = null, ItemId = null };

        internal override async Task<(string Name, string Type)> MakeAsync(ReviewRun run) => await run.WriteReportAsync("reenquadramento.json",
            await run.Renderer.ReframeAsync(run.Plan, run.Assembly(), run.Spec, run.Detector!, run.RevisionId, run.Signature,
                run.Source, run.Scratch, run.Publish, run.ProgressAsync, run.Ct, run.Spec.PersonFraming));

        internal override async Task<bool> IsWholeAsync(SequenceReviewService service, SequenceReviewReceipt receipt, Stream file, CancellationToken ct)
        {
            var report = await ReadReframeReportAsync(file, receipt, ct);
            foreach (var evidence in report.Evidence)
            {
                await using (await service.OpenReframeImageAsync(receipt, evidence.Frame, "current", evidence.Current, ct)) { }
                if (evidence.Source is { } source)
                    await using (await service.OpenReframeImageAsync(receipt, evidence.Frame, "source", source, ct)) { }
                if (evidence.Proposed is { } proposed)
                    await using (await service.OpenReframeImageAsync(receipt, evidence.Frame, "proposed", proposed, ct)) { }
            }
            return true;
        }
    }

    internal async Task<(FileStream Stream, SequenceReviewArtifact Artifact)> OpenReframeEvidenceAsync(
        Guid projectId, Guid revisionId, Guid jobId, long frame, string side, CancellationToken ct)
    {
        var (stream, receipt) = await OpenAsync(projectId, revisionId, jobId, ct);
        await using (stream)
        {
            if (receipt.Spec.Mode != SequenceReviewRequest.ReframingMode)
                throw new KeyNotFoundException("Esta execução não contém quadros de reenquadramento.");
            var report = await ReadReframeReportAsync(stream, receipt, ct);
            var evidence = report.Evidence.SingleOrDefault(entry => entry.Frame == frame);
            var artifact = side switch
            {
                "source" => evidence?.Source,
                "current" => evidence?.Current,
                "proposed" => evidence?.Proposed,
                _ => null
            } ?? throw new KeyNotFoundException("O quadro solicitado não pertence ao resultado.");
            return (await OpenReframeImageAsync(receipt, frame, side, artifact, ct), artifact);
        }
    }

    private static async Task<SequenceReframeReport> ReadReframeReportAsync(Stream stream, SequenceReviewReceipt receipt,
        CancellationToken ct)
    {
        SequenceReframeReport? report;
        try { report = await JsonSerializer.DeserializeAsync<SequenceReframeReport>(stream, SequenceReviewJson.Options, ct); }
        catch (JsonException) { throw new SequenceMediaException("O manifesto de reenquadramento está inválido."); }
        if (report is not { Schema: SequenceReframing.Schema, Version: 1 } ||
            report.RevisionId != receipt.RevisionId || report.Signature != receipt.Signature ||
            report.SourceSha256 != receipt.Inputs.SourceSha256 || report.StartFrame != receipt.Spec.StartFrame ||
            report.EndFrame != receipt.Spec.EndFrame || report.Evidence is null ||
            report.Evidence.Any(entry => entry is null || entry.Current is null || entry.Frame < report.StartFrame || entry.Frame >= report.EndFrame) ||
            report.Evidence.Select(entry => entry.Frame).Distinct().Count() != report.Evidence.Length)
            throw new SequenceMediaException("O manifesto de reenquadramento está inválido.");
        return report;
    }

    private Task<FileStream> OpenReframeImageAsync(SequenceReviewReceipt receipt, long frame, string side, SequenceReviewArtifact artifact,
        CancellationToken ct)
    {
        if (artifact.Name != SequenceReviewRenderer.ReframeName(frame, side) || artifact.ContentType != "image/png")
            throw new SequenceMediaException("A identidade do quadro de reenquadramento está inválida.");
        return VerifiedFile.OpenAsync(Path.Combine(ResultFolder(receipt.ProjectId, receipt.OwnerJobId), artifact.Name),
            artifact.Bytes, artifact.Sha256, "O quadro de reenquadramento está ausente ou alterado. Solicite uma nova execução.", ct);
    }
}
