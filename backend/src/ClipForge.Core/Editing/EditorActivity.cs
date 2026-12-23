namespace ClipForge.Core.Editing;

/// <summary>
/// One event of a human editing session (docs/index.html#producao-editor). It says when something happened, which
/// command it was and on which revision. It never carries what was typed, seen or changed.
/// </summary>
/// <param name="Kind"><see cref="EditorActivity.Interaction"/>, <see cref="EditorActivity.Command"/> or <see cref="EditorActivity.Refusal"/>.</param>
/// <param name="RevisionId">Revision that was open at that moment; for a command, the one it was applied to.
/// A cut never saved has none, and the clip editor sends the id of the cut in its place (revision 0).</param>
public sealed record EditorActivityEvent(Guid SessionId, int Sequence, DateTimeOffset At, string Kind, string? Command, Guid? RevisionId);

public sealed record EditorActivityRevision(Guid Id, int Number, string Origin);

public sealed record EditorActivityTotals(double ActiveSeconds, double IdleSeconds, int Commands, int Interventions,
    int CommandsOnUnknownOrigin, int Undos, int Refusals, IReadOnlyDictionary<string, int> CommandsByType);

public sealed record EditorActivitySession(Guid SessionId, DateTimeOffset StartedAt, DateTimeOffset EndedAt, EditorActivityTotals Totals);

public sealed record EditorActivityRevisionTotals(Guid? RevisionId, int? Number, string Origin, EditorActivityTotals Totals);

/// <summary>Report of <c>clipforge.editor-activity</c> v1: the events of one project, aggregated by session and by revision.</summary>
public sealed record EditorActivityReport(string Contract, int Version, string Surface, Guid ProjectId, int IdleLimitSeconds,
    EditorActivityTotals Totals, IReadOnlyList<EditorActivitySession> Sessions, IReadOnlyList<EditorActivityRevisionTotals> Revisions);

public static class EditorActivity
{
    public const string ReportContract = "clipforge.editor-activity";
    public const string EventsContract = "clipforge.editor-activity-events";
    public const int Version = 1;

    public const string Sequence = "sequence", Timeline = "timeline", Clip = "clip";
    public const string Interaction = "interaction", Command = "command", Refusal = "refusal";
    public const string AgentOrigin = "agent", EditorOrigin = "editor", UnknownOrigin = "unknown";
    public const string Undo = "undo";

    public const int DefaultIdleLimitSeconds = 60, MinIdleLimitSeconds = 10, MaxIdleLimitSeconds = 3600;

    /// <summary>
    /// Commands of each editor. <c>true</c> marks the ones that change the edit, which are the only ones that can be an
    /// intervention: rendering, simulating or deciding on an output reviews the agent's proposal without changing it.
    /// </summary>
    private static readonly Dictionary<string, Dictionary<string, bool>> Commands = new(StringComparer.Ordinal)
    {
        [Sequence] = Table(["split", "trim", "move", "insert", "delete", "add-track", "route", "fade", "captions", "put-caption",
            "layout-caption", "delete-caption", "finish-video", "zoom", "finish-audio", "finish-text", "mix-track", "put-broll",
            "delete-broll", "put-graphics", "delete-graphics", "put-title", "delete-title", "word-captions",
            Undo, "save-version", "select-version"], ["preview-batch", "apply-batch"]),
        [Timeline] = Table(["scene-source-in", "scene-motion", "scene-transition", "scene-crop", "scene-keyframes", "load-selections"],
            ["save-revision", "discard-draft", "render-preview", "render-final", "approve-output", "reject-output"]),
        // The clip editor saves the whole document at once: the browser names the parts that changed, and a save that
        // changed nothing only renders again.
        [Clip] = Table(["clip-cut", "clip-layout", "clip-audio", "clip-captions", Undo, "select-version"], ["save-version"]),
    };

    public static bool IsSurface(string? surface) => surface is not null && Commands.ContainsKey(surface);

    public static bool IsKnownCommand(string surface, string? command) => command is not null && Commands[surface].ContainsKey(command);

