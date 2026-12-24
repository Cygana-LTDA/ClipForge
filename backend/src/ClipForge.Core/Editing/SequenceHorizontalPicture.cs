namespace ClipForge.Core.Editing;

/// <summary>What <see cref="SequenceHorizontal"/> still refuses about the picture: framing, layouts, B-roll and graphics.</summary>
public static class SequenceHorizontalPicture
{
    /// <summary>How far from 16:9 an original may be. A 1920 × 1088 file is 0.7% away: filling the screen hides 4 lines above and
    /// 4 below, and showing it whole would leave black columns.</summary>
    private const double Tolerance = .01;

    public static HorizontalGaps Gaps { get; } = new("imagem", new Dictionary<string, string>
    {
        ["finish-video"] = "O acabamento de imagem ainda não funciona",
        ["zoom"] = "O zoom ainda não funciona",
        ["put-broll"] = "O B-roll ainda não funciona",
        ["put-graphics"] = "A animação por cima do vídeo ainda não funciona"
    }, new Dictionary<string, string>(), "layout");

    internal static IEnumerable<MontageProblem> Problems(ClipMontage montage) => (montage.Segments ?? [])
        .Select((segment, index) => (segment, index)).Where(item => item.segment?.Layout is not null)
        .Select(item => new MontageProblem($"segments[{item.index}].layout",
            SequenceHorizontal.Refusal("Os layouts da montagem ainda não funcionam") + " Tire o campo: o original ocupa a tela inteira."));

    /// <summary>Why this original cannot start a horizontal sequence, or null. It fills the screen, so another shape would be
    /// cropped, stretched or left with bars.</summary>
    /// <param name="width">Of the picture as it is shown, after its rotation. Zero when the file does not say.</param>
    public static string? SourceProblem(int width, int height, bool squarePixels)
    {
        if (width <= 0 || height <= 0) return "Não foi possível ler o tamanho da imagem do original, necessário para o vídeo deitado.";
        if (squarePixels && Math.Abs((double)width / height / SequenceGeometry.Horizontal.Aspect - 1) <= Tolerance) return null;
        return SequenceHorizontal.Refusal($"Este original tem {width} × {height}{(squarePixels ? "" : ", com pixels que não são quadrados")}, " +
            "e por enquanto só um original deitado de proporção 16:9 funciona");
    }
}
