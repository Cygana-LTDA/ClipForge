using System.Globalization;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClipForge.Core.VerticalAds;

/// <summary>One moment of the delivered video a human must listen to. Times are seconds of the OUTPUT video.</summary>
public sealed record ListeningItem(
    string Id,
    string Kind,
    string? Take,
    double Start,
    double End,
    string? Expected,
    string? Heard,
    string? Note,
    bool Resolved);

/// <summary><c>clipforge.listening-queue</c> v1, written by <c>review.py</c> to <c>&lt;work&gt;/review/listen.json</c>.</summary>
public sealed record ListeningQueue(string Edit, string Video, DateTimeOffset CreatedAt, IReadOnlyList<ListeningItem> Items);

public sealed record ListeningDecision(
    string ItemId,
    string Decision,
    string? Caption,
    string? Expected,
    string? Heard,
    DateTimeOffset DecidedAt,
    string RequestId);

/// <summary>
/// <c>clipforge.listening-decisions</c> v1 (<c>&lt;work&gt;/review/listen-decisions.json</c>). The API is the only
/// writer. The list is an append-only history: the last entry per <c>itemId</c> is the effective decision.
/// </summary>
public sealed record ListeningDecisions(IReadOnlyList<ListeningDecision> Decisions);

public sealed record ListeningDecisionCommand(string ItemId, string? Decision, string? Caption, string RequestId, DateTimeOffset DecidedAt);

public enum ListeningDecisionOutcome
{
    Appended,
    AlreadyApplied,
    Rejected,
    Conflict,
}

public sealed record ListeningDecisionResult(
    ListeningDecisionOutcome Outcome,
    ListeningDecisions? Document,
    ListeningDecision? Decision,
    string? ErrorCode,
    string? Error);

public static class ListeningContracts
{
    public const string QueueSchema = "clipforge.listening-queue";
    public const string DecisionsSchema = "clipforge.listening-decisions";
    public const string Confirmed = "confirmed";
    public const string ReplaceCaption = "replace-caption";
    public const int MaximumCaptionLength = 120;
    public const int MaximumCharacters = 16 * 1024 * 1024;
    private static readonly string[] Kinds = ["caption", "elision", "cut-edge", "cover"];
    private static readonly Regex ItemIdRegex = new("^[A-Za-z0-9_.:-]{1,128}$", RegexOptions.CultureInvariant);
    private static readonly Regex RequestIdRegex = new("^[A-Za-z0-9_.:-]{1,128}$", RegexOptions.CultureInvariant);
    private static readonly JsonWriterOptions WriterOptions = new()
    {
        Indented = true,
        // Keep accents readable for the Skill and for humans; JSON stays valid UTF-8.
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };

    /// <summary>
    /// Item ids travel in the URL path (<c>/listening/{itemId}/decision</c>), so only URL-safe characters are accepted.
    /// review.py produces <c>&lt;take&gt;:&lt;kind&gt;:&lt;n&gt;</c> and <c>_:&lt;kind&gt;:&lt;n&gt;</c> when there is no take.
    /// </summary>
    public static bool IsItemId(string? value) => value is not null && ItemIdRegex.IsMatch(value);

    public static bool IsRequestId(string? value) => value is not null && RequestIdRegex.IsMatch(value);

