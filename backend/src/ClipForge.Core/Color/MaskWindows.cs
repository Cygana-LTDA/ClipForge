using System.Buffers.Binary;

namespace ClipForge.Core.Color;

/// <summary>
/// The windows of a mask as pictures (docs/index.html#cor-mascaras). They are drawn here once, and the render and the preview use the same picture.
/// Everything is computed in pixels of the recording as it is shown, so a circle is a circle and a turn does not bend it.
/// </summary>
public static class MaskWindows
{
    /// <summary>The longest side of a window in movement: each frame of it is a picture on the disk. One that stands still is drawn at the size of the recording.</summary>
    public const int MovingSide = 1280;
    /// <summary>A soft edge as wide as this many points is drawn as well small as large: enlarged, it misses the exact one by one part in a hundred.</summary>
    private const double PointsAcross = 8;
    /// <summary>Smaller than this, the corners of a window with a wide edge would be seen.</summary>
    private const int LeastSide = 320;

    /// <summary>How much a window covers a point of the recording, from 0 to 1.</summary>
    /// <param name="width">Of the recording, in pixels.</param>
    /// <param name="pixel">The size of a point of the picture that is drawn: no edge is sharper than it, or a slow window would walk in steps.</param>
    public static Func<double, double, double> Shape(GradeMaskPart window, int width, int height, double pixel = 1)
    {
        double Value(string name) => GradeMasks.Number(window, name);
        var (centreX, centreY) = (Value("x") * width, Value("y") * height);
        var (sin, cos) = Math.SinCos(Value("rotation") * GradeStyling.Degree);
        var edge = Math.Max(pixel, Value("feather") * Math.Min(width, height)) / 2;
        if (window.Type == GradeMasks.Gradient) return (x, y) => 1 - GradeSpaces.Smooth(-edge, edge, Turned(x, y).Y);

        var (halfX, halfY) = (Value("width") * width / 2, Value("height") * height / 2);
        if (window.Type == GradeMasks.Ellipse)
        {
            // Ellipses of the same shape inside each other: the passage has no crease at the centre, whatever its width.
            var soft = edge / Math.Min(halfX, halfY);
            var (from, to) = (Math.Max(0, 1 - soft), 1 + soft);
            return (x, y) =>
            {
                var (across, down) = Turned(x, y);
                return 1 - GradeSpaces.Smooth(from, to, Math.Sqrt(across * across / (halfX * halfX) + down * down / (halfY * halfY)));
            };
        }
        if (window.Type == GradeMasks.Rectangle)
            return (x, y) =>
            {
                var (across, down) = Turned(x, y);
                var (outX, outY) = (Math.Abs(across) - halfX, Math.Abs(down) - halfY);
                var (farX, farY) = (Math.Max(outX, 0), Math.Max(outY, 0));
                return 1 - GradeSpaces.Smooth(-edge, edge, Math.Sqrt(farX * farX + farY * farY) + Math.Min(Math.Max(outX, outY), 0));
            };
        var corners = window.Points!.Select(point => ((point.X * 2 - 1) * halfX, (point.Y * 2 - 1) * halfY)).ToArray();
        return (x, y) =>
        {
            var (across, down) = Turned(x, y);
            return 1 - GradeSpaces.Smooth(-edge, edge, Away(corners, across, down));
        };

        // The point as the window sees it. A positive rotation turns the window clockwise on the screen.
        (double X, double Y) Turned(double x, double y) => ((x - centreX) * cos + (y - centreY) * sin, (y - centreY) * cos - (x - centreX) * sin);
    }

    /// <summary>Distance to the outline of a polygon, negative inside. Where it crosses itself, a part inside twice is outside.</summary>
    private static double Away((double X, double Y)[] corners, double x, double y)
    {
        var (nearest, inside) = (double.MaxValue, false);
        for (int index = 0, last = corners.Length - 1; index < corners.Length; last = index++)
        {
            var (from, to) = (corners[last], corners[index]);
            var (sideX, sideY, toX, toY) = (to.X - from.X, to.Y - from.Y, x - from.X, y - from.Y);
            var length = sideX * sideX + sideY * sideY;
            var part = length == 0 ? 0 : Math.Clamp((toX * sideX + toY * sideY) / length, 0, 1);
            var (offX, offY) = (toX - part * sideX, toY - part * sideY);
            nearest = Math.Min(nearest, offX * offX + offY * offY);
            if (to.Y > y != from.Y > y && x < (from.X - to.X) * (y - to.Y) / (from.Y - to.Y) + to.X) inside = !inside;
        }
        return Math.Sqrt(nearest) * (inside ? -1 : 1);
    }

    /// <summary>The size the windows of a mask are drawn at, for the whole of its movement: a preview of one frame and the whole export draw the same.</summary>
    public static (int Width, int Height) Size(GradeMask mask, int width, int height)
    {
        if (!GradeMasks.Moves(mask)) return (width, height);
        var (longest, shortest) = (Math.Max(width, height), Math.Min(width, height));
        var softest = mask.Parts.Where(GradeMasks.IsWindow).Min(part => part.Keys?.GetValueOrDefault("feather") is { } keys ? keys.Min(key => key.Value) : GradeMasks.Number(part, "feather")) * shortest;
        var side = Math.Min(MovingSide, Math.Max(LeastSide, longest / Math.Max(1, softest / PointsAcross)));
        if (side >= longest) return (width, height);
        return (Side(width), Side(height));

        int Side(int whole) => Math.Max(2, (int)Math.Round(whole * side / longest));
    }

    /// <summary>Windows in a row as two pictures. Whatever arrives, <c>max(min(it, High), Low)</c> is what all of them, in order, would make of it.</summary>
    /// <param name="High">Null when no part of the row takes anything out.</param>
    /// <param name="Low">Null when no part of the row adds.</param>
    public readonly record struct Limits(Func<double, double, double>? High, Func<double, double, double>? Low);

    /// <param name="windows">Without keys.</param>
    public static Limits Between(IReadOnlyList<GradeMaskPart> windows, int width, int height, double pixel = 1)
    {
        var parts = windows.Select(window => (window.Combine, window.Invert, window.Strength, Shape: Shape(window, width, height, pixel))).ToArray();
        var (takes, adds) = (windows.Any(window => window.Combine != GradeMasks.Add), windows.Any(window => window.Combine == GradeMasks.Add));
        return new(takes ? (x, y) => Through(1, x, y) : null, adds ? (x, y) => Through(0, x, y) : null);

        double Through(double value, double x, double y)
        {
            foreach (var (combine, invert, strength, shape) in parts) value = GradeMasks.Join(value, invert ? 1 - shape(x, y) : shape(x, y), combine, strength);
            return value;
        }
    }

    /// <summary>A picture of 16 bits, little endian, line by line.</summary>
    /// <param name="value">At a point of the recording, whose size in pixels is <paramref name="recordingWidth"/> by <paramref name="recordingHeight"/>.</param>
    public static byte[] Draw(Func<double, double, double> value, int width, int height, int recordingWidth, int recordingHeight, CancellationToken ct = default)
    {
        var picture = new byte[2 * width * height];
        var (stepX, stepY) = ((double)recordingWidth / width, (double)recordingHeight / height);
        Parallel.For(0, height, new ParallelOptions { CancellationToken = ct }, line =>
        {
            for (var column = 0; column < width; column++)
                BinaryPrimitives.WriteUInt16LittleEndian(picture.AsSpan(2 * (line * width + column)),
                    (ushort)Math.Round(65535 * Math.Clamp(value((column + .5) * stepX, (line + .5) * stepY), 0, 1)));
        });
        return picture;
    }
}
