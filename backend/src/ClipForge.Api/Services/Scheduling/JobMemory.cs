using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ClipForge.Api.Services.Scheduling;

/// <summary>
/// How much memory a job reserves, by what the last ones of its kind took (docs/index.html#reserva-de-memoria). The rule of
/// <c>scheduler/job_memory.py</c>, with the same cases (<c>scheduler/tests/fixtures/scheduler/job-memory.json</c>). The
/// <c>repeats</c> of the Python side is of the test runner alone: here a job always needs <see cref="Keep"/> measures to go down.
/// </summary>
public static class JobMemory
{
    public const string Schema = "clipforge.job-memory";
    public const int Version = 1;
    public const string FileName = "job-memory.json";
    public const int Keep = 5;
    public const double Margin = 1.10;
    public const double Limit = 1.5;
    public const double MinSeconds = 1.0;

    /// <summary><c>kind[/stage[/label]]</c>. Only the first word of the stage counts, as in the table.</summary>
    public static string Key(string kind, string? stage = null, string? label = null) =>
        string.Join('/', kind, JobResourceTable.StageKey(stage) ?? "", label ?? "").TrimEnd('/');

    /// <summary>What a job reserves: the largest of its last measures and a margin, at most <see cref="Limit"/> times
    /// <paramref name="baseMiB"/> (its row, or what it calculated). Two jobs of one key can have very different sizes, so it goes
    /// up from the first measure on and below <paramref name="baseMiB"/> only with <see cref="Keep"/> of them.</summary>
    /// <param name="measures">Kept peaks in MiB or, when <paramref name="calculated"/>, factors (used / calculated).</param>
    public static double Reservation(double baseMiB, IReadOnlyList<double> measures, bool calculated)
    {
        if (measures.Count == 0 || baseMiB <= 0) return baseMiB;
        var needed = measures.Max() * (calculated ? baseMiB : 1.0) * Margin;
        var reserve = Math.Floor(Math.Min(needed, baseMiB * Limit) + 0.5);
        return measures.Count == Keep ? reserve : Math.Max(reserve, baseMiB);
    }

    /// <summary>Whether a new measure is kept. That of a job that did not go to its end (failed, cancelled, or shorter than
    /// <see cref="MinSeconds"/>) only is when it is above all that is known: it may show that more is needed, never that less is
    /// enough.</summary>
    /// <param name="known">The row or, for factors, 1: what stands while nothing was measured.</param>
    public static bool Counts(double measure, IReadOnlyList<double> measures, double known, bool whole) =>
        measure > 0 && (whole || measure > (measures.Count > 0 ? measures.Max() : known));

    /// <summary>The rule cannot follow this job: with its margin it is above the limit, so its row is wrong.</summary>
    public static bool NeedsReview(double usedMiB, double baseMiB) => usedMiB * Margin > baseMiB * Limit;

    /// <summary>What to say when a job used more than it reserved (it is never stopped for it), or null.</summary>
    public static string? Warning(double usedMiB, double reservedMiB, double baseMiB, string what)
    {
        if (reservedMiB <= 0 || usedMiB <= reservedMiB) return null;
        var text = $"aviso: {what} usou {SchedulerFormat.Fixed(usedMiB, 0)} MiB de RAM e tinha reservado {SchedulerFormat.Fixed(reservedMiB, 0)}";
        return !NeedsReview(usedMiB, baseMiB) ? text
            : text + $". A reserva só sobe sozinha até {SchedulerFormat.Fixed(baseMiB * Limit, 0)} MiB (1,5 vez {SchedulerFormat.Fixed(baseMiB, 0)}, "
                + "a linha dele em scheduler/job-resources.json ou a conta que ele faz), e esse número precisa de revisão";
    }
}