    public static VerticalAdParseResult<ListeningQueue> ParseQueue(string json)
    {
        using var document = ContractReader.Parse(json, MaximumCharacters, out var parseError);
        if (document is null) return new(null, [parseError!]);
        var reader = new ContractReader();
        var root = document.RootElement;
        reader.RequireContract(root, QueueSchema, [1], out var version);
        if (version == 0) return new(null, reader.Errors);
        var edit = reader.RequiredString(root, "edit", "$.edit", 2000);
        var video = reader.RequiredString(root, "video", "$.video", 2000);
        var createdAt = reader.RequiredTimestamp(root, "createdAt", "$.createdAt");
        var items = new List<ListeningItem>();
        if (reader.RequiredArray(root, "items", "$.items") is { } array)
        {
            var ids = new HashSet<string>(StringComparer.Ordinal);
            var index = 0;
            foreach (var element in array.EnumerateArray())
            {
                var path = $"$.items[{index++}]";
                if (element.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada item deve ser um objeto.");
                    continue;
                }
                var id = reader.RequiredString(element, "id", path + ".id", 128);
                if (id is not null && !IsItemId(id))
                {
                    reader.Error("invalid_item_id", path + ".id", "O id deve usar só letras, dígitos, _, ., : ou - (até 128).");
                    id = null;
                }
                if (id is not null && !ids.Add(id))
                    reader.Error("duplicate_item_id", path + ".id", $"O item \"{id}\" se repete.");
                var kind = reader.RequiredString(element, "kind", path + ".kind", 20);
                if (kind is not null && !Kinds.Contains(kind))
                {
                    reader.Error("invalid_kind", path + ".kind", $"kind deve ser um destes: {string.Join(", ", Kinds)}.");
                    kind = null;
                }
                if (!element.TryGetProperty("take", out _))
                    reader.Error("missing_property", path + ".take", "Campo obrigatório ausente (use null quando não houver trecho).");
                var take = reader.OptionalString(element, "take", path + ".take", 32);
                if (take is not null && !VerticalAdNames.IsIdentifier(take))
                    reader.Error("invalid_take_id", path + ".take", "O trecho deve ser um id de trecho ou null.");
                var start = reader.RequiredNumber(element, "start", path + ".start", 0, 86_400);
                var end = reader.RequiredNumber(element, "end", path + ".end", 0, 86_400);
                if (start is not null && end is not null && end < start)
                    reader.Error("end_before_start", path + ".end", "end não pode ser menor que start.");
                var expected = reader.OptionalLooseString(element, "expected", path + ".expected", 4000);
                var heard = reader.OptionalLooseString(element, "heard", path + ".heard", 4000);
                var note = reader.OptionalLooseString(element, "note", path + ".note", 4000);
                var resolved = reader.RequiredBool(element, "resolved", path + ".resolved");
                if (id is not null && kind is not null && start is not null && end is not null && resolved is not null)
                    items.Add(new(id, kind, take, start.Value, end.Value, expected, heard, note, resolved.Value));
            }
        }
        if (reader.Errors.Count > 0 || edit is null || video is null || createdAt is null) return new(null, reader.Errors);
        return new(new ListeningQueue(edit, video, createdAt.Value, items), []);
    }

