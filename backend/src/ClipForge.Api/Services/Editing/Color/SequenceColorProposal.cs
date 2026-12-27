using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>A place marked on the picture that <c>color/frame</c> gives: a frame of the sequence and a rectangle in parts of the picture, from 0 to 1. It is
/// worth only on that frame, because people move.</summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ColorRegion([property: JsonRequired] long Frame, [property: JsonRequired] double X, [property: JsonRequired] double Y,
    [property: JsonRequired] double Width, [property: JsonRequired] double Height);

/// <param name="Grade">The colour the segment has now, when it is not the saved one. Absent, the saved one.</param>
/// <param name="LayerId">The layer that receives the proposal. One that is already in the grade is measured without itself and replaced where it is.</param>
/// <param name="BeforeLayer">The new layer enters before this one. Absent, <see cref="ColorPlace.Of"/> chooses.</param>
/// <param name="Neutral">Something that should be white or grey.</param>
/// <param name="Skin">Holds back a white that would take the skin away from the colours of skin.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ColorAutoTarget([property: JsonRequired] Guid SegmentId, JsonElement? Grade = null, string? LayerId = null, string? BeforeLayer = null,
    ColorRegion? Neutral = null, ColorRegion? Skin = null);

/// <param name="Segments">Absent, every segment of the sequence.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ColorAutoRequest(ColorAutoTarget[]? Segments = null);

/// <param name="Subject">One of <see cref="ColorProposals.Subjects"/>.</param>
/// <param name="Reference">On a frame of the segment of reference.</param>
/// <param name="Shot">On a frame of the segment that will change.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ColorMatchPair([property: JsonRequired] string Name, [property: JsonRequired] string Subject,
    [property: JsonRequired] ColorRegion Reference, [property: JsonRequired] ColorRegion Shot);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ColorMatchTarget([property: JsonRequired] Guid SegmentId, JsonElement? Grade = null, string? LayerId = null, string? BeforeLayer = null,
    ColorMatchPair[]? Regions = null);

/// <param name="Skin">Only for the skin: the one of the same person, on a frame of this segment.</param>
/// <param name="ProjectId">Another project that has the segment, as when two cameras filmed the scene. Absent, it is of this sequence.</param>
/// <param name="RevisionId">The version of the sequence of that project. The two come together.</param>
/// <param name="NotLog">Whoever filmed the other project says that a recording which looks like Log is ordinary. What the file itself declares is not up to them.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ColorReference([property: JsonRequired] Guid SegmentId, JsonElement? Grade = null, ColorRegion? Skin = null,
    Guid? ProjectId = null, Guid? RevisionId = null, bool? NotLog = null);

/// <param name="Segments">Absent, every segment but the one of reference.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ColorMatchRequest([property: JsonRequired] ColorReference Reference, ColorMatchTarget[]? Segments = null);

/// <param name="LayerId">The layer that receives the white.</param>
/// <param name="SkinLayerId">The layer that receives the shift of the skin, with its mask. One that is already in the grade is taken out before anything is measured.</param>
/// <param name="Person">Keeps the shift on the person cut out of the recording. Absent, it does when there is no <paramref name="Face"/>.</param>
/// <param name="Face">A window on the face, as the <c>part</c> that <c>mask-follow</c> gives: arms and hands stay out.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ColorSkinRequest([property: JsonRequired] Guid SegmentId, [property: JsonRequired] ColorRegion Skin, JsonElement? Grade = null, string? LayerId = null,
    string? BeforeLayer = null, string? SkinLayerId = null, ColorRegion? Neutral = null, ColorReference? Reference = null,
    bool? Person = null, GradeMaskPart? Face = null);

/// <summary>A layer with the reason of each number.</summary>
public sealed record ColorProposedLayer(GradeLayer Layer, IReadOnlyList<ProposedControl> Controls);

/// <summary>The picture in numbers, in levels of 0 to 255: the mean colour, the light of its darkest, middle and brightest parts (0.5%, 50% and 99.5%) and the
/// part of it that is cut in the most cut channel, from 0 to 1.</summary>
public sealed record ColorLook(IReadOnlyList<double> Rgb, double Black, double Middle, double White, double Chroma, double Cut)
{
    internal static ColorLook Of(ShotMeasure measure)
    {
        static double Level(double value) => Math.Round(255 * value, 1);
        double Mean(Func<ShotColour, double> channel) => Level(measure.Colours.Sum(colour => colour.Share * channel(colour)) / measure.Colours.Sum(colour => colour.Share));
        var clip = measure.Clipping;
        return new([Mean(colour => colour.R), Mean(colour => colour.G), Mean(colour => colour.B)], Level(measure.Light.At(.5)), Level(measure.Light.At(50)), Level(measure.Light.At(99.5)),
            Math.Round(measure.Chroma, 4), new[] { clip.RedHigh, clip.GreenHigh, clip.BlueHigh }.Max());
    }
}

