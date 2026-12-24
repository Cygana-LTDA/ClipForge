namespace ClipForge.Core.Editing;

/// <summary>What <see cref="SequenceHorizontal"/> still refuses about captions and titles.</summary>
public static class SequenceHorizontalText
{
    private const string Captions = "A legenda ainda não funciona", Titles = "O título ainda não funciona";

    // Deleting is not here: a saved cut may bring hidden captions, and taking them out draws nothing.
    public static HorizontalGaps Gaps { get; } = new("texto", new Dictionary<string, string>
    {
        ["captions"] = Captions, ["put-caption"] = Captions, ["layout-caption"] = Captions, ["word-captions"] = Captions,
        ["finish-text"] = "O acabamento de texto ainda não funciona", ["put-title"] = Titles
    }, new Dictionary<string, string> { ["text-legibility"] = "A revisão de legibilidade ainda não funciona" }, "captions", "titles");

    internal static IEnumerable<MontageProblem> Problems(ClipMontage montage)
    {
        if (montage.Captions is not null) yield return new("captions", SequenceHorizontal.Refusal(Captions));
        if (montage.Titles is { Length: > 0 }) yield return new("titles", SequenceHorizontal.Refusal(Titles));
    }
}
