using System.Globalization;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>How an original, or a B-roll, that does not have the shape of the screen enters it. Somebody has to say it: filling hides part
/// of the picture and fitting leaves part of the screen empty.</summary>
/// <param name="Fit"><c>fill</c> or <c>fit</c>.</param>
/// <param name="Background"><c>blur</c> or <c>black</c>. <c>fit</c> needs it; with <c>fill</c> it is what a later framing may uncover.</param>
public sealed record PictureFit([property: JsonRequired] string Fit,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Background = null);

/// <summary>The original of a horizontal sequence, kept in the document only when the picture is not simply the shape of the screen.</summary>
/// <param name="Width">Of the picture as it is shown: turned as the file asks and with square pixels.</param>
/// <param name="PixelAspect">Width of a pixel divided by its height, when it is not 1: the picture is resized to the size above.</param>
/// <param name="Fit">What a segment without a finish of its own does. Null when the original has the shape of the screen.</param>
public sealed record SequenceOriginal(int Width, int Height,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? PixelAspect = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Fit = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Background = null);

/// <summary>A picture as it is stored and as it is shown.</summary>
/// <param name="Width">As it is shown. Zero when the file does not say.</param>
/// <param name="Turned">Whether the file asks for a quarter turn, as phones do.</param>
public readonly record struct PictureShape(int Width, int Height, double? PixelAspect = null, bool Turned = false)
{
    /// <param name="angle">Degrees of the rotation the file asks for.</param>
    /// <param name="pixelAspect">Null, or a value that is not a proportion, is a square pixel, as players take it.</param>
    public static PictureShape From(int codedWidth, int codedHeight, double angle, double? pixelAspect)
    {
        var turned = Math.Abs(angle) % 180 is > 45 and < 135;
        var aspect = pixelAspect is > 0 && double.IsFinite(pixelAspect.Value) && Math.Abs(pixelAspect.Value - 1) > .0005 ? pixelAspect : null;
        var (width, height) = turned ? (codedHeight, codedWidth) : (codedWidth, codedHeight);
        // After a quarter turn the width of a stored pixel is its height on the screen. The size that grows is the one changed, so no line is lost.
        var shown = turned ? 1 / aspect : aspect;
        if (shown > 1) width = Even(width * shown.Value);
        else if (shown < 1) height = Even(height / shown.Value);
        return new(width, height, shown is { } value ? Math.Round(value, 6) : null, turned);

        static int Even(double size) => (int)Math.Round(size / 2) * 2;
    }
}

/// <summary>The picture of the horizontal. Nothing is stretched, hidden or left with bars unless somebody chose it: where the choice is
/// missing, it is asked for with what each answer does (docs/index.html#formato-sequencia).</summary>
public static class SequenceHorizontalPicture
{
    /// <summary>How far from 16:9 a picture may be. A 1920 × 1088 file is 0.7% away: filling the screen hides 4 lines above and
    /// 4 below, and showing it whole would leave black columns.</summary>
    private const double Tolerance = .01;
    private static readonly SequenceGeometry Screen = SequenceGeometry.Horizontal;
    private static readonly (int X, int Y)[] Corners = [(-1, -1), (1, -1), (-1, 1), (1, 1)];

    /// <summary>The starting positions of the vertical, thought again for a screen that is wide: the small picture rests in the upper
    /// right corner, inside the area where text is safe.</summary>
    public static IReadOnlyDictionary<string, VideoFinish> VideoPresets { get; } = new Dictionary<string, VideoFinish>
    {
        ["blurred-fit"] = SequenceFinishing.VideoPresets["blurred-fit"],
        ["full-screen"] = SequenceFinishing.VideoPresets["full-screen"],
        ["picture-in-picture"] = Corner(.3)
    }.AsReadOnly();

    private static VideoFinish Corner(double scale) => new("fit", "transparent", Keys: new Dictionary<string, FinishKey[]>
    {
        ["x"] = [new(0, Screen.TitleArea.Right - Screen.Width * (1 + scale) / 2)], ["y"] = [new(0, Screen.TitleArea.Top - Screen.Height * (1 - scale) / 2)],
        ["scaleX"] = [new(0, scale)], ["scaleY"] = [new(0, scale)]
    });

    private static bool FitsScreen(double aspect) => Math.Abs(aspect / Screen.Aspect - 1) <= Tolerance;

    /// <summary>Whether a horizontal sequence made from this original needs somebody to say how the picture enters.</summary>
    public static bool Asks(PictureShape shape) => !FitsScreen((double)shape.Width / shape.Height);

