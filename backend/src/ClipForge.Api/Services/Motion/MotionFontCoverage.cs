using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Globalization;
using System.Text;
using ClipForge.Core;

namespace ClipForge.Api.Services.Motion;

/// <summary>A character of a text or pill layer that the layer's brand font does not draw, or draws as
/// another letter (<paramref name="DrawnAs"/>).</summary>
public sealed record MotionMissingGlyph(string Layer, string Family, string Character, string? DrawnAs = null);

/// <summary>Checks the text of each layer against the character map of its brand font. Chromium
/// would draw an uncovered character in a fallback font, the same silent swap a missing font
/// file would cause, so the render is refused instead.</summary>
public static class MotionFontCoverage
{
    private static readonly ConcurrentDictionary<string, (DateTime Stamp, HashSet<int> Codes)> Cache = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Glyphs a brand font maps but draws as a plain letter. In the kit's Urbanist the ordinals
    /// «º» and «ª» are composites of «o» and «a» with no raise or reduction, so «5º LUGAR» reads «5o LUGAR»
    /// (IRISAC carousel of 10/12/2026). The cmap alone cannot tell them apart.</summary>
    private static readonly Dictionary<(string Family, int Code), string> Disguised = new()
    {
        [("Urbanist", 0x00BA)] = "o",
        [("Urbanist", 0x00AA)] = "a",
    };

    /// <summary>Characters not covered by the font of their layer. Arial is a system font and is not checked;
    /// a family whose file is missing is left to the missing-font error.</summary>
    public static MotionMissingGlyph[] Find(MotionDocument document, MotionTools tools)
    {
        var missing = new List<MotionMissingGlyph>();
        foreach (var layer in document.AllLayers())
        {
            if (layer.Kind is not ("text" or "pill") || string.IsNullOrEmpty(layer.Text) ||
                layer.FontFamily is null or "Arial" || tools.FontFile(layer.FontFamily) is not { } file)
                continue;
            var codes = Codepoints(file);
            // Text shaping composes a base letter and its accent when the font has the composed form.
            foreach (var rune in layer.Text.Normalize(NormalizationForm.FormC).EnumerateRunes().Distinct())
            {
                // Line breaks and other spaces become separators when the painter wraps the lines.
                if (Rune.IsControl(rune) || Rune.IsWhiteSpace(rune)) continue;
                if (!codes.Contains(rune.Value)) missing.Add(new(layer.Name, layer.FontFamily, rune.ToString()));
                else if (Disguised.TryGetValue((layer.FontFamily, rune.Value), out var drawnAs))
                    missing.Add(new(layer.Name, layer.FontFamily, rune.ToString(), drawnAs));
            }
        }
        return missing.ToArray();
    }

    /// <summary>Throws an <see cref="ArgumentException"/> naming each layer, character and font that would fall back.</summary>
    public static void Require(MotionDocument document, MotionTools tools)
    {
        var missing = Find(document, tools);
        if (missing.Length == 0) return;
        var details = missing.GroupBy(glyph => (glyph.Layer, glyph.Family, Disguised: glyph.DrawnAs is not null)).Take(3).Select(group =>
            $"a camada “{group.Key.Layer}” usa {string.Join(", ", group.Select(glyph => Describe(glyph.Character)))}, " +
            (group.Key.Disguised
                ? $"que a fonte “{group.Key.Family}” desenha como {string.Join(", ", group.Select(glyph => $"«{glyph.DrawnAs}»"))} comum"
                : $"{(group.Count() == 1 ? "que não existe" : "que não existem")} na fonte “{group.Key.Family}”"));
        var more = missing.Select(glyph => glyph.Layer).Distinct().Count() > 3 ? " Há outras camadas com o mesmo problema." : "";
        throw new ArgumentException("Render bloqueado: " + string.Join("; ", details) +
            ". O navegador desenharia o caractere com outra fonte ou como outra letra. Troque o caractere (no ordinal, escreva por extenso ou só o número) ou a fonte da camada." + more);
    }

    private static string Describe(string character) =>
        $"«{character}» (U+{char.ConvertToUtf32(character, 0).ToString("X4", CultureInfo.InvariantCulture)})";

