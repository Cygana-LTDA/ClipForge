using System.Globalization;
using System.Numerics;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace ClipForge.Api.Services.Scheduling;

/// <summary>
/// JSON and number helpers that reproduce what the Python side of the scheduler does, so both languages accept the
/// same documents and print the same pt-BR reasons (the shared fixtures in
/// <c>scheduler/tests/fixtures/scheduler/</c> compare the strings).
/// </summary>
internal static class SchedulerFormat
{
    /// <summary>UTF-8 without BOM: Python's <c>json.loads(path.read_text("utf-8"))</c> rejects a BOM.</summary>
    public static readonly Encoding Utf8 = new UTF8Encoding(false);

    public static readonly JsonSerializerOptions Json = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };

    /// <summary>Object members with the last duplicate winning, as Python's <c>json.loads</c> does.</summary>
    public static Dictionary<string, JsonElement> Members(JsonElement element)
    {
        var members = new Dictionary<string, JsonElement>(StringComparer.Ordinal);
        foreach (var property in element.EnumerateObject()) members[property.Name] = property.Value;
        return members;
    }

    /// <summary>Python's <c>isinstance(v, int) and not isinstance(v, bool)</c>: a JSON number written without a
    /// fraction or exponent (<c>2.0</c> is a float in Python and is refused where an int is required).</summary>
    public static bool IsInteger(JsonElement value, out long result)
    {
        result = 0;
        if (value.ValueKind != JsonValueKind.Number) return false;
        var raw = value.GetRawText();
        return raw.IndexOfAny(['.', 'e', 'E']) < 0 && value.TryGetInt64(out result);
    }

    /// <summary>Python's <c>_is_number</c>: an int or float (not a bool), finite.</summary>
    public static bool IsNumber(JsonElement value, out double result)
    {
        result = 0;
        if (value.ValueKind != JsonValueKind.Number || !value.TryGetDouble(out result)) return false;
        return double.IsFinite(result);
    }

    public static bool IsNull(JsonElement value) => value.ValueKind is JsonValueKind.Null or JsonValueKind.Undefined;

    /// <summary>Roughly Python's <c>repr</c> of a JSON value, for error messages.</summary>
    public static string Repr(JsonElement? value) => value switch
    {
        null => "None",
        { ValueKind: JsonValueKind.Null } => "None",
        { ValueKind: JsonValueKind.String } v => "'" + v.GetString() + "'",
        { ValueKind: JsonValueKind.True } => "True",
        { ValueKind: JsonValueKind.False } => "False",
        { } v => v.GetRawText(),
    };

    /// <summary>Python's <c>f"{value:.{digits}f}"</c>: the exact binary value rounded half to even. .NET rounds an
    /// exact tie away from zero (1280 MiB / 1024 = 1.25 → "1.3", Python "1.2"), so the rounding is done here on the
    /// exact rational value of the double.</summary>
    public static string Fixed(double value, int digits)
    {
        if (!double.IsFinite(value)) return value.ToString(CultureInfo.InvariantCulture);
        var negative = value < 0 || (value == 0 && double.IsNegative(value));
        var bits = BitConverter.DoubleToInt64Bits(Math.Abs(value));
        var exponent = (int)((bits >> 52) & 0x7FF);
        var mantissa = bits & 0xFFFFFFFFFFFFFL;
        if (exponent == 0) exponent = 1;
        else mantissa |= 1L << 52;
        exponent -= 1075;                                   // value = mantissa * 2^exponent
        var scaled = new BigInteger(mantissa) * BigInteger.Pow(10, digits);
        BigInteger rounded;
        if (exponent >= 0) rounded = scaled << exponent;
        else
        {
            var denominator = BigInteger.One << -exponent;
            var quotient = BigInteger.DivRem(scaled, denominator, out var remainder);
            var twice = remainder * 2;
            rounded = twice > denominator || (twice == denominator && !quotient.IsEven) ? quotient + 1 : quotient;
        }
        var text = rounded.ToString(CultureInfo.InvariantCulture);
        if (digits > 0)
        {
            text = text.PadLeft(digits + 1, '0');
            text = text[..^digits] + "." + text[^digits..];
        }
        return (negative ? "-" : "") + text;                // Python keeps the sign of -0.04 → "-0.0"
    }

    /// <summary>Python's <c>f"{value:g}"</c> for the limits (10 to 100): six significant digits, no trailing zeros.</summary>
    public static string General(double value) => value.ToString("G6", CultureInfo.InvariantCulture);

    /// <summary>Python's <c>text[:limit]</c>: counts code points, never splits a surrogate pair.</summary>
    public static string Truncate(string text, int limit)
    {
        var builder = new StringBuilder();
        var count = 0;
        foreach (var rune in text.EnumerateRunes())
        {
            if (count++ == limit) break;
            builder.Append(rune.ToString());
        }
        return builder.ToString();
    }

    public static int CodePoints(string text) => text.EnumerateRunes().Count();

    /// <summary>Nanoseconds since the Unix epoch, the clock of Python's <c>time.time_ns()</c>.</summary>
    public static long NowNs() => (DateTime.UtcNow.Ticks - DateTime.UnixEpoch.Ticks) * 100;

    /// <summary>Atomic replace through a temporary file in the same folder; Windows refuses to replace a file a reader
    /// holds open for a moment, so the move is retried (jobqueue.write_json_atomic). False when it never could.</summary>
    public static bool WriteJsonAtomic(string path, object document)
    {
        var folder = Path.GetDirectoryName(path)!;
        var temporary = Path.Combine(folder, "." + Path.GetFileName(path) + "." + Guid.NewGuid().ToString("N") + ".tmp");
        try
        {
            File.WriteAllText(temporary, JsonSerializer.Serialize(document, Json), Utf8);
            for (var attempt = 0; attempt < 50; attempt++)
            {
                try
                {
                    File.Move(temporary, path, overwrite: true);
                    return true;
                }
                catch (Exception error) when (error is IOException or UnauthorizedAccessException)
                {
                    Thread.Sleep(10);
                }
            }
            return false;
        }
        finally
        {
            TryDelete(temporary);
        }
    }

    /// <summary>Deletes a file, retrying briefly while another process (Python opens without FILE_SHARE_DELETE) has
    /// it open. A file that cannot be deleted is left for the stale-ticket rule; never throws.</summary>
    public static bool TryDelete(string path, int attempts = 1)
    {
        for (var attempt = 0; attempt < attempts; attempt++)
        {
            try
            {
                File.Delete(path);
                return true;
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                if (attempt + 1 < attempts) Thread.Sleep(20);
            }
        }
        return false;
    }
}
