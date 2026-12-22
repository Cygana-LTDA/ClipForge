using System.Globalization;
using System.Text;
using System.Text.Json.Serialization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EditorActivityEventInput([property: JsonRequired] int Sequence, [property: JsonRequired] DateTimeOffset At,
    string? Kind, string? Command = null, Guid? RevisionId = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record EditorActivityEventsRequest(string? Contract, int Version, Guid SessionId, string? Surface, Guid ProjectId,
    IReadOnlyList<EditorActivityEventInput>? Events);

public sealed record EditorActivityReceipt(Guid SessionId, int Recorded, int AlreadyRecorded);

/// <summary>
/// Stores the events of the human editors and reports active time and interventions
/// (docs/index.html#atividade-editor). Everything stays in the local database.
/// </summary>
public sealed class EditorActivityService(IDbContextFactory<AppDbContext> factory, IConfiguration configuration, TimeProvider clock)
{
    public const int MaximumEvents = 500;

    /// <summary>Header the browser editor sends with a write. A sequence or clip revision written without it came from an agent or script.</summary>
    public const string ClientHeader = "X-ClipForge-Client";
    public const string EditorClient = "editor", ApiClient = "api";

    private static readonly DateTimeOffset Earliest = new(2026, 1, 1, 0, 0, 0, TimeSpan.Zero);

    internal static string ClientOf(HttpRequest request) =>
        request.Headers.TryGetValue(ClientHeader, out var value) && value == EditorClient ? EditorClient : ApiClient;

    /// <summary>
    /// Appends a batch. The browser resends a batch it got no answer for, so an event already stored with the same content is
    /// skipped and one with different content is refused. A batch is stored whole or not at all.
    /// </summary>
    public async Task<EditorActivityReceipt> RecordAsync(EditorActivityEventsRequest input, CancellationToken ct)
    {
        Validate(input);
        var surface = input.Surface!;
        var events = input.Events!;
        await using var db = await factory.CreateDbContextAsync(ct);
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        var revisions = (await RevisionsAsync(db, surface, input.ProjectId, ct)).Select(revision => revision.Id).ToHashSet();
        if (events.Any(item => item.RevisionId is Guid id && !revisions.Contains(id)))
            throw Invalid("activity_revision_not_found", "Um evento cita uma revisão que não é deste projeto.");

        var session = await db.Set<EditorActivitySessionRow>().AsNoTracking().SingleOrDefaultAsync(row => row.Id == input.SessionId, ct);
        if (session is null)
            db.Add(new EditorActivitySessionRow
            {
                Id = input.SessionId, Surface = surface,
                ProjectId = surface != EditorActivity.Timeline ? input.ProjectId : null,
                ProductionProjectId = surface == EditorActivity.Timeline ? input.ProjectId : null,
            });
        else if (session.Surface != surface || (session.ProjectId ?? session.ProductionProjectId) != input.ProjectId)
            throw Conflict("A sessão pertence a outro editor ou projeto.");

        var first = events.Min(item => item.Sequence);
        var last = events.Max(item => item.Sequence);
        var stored = await db.Set<EditorActivityEventRow>().AsNoTracking()
            .Where(row => row.SessionId == input.SessionId && row.Sequence >= first && row.Sequence <= last)
            .ToDictionaryAsync(row => row.Sequence, ct);
        var recorded = 0;
        foreach (var item in events)
        {
            if (stored.TryGetValue(item.Sequence, out var row))
            {
                if (row.AtUtcTicks != item.At.UtcTicks || row.Kind != item.Kind || row.Command != item.Command || row.RevisionId != item.RevisionId)
                    throw Conflict($"O evento {item.Sequence} da sessão já foi gravado com outro conteúdo.");
                continue;
            }
            db.Add(new EditorActivityEventRow
            {
                SessionId = input.SessionId, Sequence = item.Sequence, AtUtcTicks = item.At.UtcTicks, Kind = item.Kind!,
                Command = item.Command, RevisionId = item.RevisionId,
            });
            recorded++;
        }
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        return new(input.SessionId, recorded, events.Count - recorded);
    }

    public async Task<EditorActivityReport> ReportAsync(string? surface, Guid projectId, int? idleSeconds, CancellationToken ct)
    {
        if (!EditorActivity.IsSurface(surface)) throw Invalid("invalid_activity_surface", "Use surface=sequence, surface=clip ou surface=timeline.");
        var limit = idleSeconds ?? configuration.GetValue("EditorActivity:IdleLimitSeconds", EditorActivity.DefaultIdleLimitSeconds);
        if (limit is < EditorActivity.MinIdleLimitSeconds or > EditorActivity.MaxIdleLimitSeconds)
            throw Invalid("invalid_idle_limit", $"O limite de ocioso vai de {EditorActivity.MinIdleLimitSeconds} a {EditorActivity.MaxIdleLimitSeconds} segundos.");
        await using var db = await factory.CreateDbContextAsync(ct);
        var revisions = await RevisionsAsync(db, surface!, projectId, ct);
        var rows = await (from session in db.Set<EditorActivitySessionRow>().AsNoTracking()
                          where session.Surface == surface && (session.ProjectId == projectId || session.ProductionProjectId == projectId)
                          join item in db.Set<EditorActivityEventRow>().AsNoTracking() on session.Id equals item.SessionId
                          select item).ToListAsync(ct);
        return EditorActivity.Aggregate(surface!, projectId, limit, rows.Select(row => new EditorActivityEvent(row.SessionId, row.Sequence,
            new(row.AtUtcTicks, TimeSpan.Zero), row.Kind, row.Command, row.RevisionId)).ToArray(), revisions);
    }

    internal static string ToText(EditorActivityReport report)
    {
        var text = new StringBuilder();
        text.AppendLine($"Atividade do editor · {Editor(report.Surface)} · projeto {report.ProjectId}");
        text.AppendLine($"Pausa maior que {report.IdleLimitSeconds} s conta como tempo ocioso.");
        text.AppendLine();
        Write("Total", report.Totals);
        foreach (var row in report.Revisions)
            Write(Title(row), row.Totals);
        foreach (var session in report.Sessions)
            Write($"Sessão de {session.StartedAt:yyyy-MM-dd HH:mm} a {session.EndedAt:yyyy-MM-dd HH:mm} UTC", session.Totals);
        return text.ToString();

        void Write(string title, EditorActivityTotals totals)
        {
            text.AppendLine(title);
            text.AppendLine($"  ativo {Clock(totals.ActiveSeconds)} · ocioso {Clock(totals.IdleSeconds)}");
            text.AppendLine($"  {totals.Commands} comandos · {totals.Interventions} intervenções em revisão de agente · {totals.Undos} desfazer · {totals.Refusals} recusas");
            if (totals.CommandsOnUnknownOrigin > 0)
                text.AppendLine($"  {totals.CommandsOnUnknownOrigin} edições em revisão de origem desconhecida, fora das intervenções");
            foreach (var (command, count) in totals.CommandsByType) text.AppendLine($"    {command}: {count}");
        }

        // Each clip numbers its own revisions, so in a project with several clips the number alone names more than one.
        string Title(EditorActivityRevisionTotals row) => row.RevisionId is not Guid id ? "Sem revisão aberta"
            : report.Surface == EditorActivity.Clip && row.Number == 0 ? $"Corte original [{id.ToString()[..8]}] (origem: {Origin(row.Origin)})"
            : $"Revisão {row.Number?.ToString(CultureInfo.InvariantCulture) ?? id.ToString()}{(report.Surface == EditorActivity.Clip ? $" [{id.ToString()[..8]}]" : "")} (origem: {Origin(row.Origin)})";

        static string Editor(string surface) => surface switch
        {
            EditorActivity.Sequence => "sequência de edição", EditorActivity.Clip => "editor de corte", _ => "timeline narrativa",
        };
        static string Clock(double seconds) => TimeSpan.FromSeconds(Math.Round(seconds)) is var time
            ? $"{(int)time.TotalHours:00}:{time.Minutes:00}:{time.Seconds:00}" : "";
        static string Origin(string origin) => origin switch
        {
            EditorActivity.AgentOrigin => "agente", EditorActivity.EditorOrigin => "pessoa", _ => "desconhecida",
        };
    }

    private static async Task<IReadOnlyList<EditorActivityRevision>> RevisionsAsync(AppDbContext db, string surface, Guid projectId, CancellationToken ct)
    {
        if (surface == EditorActivity.Sequence)
        {
            if (!await db.Projects.AnyAsync(row => row.Id == projectId, ct)) throw NotFound();
            var rows = await (from sequence in db.EditingSequences.AsNoTracking()
                              where sequence.ProjectId == projectId
                              from revision in sequence.Revisions
                              select new { revision.Id, revision.Number, revision.Client }).ToListAsync(ct);
            return rows.Select(row => new EditorActivityRevision(row.Id, row.Number, Written(row.Client))).ToArray();
        }

        if (surface == EditorActivity.Clip)
        {
            if (!await db.Projects.AnyAsync(row => row.Id == projectId, ct)) throw NotFound();
            var rows = await db.EditRevisions.AsNoTracking().Where(row => row.Clip.ProjectId == projectId)
                .Select(row => new { row.Id, row.RevisionNumber, row.Client }).ToListAsync(ct);
            // A cut has no revision until its first save. As created it counts as revision 0, named by the id of the cut.
            // A promoted candidate or a batch with a requestId is an agent's proposal, so the first edit over it is an
            // intervention; an interval typed in the form and one posted by a script look the same, and stay unknown.
            var originals = await db.Clips.AsNoTracking().Where(row => row.ProjectId == projectId)
                .Select(row => new { row.Id, Agent = row.ProductionKey != null || db.ClipCandidates.Any(item => item.PromotedClipId == row.Id) })
                .ToListAsync(ct);
            return [.. originals.Select(row => new EditorActivityRevision(row.Id, 0, row.Agent ? EditorActivity.AgentOrigin : EditorActivity.UnknownOrigin)),
                .. rows.Select(row => new EditorActivityRevision(row.Id, row.RevisionNumber, Written(row.Client)))];
        }

        if (!await db.ProductionProjects.AnyAsync(row => row.Id == projectId, ct)) throw NotFound();
        var timelines = await db.Set<TimelineRevision>().AsNoTracking().Where(row => row.ProductionProjectId == projectId)
            .Select(row => new { row.Id, row.Number }).ToListAsync(ct);
        var agents = (await db.Set<TimelineOperation>().AsNoTracking()
            .Where(row => row.ProductionProjectId == projectId && row.Action == TimelineRevisionAction && row.RevisionId != null
                && (row.AgentRunId != null || row.Skill != null || row.SkillVersion != null))
            .Select(row => row.RevisionId!.Value).ToListAsync(ct)).ToHashSet();
        return timelines.Select(row => new EditorActivityRevision(row.Id, row.Number,
            agents.Contains(row.Id) ? EditorActivity.AgentOrigin : EditorActivity.EditorOrigin)).ToArray();

        static string Written(string? client) => client switch
        {
            EditorClient => EditorActivity.EditorOrigin, ApiClient => EditorActivity.AgentOrigin,
            // Written before the client was recorded: guessing would turn a person's own work into interventions.
            _ => EditorActivity.UnknownOrigin,
        };
    }

    /// <summary>Audit action of <c>TimelineService.CreateRevisionAsync</c>, whose actor says who wrote the revision.</summary>
    private const string TimelineRevisionAction = "create_timeline_revision";

    private void Validate(EditorActivityEventsRequest input)
    {
        if (input.Contract != EditorActivity.EventsContract || input.Version != EditorActivity.Version)
            throw Invalid("unsupported_activity_contract", $"Envie {EditorActivity.EventsContract} v{EditorActivity.Version}.");
        if (!EditorActivity.IsSurface(input.Surface)) throw Invalid("invalid_activity_surface", "O editor deve ser sequence, clip ou timeline.");
        if (input.SessionId == Guid.Empty || input.ProjectId == Guid.Empty)
            throw Invalid("invalid_activity_session", "Informe a sessão e o projeto dos eventos.");
        if (input.Events is not { Count: >= 1 and <= MaximumEvents } events || events.Any(item => item is null))
            throw Invalid("invalid_activity_events", $"Envie de 1 a {MaximumEvents} eventos por lote.");
        if (events.Any(item => item.Sequence < 0) || events.Select(item => item.Sequence).Distinct().Count() != events.Count)
            throw Invalid("invalid_activity_events", "Os eventos precisam de números distintos e não negativos.");
        var latest = clock.GetUtcNow().AddMinutes(5);
        if (events.Any(item => item.At < Earliest || item.At > latest))
            throw Invalid("invalid_activity_time", "Um evento tem data fora do intervalo aceito.");
        foreach (var item in events)
        {
            var valid = item.Kind switch
            {
                EditorActivity.Interaction => item.Command is null,
                EditorActivity.Command or EditorActivity.Refusal => EditorActivity.IsKnownCommand(input.Surface!, item.Command),
                _ => false,
            };
            if (!valid) throw Invalid("invalid_activity_event", $"O evento {item.Sequence} tem tipo ou comando desconhecido.");
        }
    }

    private static ProductionRequestException Invalid(string code, string message) => new(StatusCodes.Status400BadRequest, code, message);
    private static ProductionRequestException Conflict(string message) => new(StatusCodes.Status409Conflict, "activity_conflict", message);
    private static ProductionRequestException NotFound() => new(StatusCodes.Status404NotFound, "activity_project_not_found", "Projeto não encontrado.");
}

internal static class EditorActivityEndpoints
{
    internal static void MapEditorActivity(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/editor-activity");
        group.MapPost("/events", (HttpRequest request, EditorActivityService activity, CancellationToken ct) =>
            ProductionEditorialHttp.WithBodyAsync<EditorActivityEventsRequest>(request,
                async input => Results.Ok(await activity.RecordAsync(input, ct)), ct)).Accepts<EditorActivityEventsRequest>("application/json");
        group.MapGet("/report", (string? surface, Guid projectId, int? idleSeconds, string? format, EditorActivityService activity, CancellationToken ct) =>
            ProductionEditorialHttp.ReadAsync(() => activity.ReportAsync(surface, projectId, idleSeconds, ct),
                report => format == "text"
                    ? Results.Text(EditorActivityService.ToText(report), "text/plain", Encoding.UTF8) : Results.Ok(report)));
    }
}