    /// <summary>
    /// Time between two consecutive events of a session counts as active up to the idle limit; a longer gap is idle as a
    /// whole. It belongs to the revision open at the earlier event. Totals join overlapping sessions (two tabs) so the same
    /// minute is never counted twice. Whatever happens after the last event of a session is unknown and is not counted.
    /// </summary>
    public static EditorActivityReport Aggregate(string surface, Guid projectId, int idleLimitSeconds,
        IReadOnlyCollection<EditorActivityEvent> events, IReadOnlyCollection<EditorActivityRevision> revisions)
    {
        if (!IsSurface(surface)) throw new ArgumentException("Editor desconhecido.", nameof(surface));
        ArgumentOutOfRangeException.ThrowIfLessThan(idleLimitSeconds, MinIdleLimitSeconds);
        ArgumentOutOfRangeException.ThrowIfGreaterThan(idleLimitSeconds, MaxIdleLimitSeconds);
        var limit = TimeSpan.FromSeconds(idleLimitSeconds);
        var known = revisions.ToDictionary(revision => revision.Id);
        var spans = new List<Span>();
        var sessions = new List<EditorActivitySession>();
        foreach (var group in events.GroupBy(item => item.SessionId))
        {
            // The clock can step back during a session, so the instant decides and the sequence only breaks ties.
            var ordered = group.OrderBy(item => item.At).ThenBy(item => item.Sequence).ToArray();
            var own = ordered.Zip(ordered.Skip(1), (from, to) => new Span(from.At, to.At, to.At - from.At <= limit, from.RevisionId)).ToArray();
            spans.AddRange(own);
            sessions.Add(new(group.Key, ordered[0].At, ordered[^1].At, Total(own, ordered)));
        }

        var byRevision = events.GroupBy(item => item.RevisionId)
            .Select(group =>
            {
                var revision = group.Key is Guid id ? known.GetValueOrDefault(id) : null;
                return new EditorActivityRevisionTotals(group.Key, revision?.Number, revision?.Origin ?? UnknownOrigin,
                    Total(spans.Where(span => span.RevisionId == group.Key).ToArray(), group.ToArray()));
            })
            .OrderBy(row => row.Number ?? 0).ThenBy(row => row.RevisionId).ToArray();
        return new(ReportContract, Version, surface, projectId, idleLimitSeconds, Total(spans, events),
            sessions.OrderBy(session => session.StartedAt).ThenBy(session => session.SessionId).ToArray(), byRevision);

        EditorActivityTotals Total(IReadOnlyCollection<Span> intervals, IReadOnlyCollection<EditorActivityEvent> items)
        {
            var active = Union(intervals.Where(span => span.Active));
            var commands = items.Where(item => item.Kind == Command).ToArray();
            var edits = commands.Where(item => Commands[surface].GetValueOrDefault(item.Command!)).ToArray();
            return new(Math.Round(active, 3), Math.Round(Union(intervals) - active, 3), commands.Length,
                edits.Count(item => Origin(item) == AgentOrigin), edits.Count(item => Origin(item) == UnknownOrigin),
                commands.Count(item => item.Command == Undo), items.Count(item => item.Kind == Refusal),
                new SortedDictionary<string, int>(commands.GroupBy(item => item.Command!).ToDictionary(g => g.Key, g => g.Count()),
                    StringComparer.Ordinal));
        }

        string Origin(EditorActivityEvent item) =>
            item.RevisionId is Guid id && known.TryGetValue(id, out var revision) ? revision.Origin : UnknownOrigin;
    }

    private readonly record struct Span(DateTimeOffset From, DateTimeOffset To, bool Active, Guid? RevisionId);

    private static double Union(IEnumerable<Span> spans)
    {
        var total = TimeSpan.Zero;
        DateTimeOffset? end = null;
        foreach (var span in spans.OrderBy(span => span.From))
        {
            var from = end > span.From ? end.Value : span.From;
            if (span.To > from) { total += span.To - from; end = span.To; }
        }
        return total.TotalSeconds;
    }

    private static Dictionary<string, bool> Table(string[] edits, string[] others) =>
        edits.Select(name => (name, true)).Concat(others.Select(name => (name, false)))
            .ToDictionary(row => row.name, row => row.Item2, StringComparer.Ordinal);
}
