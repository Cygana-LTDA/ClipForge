namespace ClipForge.Core;

/// <summary>Edges in pixels of the final video. Right and bottom are where the area ends, not its size.</summary>
public sealed record FrameArea(int Left, int Top, int Right, int Bottom);

/// <summary>The canvas the pixel art draws on, and how many times each of its pixels is enlarged.</summary>
public sealed record PixelGrid(int Width, int Height, int Scale);

/// <summary>
/// A video format shared by the pixel art, the animation and Edição: <c>clipforge.frame-format</c>
/// (docs/index.html#contratos). The Core reads no disk, so this is a copy of <c>formats/formats.json</c>, the
/// authority; <c>FrameFormatTests</c> fails when the two differ.
/// </summary>
/// <param name="MaxFrames">In the vertical, a limit only where one already existed (the animation document): the
/// sequences of Edição never had one, and refusing now would lock old projects.</param>
/// <param name="TextArea">Null in the vertical, where each module keeps its own ruler.</param>
/// <param name="CaptionArea">Null in the vertical, for the same reason.</param>
public sealed record FrameFormat(string Name, int Width, int Height, int Fps, int MaxFrames, PixelGrid PixelGrid,
    FrameArea? TextArea, FrameArea? CaptionArea)
{
    public const string ContractName = "clipforge.frame-format";
    public const int ContractVersion = 1;

    public static FrameFormat Vertical { get; } = new("vertical", 1080, 1920, 30, 5400, new(180, 320, 6), null, null);
    public static FrameFormat Horizontal { get; } = new("horizontal", 1920, 1080, 30, 36_000, new(480, 270, 4),
        new(96, 56, 1824, 1024), new(336, 728, 1584, 928));

    /// <summary>What a document that says nothing is.</summary>
    public static FrameFormat Default => Vertical;
    public static IReadOnlyList<FrameFormat> All { get; } = Array.AsReadOnly(new[] { Vertical, Horizontal });

    /// <summary>The format of a document; null, a document that says nothing, is the vertical.</summary>
    /// <exception cref="ArgumentException">The name is no format. The message is for the user.</exception>
    public static FrameFormat Get(string? name = null) => name is null ? Default : All.FirstOrDefault(f => f.Name == name)
        ?? throw new ArgumentException($"Formato de vídeo desconhecido: «{name}». Use {string.Join(" ou ", All.Select(f => f.Name))}.");

    /// <summary>The format of a canvas, for a document or a file that only says its size; null when it is no format.</summary>
    public static FrameFormat? ForSize(int width, int height) => All.FirstOrDefault(f => f.Width == width && f.Height == height);
}
