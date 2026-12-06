using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services.Editing;

internal sealed record ReviewContextOmission(string Kind, int? Count, string Reason);
internal sealed record ReviewContextArtifact(string Href, string Sha256, long Bytes, int? BoardIndex = null);
internal sealed record ReviewContextFrame(string Role, long? Frame, string? Basis, ReviewContextArtifact? Evidence);
internal sealed record ReviewContextAlertFrame(long Frame, ReviewContextArtifact Evidence);
internal sealed record ReviewContextAlert(string Id, string Kind, string Priority, string Clock, long Start, long End,
    ReviewContextAlertFrame[] Frames, string? Decision, string Href);
internal sealed record ReviewContextPerception(Guid JobId, string Signature, ReviewContextWindow Coverage, string Href,
    IReadOnlyList<SequencePerceptionCount> CountsInReport, ReviewContextAlert[] Alerts);
internal sealed record ReviewContextFinding(int Index, string Code, string Severity, string Unit, long Start, long End,
    string? TrackId, string? ItemId);
internal sealed record ReviewContextQc(Guid JobId, string Signature, ReviewContextWindow Coverage, string Status,
    double? MixSamplePeakDbfs, bool SilentMix, string Href, ReviewContextFinding[] Findings);
internal sealed record ReviewContextJob(Guid Id, string Mode, long StartFrame, long EndFrame, string Status, int Progress,
    string? Error, string? CacheStatus, string? Signature, Guid? OwnerJobId, string Href, string WaitHref,
    string? CancelHref, ReviewContextArtifact? Artifact);
internal sealed record ReviewContextLinks(string Self, string Revision, string Transcripts, string Reviews, int MaxFrames);
internal sealed record SequenceReviewContext(string Schema, int Version, Guid ProjectId, ReviewContextRevision Revision,
    ReviewContextSource Source, ReviewContextWindow Window, ReviewContextChanges? Changes, ReviewContextSpeech[] Speech,
    ReviewContextFrame[] Frames, ReviewContextPerception? Perception, ReviewContextQc? Qc, ReviewContextJob[] Jobs,
    ReviewContextOmission[] Omitted, ReviewContextLinks Links,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] ReviewContextBroll[]? Broll = null);

public sealed partial class SequenceReviewService
{
    private const int ContextJobs = 12;
    private const int ContextFindings = 24;

    internal async Task<SequenceReviewJob> WaitAsync(Guid projectId, Guid revisionId, Guid jobId, string? afterStatus,
        int? afterProgress, int timeoutSeconds, CancellationToken ct)
    {
        if (timeoutSeconds is < 1 or > 30)
            throw new ArgumentException("A espera de uma revisão aceita de 1 a 30 segundos.");
        if ((afterStatus is null) != (afterProgress is null) ||
            afterStatus is not (null or JobStatus.Queued or JobStatus.Running or JobStatus.Completed or JobStatus.Failed or JobStatus.Cancelled) ||
            afterProgress is < 0 or > 100)
            throw new ArgumentException("Informe status e progresso válidos em conjunto ou deixe os dois vazios.");

        var timer = System.Diagnostics.Stopwatch.StartNew();
        var timeout = TimeSpan.FromSeconds(timeoutSeconds);
        while (true)
        {
            // Each read opens a fresh SQLite snapshot, so the worker can commit while the client waits.
            var job = await ReadAsync(projectId, revisionId, jobId, ct);
            if (!IsActive(job) || (afterStatus is not null && (afterStatus != job.Status || afterProgress != job.Progress)))
                return job;
            var remaining = timeout - timer.Elapsed;
            if (remaining <= TimeSpan.Zero) return job;
            await Task.Delay(remaining < TimeSpan.FromMilliseconds(300) ? remaining : TimeSpan.FromMilliseconds(300), ct);
        }
    }

