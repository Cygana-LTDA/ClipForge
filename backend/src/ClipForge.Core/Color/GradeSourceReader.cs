using System.Globalization;
using System.Text.Json;

namespace ClipForge.Core.Color;

/// <summary>What ffprobe said of a recording, as a <see cref="GradeSource"/>. The Edição and the vertical ad read a file with it
/// (docs/index.html#cor-entrada). It opens no file and starts no process: whoever calls runs ffprobe.</summary>
public static class GradeSourceReader
{
    /// <summary>The answer of ffprobe is a text of outside: what is not there, or is not a number, stays unknown.</summary>
    /// <param name="json"><c>streams</c>, with the video first, <c>format</c> and, for the light levels of HEVC, <c>frames</c>.</param>
    /// <param name="fullRange">Said by the reader of the range of the render. Without it stays the word of the file.</param>
    public static GradeSource Read(string json, bool fullRange = false)
    {
        using var document = JsonDocument.Parse(json);
        var root = document.RootElement;
        var stream = First("streams");
        var sides = Sides(stream).Concat(Sides(First("frames"))).ToArray();
        // iPhones and cameras each write the names in their own field.
        var tags = new[] { root.TryGetProperty("format", out var format) ? format : default, stream }
            .Where(owner => owner.ValueKind == JsonValueKind.Object && owner.TryGetProperty("tags", out var given) && given.ValueKind == JsonValueKind.Object)
            .SelectMany(owner => owner.GetProperty("tags").EnumerateObject()).Where(tag => tag.Value.ValueKind == JsonValueKind.String).ToArray();
        string? Tag(params string[] names) => names.Select(name => tags.FirstOrDefault(tag => tag.Name.Equals(name, StringComparison.OrdinalIgnoreCase)).Value)
            .Where(value => value.ValueKind == JsonValueKind.String).Select(value => value.GetString()!.Trim()).FirstOrDefault(text => text.Length is > 0 and <= 200);
        var pixels = Text(stream, "pix_fmt") ?? "";
        return new(Text(stream, "color_transfer"), Text(stream, "color_primaries"), Text(stream, "color_space"),
            fullRange ? "pc" : Text(stream, "color_range"), Depth(),
            Tag("com.apple.quicktime.make", "com.android.manufacturer", "make", "manufacturer"),
            Tag("com.apple.quicktime.model", "com.android.model", "model"),
            Side("max_content"), Side("max_luminance"), Tag("major_brand"));

        JsonElement First(string name) => root.TryGetProperty(name, out var list) && list.ValueKind == JsonValueKind.Array ? list.EnumerateArray().FirstOrDefault() : default;
        static IEnumerable<JsonElement> Sides(JsonElement owner) => owner.ValueKind == JsonValueKind.Object && owner.TryGetProperty("side_data_list", out var list) &&
            list.ValueKind == JsonValueKind.Array ? list.EnumerateArray() : [];
        static string? Text(JsonElement owner, string name) => owner.ValueKind == JsonValueKind.Object && owner.TryGetProperty(name, out var value) &&
            value.ValueKind == JsonValueKind.String && value.GetString() is { Length: > 0 and <= 40 } text && text != "unknown" ? text : null;
        double? Side(string name) => sides.Where(side => side.ValueKind == JsonValueKind.Object).Select(side => side.TryGetProperty(name, out var value) ? Number(value) : null).FirstOrDefault(nits => nits > 0);
        // «10bit» formats end in 10, 12 or 16 and the byte order; the others have eight.
        int? Depth() => int.TryParse(Text(stream, "bits_per_raw_sample"), NumberStyles.None, CultureInfo.InvariantCulture, out var bits) && bits is >= 8 and <= 32 ? bits
            : pixels.Length == 0 ? null : new[] { 16, 14, 12, 10 }.FirstOrDefault(depth => pixels.Contains($"p{depth}", StringComparison.Ordinal), pixels.StartsWith("p010", StringComparison.Ordinal) ? 10 : 8);
    }

    /// <summary>A number, or two of them with a bar: ffprobe writes 1000 as «10000000/10000».</summary>
    private static double? Number(JsonElement value)
    {
        if (value.ValueKind == JsonValueKind.Number) return value.GetDouble();
        if (value.ValueKind != JsonValueKind.String) return null;
        var parts = value.GetString()!.Split('/');
        return parts.Length <= 2 && double.TryParse(parts[0], NumberStyles.Float, CultureInfo.InvariantCulture, out var above) &&
            (parts.Length == 1 ? 1 : double.TryParse(parts[1], NumberStyles.Float, CultureInfo.InvariantCulture, out var under) ? under : 0) is > 0 and var below &&
            double.IsFinite(above / below) ? above / below : null;
    }
}
