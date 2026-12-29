using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>Centre of the framing window at one frame, as fractions of the source picture from its top-left corner.</summary>
public sealed record FramingPoint([property: JsonRequired] long Frame, [property: JsonRequired] double X,
    [property: JsonRequired] double Y, string Curve = "linear");

/// <summary>A window of constant size that travels inside the source picture and is cut out before the enlargement.</summary>
/// <param name="Size">Fraction of the largest window with this <paramref name="Aspect"/> that fits the source (1 = no extra zoom).</param>
/// <param name="Aspect">Width divided by height in source pixels. 9:16 covers the whole canvas.</param>
/// <remarks>Points use the same clock as the finishing keys, so a split or a trim only advances the offset
/// (docs/index.html#enquadramento-fonte).</remarks>
public sealed record SourceFraming([property: JsonRequired] FramingPoint[] Points, double Size = 1,
    double Aspect = SequenceFraming.CanvasAspect);

public readonly record struct FramingWindow(double Left, double Top, double Width, double Height);

public static class SequenceFraming
{
    public const double CanvasAspect = 9d / 16;
    /// <summary>FFmpeg's expression parser refuses a sum of 128 terms; 64 keeps a margin.</summary>
    public const int MaxPoints = 64;
    public const double MinSize = .1;
    public const double MinAspect = .25;
    public const double MaxAspect = 4;

    public static void Validate(SourceFraming framing, long length, long first = 0)
    {
        if (framing.Points is not { Length: >= 1 and <= MaxPoints })
            throw new ArgumentException($"O enquadramento na fonte aceita de 1 a {MaxPoints} pontos.");
        SequenceFinishing.Range(framing.Size, MinSize, 1, "Tamanho do enquadramento");
        SequenceFinishing.Range(framing.Aspect, MinAspect, MaxAspect, "Proporção do enquadramento");
        var previous = first - 1;
        foreach (var point in framing.Points)
        {
            if (point is null || point.Frame <= previous || point.Frame >= length)
                throw new ArgumentException("Os pontos do enquadramento devem ter quadros únicos, crescentes e internos ao trecho.");
            _ = SequenceCurves.Shaped(point.Curve);
            SequenceFinishing.Range(point.X, 0, 1, "Centro horizontal do enquadramento");
            SequenceFinishing.Range(point.Y, 0, 1, "Centro vertical do enquadramento");
            previous = point.Frame;
        }
        SequenceCurves.RequireRange(Keys(framing, point => point.X), 0, 1, "Centro horizontal do enquadramento");
        SequenceCurves.RequireRange(Keys(framing, point => point.Y), 0, 1, "Centro vertical do enquadramento");
    }

    /// <summary>One axis of the points, as finishing keys.</summary>
    internal static FinishKey[] Keys(SourceFraming framing, Func<FramingPoint, double> value) =>
        framing.Points.Select(point => new FinishKey(point.Frame, value(point), point.Curve)).ToArray();

    /// <summary>The window in source pixels at a frame of the finishing clock.</summary>
    /// <remarks>
    /// The render graph and the browser (frontend/src/sequence/framing/sequenceFraming.ts) repeat this arithmetic; the fixture
    /// source-framing.json keeps the three together. Each point is held inside the picture before interpolating:
    /// the window never leaves the source and does not stand still at an edge while an outside centre travels back.
    /// A curve that passes its ends (<c>elastic</c>, or <c>bezier</c> with y outside 0 to 1) is held inside the picture as well, at every frame.
    /// </remarks>
    public static FramingWindow Window(SourceFraming framing, double position, int sourceWidth, int sourceHeight)
    {
        var width = Pixels(Math.Min(sourceWidth, sourceHeight * framing.Aspect));
        var height = Pixels(Math.Min(sourceHeight, sourceWidth / framing.Aspect));
        return new(Travel(point => point.X, sourceWidth, width), Travel(point => point.Y, sourceHeight, height), width, height);

        double Pixels(double largest) => Math.Max(2, Math.Round(largest * framing.Size, MidpointRounding.AwayFromZero));

        double Travel(Func<FramingPoint, double> centre, int source, double window) => Math.Clamp(SequenceFinishing.Sample(
            Keys(framing, point => Math.Clamp(centre(point) * source - window / 2, 0, source - window)), position, 0), 0, source - window);
    }
}