    internal async Task<SequenceReviewContext> ReadContextAsync(Guid projectId, Guid revisionId, ReviewContextRequest input,
        SequenceService sequences, CancellationToken ct)
    {
        var revisionPath = $"/api/projects/{projectId}/sequence/revisions/{revisionId}";
        var reviewsPath = $"{revisionPath}/reviews";
        var basis = await sequences.ReadContextBasisAsync(projectId, revisionId, input, revisionPath, ct);
        var window = basis.Window;
        var jobs = await ListAsync(projectId, revisionId, ct);
        var pinned = input.JobId is Guid pinnedJob
            ? jobs.FirstOrDefault(job => job.Id == pinnedJob)
                ?? throw new KeyNotFoundException("Execução não encontrada nesta versão.")
            : null;
        var overlapping = jobs.Where(job => window.Overlap(job.Spec.StartFrame, job.Spec.EndFrame) > 0).ToArray();
        var related = overlapping.OrderByDescending(job => job.Id == pinned?.Id).ThenByDescending(IsActive).ToList();
        if (pinned is not null && related.All(job => job.Id != pinned.Id)) related.Insert(0, pinned);

        var omitted = new List<ReviewContextOmission>
        {
            new("media", null, "PNG, WAV e outros arquivos são consultados pelos links ou gerados sob demanda.")
        };
        DescribeOmission(omitted, "words", basis.Speech.Sum(entry => entry.OmittedWords),
            "Palavras além do limite do pacote. Consulte os índices na transcrição vinculada.");
        DescribeOmission(omitted, "unlinked_text", basis.Speech.Count(entry => entry.Status == "unlinked"),
            "Trechos sem transcrição vinculada. Informe transcriptId para consultar uma revisão compatível.");
        DescribeOmission(omitted, "unavailable_text", basis.Speech.Count(entry => entry.Status == "unavailable"),
            "Trechos cuja transcrição ou hash vinculado não pôde ser verificado.");

        var perceptionJob = SelectReport("perception");
        var qcJob = SelectReport("qc");
        var perception = await ReadPerceptionSummaryAsync(perceptionJob, window, reviewsPath, omitted, ct);
        var qc = await ReadQcSummaryAsync(qcJob, window, reviewsPath, omitted, ct);
        var frames = ContextFrames(basis, perception, overlapping, reviewsPath);
        DescribeOmission(omitted, "frames", frames.Count(frame => frame.Evidence is null),
            "Quadros de referência sem PNG confirmado. É possível gerar quadros que indicam uma posição.");
        // Always show the executions supplying evidence, even if newer jobs have filled the list.
        var retained = new[] { pinned, perceptionJob, qcJob }.OfType<SequenceReviewJob>()
            .Concat(related).DistinctBy(job => job.Id).Take(ContextJobs).ToArray();
        DescribeOmission(omitted, "jobs", related.Count - retained.Length,
            "Outras execuções que sobrepõem a janela. Consulte o histórico de revisões de mídia.");
        var self = $"{revisionPath}/review-context?startFrame={window.StartFrame}&endFrame={window.EndFrame}" +
            (basis.Changes is { } changes ? $"&baseRevisionId={changes.BaseRevisionId}" : "") +
            (input.TranscriptId is Guid transcript ? $"&transcriptId={transcript}" : "") +
            (pinned is not null ? $"&jobId={pinned.Id}" : "");

        return new("clipforge.sequence-review-context", 1, projectId, basis.Revision, basis.Source, window, basis.Changes,
            basis.Speech, frames, perception, qc, retained.Select(job => ContextJob(job, reviewsPath)).ToArray(),
            omitted.ToArray(), new(self, revisionPath, $"{revisionPath}/transcripts", reviewsPath, SequenceReviewRequest.MaxPreviewFrames),
            basis.Broll.Length == 0 ? null : basis.Broll);

        SequenceReviewJob? SelectReport(string mode) => overlapping.Where(job => job.Spec.Mode == mode && job.Result is not null)
            .OrderByDescending(job => job.Id == pinned?.Id)
            .ThenByDescending(job => window.Overlap(job.Spec.StartFrame, job.Spec.EndFrame))
            .ThenBy(job => job.Spec.EndFrame - job.Spec.StartFrame)
            .FirstOrDefault();
    }

