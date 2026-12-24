namespace ClipForge.Core.Editing;

/// <summary>What <see cref="SequenceHorizontal"/> still refuses about finding and following a person.</summary>
public static class SequenceHorizontalPerson
{
    public static HorizontalGaps Gaps { get; } = new("pessoa", new Dictionary<string, string>(),
        new Dictionary<string, string> { ["reframing"] = "O reenquadramento e o seguir a pessoa ainda não funcionam" });
}
