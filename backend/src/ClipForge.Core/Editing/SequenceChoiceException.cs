namespace ClipForge.Core.Editing;

/// <summary>Something only a person can choose is missing or out of reach (docs/index.html#recusa-escolha). The message is read on the
/// screen, so it has no name of a field; who wrote the request finds the field, the reason and the accepted values here.</summary>
/// <param name="field">Path in the request, such as <c>personFraming.size</c>.</param>
/// <param name="reason">Stable name of the refusal.</param>
/// <param name="accepts">The values the field takes, when they can be listed.</param>
public sealed class SequenceChoiceException(string field, string reason, string message, IReadOnlyList<object>? accepts = null) : ArgumentException(message)
{
    public const string PictureFitMissing = "picture-fit-missing";
    public const string PictureFitInvalid = "picture-fit-invalid";
    public const string PersonFramingMissing = "person-framing-missing";
    public const string PersonFramingInvalid = "person-framing-invalid";
    public const string PersonFramingUnused = "person-framing-unused";

    public string Field { get; } = field;
    public string Reason { get; } = reason;
    public IReadOnlyList<object>? Accepts { get; } = accepts;
}
