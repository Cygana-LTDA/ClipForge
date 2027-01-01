using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SequenceAlertDecisionRequest(
    [property: JsonRequired] string Schema, [property: JsonRequired] int Version,
    [property: JsonRequired] Guid RequestId, [property: JsonRequired] int ExpectedVersion,
    [property: JsonRequired] string Decision, string? Note)
{
    internal static SequenceAlertDecisionRequest Parse(JsonElement json)
    {
        SequenceAlertDecisionRequest? input;
        try { input = json.Deserialize<SequenceAlertDecisionRequest>(SequenceReviewRequest.RequestJson); }
        catch (JsonException error) { throw new ArgumentException(ApiError.WhatIsWrong(error) ?? "O pedido de decisão tem campos inválidos ou repetidos."); }
        if (input is not { Schema: "clipforge.sequence-alert-decision", Version: 1, ExpectedVersion: >= 0 and < int.MaxValue } ||
            input.RequestId == Guid.Empty || input.Decision is not ("confirmed" or "dismissed" or "pending") ||
            input.Note is { Length: > 1000 })
            throw new ArgumentException("Informe uma decisão válida, a versão esperada e uma nota de até 1000 caracteres.");
        return input;
    }
}

public sealed record SequenceAlertDecisionEntry(int Version, Guid RequestId, string Decision, string? Note, DateTimeOffset CreatedAt);
public sealed record SequenceAlertView(SequencePerceptionAlert Alert, IReadOnlyList<SequenceAlertDecisionEntry> Decisions);
public sealed record SequencePerceptionView(SequencePerceptionReport Report, IReadOnlyDictionary<string, SequenceAlertDecisionEntry> Latest);

public sealed partial class SequenceReviewService
{
    /// <summary>Changes of scene, silences and gaps, with the frames that show them.</summary>
    private sealed class PerceptionSteps : ReviewSteps
    {
        internal override async Task<(string Name, string Type)> MakeAsync(ReviewRun run) => await run.WriteReportAsync("percepcao.json",
            await run.Renderer.PerceiveAsync(run.Plan, run.Spec, run.RevisionId, run.Signature, run.Source, run.Scratch, run.Publish, run.ProgressAsync, run.Ct));

        internal override async Task<bool> IsWholeAsync(SequenceReviewService service, SequenceReviewReceipt receipt, Stream file, CancellationToken ct)
        {
            var report = await ReadPerceptionReportAsync(file, receipt, ct);
            foreach (var evidence in report.Frames)
                await using (await service.OpenEvidenceAsync(receipt, evidence, ct)) { }
            return true;
        }
    }

    internal async Task<SequencePerceptionView> ListAlertsAsync(Guid projectId, Guid revisionId, Guid jobId, CancellationToken ct)
    {
        var report = (await LoadPerceptionAsync(projectId, revisionId, jobId, ct)).Report;
        await using var db = await factory.CreateDbContextAsync(ct);
        var latest = await db.SequenceAlertDecisions.AsNoTracking()
            .Where(d => d.RevisionId == revisionId && d.Signature == report.Signature &&
                !db.SequenceAlertDecisions.Any(next => next.RevisionId == d.RevisionId && next.Signature == d.Signature &&
                    next.AlertId == d.AlertId && next.Version > d.Version))
            .ToDictionaryAsync(d => d.AlertId, ToDecision, ct);
        return new(report, latest);
    }

    internal async Task<SequenceAlertView> ReadAlertAsync(Guid projectId, Guid revisionId, Guid jobId, string alertId,
        CancellationToken ct)
    {
        var report = (await LoadPerceptionAsync(projectId, revisionId, jobId, ct)).Report;
        var alert = FindAlert(report, alertId);
        await using var db = await factory.CreateDbContextAsync(ct);
        var rows = await Decisions(db, report, alertId).OrderByDescending(d => d.Version).ToListAsync(ct);
        return new(alert, rows.Select(ToDecision).ToArray());
    }

    internal async Task<SequenceAlertDecisionEntry> DecideAsync(Guid projectId, Guid revisionId, Guid jobId, string alertId,
        SequenceAlertDecisionRequest input, CancellationToken ct)
    {
        var report = (await LoadPerceptionAsync(projectId, revisionId, jobId, ct)).Report;
        FindAlert(report, alertId);
        await using var db = await factory.CreateDbContextAsync(ct);
        var history = Decisions(db, report, alertId);
        var replay = await FindRequestAsync();
        if (replay is not null) return ReplayDecision(replay, input);
        var current = await history.MaxAsync(d => (int?)d.Version, ct) ?? 0;
        if (current != input.ExpectedVersion)
            throw new SequenceConflictException("Outra decisão foi registrada. Reabra o alerta antes de decidir.");
        var row = new SequenceAlertDecision
        {
            RevisionId = revisionId, Signature = report.Signature, AlertId = alertId, Version = current + 1,
            RequestId = input.RequestId, Decision = input.Decision, Note = input.Note, CreatedAt = DateTimeOffset.UtcNow
        };
        // The next version is unique in SQLite. Concurrent decisions cannot overwrite one another.
        db.SequenceAlertDecisions.Add(row);
        try { await db.SaveChangesAsync(ct); }
        catch (DbUpdateException ex) when (ex.InnerException is SqliteException { SqliteExtendedErrorCode: 1555 or 2067 })
        {
            replay = await FindRequestAsync();
            if (replay is not null) return ReplayDecision(replay, input);
            throw new SequenceConflictException("Outra decisão foi registrada. Reabra o alerta antes de decidir.");
        }
        return ToDecision(row);

        Task<SequenceAlertDecision?> FindRequestAsync() => history.SingleOrDefaultAsync(d => d.RequestId == input.RequestId, ct);
    }

