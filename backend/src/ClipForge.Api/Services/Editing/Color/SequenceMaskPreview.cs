using System.Globalization;
using System.Text.Json.Serialization;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>What a graph needs to put something of its own on the picture of a segment, right after it is decoded.</summary>
/// <param name="Graph">Where filters are added.</param>
/// <param name="Open">Adds an input to the command and returns its number.</param>
internal sealed record DecodedPicture(List<string> Graph, string Label, Func<string[], int> Open, Func<PersonStream> Person);

/// <summary>What the screen needs to draw a grade with masks by itself: the tables of each step, in the order of the answer, and how the steps join.</summary>
/// <param name="Base">How many of the first steps make the picture that <c>fromBase</c> reads.</param>
internal sealed record ColorSteps(int Base, IReadOnlyList<ColorStep> Steps)
{
    internal const string Header = "X-Color-Steps";
}

/// <param name="Tables">How many of the next tables belong to it.</param>
/// <param name="Layer">The layer whose mask mixes it with what was there; its picture is another route. Null takes the place of the picture, or mixes by the strength alone.</param>
internal sealed record ColorStep(int Tables, bool FromBase, string? Layer, double Strength);

/// <summary>What following a face found (docs/index.html#cor-mascaras). Nothing is applied: whoever asked puts the part in a mask.</summary>
/// <param name="Part">An ellipse with ordinary keys. Null when there is nothing to follow, and <paramref name="Reason"/> says why.</param>
/// <param name="Seen">Observations where the face was found, of <paramref name="Observations"/>.</param>
/// <param name="Cuts">Frames of the sequence where the recording itself changes scene.</param>
internal sealed record SequenceMaskFollowReport(string Schema, int Version, Guid SegmentId, string ItemId, long StartFrame, long EndFrame, int Observations, int Seen,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] GradeMaskPart? Part, string? Reason, string? Message, IReadOnlyList<long> Cuts);

/// <summary>The cut-out of the person for a segment is ready.</summary>
/// <param name="Blocks">The names of the files. A result whose files went away is not used again.</param>
internal sealed record SequencePersonReport(string Schema, int Version, Guid SegmentId, string ItemId, long StartFrame, long EndFrame, int BlockSeconds, IReadOnlyList<string> Blocks);

/// <summary>The skin that was measured, as it arrives at the layer: after the white (<c>corrected</c> of the proposal of skin).</summary>
/// <param name="Person">Uses the cut-out of the person.</param>
/// <param name="Face">A window on the face, as the one that <c>mask-follow</c> gives.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SkinMaskRequest([property: JsonRequired] SkinTone Skin, bool Person = false, GradeMaskPart? Face = null)
{
    internal GradeMask Mask()
    {
        if (Skin is null || !(Skin.Lightness is >= 0 and <= 1 && Skin.Chroma is >= 0 and <= .5 && double.IsFinite(Skin.Hue))) throw new ArgumentException("skin: informe lightness de 0 a 1, chroma de 0 a 0,5 e hue em graus.");
        if (Face is { } face && !(face.Type is not null && GradeMasks.Kinds.TryGetValue(face.Type, out var kind) && kind.IsWindow)) throw new ArgumentException("face: use uma janela (ellipse, rectangle, polygon ou gradient).");
        var mask = SkinMask.Of(Skin, Person, Face);
        Grading.Validate(new(Grading.Version, Grading.MathVersion, [new("pele", "adjust", Mask: mask)]));
        return mask;
    }
}

internal static class SequenceMaskReview
{
    internal const string FollowMode = "mask-follow", FollowFile = "seguir-rosto.json", FollowRecipe = "mask-follow-v1", FollowSchema = "clipforge.mask-follow";
    internal const string PersonMode = "person-mask", PersonFile = "pessoa.json", PersonReportRecipe = "person-mask-v1", PersonSchema = "clipforge.person-mask";
    /// <summary>Both read one segment of the original, and nothing of the composition.</summary>
    internal static bool Is(string mode) => mode is FollowMode or PersonMode;
}
