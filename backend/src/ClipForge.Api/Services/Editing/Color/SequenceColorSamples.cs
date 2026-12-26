using System.Globalization;
using System.Text;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>A small frame of the recording in RGB, sixteen bits a channel, before any colour of the edit: the layers are applied to it by the account of
/// the Core, so nothing that is kept here depends on them.</summary>
internal sealed record ColorPicture(int Width, int Height, ushort[] Rgb)
{
    /// <summary>The binary PPM that FFmpeg writes: a header in text and the values, the high byte first.</summary>
    internal static ColorPicture Read(byte[] file)
    {
        var place = 0;
        string Word()
        {
            var from = place;
            while (place < file.Length && place - from < 12 && file[place] > ' ') place++;
            return Encoding.ASCII.GetString(file, from, place++ - from);
        }
        if (Word() != "P6" || !int.TryParse(Word(), NumberStyles.None, CultureInfo.InvariantCulture, out var width) || !int.TryParse(Word(), NumberStyles.None, CultureInfo.InvariantCulture, out var height) ||
            Word() != "65535" || width is < 1 or > 4096 || height is < 1 or > 4096 || file.Length - place != 6L * width * height)
            throw new InvalidDataException("O FFmpeg devolveu um quadro de medida em outro formato.");
        var values = new ushort[3 * width * height];
        for (var i = 0; i < values.Length; i++) values[i] = (ushort)(file[place + 2 * i] << 8 | file[place + 2 * i + 1]);
        return new(width, height, values);
    }

    /// <summary>The frame in ordinary eight bits, through the layers.</summary>
    /// <param name="pixel">Null leaves the colours of the recording.</param>
    internal ShotFrame Through(GradePixel? pixel, CancellationToken ct) => ThroughAt(pixel is null ? null : (colour, _, _) => pixel(colour), ct);

    /// <param name="pixel">The colour and the centre of the point, in pixels of this picture.</param>
    internal ShotFrame ThroughAt(Func<Rgb, double, double, Rgb>? pixel, CancellationToken ct)
    {
        var made = new byte[Rgb.Length];
        Parallel.For(0, Height, new ParallelOptions { CancellationToken = ct }, y =>
        {
            for (var x = 0; x < Width; x++)
            {
                var at = 3 * (y * Width + x);
                Rgb colour = new(Rgb[at] / 65535d, Rgb[at + 1] / 65535d, Rgb[at + 2] / 65535d);
                if (pixel is not null) colour = pixel(colour, x + .5, y + .5);
                (made[at], made[at + 1], made[at + 2]) = (Code(colour.R), Code(colour.G), Code(colour.B));
            }
        });
        return new(Width, Height, made);

        // FFmpeg counts a level as 256 of the 65,536, not as 257: its white is 65,280 (docs/index.html#cor-render).
        static byte Code(double value) => (byte)Math.Clamp((int)Math.Round(value * 65535 / 256), 0, 255);
    }
}

/// <summary>Where a frame of the measure comes from. The recording is in it by its place, size and date, and the piece by its times; the layers are not, because
/// they are applied after. What changes the reading of the picture is: the matrix of a Log recording and the old controls of brightness.</summary>
internal sealed record ColorPictureKey(string Path, DateTime Written, long Bytes, SequenceSourceRange Range, long Lead, long Frame, int Side, bool Log, string Shape, string Tone);

/// <summary>The last frames that were read, in memory, so that marking another region does not read the video again.</summary>
internal sealed class ColorPictures(long maxBytes)
{
    private readonly Dictionary<ColorPictureKey, LinkedListNode<(ColorPictureKey Key, ColorPicture Picture)>> kept = [];
    private readonly LinkedList<(ColorPictureKey Key, ColorPicture Picture)> order = [];
    private long bytes;

    internal ColorPicture? Find(ColorPictureKey key)
    {
        lock (kept)
        {
            if (!kept.TryGetValue(key, out var node)) return null;
            order.Remove(node);
            order.AddFirst(node);
            return node.Value.Picture;
        }
    }

    internal void Keep(ColorPictureKey key, ColorPicture picture)
    {
        lock (kept)
        {
            if (kept.ContainsKey(key)) return;
            kept.Add(key, order.AddFirst((key, picture)));
            bytes += 2L * picture.Rgb.Length;
            while (bytes > maxBytes && order.Last is { } last)
            {
                order.RemoveLast();
                kept.Remove(last.Value.Key);
                bytes -= 2L * last.Value.Picture.Rgb.Length;
            }
        }
    }
}
