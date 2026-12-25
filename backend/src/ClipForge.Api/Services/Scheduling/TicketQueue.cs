using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClipForge.Api.Services.Scheduling;

/// <summary>
/// A queue ticket, named like <c>jobqueue.py</c> does:
/// <c>&lt;enqueued_ns:020d&gt;-&lt;pid&gt;-&lt;short|long&gt;-&lt;seniority_ns:020d&gt;-&lt;seq&gt;.ticket</c>.
/// </summary>
/// <remarks>
/// The first two fields are the legacy name <c>&lt;time_ns&gt;-&lt;pid&gt;.ticket</c>, so older copies of the scripts
/// (other clones of the same user share the render queue) still read the enqueue time from the prefix. Legacy names
/// are read as <c>long</c> with seniority = enqueue time; an unknown name is ordered by its numeric prefix. Seniority
/// is never newer than the enqueue time (<c>min(sen, enqueue)</c>): the no-deadlock argument of the mixed old/new
/// queue relies on it (every "who is ahead" edge strictly lowers the order key).
/// </remarks>
public sealed record QueueTicket(string Path, string Name, long EnqueuedNs, string Pid, string Priority, long SeniorityNs, bool Legacy)
{
    public string Stem => Name.EndsWith(".ticket", StringComparison.Ordinal) ? Name[..^".ticket".Length] : System.IO.Path.GetFileNameWithoutExtension(Name);
}

/// <summary>Order key of the common ticket queue (<c>jobqueue.order_key</c>): (group, seniority, name), names compared
/// by code point like Python strings.</summary>
public readonly record struct QueueOrderKey(int Group, long Seniority, string Name) : IComparable<QueueOrderKey>
{
    public int CompareTo(QueueOrderKey other)
    {
        var result = Group.CompareTo(other.Group);
        if (result == 0) result = Seniority.CompareTo(other.Seniority);
        return result != 0 ? result : string.CompareOrdinal(Name, other.Name);
    }

    public static bool operator <(QueueOrderKey left, QueueOrderKey right) => left.CompareTo(right) < 0;
    public static bool operator >(QueueOrderKey left, QueueOrderKey right) => left.CompareTo(right) > 0;
}

/// <summary>
/// The parts of <c>scheduler/jobqueue.py</c> the machine scheduler reuses: ticket names,
/// order, the stale rule and the starvation-guard count. A function of the shared files only, so every process (Python
/// or the API) computes the same order.
/// </summary>
public static partial class TicketQueue
{
    public const string Short = "short";
    public const string Long = "long";
    public const int DefaultMaxShortBypass = 3;
    public const string MaxShortBypassEnvironment = "CLIPFORGE_QUEUE_MAX_SHORT_BYPASS";
    /// <summary>A ticket younger than this (by its name prefix) is never removed: its owner may not have locked it yet.</summary>
    public static readonly TimeSpan StaleGrace = TimeSpan.FromSeconds(5);

    [GeneratedRegex(@"^([0-9]+)-([0-9]+)(?:-(short|long)-([0-9]+)-([0-9]+))?\.ticket\z", RegexOptions.CultureInvariant)]
    private static partial Regex TicketPattern();

    public static bool IsTicketName(string name) => TicketPattern().IsMatch(name);

    public static QueueTicket Parse(string path)
    {
        var name = System.IO.Path.GetFileName(path);
        var match = TicketPattern().Match(name);
        if (!match.Success)
        {
            var ns = TicketNs(name);
            return new QueueTicket(path, name, ns, "?", Long, ns, true);
        }
        var enqueued = ParseNs(match.Groups[1].Value);
        if (!match.Groups[3].Success) return new QueueTicket(path, name, enqueued, match.Groups[2].Value, Long, enqueued, true);
        return new QueueTicket(path, name, enqueued, match.Groups[2].Value, match.Groups[3].Value,
            Math.Min(ParseNs(match.Groups[4].Value), enqueued), false);
    }

    /// <summary>The enqueue time of a name or stem (its numeric prefix), 0 when unreadable.</summary>
    public static long TicketNs(string name)
    {
        var dash = name.IndexOf('-');
        var prefix = dash < 0 ? name : name[..dash];
        return long.TryParse(prefix, NumberStyles.Integer, CultureInfo.InvariantCulture, out var value) ? value : 0;
    }

