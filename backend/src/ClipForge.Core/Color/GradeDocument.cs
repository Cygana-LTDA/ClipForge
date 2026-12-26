using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary><c>clipforge.grade</c> (docs/index.html#cor): the colour of a picture as named numbers. The colour table made from it
/// is only a cache. Unknown fields are refused by every reader, so a document from a newer program is never drawn in part.</summary>
/// <param name="MathVersion">Which formulas read the numbers. A changed formula is a new version; the old one stays.</param>
/// <param name="Layers">Applied from the first to the last. An empty list changes nothing.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record GradeDocument([property: JsonRequired] int Version, [property: JsonRequired] int MathVersion,
    [property: JsonRequired] IReadOnlyList<GradeLayer> Layers);

/// <summary>One step. <see cref="Type"/> says which names the five groups take (<see cref="GradeLayerType"/>); an absent name is neutral.</summary>
/// <param name="Id">Chosen by who writes and kept while the layer lives, so that a command or a preview can point to it.</param>
/// <param name="Strength">From 0, the picture as it arrived, to 1.</param>
/// <param name="Keys">Animated controls, by the name they have in <paramref name="Values"/>, and <c>strength</c>. Same keys, curves and clock as the
/// ones of the picture (<see cref="VideoFinish"/>). A control is either still or animated, never written in both places.</param>
/// <param name="Mask">Reserved, like <paramref name="Blend"/> and <paramref name="Input"/>: declared so that they are refused in
/// Portuguese until something draws them. There is no <c>stage</c>: where a layer acts belongs to its type (<see cref="GradeLayerType.First"/>), and a
/// field could only contradict it.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record GradeLayer([property: JsonRequired] string Id, [property: JsonRequired] string Type, bool Enabled = true, double Strength = 1,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, double>? Values = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, GradePoint[]>? Curves = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, string>? Options = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, double[][]>? Grids = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, FinishKey[]>? Keys = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] JsonElement? Mask = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] JsonElement? Blend = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] JsonElement? Input = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record GradePoint([property: JsonRequired] double X, [property: JsonRequired] double Y);