    private async Task<ReviewContextPerception?> ReadPerceptionSummaryAsync(SequenceReviewJob? job, ReviewContextWindow window,
        string reviews, List<ReviewContextOmission> omitted, CancellationToken ct)
    {
        if (job?.Result is not { } receipt)
        {
            omitted.Add(new("perception_report", null, "Nenhuma percepção confirmada sobrepõe a janela. Execute a análise da janela."));
            return null;
        }
        SequencePerceptionView view;
        try { view = await ListAlertsAsync(receipt.ProjectId, receipt.RevisionId, job.Id, ct); }
        catch (SequenceMediaException error)
        {
            omitted.Add(new("perception_report", null, error.Message));
            return null;
        }
        var report = view.Report;
        var coverage = new ReviewContextWindow(report.StartFrame, report.EndFrame);
        DescribeCoverage(omitted, "perception_coverage", coverage, window);
        var path = $"{reviews}/{job.Id}/alerts";
        var frames = report.Frames.ToDictionary(frame => frame.Frame);
        var alerts = report.Alerts.Where(alert => Overlaps(window, alert.Clock, alert.Start, alert.End))
            .Select(alert => new ReviewContextAlert(alert.Id, alert.Kind, alert.Priority, alert.Clock, alert.Start, alert.End,
                alert.Frames.Select(frame => new ReviewContextAlertFrame(frame, new(
                    $"{path}/{alert.Id}/frames/{frame}", frames[frame].Sha256, frames[frame].Bytes))).ToArray(),
                view.Latest.GetValueOrDefault(alert.Id)?.Decision, $"{path}/{alert.Id}")).ToArray();
        DescribeOmission(omitted, "alerts_outside_window", report.Alerts.Count - alerts.Length,
            "Alertas confirmados fora da janela. A contagem do relatório usa toda a sua cobertura.");
        DescribeOmission(omitted, "alerts_limited_by_report", report.Counts.Sum(count => count.Detected - count.Returned),
            "Limite de alertas atingido na análise. Analise janelas menores para consultar o restante.");
        return new(job.Id, receipt.Signature, coverage, path, report.Counts, alerts);
    }

    private async Task<ReviewContextQc?> ReadQcSummaryAsync(SequenceReviewJob? job, ReviewContextWindow window,
        string reviews, List<ReviewContextOmission> omitted, CancellationToken ct)
    {
        if (job?.Result is not { } receipt)
        {
            omitted.Add(new("qc_report", null, "Nenhum QC confirmado sobrepõe a janela. Execute o QC da janela."));
            return null;
        }
        SequenceQcReport? report;
        try
        {
            var (stream, _) = await OpenAsync(receipt.ProjectId, receipt.RevisionId, job.Id, ct);
            await using (stream) report = await JsonSerializer.DeserializeAsync<SequenceQcReport>(stream, SequenceReviewJson.Options, ct);
            if (report is not { Schema: "clipforge.sequence-qc", Version: 1 } ||
                report.StartFrame != job.Spec.StartFrame || report.EndFrame != job.Spec.EndFrame)
                throw new SequenceMediaException("O relatório de QC confirmado está inválido.");
        }
        catch (Exception error) when (error is SequenceMediaException or JsonException)
        {
            omitted.Add(new("qc_report", null, "O relatório de QC confirmado está ausente ou alterado. Solicite uma nova execução."));
            return null;
        }
        var coverage = new ReviewContextWindow(report.StartFrame, report.EndFrame);
        DescribeCoverage(omitted, "qc_coverage", coverage, window);
        var matching = report.Findings.Select((finding, index) => new ReviewContextFinding(index, finding.Code, finding.Severity,
                finding.Unit, finding.Start, finding.End, finding.TrackId, finding.ItemId))
            .Where(finding => Overlaps(window, finding.Unit, finding.Start, finding.End)).ToArray();
        var findings = matching.OrderBy(finding => finding.Severity switch { "error" => 0, "warning" => 1, _ => 2 })
            .Take(ContextFindings).ToArray();
        DescribeOmission(omitted, "qc_outside_window", report.Findings.Count - matching.Length,
            "Achados fora da janela. O estado do QC cobre todo o relatório.");
        DescribeOmission(omitted, "qc_findings", matching.Length - findings.Length,
            "Outros achados da janela constam do relatório de QC.");
        return new(job.Id, receipt.Signature, coverage, report.Status, report.MixSamplePeakDbfs, report.SilentMix,
            $"{reviews}/{job.Id}/artifact", findings);
    }