    /// <summary>Unicode code points mapped to a real glyph in the font's cmap (formats 4 and 12).</summary>
    public static HashSet<int> Codepoints(string fontFile)
    {
        var stamp = File.GetLastWriteTimeUtc(fontFile);
        if (Cache.TryGetValue(fontFile, out var cached) && cached.Stamp == stamp) return cached.Codes;
        var codes = ReadCmap(File.ReadAllBytes(fontFile));
        Cache[fontFile] = (stamp, codes);
        return codes;
    }

    internal static HashSet<int> ReadCmap(byte[] font)
    {
        try
        {
            var data = font.AsSpan();
            var tables = BinaryPrimitives.ReadUInt16BigEndian(data[4..]);
            var cmap = -1;
            for (var index = 0; index < tables; index++)
            {
                var record = data.Slice(12 + 16 * index, 16);
                if (Encoding.ASCII.GetString(record[..4]) == "cmap") cmap = checked((int)BinaryPrimitives.ReadUInt32BigEndian(record[8..]));
            }
            if (cmap < 0) throw new InvalidDataException("A fonte não tem tabela cmap.");

            var codes = new HashSet<int>();
            var subtables = BinaryPrimitives.ReadUInt16BigEndian(data[(cmap + 2)..]);
            for (var index = 0; index < subtables; index++)
            {
                var record = data.Slice(cmap + 4 + 8 * index, 8);
                var platform = BinaryPrimitives.ReadUInt16BigEndian(record);
                var encoding = BinaryPrimitives.ReadUInt16BigEndian(record[2..]);
                // Unicode platform, or Windows Unicode BMP (1) and full repertoire (10).
                if (platform != 0 && !(platform == 3 && encoding is 1 or 10)) continue;
                var table = data[checked(cmap + (int)BinaryPrimitives.ReadUInt32BigEndian(record[4..]))..];
                switch (BinaryPrimitives.ReadUInt16BigEndian(table))
                {
                    case 4: ReadFormat4(table, codes); break;
                    case 12: ReadFormat12(table, codes); break;
                }
            }
            return codes;
        }
        catch (Exception ex) when (ex is ArgumentOutOfRangeException or IndexOutOfRangeException or OverflowException)
        {
            throw new InvalidDataException("Não foi possível ler o mapa de caracteres da fonte.", ex);
        }
    }

    private static void ReadFormat4(ReadOnlySpan<byte> table, HashSet<int> codes)
    {
        var segments = BinaryPrimitives.ReadUInt16BigEndian(table[6..]) / 2;
        var ends = table[14..];
        var starts = table[(16 + 2 * segments)..];
        var deltas = table[(16 + 4 * segments)..];
        var offsets = table[(16 + 6 * segments)..];
        for (var segment = 0; segment < segments; segment++)
        {
            int end = BinaryPrimitives.ReadUInt16BigEndian(ends[(2 * segment)..]);
            int start = BinaryPrimitives.ReadUInt16BigEndian(starts[(2 * segment)..]);
            var delta = BinaryPrimitives.ReadInt16BigEndian(deltas[(2 * segment)..]);
            int offset = BinaryPrimitives.ReadUInt16BigEndian(offsets[(2 * segment)..]);
            for (var code = start; code <= end && code != 0xFFFF; code++)
            {
                int glyph;
                if (offset == 0) glyph = (code + delta) & 0xFFFF;
                else
                {
                    // idRangeOffset counts bytes from its own position in the offsets array.
                    glyph = BinaryPrimitives.ReadUInt16BigEndian(offsets[(2 * segment + offset + 2 * (code - start))..]);
                    if (glyph != 0) glyph = (glyph + delta) & 0xFFFF;
                }
                if (glyph != 0) codes.Add(code);
            }
        }
    }

    private static void ReadFormat12(ReadOnlySpan<byte> table, HashSet<int> codes)
    {
        var groups = BinaryPrimitives.ReadUInt32BigEndian(table[12..]);
        for (var index = 0; index < groups; index++)
        {
            var group = table.Slice(16 + 12 * index, 12);
            var start = BinaryPrimitives.ReadUInt32BigEndian(group);
            var end = Math.Min(BinaryPrimitives.ReadUInt32BigEndian(group[4..]), 0x10FFFFu);
            var glyph = BinaryPrimitives.ReadUInt32BigEndian(group[8..]);
            for (var code = start; code <= end; code++)
                if (glyph + (code - start) != 0) codes.Add((int)code);
        }
    }
}
