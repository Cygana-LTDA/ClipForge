using System.Text.Json.Serialization;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary><c>clipforge.grade</c> (docs/index.html#cor): the colour of a picture as named numbers. The colour table made from it
/// is only a cache. Unknown fields are refused by every reader, so a document from a newer program is never drawn in part.</summary>
/// <param name="MathVersion">Which formulas read the numbers, from 1 to <see cref="Grading.MathVersion"/>. A changed formula is a new version; the old one stays.</param>
/// <param name="Layers">Applied from the first to the last. An empty list changes nothing.</param>
/// <param name="Halation">The glow around strong lights (<see cref="GradeHalation"/>): after the corrections and before the styles. Absent draws none.</param>
/// <param name="Grain">Film grain (<see cref="GradeGrain"/>): after everything else in the picture and before captions, titles and graphics. Absent draws none.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record GradeDocument([property: JsonRequired] int Version, [property: JsonRequired] int MathVersion,
    [property: JsonRequired] IReadOnlyList<GradeLayer> Layers,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] GradeEffect? Halation = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] GradeEffect? Grain = null);

/// <summary>One step. <see cref="Type"/> says which names the five groups take (<see cref="GradeLayerType"/>); an absent name has the default of
/// its type: neutral in a correction, a starting point in a style.</summary>
/// <param name="Id">Chosen by who writes and kept while the layer lives, so that a command or a preview can point to it.</param>
/// <param name="Strength">From 0, the picture as it arrived, to 1.</param>
/// <param name="Keys">Animated controls, by the name they have in <paramref name="Values"/>, and <c>strength</c>. Same keys, curves and clock as the
/// ones of the picture (<see cref="VideoFinish"/>). A control is either still or animated, never written in both places.</param>
/// <param name="Mask">Where the layer acts; absent, the whole picture. There is no <c>stage</c>: where a layer acts belongs to its type (<see cref="GradeLayerType.First"/>), and a
/// field could only contradict it.</param>
/// <param name="Blend">How the result joins the picture below: one of <see cref="GradeBlend.Modes"/>. Absent is <c>normal</c>.</param>
/// <param name="Input">What the layer reads, one of <see cref="GradeBlend.Inputs"/>: absent or <c>previous</c>, the result of the layer before it; <c>base</c>, the
/// picture as it reached the list, already converted from HDR or Log.</param>
/// <param name="Name">What the person calls the layer, with the accents and spaces that an id does not take. It draws nothing and is not in the signature.</param>
/// <param name="MathVersion">The formulas of this layer, when they are not the ones of the document: a style saved with the old formulas that entered a new grade, or a new
/// adjustment in an old one. Absent, the ones of the document.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record GradeLayer([property: JsonRequired] string Id, [property: JsonRequired] string Type, bool Enabled = true, double Strength = 1,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, double>? Values = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, GradePoint[]>? Curves = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, string>? Options = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, double[][]>? Grids = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, FinishKey[]>? Keys = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] GradeMask? Mask = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Blend = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Input = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Name = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? MathVersion = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record GradePoint([property: JsonRequired] double X, [property: JsonRequired] double Y);
