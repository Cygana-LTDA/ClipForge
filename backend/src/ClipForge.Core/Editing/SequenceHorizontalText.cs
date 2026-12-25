namespace ClipForge.Core.Editing;

/// <summary>What <see cref="SequenceHorizontal"/> still refuses about captions and titles: only the review whose request is still read
/// with the measures of the vertical screen.</summary>
public static class SequenceHorizontalText
{
    public static HorizontalGaps Gaps { get; } = new("texto", new Dictionary<string, string>(),
        new Dictionary<string, string> { ["text-legibility"] = "A revisão de legibilidade ainda não funciona" });

    internal static IEnumerable<MontageProblem> Problems(ClipMontage montage) => [];
}
