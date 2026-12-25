namespace ClipForge.Core.Editing;

/// <summary>What <see cref="SequenceHorizontal"/> still refuses about captions and titles: nothing.</summary>
public static class SequenceHorizontalText
{
    public static HorizontalGaps Gaps { get; } = new("texto", new Dictionary<string, string>(), new Dictionary<string, string>());

    internal static IEnumerable<MontageProblem> Problems(ClipMontage montage) => [];
}