    private static long ParseNs(string digits) =>
        long.TryParse(digits, NumberStyles.None, CultureInfo.InvariantCulture, out var value) ? value : long.MaxValue;

    public static QueueOrderKey OrderKey(QueueTicket ticket, bool shortsFirstNow) =>
        new(shortsFirstNow && ticket.Priority == Short ? 0 : 1, ticket.SeniorityNs, ticket.Name);

    public static int MaxShortBypass()
    {
        var text = Environment.GetEnvironmentVariable(MaxShortBypassEnvironment);
        if (text is null) return DefaultMaxShortBypass;
        return int.TryParse(text.Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out var value) ? Math.Max(0, value) : DefaultMaxShortBypass;
    }

    /// <summary>Marks in <c>&lt;queue&gt;/../bypass</c>: jobs that passed an older waiting one in a row.</summary>
    public static int BypassCount(string queue)
    {
        var folder = System.IO.Path.Combine(System.IO.Path.GetDirectoryName(queue)!, "bypass");
        try
        {
            return Directory.Exists(folder)
                ? Directory.EnumerateFiles(folder, "*.mark").Count(path => path.EndsWith(".mark", StringComparison.Ordinal))
                : 0;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return 0; }
    }

    /// <summary>Short priority is on until <see cref="MaxShortBypass"/> marks accumulate (the starvation guard).</summary>
    public static bool ShortsFirst(string queue) => BypassCount(queue) < MaxShortBypass();

    /// <summary>True when nobody holds the ticket's lock and it is past the creation grace (<c>jobqueue._is_stale</c>).
    /// A file that vanished or cannot be opened is not stale.</summary>
    public static bool IsStale(string path, long nowNs)
    {
        if ((nowNs - TicketNs(System.IO.Path.GetFileName(path))) / 1e9 < StaleGrace.TotalSeconds) return false;
        try
        {
            using var file = new FileStream(path, FileMode.Open, FileAccess.ReadWrite, FileShare.ReadWrite | FileShare.Delete);
            if (!FileLocks.TryLockExclusive(file)) return false;
            FileLocks.Unlock(file);
            return true;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return false; }
    }

    /// <summary>Live tickets in name order, removing stale ones on the way (<c>jobqueue.live_tickets</c>). A stale
    /// ticket that cannot be deleted stays in the list, as in Python.</summary>
    public static List<QueueTicket> LiveTickets(string queue, Action<string>? say = null)
    {
        var now = SchedulerFormat.NowNs();
        var live = new List<QueueTicket>();
        IEnumerable<string> paths;
        try
        {
            paths = Directory.EnumerateFiles(queue, "*.ticket").Where(path => path.EndsWith(".ticket", StringComparison.Ordinal))
                .OrderBy(path => System.IO.Path.GetFileName(path), StringComparer.Ordinal).ToList();
        }
        catch (DirectoryNotFoundException) { return live; }
        foreach (var path in paths)
        {
            if (IsStale(path, now) && SchedulerFormat.TryDelete(path))
            {
                say?.Invoke($"ticket abandonado removido: {System.IO.Path.GetFileName(path)}");
                continue;
            }
            live.Add(Parse(path));
        }
        return live;
    }

