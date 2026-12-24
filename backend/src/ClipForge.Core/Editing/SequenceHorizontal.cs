using System.Reflection;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>What one part of Edição still refuses in the horizontal. Each entry is the subject of the sentence the user reads.</summary>
/// <param name="Operations">By the name of the operation.</param>
/// <param name="Reviews">By the mode of <c>clipforge.sequence-review</c>.</param>
/// <param name="Montage">The fields of <c>clipforge.clip-montage</c>, for the capabilities. The message is in <c>Problems</c>.</param>
public sealed record HorizontalGaps(string Part, IReadOnlyDictionary<string, string> Operations, IReadOnlyDictionary<string, string> Reviews, params string[] Montage);

/// <summary>
/// The horizontal refuses, with a clear message, everything whose drawing still assumes the vertical screen: a refusal is better
/// than a wrong picture. Each part of the work has its own file with its own list, and whoever makes a thing work in the horizontal
/// deletes its line there. When the last list is empty, the lists go too.
/// </summary>
public static class SequenceHorizontal
{
    private static readonly IReadOnlyDictionary<Type, string> Names = typeof(AssemblyOperation).GetCustomAttributes<JsonDerivedTypeAttribute>()
        .ToDictionary(item => item.DerivedType, item => (string)item.TypeDiscriminator!);

    public static IReadOnlyList<HorizontalGaps> Gaps { get; } =
        Array.AsReadOnly(new[] { SequenceHorizontalPicture.Gaps, SequenceHorizontalText.Gaps, SequenceHorizontalPerson.Gaps });

    public static bool Is(string? format) => FrameFormat.Get(format) == FrameFormat.Horizontal;

    /// <summary>The one sentence every refusal uses.</summary>
    public static string Refusal(string subject) => $"{subject} no vídeo deitado ({SequenceGeometry.Horizontal.Size}).";

    /// <exception cref="ArgumentException">The operation does not work in this format yet.</exception>
    internal static void RequireOperation(string? format, AssemblyOperation operation)
    {
        if (Is(format) && Names.TryGetValue(operation.GetType(), out var name)) Require(Gaps.Select(gaps => gaps.Operations), name);
    }

    /// <exception cref="ArgumentException">The review does not work in this format yet.</exception>
    public static void RequireReview(string? format, string mode)
    {
        if (Is(format)) Require(Gaps.Select(gaps => gaps.Reviews), mode);
    }

    /// <summary>The fields of a montage that do not work in this format yet, all at once.</summary>
    internal static IEnumerable<MontageProblem> Problems(string? format, ClipMontage montage) => !Is(format) ? []
        : SequenceHorizontalPicture.Problems(montage).Concat(SequenceHorizontalText.Problems(montage));

    /// <summary>Why a finished video of this length is not accepted, or null. The vertical never had a limit here, and saved
    /// projects may pass three minutes.</summary>
    public static string? TooLong(string? format, long frames) => Is(format) && frames > FrameFormat.Horizontal.MaxFrames
        ? $"O vídeo deitado tem no máximo {FrameFormat.Horizontal.MaxFrames / 30 / 60} minutos, e este tem {frames / 30 / 60} min {frames / 30 % 60} s. Corte a sequência antes." : null;

    private static void Require(IEnumerable<IReadOnlyDictionary<string, string>> lists, string name)
    {
        foreach (var list in lists)
            if (list.TryGetValue(name, out var subject)) throw new ArgumentException(Refusal(subject));
    }
}