    /// <summary>What the document keeps about an original, or null when there is nothing to say: 16:9, square pixels and no choice.</summary>
    /// <param name="choice">What somebody asked for. Needed when the original has another shape.</param>
    /// <exception cref="ArgumentException">The message says what each choice does to this original.</exception>
    public static SequenceOriginal? Original(PictureShape shape, PictureFit? choice)
    {
        if (shape.Width <= 0 || shape.Height <= 0) throw new ArgumentException("Não foi possível ler o tamanho da imagem do original, necessário para o vídeo deitado.");
        if (choice is not null) Validate(choice, "original");
        if (choice is null && Asks(shape)) throw Ask("Esta gravação", "original", shape.Width, shape.Height);
        return choice is null && shape.PixelAspect is null && !shape.Turned ? null
            : new(shape.Width, shape.Height, shape.PixelAspect, choice?.Fit, choice?.Background);
    }

    private static void Validate(PictureFit choice, string field)
    {
        if (choice.Fit is not ("fill" or "fit"))
            throw Refuse(field + ".fit", "Escolha entre preencher a tela, cortando a sobra, e mostrar a imagem inteira.", "fill", "fit");
        if (choice.Background is not (null or "blur" or "black"))
            throw Refuse(field + ".background", "Escolha o fundo em volta da imagem: desfocado ou preto.", "blur", "black");
        if (choice is { Fit: "fit", Background: null })
            throw Refuse(field + ".background", "Com a imagem inteira pode sobrar tela em volta dela. Escolha o fundo: desfocado ou preto.", "blur", "black");

        static SequenceChoiceException Refuse(string field, string message, params object[] accepts) =>
            new(field, SequenceChoiceException.PictureFitInvalid, message, accepts);
    }

    private static readonly PictureFit[] Choices = [new("fill"), new("fit", "blur"), new("fit", "black")];

    /// <summary>The question every picture of another shape gets, with the numbers of this one.</summary>
    private static SequenceChoiceException Ask(string subject, string field, int width, int height)
    {
        var aspect = (double)width / height;
        var seen = Math.Round(100 * Math.Min(aspect / Screen.Aspect, Screen.Aspect / aspect));
        var sides = aspect < Screen.Aspect ? ("em cima e embaixo", "dos lados") : ("dos lados", "em cima e embaixo");
        return new(field, SequenceChoiceException.PictureFitMissing, $"{subject} tem {width} × {height}, e a tela deitada tem {Screen.Size}. " +
            $"Escolha como a imagem entra: preencher a tela, que corta {sides.Item1} e mostra {seen.ToString(CultureInfo.InvariantCulture)}% da imagem, " +
            $"ou mostrar a imagem inteira, com fundo desfocado ou preto {sides.Item2}.", Choices);
    }

    /// <summary>What a segment without a finish of its own shows. It never means bars nobody chose: without a choice the original has the
    /// shape of the screen.</summary>
    public static VideoFinish Base(SequenceOriginal? original) => new(original?.Fit ?? "fill", original?.Background ?? "black");

    /// <summary>Why a B-roll of another shape cannot enter without a choice, or null.</summary>
    public static ArgumentException? BrollProblem(PictureShape shape, PictureFit? choice)
    {
        if (shape.PixelAspect is not null)
            return new($"Este B-roll tem pixels que não são quadrados e sairia esticado. Converta o arquivo para {shape.Width} × {shape.Height} com pixels quadrados e importe de novo.");
        return choice is not null || !Asks(shape) ? null : Ask("Este B-roll", "picture", shape.Width, shape.Height);
    }

    internal static void ValidateBroll(PictureFit? choice)
    {
        if (choice is not null) Validate(choice, "picture");
    }

    /// <summary>Why the framing of a saved cut cannot enter, or null. It was made while looking at another screen, so what it hides or
    /// uncovers on this one needs the choice of the sequence.</summary>
    /// <param name="framing">The cut as a finish, on this screen.</param>
    /// <param name="fills">Whether the cut itself was saved to fill the screen.</param>
    public static SequenceChoiceException? CutProblem(VideoFinish framing, SequenceOriginal? original, bool fills)
    {
        const string ways = " Escolha, ao salvar a sequência, se a gravação preenche a tela ou aparece inteira, com fundo desfocado ou preto. " +
            "Ou volte o enquadramento do corte ao padrão, salve e use a nova versão dele.";
        if (original?.Fit is null && !fills && !FitsScreen(Region(framing, original)))
            return Missing($"O recorte deste corte salvo não tem a forma da tela deitada ({Screen.Size}): preencher corta mais, e encaixar deixa sobra.");
        return original?.Background is null && !Covering(framing, original)(0)
            ? Missing($"O enquadramento deste corte salvo deixa parte da tela deitada ({Screen.Size}) sem imagem.") : null;

        static SequenceChoiceException Missing(string why) => new("original", SequenceChoiceException.PictureFitMissing, why + ways, Choices);
    }