    /// <summary>The ticket body (the description), whitespace collapsed and cut to <paramref name="limit"/> code
    /// points (<c>jobqueue._description</c>). The lock sits past the text, so reading never conflicts with it.</summary>
    public static string Description(QueueTicket ticket, int limit = 120)
    {
        string text;
        try
        {
            using var file = new FileStream(ticket.Path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            var buffer = new byte[Math.Min(file.Length, 64 * 1024)];
            var read = file.ReadAtLeast(buffer, buffer.Length, throwOnEndOfStream: false);
            text = new UTF8Encoding(false, false).GetString(buffer, 0, read);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return "?"; }
        return Collapse(text, limit);
    }

    internal static string Collapse(string text, int limit)
    {
        var collapsed = string.Join(' ', text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        if (collapsed.Length == 0) return "?";
        var cut = SchedulerFormat.Truncate(collapsed, limit);
        return cut + (SchedulerFormat.CodePoints(collapsed) > limit ? "…" : "");
    }
}

/// <summary>
/// The sidecar of a machine ticket, contract <c>clipforge.scheduler-ticket</c> v1 (<c>queue/&lt;stem&gt;.job.json</c>),
/// as read from any process. The ticket name must stay readable by older copies of the scripts, so every new datum
/// lives here.
/// </summary>
public sealed record SidecarInfo(string? State, double? EstimateS, string? Description, JsonElement? Need,
    IReadOnlyList<string> Slots, string? Source, string? WaitReason)
{
    public const string Schema = "clipforge.scheduler-ticket";
    public const int Version = 1;

    /// <summary>Null when missing, unreadable or of another schema (a live ticket without a readable sidecar is a
    /// job being created and counts as a waiting whole-machine job).</summary>
    public static SidecarInfo? Read(string path)
    {
        try
        {
            using var document = JsonDocument.Parse(File.ReadAllText(path, SchedulerFormat.Utf8));
            return FromJson(document.RootElement);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException) { return null; }
    }

    public static SidecarInfo? FromJson(JsonElement root)
    {
        if (root.ValueKind != JsonValueKind.Object) return null;
        var members = SchedulerFormat.Members(root);
        if (!members.TryGetValue("schema", out var schema) || schema.ValueKind != JsonValueKind.String || schema.GetString() != Schema)
            return null;
        string? Text(string key) => members.TryGetValue(key, out var value) && value.ValueKind == JsonValueKind.String ? value.GetString() : null;
        double? estimate = members.TryGetValue("estimateS", out var est) && SchedulerFormat.IsNumber(est, out var seconds) && seconds >= 0
            ? seconds : null;
        var slots = members.TryGetValue("slots", out var list) && list.ValueKind == JsonValueKind.Array
            ? list.EnumerateArray().Where(item => item.ValueKind == JsonValueKind.String).Select(item => item.GetString()!).ToList()
            : [];
        JsonElement? need = members.TryGetValue("need", out var n) ? n.Clone() : null;
        return new SidecarInfo(Text("state"), estimate, Text("description"), need, slots, Text("source"), Text("waitReason"));
    }
}

/// <summary>A live ticket of the machine queue with its sidecar (<c>scheduler.Job</c>).</summary>
public sealed record MachineJob(QueueTicket Ticket, SidecarInfo? Info)
{
    public const string Waiting = "waiting";
    public const string Running = "running";
    public const string Seat = "seat";

    public string Name => Ticket.Name;

    /// <summary>waiting, running or seat; anything else (or no sidecar) reads as waiting.</summary>
    public string State => Info?.State is Running or Seat or Waiting ? Info.State : Waiting;

    public bool Preview => Ticket.Priority == TicketQueue.Short;

    /// <summary>A preview the user asked for in the app: nothing of an agent goes ahead of it, in any order of the queue
    /// (<c>scheduler.Job.on_screen</c>).</summary>
    public bool OnScreen => Preview && Info?.Source == MachineScheduler.Source;

    public double? EstimateS => Info?.EstimateS;

    public MachineNeed Need(MachineProfile profile) => MachineNeed.FromJson(Info?.Need, profile);

    public string Describe(int limit = 80)
    {
        var text = Info?.Description is { Length: > 0 } description ? description : TicketQueue.Description(Ticket, limit);
        var collapsed = string.Join(' ', text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        return SchedulerFormat.Truncate(collapsed, limit) + (SchedulerFormat.CodePoints(collapsed) > limit ? "…" : "");
    }
}

/// <summary>Order of the machine queue (<c>scheduler.machine_key</c>): (group, remaining, seniority, name). Group 0 =
/// previews (short), 1 = the rest; remaining = estimateS, unknown last; ties by seniority and name.</summary>
public readonly record struct MachineOrderKey(int Group, double Remaining, long Seniority, string Name) : IComparable<MachineOrderKey>
{
    public int CompareTo(MachineOrderKey other)
    {
        var result = Group.CompareTo(other.Group);
        if (result == 0) result = Remaining.CompareTo(other.Remaining);
        if (result == 0) result = Seniority.CompareTo(other.Seniority);
        return result != 0 ? result : string.CompareOrdinal(Name, other.Name);
    }

    public static bool operator <(MachineOrderKey left, MachineOrderKey right) => left.CompareTo(right) < 0;
    public static bool operator >(MachineOrderKey left, MachineOrderKey right) => left.CompareTo(right) > 0;
}