    public static VerticalAdParseResult<ListeningDecisions> ParseDecisions(string json)
    {
        using var document = ContractReader.Parse(json, MaximumCharacters, out var parseError);
        if (document is null) return new(null, [parseError!]);
        var reader = new ContractReader();
        var root = document.RootElement;
        reader.RequireContract(root, DecisionsSchema, [1], out var version);
        if (version == 0) return new(null, reader.Errors);
        var decisions = new List<ListeningDecision>();
        if (reader.RequiredArray(root, "decisions", "$.decisions") is { } array)
        {
            var requests = new HashSet<string>(StringComparer.Ordinal);
            var index = 0;
            foreach (var element in array.EnumerateArray())
            {
                var path = $"$.decisions[{index++}]";
                if (element.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada decisão deve ser um objeto.");
                    continue;
                }
                var itemId = reader.RequiredString(element, "itemId", path + ".itemId", 128);
                if (itemId is not null && !IsItemId(itemId))
                {
                    reader.Error("invalid_item_id", path + ".itemId", "itemId inválido.");
                    itemId = null;
                }
                var decision = reader.RequiredString(element, "decision", path + ".decision", 40);
                if (!element.TryGetProperty("caption", out _))
                    reader.Error("missing_property", path + ".caption", "Campo obrigatório ausente (use null para confirmed).");
                var caption = reader.OptionalLooseString(element, "caption", path + ".caption", 4000);
                var captionError = decision is null ? null : ValidateDecision(decision, caption);
                if (captionError is not null) reader.Error(captionError.Value.Code, path + (captionError.Value.Code == "invalid_decision" ? ".decision" : ".caption"), captionError.Value.Message);
                var expected = reader.OptionalLooseString(element, "expected", path + ".expected", 4000);
                var heard = reader.OptionalLooseString(element, "heard", path + ".heard", 4000);
                var decidedAt = reader.RequiredTimestamp(element, "decidedAt", path + ".decidedAt");
                var requestId = reader.RequiredString(element, "requestId", path + ".requestId", 128);
                if (requestId is not null && !IsRequestId(requestId))
                {
                    reader.Error("invalid_request_id", path + ".requestId", "requestId inválido.");
                    requestId = null;
                }
                // The API never writes a request twice. A repeated requestId means the history was edited by hand,
                // and picking one of the copies would be a silent repair.
                if (requestId is not null && !requests.Add(requestId))
                    reader.Error("duplicate_request_id", path + ".requestId", $"O requestId \"{requestId}\" se repete.");
                if (itemId is not null && decision is not null && captionError is null && decidedAt is not null && requestId is not null)
                    decisions.Add(new(itemId, decision, caption, expected, heard, decidedAt.Value, requestId));
            }
        }
        if (reader.Errors.Count > 0) return new(null, reader.Errors);
        return new(new ListeningDecisions(decisions), []);
    }

    /// <summary>Effective decision per item: the last one in list order (the file is append-only).</summary>
    public static IReadOnlyDictionary<string, ListeningDecision> LatestByItem(ListeningDecisions? document)
    {
        var latest = new Dictionary<string, ListeningDecision>(StringComparer.Ordinal);
        foreach (var decision in document?.Decisions ?? [])
            latest[decision.ItemId] = decision;
        return latest;
    }

    /// <summary>
    /// True when a decision was taken on exactly the expected/heard pair the item shows now. After a re-render the
    /// queue may report different text for the same id; the earlier decision then no longer covers it (same rule as
    /// <c>review.apply_decisions</c> for <c>confirmed</c>).
    /// </summary>
    public static bool IsCurrent(ListeningItem item, ListeningDecision decision) =>
        string.Equals(item.Expected, decision.Expected, StringComparison.Ordinal)
        && string.Equals(item.Heard, decision.Heard, StringComparison.Ordinal);

    /// <summary>
    /// An item still needs a human unless a decision taken on exactly its current expected/heard pair covers it
    /// (<c>confirmed</c> or <c>replace-caption</c>), or review.py resolved it without any decision for its id.
    /// Ids <c>&lt;take&gt;:&lt;kind&gt;:&lt;n&gt;</c> are renumbered on every review, so another divergence may inherit a
    /// decision's id: when the latest decision for the id was taken on other texts, the item is pending even if the
    /// queue says <c>resolved</c> (review.py before 2026-12-01 resolved replace-caption by the caption alone). Same
    /// rule as <c>review.apply_decisions</c>.
    /// </summary>
    public static bool IsPending(ListeningItem item, ListeningDecision? latest) =>
        latest is null ? !item.Resolved : !IsCurrent(item, latest);

