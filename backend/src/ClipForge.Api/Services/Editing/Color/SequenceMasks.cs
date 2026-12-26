using System.Globalization;
using ClipForge.Core.Color;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>The pictures of the masks of a grade (docs/index.html#cor-mascaras): the windows are drawn here and handed to FFmpeg in a file, and the ranges are read
/// by FFmpeg from the picture that enters the layer, through a table like the ones of the colours.</summary>
internal static class SequenceMasks
{
    /// <summary>Added to the recipe of a result that draws a mask. Bump when the filters or the way a mask is written change.</summary>
    internal const string Recipe = "/mask-v1";

    /// <summary>Windows in a row, as one picture for each frame where they change.</summary>
    /// <param name="grade">The one the mask belongs to.</param>
    /// <param name="windows">With their keys.</param>
    /// <param name="upper">Which of the two limits of <see cref="MaskWindows.Between"/> is drawn.</param>
    /// <param name="low">What the file says where the limit is 0, and <paramref name="high"/> where it is 1.</param>
    /// <param name="clock">Of the keys, at the first frame.</param>
    internal static GradeFile Windows(GradeDocument grade, IReadOnlyList<GradeMaskPart> windows, bool upper, double low, double high, (int Width, int Height) recording, long clock, long count)
    {
        var mask = new GradeMask(windows);
        var (width, height) = MaskWindows.Size(mask, recording.Width, recording.Height);
        var clocks = new List<long> { clock };
        if (GradeMasks.Moves(mask))
            for (var (frame, before) = (clock + 1, Numbers(GradeMasks.At(mask, clock))); frame < clock + count; frame++)
            {
                var now = Numbers(GradeMasks.At(mask, frame));
                if (now == before) continue;
                clocks.Add(frame);
                before = now;
            }
        // One that stands still is the same file on any frame.
        var moment = clocks.Count > 1 ? Text($"{SequenceReviewJson.Write(windows)} {clock} {count}") : Numbers(GradeMasks.At(mask, clock));
        return File(grade, Text($"{upper} {low:R} {high:R} {recording.Width} {recording.Height} {width} {height} {string.Join(';', windows.Select(One))}\n{moment}"), width, height, clocks, (at, ct) =>
        {
            var limits = MaskWindows.Between(GradeMasks.At(mask, at).Parts, recording.Width, recording.Height, (double)recording.Width / width);
            var value = (upper ? limits.High : limits.Low)!;
            return MaskWindows.Draw((x, y) => low + (high - low) * value(x, y), width, height, recording.Width, recording.Height, ct);
        });
    }

    /// <summary>The same value on the whole picture.</summary>
    internal static GradeFile Level(GradeDocument grade, double value, (int Width, int Height) recording) =>
        File(grade, Text($"{value:R} {recording.Width} {recording.Height}"), recording.Width, recording.Height, [0],
            (_, ct) => MaskWindows.Draw((_, _) => value, recording.Width, recording.Height, recording.Width, recording.Height, ct));

    /// <summary>The table that turns the colours of a range into its mask.</summary>
    internal static GradeFile Range(GradeDocument grade, GradeMaskPart range, int size) =>
        new($"faixa-{Key(Text($"{Numbers(new([range]))} {size}"))}.cube", grade, size, []) { Pixel = MaskRange.Picture(range) };

    private static GradeFile File(GradeDocument grade, string content, int width, int height, IReadOnlyList<long> clocks, Func<long, CancellationToken, byte[]> draw) =>
        new($"mascara-{Key(content)}.g16", grade, 0, clocks) { Picture = new(width, height, draw) };

    private static string Key(string content) => SequenceReviewService.Hash($"{Recipe}\n{content}")[..32];
    private static string Text(FormattableString text) => FormattableString.Invariant(text);
    private static string One(GradeMaskPart part) => Text($"{part.Type} {part.Combine} {part.Invert} {part.Strength:R}");

    /// <summary>What the drawing of a mask without keys depends on, always written the same way.</summary>
    private static string Numbers(GradeMask mask) => string.Join('\n', mask.Parts.Select(part =>
        Text($"{One(part)} {string.Join(' ', GradeMasks.Kinds[part.Type].Values.Keys.Select(name => GradeMasks.Number(part, name).ToString("R", CultureInfo.InvariantCulture)))} ") +
        string.Join(' ', (part.Points ?? []).Select(point => Text($"{point.X:R},{point.Y:R}")))));
}

/// <summary>Grey pictures of 16 bits, one for each clock of their file.</summary>
internal sealed record MaskPicture(int Width, int Height, Func<long, CancellationToken, byte[]> Draw)
{
    internal long Bytes => 2L * Width * Height;
}

/// <summary>The person cut out of the recording, already sampled as the picture of the segment is.</summary>
/// <param name="Label">A grey stream with one picture a frame, white on the person.</param>
internal sealed record PersonStream(string Label, int Width, int Height);