/// <summary>Mean difference in OKLab times 100, by the formulas of the layer; about 2 is what an eye sees side by side.</summary>
public sealed record ColorDifference(double Before, double After);

/// <param name="Frame">Of the sequence, in the segment that changes.</param>
/// <param name="Before">Mean colour, 0 to 255, of what <c>color/frame</c> gives there with the grade as it is.</param>
/// <param name="After">The same with the grade of the answer.</param>
/// <param name="Reference">The mean colour of its pair in the shot of reference.</param>
/// <param name="Difference">Null when the region did not take part in the comparison, as the skin of two people.</param>
public sealed record ColorRegionLook(string Name, string Subject, long Frame, IReadOnlyList<double> Before, IReadOnlyList<double> After,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<double>? Reference = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] ColorDifference? Difference = null);

/// <param name="Before">Through the layers that come before the proposal.</param>
/// <param name="After">With the white and the shift, where the mask is whole.</param>
public sealed record ColorSkinLook(SkinTone Before, SkinTone After);

/// <summary>What a segment gets. Nothing is saved: <see cref="Operation"/> is a common <c>finish-video</c>, for whoever accepts.</summary>
/// <param name="Status">One of the names in <see cref="ColorProposals"/>.</param>
/// <param name="Problem">Why there is no proposal, when the segment could not be read or measured.</param>
/// <param name="Refusal">The same reason as data, for a screen with names of its own.</param>
/// <param name="Grade">The whole grade of the segment with the proposal in its place. Null when there is nothing to change.</param>
/// <param name="Operation">Ready for a batch of operations, with everything the segment already has.</param>
/// <param name="Notes">To be shown always: what could not be decided and what was assumed.</param>
/// <param name="Conversion">When the recording seems to be HDR or Log and reaches the measure without a conversion.</param>
/// <param name="Frames">The frames of the sequence that were measured.</param>
public sealed record ColorProposal(Guid SegmentId, string Status, string? Problem, IReadOnlyList<ColorProposedLayer> Layers, GradeDocument? Grade, AssemblyOperation? Operation,
    double Confidence, IReadOnlyList<string> Notes, ColorLook? Before, ColorLook? After, IReadOnlyList<ColorRegionLook> Regions, IReadOnlyList<long> Frames,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] ColorDifference? Difference = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequenceColorSource? Conversion = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] ColorSkinLook? Skin = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] EditRefusal? Refusal = null);

public sealed record ColorProposalList(Guid RevisionId, IReadOnlyList<ColorProposal> Segments);

/// <summary>What the requests may say and what the answers are called (docs/index.html#cor-automatico).</summary>
internal static class ColorProposals
{
    internal const string Proposed = "proposed", Nothing = "nothing", NotComparable = "not-comparable", NeedsConversion = "needs-conversion", Failed = "failed";
    internal static readonly string[] Statuses = [Proposed, Nothing, NotComparable, NeedsConversion, Failed];
    internal const string AutoLayer = "auto", MatchLayer = "igualar", WhiteLayer = "branco-da-pele", SkinLayer = "pele";
    internal const int MaxRegions = 8, MaxName = 60;
    /// <summary>The longest side of a marked frame. A face in a wide shot has some 100 pixels at the size of the whole measure, and five times as many here.</summary>
    internal const int RegionSide = 640;
    internal static readonly IReadOnlyDictionary<string, MatchSubject> Subjects = new Dictionary<string, MatchSubject>
        { ["same-thing"] = MatchSubject.SameThing, ["same-person"] = MatchSubject.SamePerson, ["different-people"] = MatchSubject.DifferentPeople };

    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { NumberHandling = JsonNumberHandling.Strict, AllowDuplicateProperties = false };

    /// <exception cref="ArgumentException">The body is not this request.</exception>
    internal static T Read<T>(JsonElement input)
    {
        try { return input.Deserialize<T>(Json) ?? throw new JsonException(); }
        catch (JsonException problem) { throw new ArgumentException($"O pedido de cor tem um campo que falta, sobra ou é de outro tipo, perto de {problem.Path ?? "$"}."); }
    }

    internal static void Check(ColorRegion? region, string name)
    {
        if (region is null) return;
        // Written so that a NaN is refused too.
        if (!(region.X >= 0 && region.Y >= 0 && region.Width > 0 && region.Height > 0 && region.X + region.Width <= 1 + 1e-9 && region.Y + region.Height <= 1 + 1e-9))
            throw EditRefusal.Field(name, "A região marcada precisa ficar dentro da imagem. Use de 0 a 1, com largura e altura maiores que zero.");
    }

