using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Text;

namespace ClipForge.Api.Services.Editing;

/// <summary>Names and advance widths read from a TrueType/OpenType file, with the same scale libass uses: the ASS font
/// size is the height from winAscent to winDescent. It exists so a lit word can grow without moving its neighbours.</summary>
internal sealed class FontMetrics
{
    private static readonly ConcurrentDictionary<(string Path, DateTime Stamp), FontMetrics?> Cache = new();
    private readonly byte[] data;
    private readonly Dictionary<string, int> tables;
    private readonly int cmap;
    private readonly int format;
    private readonly int metricCount;
    private readonly double height;

    private FontMetrics(byte[] font)
    {
        data = font;
        tables = Tables(font, 0);
        metricCount = U16(tables["hhea"] + 34);
        height = U16(tables["OS/2"] + 74) + U16(tables["OS/2"] + 76);
        var origin = tables["cmap"];
        for (var i = 0; i < U16(origin + 2); i++)
        {
            var record = origin + 4 + 8 * i;
            if (U16(record) != 3 || U16(record + 2) is not (1 or 10)) continue;
            var table = origin + checked((int)U32(record + 4));
            if (U16(table) is not (4 or 12) || U16(table) < format) continue;
            (cmap, format) = (table, U16(table));
        }
        if (format == 0 || height <= 0 || metricCount == 0) throw new InvalidDataException("A fonte não traz as medidas esperadas.");
    }

    /// <summary>Null when the file cannot be measured; the caller then keeps the text whole and only changes its colour.</summary>
    internal static FontMetrics? Load(string? path)
    {
        if (path is null || !File.Exists(path)) return null;
        return Cache.GetOrAdd((path, File.GetLastWriteTimeUtc(path)), key =>
        {
            try { return new(File.ReadAllBytes(key.Path)); }
            catch (Exception error) when (InstalledFonts.Unreadable(error)) { return null; }
        });
    }

    /// <summary>Width in output pixels, or null for text whose shape is not the sum of its letters (missing glyphs,
    /// combining marks, right-to-left and complex scripts).</summary>
    internal double? Width(string text, double size, double tracking)
    {
        long units = 0;
        foreach (var letter in text)
        {
            if (!Simple(letter)) return null;
            var glyph = Glyph(letter);
            if (glyph == 0) return null;
            units += U16(tables["hmtx"] + 4 * Math.Min(glyph, metricCount - 1));
        }
        return units * size / height + tracking * text.Length;
    }

    // Latin, Greek, Cyrillic, punctuation and currency: one letter, one glyph, left to right.
    private static bool Simple(char letter) =>
        letter is < '\u0300' or >= '\u0370' and < '\u0483' or >= '\u048A' and < '\u0530' or >= '\u1E00' and < '\u200B' or >= '\u2010' and < '\u2028' or
            >= '\u2030' and < '\u2060' or >= '\u20A0' and < '\u20D0' or >= '\u2100' and < '\u2200' or '｛' or '｝' or '＼';

    private int Glyph(int code)
    {
        if (format == 12)
        {
            var groups = (int)U32(cmap + 12);
            for (var i = 0; i < groups; i++)
            {
                var group = cmap + 16 + 12 * i;
                if (code <= U32(group + 4)) return code < U32(group) ? 0 : (int)(U32(group + 8) + code - U32(group));
            }
            return 0;
        }
        var segments = U16(cmap + 6) / 2;
        for (var i = 0; i < segments; i++)
        {
            if (code > U16(cmap + 14 + 2 * i)) continue;
            var start = U16(cmap + 16 + 2 * segments + 2 * i);
            if (code < start) return 0;
            var delta = U16(cmap + 16 + 4 * segments + 2 * i);
            // idRangeOffset counts bytes from its own position in the offsets array.
            var at = cmap + 16 + 6 * segments + 2 * i;
            var offset = U16(at);
            if (offset == 0) return (code + delta) & 0xFFFF;
            var glyph = U16(at + offset + 2 * (code - start));
            return glyph == 0 ? 0 : (glyph + delta) & 0xFFFF;
        }
        return 0;
    }

    private int U16(int at) => BinaryPrimitives.ReadUInt16BigEndian(data.AsSpan(at));
    private uint U32(int at) => BinaryPrimitives.ReadUInt32BigEndian(data.AsSpan(at));

    private static Dictionary<string, int> Tables(ReadOnlySpan<byte> font, int origin)
    {
        var tables = new Dictionary<string, int>(StringComparer.Ordinal);
        for (var i = 0; i < BinaryPrimitives.ReadUInt16BigEndian(font[(origin + 4)..]); i++)
        {
            var record = font.Slice(origin + 12 + 16 * i, 16);
            tables[Encoding.ASCII.GetString(record[..4])] = checked((int)BinaryPrimitives.ReadUInt32BigEndian(record[8..]));
        }
        return tables;
    }
}