    /// <summary>Writes what the request left out. In the vertical an absent fit is <c>fit</c> over a blur; here it is what the sequence
    /// chose, and without a choice it is asked for whenever it would show.</summary>
    /// <param name="unsaid">Names of <see cref="SetVideoFinish.Unsaid"/>.</param>
    internal static VideoFinish Settle(VideoFinish finish, IReadOnlyCollection<string>? unsaid, SequenceOriginal? original, long offset, long length)
    {
        if (unsaid is not { Count: > 0 }) return finish;
        if (finish.Framing is { } framing && unsaid.Contains(SetVideoFinish.AspectField)) finish = finish with { Framing = framing with { Aspect = Screen.Aspect } };
        if (unsaid.Contains(SetVideoFinish.FitField))
        {
            if (original?.Fit is null && !FitsScreen(Region(finish, original)))
                throw new ArgumentException($"O recorte não tem a forma da tela deitada ({Screen.Size}). Diga em fit: fill preenche e corta a sobra; fit mostra o recorte inteiro e pede background.");
            finish = finish with { Fit = Base(original).Fit };
        }
        if (!unsaid.Contains(SetVideoFinish.BackgroundField)) return finish;
        if (original?.Background is null && Uncovered(finish, original, offset, length) is { } frame)
            throw new ArgumentException($"Parte da tela deitada fica sem imagem no quadro {frame} deste trecho. Diga em background o que aparece ali: blur, black ou transparent.");
        return finish with { Background = Base(original).Background };
    }

    /// <summary>A zoom that moves away until the edge of the picture shows needs somebody to have chosen what is behind it.</summary>
    internal static void RequireZoomCovers(VideoFinish before, VideoFinish after, SequenceOriginal? original, long offset, long length)
    {
        // Black is what a covered picture has behind it when nobody said anything; the others were asked for by name.
        if (after.Background != "black" || original?.Background is not null || Uncovered(before, original, offset, length) is not null) return;
        if (Uncovered(after, original, offset, length) is { } frame)
            throw new ArgumentException($"Este zoom afasta a imagem até aparecer a borda dela, no quadro {frame} deste trecho. Aproxime antes com finish-video, escolha nele " +
                "o fundo blur, ou escreva a escala nos keys dele com o fundo black.");
    }

    /// <summary>The first frame, from the start of the segment, on which part of the screen has no picture.</summary>
    private static long? Uncovered(VideoFinish finish, SequenceOriginal? original, long offset, long length)
    {
        var moves = finish.Live is { Count: > 0 } || finish.Keys?.Any(key => SequenceFinishing.Geometry.Contains(key.Key) && key.Value is { Length: > 1 }) == true;
        var covers = Covering(finish, original);
        for (var frame = 0L; frame < (moves ? length : 1); frame++)
            if (!covers(offset + frame)) return frame;
        return null;
    }

    private static double Region(VideoFinish finish, SequenceOriginal? original)
    {
        if (finish.Framing is { } framing) return framing.Aspect;
        var crop = finish.Crop ?? new FinishCrop();
        return (original is null ? Screen.Aspect : (double)original.Width / original.Height) * (1 - crop.Left - crop.Right) / (1 - crop.Top - crop.Bottom);
    }

    /// <summary>Whether, on a frame, the picture covers the four corners of the screen: each one, taken back through the movement, has to
    /// be inside it.</summary>
    private static Func<long, bool> Covering(VideoFinish finish, SequenceOriginal? original)
    {
        var region = Region(finish, original);
        var whole = finish.Fit == "fill" || FitsScreen(region);
        // Half of the empty space on each side of a picture that is only fitted.
        var (gapX, gapY) = whole ? (0, 0) : ((Screen.Width - Math.Min(Screen.Width, Screen.Height * region)) / 2, (Screen.Height - Math.Min(Screen.Height, Screen.Width / region)) / 2);
        var values = SequenceFinishing.Geometry.ToDictionary(name => name, name => SequenceLive.Sampler(finish, name, Screen.Video[name].Default));
        return frame =>
        {
            var (x, y, scaleX, scaleY) = (values["x"](frame), values["y"](frame), values["scaleX"](frame), values["scaleY"](frame));
            var (anchorX, anchorY) = (values["anchorX"](frame) * Screen.Width, values["anchorY"](frame) * Screen.Height);
            var (sin, cos) = Math.SinCos(values["rotation"](frame) * Math.PI / 180);
            return Corners.All(corner =>
            {
                var (across, down) = (corner.X * Screen.Width / 2d - x, corner.Y * Screen.Height / 2d - y);
                return Inside(anchorX + (across * cos + down * sin) / scaleX, gapX, Screen.Width) && Inside(anchorY + (down * cos - across * sin) / scaleY, gapY, Screen.Height);
            });
        };

        // Half a pixel is rounding, not a bar.
        static bool Inside(double place, double gap, double size) => place >= gap - .5 && place <= size - gap + .5;
    }
}