    internal static T[] Check<T>(T[]? targets, Func<T, Guid> of, string name)
    {
        if (targets is null) return [];
        if (targets.Length is 0 or > SequenceAssembler.MaxSegments || targets.Contains(default) || targets.DistinctBy(of).Count() != targets.Length)
            throw new ArgumentException($"{name}: envie de 1 a {SequenceAssembler.MaxSegments} trechos, cada um uma vez, ou tire o campo para valer a sequência inteira.");
        return targets;
    }

    internal static void Check(ColorMatchPair[]? pairs)
    {
        if (pairs is null) return;
        if (pairs.Length > MaxRegions || pairs.Contains(null)) throw EditRefusal.Field("regions", $"Marque até {MaxRegions} pares de regiões por trecho.");
        foreach (var pair in pairs)
        {
            if (pair.Name is not { Length: >= 1 and <= MaxName } || string.IsNullOrWhiteSpace(pair.Name)) throw EditRefusal.Field("regions", $"Dê a cada par um nome de 1 a {MaxName} letras.");
            if (!Subjects.ContainsKey(pair.Subject ?? "")) throw new ArgumentException($"regions, {pair.Name}: em subject, use {string.Join(", ", Subjects.Keys)}.");
            Check(pair.Reference, $"regions, {pair.Name}, reference");
            Check(pair.Shot, $"regions, {pair.Name}, shot");
        }
        if (pairs.DistinctBy(pair => pair.Name).Count() != pairs.Length) throw EditRefusal.Field("regions", "Cada par precisa de um nome só dele.");
    }

    /// <summary>Frames in the middle of equal parts of what the segment shows.</summary>
    internal static long[] Spread(IReadOnlyList<SequenceItem> items, int count)
    {
        var total = items.Sum(item => item.End - item.Start);
        return [.. Enumerable.Range(0, count).Select(i => At((2 * i + 1) * total / (2 * count))).Distinct()];

        long At(long place)
        {
            foreach (var item in items)
            {
                if (place < item.End - item.Start) return item.Start + place;
                place -= item.End - item.Start;
            }
            return items[^1].End - 1;
        }
    }
}

/// <summary>Where a proposal enters the list of layers.</summary>
/// <param name="Index">The layers before it are what it receives.</param>
/// <param name="Replaces">There is already a layer with this id at that place.</param>
internal sealed record ColorPlace(string Id, int Index, bool Replaces)
{
    /// <param name="last">At the end, over the colour the shot already has. If not, after the conversion of the recording and the corrections that open the list, and before
    /// the styles: a correction made twice would be the worst mistake, and measured after them it is not proposed again.</param>
    internal static ColorPlace Of(GradeDocument grade, string id, string? before, bool last)
    {
        var layers = grade.Layers;
        int Find(string name) => layers.Select(layer => layer.Id).ToList().IndexOf(name);
        if (Find(id) is >= 0 and var there)
        {
            if (before is not null) throw new ArgumentException($"A camada {id} já está neste ajuste e será trocada no lugar dela. Tire beforeLayer, ou use outro layerId.");
            if (layers[there].Type != "adjust") throw new ArgumentException($"A camada {id} é do tipo {layers[there].Type}, e a proposta é uma camada adjust. Use outro layerId.");
            return new(id, there, true);
        }
        var converted = layers.TakeWhile(Converts).Count();
        if (before is null) return new(id, last ? layers.Count : converted + layers.Skip(converted).TakeWhile(layer => layer.Type == "adjust").Count(), false);
        if (Find(before) is not (>= 0 and var next)) throw new ArgumentException($"beforeLayer: a camada {before} não está neste ajuste.");
        return next >= converted ? new(id, next, false) : throw new ArgumentException("beforeLayer: a conversão da gravação vem antes de qualquer ajuste.");

        static bool Converts(GradeLayer layer) => layer.Type is "hdr" or "log" || layer.Type == "lut" && layer.Options?.GetValueOrDefault("role") == "technical";
    }

    /// <summary>What reaches the proposal.</summary>
    internal GradeDocument Prior(GradeDocument grade) => grade with { Layers = [.. grade.Layers.Take(Index)] };

    /// <param name="layers">In the order they are applied. All of them enter together.</param>
    /// <exception cref="ArgumentException">There are too many layers already.</exception>
    internal GradeDocument With(GradeDocument grade, params IReadOnlyList<GradeLayer> layers)
    {
        var made = grade with { Layers = [.. grade.Layers.Take(Index), .. layers, .. grade.Layers.Skip(Replaces ? Index + 1 : Index)] };
        Grading.Validate(made);
        return made;
    }
}