/// <summary>
/// <c>job-memory.json</c> of the scheduler's folder (contract <c>clipforge.job-memory</c> v1), shared with the scripts. Read
/// without a lock, because it is replaced at once; read again, changed and written under the byte lock of <c>job-memory.lock</c>.
/// A field this code does not know stays, a broken file is made whole again, and one of another version is never written: a newer
/// copy of the code runs beside this one. What cannot be read or written is one measure less, never a job less.
/// </summary>
public sealed class JobMemoryStore(string path, TimeSpan? lockWait = null)
{
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);
    private readonly TimeSpan _lockWait = lockWait ?? TimeSpan.FromSeconds(1);

    /// <summary>The kept measures of a key, oldest first: peaks in MiB or factors. Empty when there is none to read.</summary>
    public IReadOnlyList<double> Measures(string key, bool calculated)
    {
        try { return Valid((Load()?["jobs"]?[key] as JsonObject)?[Name(calculated)]); }
        catch (Exception error) when (IsUnusable(error)) { return []; }
    }

    /// <summary>Keeps one measure when <see cref="JobMemory.Counts"/> says so. False: not kept.</summary>
    public bool Note(string key, double usedMiB, double baseMiB, bool calculated, bool whole)
    {
        if (calculated && baseMiB <= 0) return false;
        try
        {
            // Rounded as Python's round(x, 4), so both write the same factor for the same job.
            var measure = calculated
                ? double.Parse(SchedulerFormat.Fixed(usedMiB / baseMiB, 4), System.Globalization.CultureInfo.InvariantCulture)
                : Math.Floor(usedMiB + 0.5);
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            using var file = FileLocks.OpenForLock(Path.ChangeExtension(path, ".lock"));
            var started = Stopwatch.GetTimestamp();
            while (!FileLocks.TryLockExclusive(file))
            {
                if (Stopwatch.GetElapsedTime(started) > _lockWait) return false;
                Thread.Sleep(10);
            }
            try
            {
                if (Load() is not { } document) return false;
                var jobs = document["jobs"]!.AsObject();
                if (jobs[key] is not JsonObject entry) jobs[key] = entry = [];
                var last = Valid(entry[Name(calculated)]);
                if (!JobMemory.Counts(measure, last, calculated ? 1.0 : baseMiB, whole)) return false;
                entry[Name(calculated)] = new JsonArray([.. last.Append(measure).TakeLast(JobMemory.Keep)
                    .Select(value => value == Math.Floor(value) ? JsonValue.Create((long)value) : JsonValue.Create(value))]);
                entry["updatedNs"] = SchedulerFormat.NowNs();
                return SchedulerFormat.WriteJsonAtomic(path, document);
            }
            finally { FileLocks.Unlock(file); }
        }
        catch (Exception error) when (IsUnusable(error)) { return false; }
    }

    private static string Name(bool calculated) => calculated ? "factors" : "peaks";

    /// <summary>The document, a new one when there is none to use, or null when it may not be written over.</summary>
    private JsonObject? Load()
    {
        byte[] bytes = [];
        for (var attempt = 1; ; attempt++)
        {
            try
            {
                using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                using var copy = new MemoryStream();
                file.CopyTo(copy);
                bytes = copy.ToArray();
                break;
            }
            catch (Exception error) when (error is FileNotFoundException or DirectoryNotFoundException) { break; }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                if (attempt == 3) return null;
                Thread.Sleep(20);                   // another process is replacing it
            }
        }
        JsonNode? node = null;
        try { node = JsonNode.Parse(StrictUtf8.GetString(bytes).TrimStart('\uFEFF')); }
        catch (Exception error) when (error is JsonException or DecoderFallbackException) { }
        if (node is JsonObject document && document["schema"] is JsonValue schema && schema.TryGetValue(out string? name) && name == JobMemory.Schema)
        {
            if (document["version"] is not JsonValue version || !version.TryGetValue(out double number) || number != JobMemory.Version) return null;
            if (document["jobs"] is JsonObject) return document;
        }
        return new JsonObject { ["schema"] = JobMemory.Schema, ["version"] = JobMemory.Version, ["jobs"] = new JsonObject() };
    }

    private static List<double> Valid(JsonNode? values) => values is not JsonArray list ? []
        : list.Select(value => value is JsonValue number && number.GetValueKind() == JsonValueKind.Number && number.TryGetValue(out double measure)
                && double.IsFinite(measure) ? measure : 0)
            .Where(measure => measure > 0).TakeLast(JobMemory.Keep).ToList();

    // ArgumentException: a key written twice in the file, which JsonObject refuses when it is first read.
    private static bool IsUnusable(Exception error) => error is IOException or UnauthorizedAccessException or JsonException
        or ArgumentException or InvalidOperationException or NotSupportedException;
}
