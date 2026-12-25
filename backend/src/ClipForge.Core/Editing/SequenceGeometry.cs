namespace ClipForge.Core.Editing;

/// <summary>
/// The screen a sequence is drawn on: its size, how far each thing may go and where text rests by default. It comes from the
/// <see cref="FrameFormat"/> of the document (docs/index.html#formato-video). The vertical repeats, number by number, what the
/// saved sequences were made with.
/// </summary>
public sealed class SequenceGeometry
{
    public static SequenceGeometry Vertical { get; } = new(FrameFormat.Vertical, SequenceFinishing.Video, SequenceFinishing.Title,
        SequenceTitles.Motion, SequenceFinishing.TextPresets,
        // MINIMUM_MARGINS of animation/src/lint/math.ts: what the buttons and the text of the networks cover.
        new(48, 120, 1080 - 130, 1920 - 340));

    public static SequenceGeometry Horizontal { get; } = Landscape(FrameFormat.Horizontal);

    private SequenceGeometry(FrameFormat format, IReadOnlyDictionary<string, FinishParameter> video, IReadOnlyDictionary<string, FinishParameter> title,
        IReadOnlyDictionary<string, FinishParameter> timedTitle, IReadOnlyDictionary<string, FinishType> textPresets, FrameArea titleArea)
    {
        (Format, Video, Title, TimedTitle, TextPresets, TitleArea) = (format, video, title, timedTitle, textPresets, titleArea);
    }

    public FrameFormat Format { get; }
    public int Width => Format.Width;
    public int Height => Format.Height;
    public double Aspect => (double)Width / Height;
    /// <summary>Limits of what <c>finish-video</c> animates. The picture may leave the screen completely on every side.</summary>
    public IReadOnlyDictionary<string, FinishParameter> Video { get; }
    /// <summary>Limits of the title of a segment, whose anchor stays on the screen.</summary>
    public IReadOnlyDictionary<string, FinishParameter> Title { get; }
    /// <summary>Limits of a title with its own time: the anchor goes one screen past each side.</summary>
    public IReadOnlyDictionary<string, FinishParameter> TimedTitle { get; }
    public IReadOnlyDictionary<string, FinishType> TextPresets { get; }
    /// <summary>Where a moving title has to rest.</summary>
    public FrameArea TitleArea { get; }
    /// <summary>What a line of caption leaves on each side before it breaks. The vertical is the margin every saved caption was
    /// drawn with. The horizontal keeps the line inside the caption area: across the whole screen the eye would lose the next line.</summary>
    public int CaptionMargin => Format.CaptionArea?.Left ?? 70;
    /// <summary>The same for a title, which may take the whole text area.</summary>
    public int TitleMargin => Format.TextArea?.Left ?? 70;
    public int CaptionWidth => Width - 2 * CaptionMargin;
    public int TitleWidth => Width - 2 * TitleMargin;
    /// <summary>How the size of the screen is written in a message.</summary>
    public string Size => $"{Width} × {Height}";

    /// <summary>The geometry of a document; null, one that says nothing, is the vertical.</summary>
    public static SequenceGeometry For(string? format) => FrameFormat.Get(format) == FrameFormat.Horizontal ? Horizontal : Vertical;

    private static SequenceGeometry Landscape(FrameFormat format)
    {
        var (width, height, text, caption) = (format.Width, format.Height, format.TextArea!, format.CaptionArea!);
        var (middle, titleY) = (width / 2d, 200d);
        return new(format,
            With(SequenceFinishing.Video, ("x", new(0, -width, width, "px")), ("y", new(0, -height, height, "px"))),
            With(SequenceFinishing.Title, ("x", new(middle, 0, width, "px")), ("y", new(titleY, 0, height, "px"))),
            With(SequenceTitles.Motion, ("x", new(middle, -width, 2 * width, "px")), ("y", new(titleY, -height, 2 * height, "px"))),
            new Dictionary<string, FinishType>
            {
                // 56 px is the size the caption area of the format was measured with. A caption hangs from its bottom edge.
                ["clean-caption"] = new(Size: 56, X: middle, Y: caption.Bottom),
                ["safe-title"] = new(Size: 76, X: middle, Y: titleY)
            }.AsReadOnly(), text);
    }

    private static IReadOnlyDictionary<string, FinishParameter> With(IReadOnlyDictionary<string, FinishParameter> table,
        params (string Name, FinishParameter Parameter)[] changes)
    {
        var copy = new Dictionary<string, FinishParameter>(table);
        foreach (var (name, parameter) in changes) copy[name] = parameter;
        return copy.AsReadOnly();
    }
}