    internal async Task<(FileStream Stream, SequencePerceptionFrame Frame)> OpenAlertFrameAsync(Guid projectId, Guid revisionId,
        Guid jobId, string alertId, long frame, CancellationToken ct)
    {
        var (report, receipt) = await LoadPerceptionAsync(projectId, revisionId, jobId, ct);
        if (!FindAlert(report, alertId).Frames.Contains(frame))
            throw new KeyNotFoundException("O quadro não pertence às evidências deste alerta.");
        var evidence = report.Frames.Single(entry => entry.Frame == frame);
        return (await OpenEvidenceAsync(receipt, evidence, ct), evidence);
    }

    private async Task<(SequencePerceptionReport Report, SequenceReviewReceipt Receipt)> LoadPerceptionAsync(Guid projectId,
        Guid revisionId, Guid jobId, CancellationToken ct)
    {
        var (stream, receipt) = await OpenAsync(projectId, revisionId, jobId, ct);
        await using (stream)
        {
            if (receipt.Spec.Mode != "perception") throw new KeyNotFoundException("A execução não contém alertas de percepção.");
            return (await ReadPerceptionReportAsync(stream, receipt, ct), receipt);
        }
    }

    private static async Task<SequencePerceptionReport> ReadPerceptionReportAsync(Stream file, SequenceReviewReceipt receipt,
        CancellationToken ct)
    {
        SequencePerceptionReport? report;
        try { report = await JsonSerializer.DeserializeAsync<SequencePerceptionReport>(file, SequenceReviewJson.Options, ct); }
        catch (JsonException) { throw new SequenceMediaException("O manifesto de percepção está inválido."); }
        if (report is not { Schema: SequencePerception.Schema, Version: 1 } || report.RevisionId != receipt.RevisionId ||
            report.Signature != receipt.Signature || report.SourceSha256 != receipt.Inputs.SourceSha256 ||
            report.StartFrame != receipt.Spec.StartFrame || report.EndFrame != receipt.Spec.EndFrame)
            throw new SequenceMediaException("O manifesto de percepção está inválido.");
        return report;
    }

    private Task<FileStream> OpenEvidenceAsync(SequenceReviewReceipt receipt, SequencePerceptionFrame frame, CancellationToken ct)
    {
        if (frame.Name.Length != 12 || !frame.Name.StartsWith("event-", StringComparison.Ordinal) ||
            !char.IsAsciiDigit(frame.Name[6]) || !char.IsAsciiDigit(frame.Name[7]) ||
            !frame.Name.EndsWith(".png", StringComparison.Ordinal))
            throw new SequenceMediaException("O quadro confirmado está ausente ou alterado. Solicite uma nova análise da mesma janela.");
        return VerifiedFile.OpenAsync(Path.Combine(ResultFolder(receipt.ProjectId, receipt.OwnerJobId), frame.Name),
            frame.Bytes, frame.Sha256, "O quadro confirmado está ausente ou alterado. Solicite uma nova análise da mesma janela.", ct);
    }

    private static SequencePerceptionAlert FindAlert(SequencePerceptionReport report, string id) =>
        report.Alerts.SingleOrDefault(alert => alert.Id == id) ?? throw new KeyNotFoundException("Alerta não encontrado nesta execução.");

    private static IQueryable<SequenceAlertDecision> Decisions(AppDbContext db, SequencePerceptionReport report, string alertId) =>
        db.SequenceAlertDecisions.AsNoTracking().Where(d => d.RevisionId == report.RevisionId &&
            d.Signature == report.Signature && d.AlertId == alertId);

    private static SequenceAlertDecisionEntry ToDecision(SequenceAlertDecision row) =>
        new(row.Version, row.RequestId, row.Decision, row.Note, row.CreatedAt);

    private static SequenceAlertDecisionEntry ReplayDecision(SequenceAlertDecision row, SequenceAlertDecisionRequest input) =>
        row.Version - 1 == input.ExpectedVersion && row.Decision == input.Decision && row.Note == input.Note
            ? ToDecision(row) : throw new SequenceConflictException("Este requestId já pertence a outra decisão.");
}