    private static ReviewContextFrame[] ContextFrames(ReviewContextBasis basis, ReviewContextPerception? perception,
        SequenceReviewJob[] jobs, string reviews)
    {
        var window = basis.Window;
        var scene = perception?.Alerts.Where(alert => alert.Kind == "scene_cut" && alert.Decision != "dismissed" &&
                alert.Start > window.StartFrame && alert.Start < window.EndFrame - 1)
            .MinBy(alert => alert.Start);
        var change = scene?.Start ?? basis.SequenceChanges.Select(frame => (long?)frame).FirstOrDefault();
        return
        [
            Frame("opening", window.StartFrame, "window"),
            Frame("change", change, scene is not null ? "scene_cut" : change is not null ? "video_boundary" : null),
            Frame("ending", window.EndFrame - 1, "window")
        ];

        ReviewContextFrame Frame(string role, long? frame, string? reason)
        {
            if (frame is not long target) return new(role, null, reason, null);
            var still = jobs.FirstOrDefault(job => job.Result is not null && job.Spec.Mode == "frame" &&
                job.Spec.TrackId is null && job.Spec.StartFrame == target);
            if (still?.Result is { } image)
                return new(role, target, reason, Artifact(image.Artifact, $"{reviews}/{still.Id}/artifact"));
            var measured = perception?.Alerts.SelectMany(alert => alert.Frames).FirstOrDefault(entry => entry.Frame == target);
            if (measured is not null) return new(role, target, reason, measured.Evidence);
            var board = jobs.FirstOrDefault(job => job.Result is not null && job.Spec.Mode == "board" &&
                job.Spec.TrackId is null && job.Spec.Frames.Contains(target));
            if (board?.Result is { } sheet)
                return new(role, target, reason,
                    Artifact(sheet.Artifact, $"{reviews}/{board.Id}/artifact", Array.IndexOf(board.Spec.Frames.ToArray(), target)));
            return new(role, target, reason, null);
        }
    }

    private static ReviewContextJob ContextJob(SequenceReviewJob job, string reviews)
    {
        var href = $"{reviews}/{job.Id}";
        return new(job.Id, job.Spec.Mode, job.Spec.StartFrame, job.Spec.EndFrame, job.Status, job.Progress, job.Error,
            job.CacheStatus, job.Result?.Signature, job.Result?.OwnerJobId, href, $"{href}/wait",
            IsActive(job) ? $"/api/jobs/{job.Id}/cancel" : null,
            job.Result is { } result ? Artifact(result.Artifact, $"{href}/artifact") : null);
    }

    private static ReviewContextArtifact Artifact(SequenceReviewArtifact artifact, string href, int? boardIndex = null) =>
        new(href, artifact.Sha256, artifact.Bytes, boardIndex);

    private static bool IsActive(SequenceReviewJob job) => job.Status is JobStatus.Queued or JobStatus.Running;

    private static bool Overlaps(ReviewContextWindow window, string unit, long start, long end)
    {
        var scale = unit == "sample" ? SequenceRenderPlan.SamplesPerFrame : 1;
        return start < window.EndFrame * scale && end > window.StartFrame * scale;
    }

    private static void DescribeCoverage(List<ReviewContextOmission> omitted, string kind, ReviewContextWindow coverage,
        ReviewContextWindow window)
    {
        if (coverage.StartFrame > window.StartFrame || coverage.EndFrame < window.EndFrame)
            omitted.Add(new(kind, checked((int)((window.EndFrame - window.StartFrame) -
                window.Overlap(coverage.StartFrame, coverage.EndFrame))),
                "Quadros da janela fora da cobertura do relatório. Execute a medição para a janela completa."));
    }

    private static void DescribeOmission(List<ReviewContextOmission> omitted, string kind, int count, string reason)
    {
        if (count > 0) omitted.Add(new(kind, count, reason));
    }
}
