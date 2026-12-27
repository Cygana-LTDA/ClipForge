using System.Globalization;

namespace ClipForge.Core.Editing;

/// <summary>What a caption draws over the picture. A colour is null when there is nothing of it to see on its own.</summary>
/// <param name="Text">Words that are not being spoken.</param>
/// <param name="Spoken">The word being spoken.</param>
/// <param name="Hollow">The box is only its contour.</param>
/// <param name="Outline">Black contour and shadow of the letters, in pixels.</param>
public sealed record CaptionColors(string? Text, string? Spoken, string? Box, bool Hollow, double Outline);

/// <summary>Two colours that are too close. <c>Pair</c> is one of <c>spoken-box</c>, <c>text-video</c>, <c>spoken-video</c>,
/// <c>box-video</c> and <c>border-video</c>.</summary>
public sealed record WeakPair(string Pair, string Color, string Against, double Contrast);

/// <summary>
/// Which colours of a caption are hard to tell apart (docs/index.html#legenda-contraste). It is the measure the vertical ad already
/// uses (verticalad/scripts/legenda/capcontrast.py): the WCAG ratio, 3 over a chosen box and 1.6 over the median of the picture.
/// It only reports. The browser applies the same rule while the colours are being chosen (frontend/src/sequence/captions/captionContrast.ts, fixture
/// caption-contrast.json).
/// </summary>
public static class CaptionContrast
{
    public const double OverBox = 3;
    public const double OverVideo = 1.6;
    /// <summary>A shape is not read, so its hue also tells it apart: red over grey is visible with equal luminance.</summary>
    public const double ShapeDistance = 90;
    /// <summary>From here on the black contour separates the letters from the picture, whatever is behind them.</summary>
    public const double EnoughOutline = 2;

    public static double Ratio(string first, string second)
    {
        var (a, b) = (Luminance(first), Luminance(second));
        return (Math.Max(a, b) + .05) / (Math.Min(a, b) + .05);
    }

    /// <summary>The pair that does not depend on the video.</summary>
    public static WeakPair? Inside(CaptionColors colors) =>
        colors is { Spoken: { } spoken, Box: { } box, Hollow: false } && Ratio(spoken, box) is < OverBox and var ratio
            ? new("spoken-box", spoken, box, ratio) : null;

    /// <param name="video">Typical colour behind the caption, <c>#RRGGBB</c>.</param>
    public static IReadOnlyList<WeakPair> Over(CaptionColors colors, string video)
    {
        var weak = new List<WeakPair>();
        if (colors.Text is { } text) Letters("text-video", text);
        if (colors.Spoken is { } spoken && (colors.Box is null || colors.Hollow)) Letters("spoken-video", spoken);
        if (colors.Box is { } box && Ratio(box, video) is < OverVideo and var ratio && Distance(box, video) < ShapeDistance)
            weak.Add(new(colors.Hollow ? "border-video" : "box-video", box, video, ratio));
        return weak;

        void Letters(string pair, string color)
        {
            var contrast = Ratio(color, video);
            var outlined = colors.Outline >= EnoughOutline && Ratio(color, "#000000") >= OverBox;
            if (contrast < OverVideo && !outlined) weak.Add(new(pair, color, video, contrast));
        }
    }

    public static string Message(WeakPair weak, int frames = 0, int measured = 0)
    {
        var part = weak.Pair switch
        {
            "spoken-box" or "spoken-video" => "A palavra falada",
            "text-video" => "O texto da legenda",
            "box-video" => "A caixa",
            _ => "O contorno da caixa"
        };
        var ratio = weak.Contrast.ToString("0.0", CultureInfo.GetCultureInfo("pt-BR"));
        return weak.Pair == "spoken-box"
            ? $"{part} ({weak.Color}) quase some na cor da caixa ({weak.Against}): contraste {ratio}, e abaixo de 3 fica difícil de ler. Veja o quadro antes de decidir a cor."
            : $"{part} ({weak.Color}) quase some no fundo do vídeo (perto de {weak.Against}) {(measured == 1 ? "no quadro medido" : $"em {frames} de {measured} quadros medidos")}: contraste {ratio}. Veja o quadro antes de decidir a cor.";
    }

    private static double Luminance(string color)
    {
        var (r, g, b) = Channels(color);
        return .2126 * Linear(r) + .7152 * Linear(g) + .0722 * Linear(b);
        static double Linear(int value) => value / 255d is var c && c <= .04045 ? c / 12.92 : Math.Pow((c + .055) / 1.055, 2.4);
    }

    private static double Distance(string first, string second)
    {
        var (a, b) = (Channels(first), Channels(second));
        return Math.Sqrt(Math.Pow(a.R - b.R, 2) + Math.Pow(a.G - b.G, 2) + Math.Pow(a.B - b.B, 2));
    }

    private static (int R, int G, int B) Channels(string color)
    {
        var value = int.Parse(color.AsSpan(1, 6), NumberStyles.HexNumber, CultureInfo.InvariantCulture);
        return (value >> 16, value >> 8 & 255, value & 255);
    }
}
