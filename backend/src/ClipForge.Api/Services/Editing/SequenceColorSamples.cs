using System.Globalization;
using System.Text;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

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

internal sealed partial record SequenceRenderPlan
{
    /// <summary>Two frames closer than this are read in one go; farther, each has its own place to start in the file. A camera has a key frame about every second.</summary>
    private const int NearFrames = 24;

    /// <summary>One run of FFmpeg for frames spread over a piece of the original, before the crop and the fit, as <see cref="SequenceColorPreview"/> shows them. The clock is the one of
    /// <see cref="Compile"/>, which reads everything from the first frame to the last: minutes in a long piece.</summary>
    /// <param name="picks">Frames counted from the start of the segment, and the longest side of each.</param>
    /// <param name="log">The recording is Log and does not say its matrix.</param>
    /// <param name="old">With the old controls of brightness, contrast and saturation of the segment.</param>
    internal IReadOnlyList<string> Sampling(string source, SequenceItem item, SequenceSegment segment, IReadOnlyCollection<(long Frame, int Side)> picks, bool log, bool old)
    {
        Sources.KeptSource.Require(Kept, segment.SourceStartSeconds, segment.SourceEndSeconds);
        var range = item.Source!;
        var stream = Document.Source.Streams.Single(entry => entry.Index == range.StreamIndex);
        var groups = new List<List<(long Frame, int Side)>>();
        foreach (var pick in picks.Distinct().Order())
        {
            if (groups.Count == 0 || pick.Frame - groups[^1][^1].Frame > NearFrames) groups.Add([]);
            groups[^1].Add(pick);
        }
        var (inputs, outputs) = (new List<string>(), new List<string>());
        for (var k = 0; k < groups.Count; k++)
        {
            var (first, last) = (groups[k][0].Frame, groups[k][^1].Frame);
            // A little before the frame, for a file of variable rate to have the one that is still on the screen.
            inputs.AddRange(["-threads", groups.Count == 1 ? "0" : "2", "-protocol_whitelist", "file", "-noaccurate_seek",
                "-ss", Num(Math.Max(0, segment.SourceStartSeconds + first / (decimal)Fps - .3m)), "-i", source]);
            var sides = groups[k].GroupBy(pick => pick.Side).ToArray();
            var graph = $"[{k}:{stream.Index}]settb={stream.TimeBase.Numerator}/{stream.TimeBase.Denominator},trim=end_pts={range.EndPts},setpts=PTS-({range.StartPts})," +
                $"fps=fps={Fps}:start_time=0:round=up,tpad=start={item.Start - segment.StartFrame}:start_mode=clone:stop={item.End - item.Start}:stop_mode=clone," +
                $"trim=start_frame={first}:end_frame={last + 1},{SquarePixels}setsar=1{(old ? ToneAt(segment, first, last + 1) : "")},settb=1/{Fps},split={sides.Length}{string.Concat(sides.Select((_, s) => $"[s{s}]"))}";
            var files = new List<string>();
            for (var s = 0; s < sides.Length; s++)
            {
                graph += $";[s{s}]select='{string.Join('+', sides[s].Select(pick => $"eq(pts,{pick.Frame})"))}',format=yuv420p16le," +
                    $"scale=w='min({sides[s].Key},iw)':h='min({sides[s].Key},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2:flags=area," +
                    $"scale=flags=bicubic{(log ? LogMatrix : "")},format=gbrp16le[p{k}x{s}]";
                files.AddRange(["-map", $"[p{k}x{s}]", "-fps_mode", "passthrough", "-c:v", "ppm", "-pix_fmt", "rgb48be", "-threads:v", "1",
                    "-f", "image2", "-frame_pts", "1", PictureName(sides[s].Key, "%d")]);
            }
            // A graph for each place: in a single one, FFmpeg 9 keeps decoding every input until all of them are ready (60 s against 2 in a minute of 4K).
            outputs.AddRange(["-filter_complex", graph, .. files]);
        }
        return ["-hide_banner", "-nostdin", "-loglevel", "error", "-nostats", "-xerror", "-n", "-copyts", "-filter_complex_threads", "2", .. inputs, .. outputs];
    }

    internal static string PictureName(int side, string frame) => $"cor-{side}-{frame}.ppm";

    /// <summary>The old controls of brightness, contrast and saturation, for a segment that has them instead of a grade.</summary>
    internal string ToneAt(SequenceSegment segment, long from, long to) =>
        Document.Assembly?.Segments.SingleOrDefault(entry => entry.Input.Id == segment.Id)?.VideoFinish is { } finish ? Tone(finish, from, to) : "";

    /// <summary>What the horizontal does to a picture whose pixels are not square; part of the identity of a frame that is kept.</summary>
    internal string Shape => SquarePixels;
}