    /// <summary>
    /// Applies a human decision with idempotency by <c>requestId</c>. The same requestId with the same content returns
    /// the stored decision untouched (no duplicate entry); with different content it is a conflict. The decision copies
    /// the item's expected/heard so a later review can tell whether it still applies.
    /// </summary>
    public static ListeningDecisionResult Apply(ListeningDecisions? existing, ListeningItem item, ListeningDecisionCommand command)
    {
        if (!IsRequestId(command.RequestId))
            return new(ListeningDecisionOutcome.Rejected, null, null, "invalid_idempotency_key", "Idempotency-Key inválido.");
        if (command.ItemId != item.Id)
            return new(ListeningDecisionOutcome.Rejected, null, null, "listening_item_mismatch", "A decisão não corresponde ao item informado.");
        var problem = command.Decision is null
            ? (Code: "invalid_decision", Message: "Informe decision: confirmed ou replace-caption.")
            : ValidateDecision(command.Decision, command.Caption);
        if (problem is not null)
            return new(ListeningDecisionOutcome.Rejected, null, null, problem.Value.Code, problem.Value.Message);

        var decisions = existing?.Decisions ?? [];
        var previous = decisions.FirstOrDefault(decision => decision.RequestId == command.RequestId);
        if (previous is not null)
        {
            return previous.ItemId == command.ItemId && previous.Decision == command.Decision && previous.Caption == command.Caption
                ? new(ListeningDecisionOutcome.AlreadyApplied, existing, previous, null, null)
                : new(ListeningDecisionOutcome.Conflict, null, null, "idempotency_conflict",
                    "O Idempotency-Key já foi usado com outra decisão de escuta.");
        }
        // The file stores milliseconds; truncating here makes the first answer identical to every replay.
        var decidedAt = command.DecidedAt.ToUniversalTime();
        decidedAt = new DateTimeOffset(decidedAt.Ticks - decidedAt.Ticks % TimeSpan.TicksPerMillisecond, TimeSpan.Zero);
        var decisionValue = new ListeningDecision(command.ItemId, command.Decision!, command.Caption, item.Expected, item.Heard,
            decidedAt, command.RequestId);
        return new(ListeningDecisionOutcome.Appended, new ListeningDecisions([.. decisions, decisionValue]), decisionValue, null, null);
    }

    /// <summary>Canonical UTF-8 (no BOM) JSON accepted by <see cref="ParseDecisions"/> and by review.py.</summary>
    public static byte[] Serialize(ListeningDecisions document)
    {
        using var buffer = new MemoryStream();
        using (var writer = new Utf8JsonWriter(buffer, WriterOptions))
        {
            writer.WriteStartObject();
            writer.WriteString("schema", DecisionsSchema);
            writer.WriteNumber("version", 1);
            writer.WriteStartArray("decisions");
            foreach (var decision in document.Decisions)
            {
                writer.WriteStartObject();
                writer.WriteString("itemId", decision.ItemId);
                writer.WriteString("decision", decision.Decision);
                WriteNullable(writer, "caption", decision.Caption);
                WriteNullable(writer, "expected", decision.Expected);
                WriteNullable(writer, "heard", decision.Heard);
                writer.WriteString("decidedAt", FormatTimestamp(decision.DecidedAt));
                writer.WriteString("requestId", decision.RequestId);
                writer.WriteEndObject();
            }
            writer.WriteEndArray();
            writer.WriteEndObject();
        }
        buffer.WriteByte((byte)'\n');
        return buffer.ToArray();
    }

    public static string FormatTimestamp(DateTimeOffset value) =>
        value.ToUniversalTime().ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", CultureInfo.InvariantCulture);

    private static (string Code, string Message)? ValidateDecision(string decision, string? caption)
    {
        if (decision == Confirmed)
            return caption is null ? null : ("caption_not_allowed", "confirmed não aceita caption; use replace-caption para trocar a legenda.");
        if (decision != ReplaceCaption)
            return ("invalid_decision", "decision deve ser confirmed ou replace-caption.");
        if (string.IsNullOrWhiteSpace(caption))
            return ("caption_required", "replace-caption exige caption não vazio.");
        if (caption.Length > MaximumCaptionLength)
            return ("caption_too_long", $"caption pode ter no máximo {MaximumCaptionLength} caracteres.");
        if (caption.Any(char.IsControl))
            return ("invalid_caption", "caption não pode conter quebras de linha ou caracteres de controle.");
        return null;
    }

    private static void WriteNullable(Utf8JsonWriter writer, string name, string? value)
    {
        if (value is null) writer.WriteNull(name);
        else writer.WriteString(name, value);
    }
}
