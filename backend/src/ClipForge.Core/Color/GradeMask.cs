using System.Text.Json.Serialization;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>Where a layer acts (docs/index.html#cor-mascaras): from 0, the picture that arrived, to 1, the layer at its whole strength.</summary>
/// <param name="Parts">Joined from the first to the last. The first one adds to nothing, so it is always <c>add</c>.</param>
/// <param name="Invert">Of the result, after every part.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record GradeMask([property: JsonRequired] IReadOnlyList<GradeMaskPart> Parts,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Invert = false);

/// <summary>A window drawn on the recording, a range of colours read from the picture that enters the layer, or the person cut out of it.</summary>
/// <param name="Id">Chosen by who writes, unique in the mask.</param>
/// <param name="Type">One of <see cref="GradeMasks.Kinds"/>, which says what <paramref name="Values"/> takes.</param>
/// <param name="Combine"><c>add</c>, <c>subtract</c> or <c>intersect</c> with what the parts before it made.</param>
/// <param name="Invert">Of this part alone, before it is joined.</param>
/// <param name="Strength">How much the part counts: with 0 the mask is the one it would be without it.</param>
/// <param name="Keys">Only for windows. The clock and the curves of the keys of the layer.</param>
/// <param name="Points">Only for <c>polygon</c>: the corners, in fractions of the box that <c>x</c>, <c>y</c>, <c>width</c> and <c>height</c> place.</param>
/// <param name="Unseen">Written by whoever followed a face: the frames where nobody saw it and the window waits at the last place. It warns the person and draws nothing.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record GradeMaskPart([property: JsonRequired] string Id, [property: JsonRequired] string Type,
    string Combine = GradeMasks.Add,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Invert = false,
    double Strength = 1,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, double>? Values = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, FinishKey[]>? Keys = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] GradePoint[]? Points = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] MaskGap[]? Unseen = null);

/// <summary>Frames [StartFrame, EndFrame) of the clock of the keys.</summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record MaskGap([property: JsonRequired] long StartFrame, [property: JsonRequired] long EndFrame, [property: JsonRequired] string Reason);

/// <param name="IsWindow">Drawn here from its numbers, and the only ones that move.</param>
public sealed record GradeMaskKind(string Name, bool IsWindow, IReadOnlyDictionary<string, FinishParameter> Values);

/// <summary>The kinds of part, their limits and how they are joined.</summary>
public static class GradeMasks
{
    public const string Ellipse = "ellipse", Rectangle = "rectangle", Polygon = "polygon", Gradient = "gradient", Range = "range", Person = "person";
    public const string Add = "add", Subtract = "subtract", Intersect = "intersect";
    public const int MaxParts = 8;
    public const int MinPoints = 3, MaxPoints = 32;
    /// <summary>More than the twelve of a control: these come from following a face, and no filter text carries them.</summary>
    public const int MaxKeys = 240;
    /// <summary>Two minutes. Each frame of a window in movement is an image on the disk.</summary>
    public const int MaxMovingFrames = 3600;
    public static IReadOnlyList<string> Combinations { get; } = Array.AsReadOnly([Add, Subtract, Intersect]);

    private static FinishParameter Place => new(.5, -.5, 1.5, "fraction");
    private static FinishParameter Turn => new(0, -180, 180, "deg");
    private static Dictionary<string, FinishParameter> Box(double size) => new()
    {
        ["x"] = Place, ["y"] = Place, ["width"] = new(size, .005, 3, "fraction"), ["height"] = new(size, .005, 3, "fraction"),
        ["rotation"] = Turn, ["feather"] = new(.1, 0, 2, "side")
    };

    /// <summary>Lengths are fractions of the recording as it is shown: <c>fraction</c> of its own side, <c>side</c> of the shorter one.</summary>
    public static IReadOnlyDictionary<string, GradeMaskKind> Kinds { get; } = new[]
    {
        Window(Ellipse, Box(.4)), Window(Rectangle, Box(.4)), Window(Polygon, Box(1)),
        // The whole effect above the line and none below it; the feather is the length of the passage.
        Window(Gradient, new() { ["x"] = Place, ["y"] = Place, ["rotation"] = Turn, ["feather"] = new(.5, 0, 2, "side") }),
        new GradeMaskKind(Range, false, SequenceFinishing.Parameters(new()
        {
            ["hueStart"] = new(0, 0, 360, "deg"), ["hueEnd"] = new(360, 0, 360, "deg"), ["hueSoftness"] = new(20, 5, 90, "deg"),
            ["saturationStart"] = new(0, 0, 1, "chroma"), ["saturationEnd"] = new(1, 0, 1, "chroma"), ["saturationSoftness"] = new(.08, .02, .5, "chroma"),
            ["lumaStart"] = new(0, 0, 1, "lightness"), ["lumaEnd"] = new(1, 0, 1, "lightness"), ["lumaSoftness"] = new(.1, .02, .5, "lightness"),
            ["clean"] = new(0, 0, 100, "percent"), ["blur"] = new(0, 0, .1, "side")
        })),
        new GradeMaskKind(Person, false, SequenceFinishing.Parameters(new() { ["blur"] = new(0, 0, .1, "side") }))
    }.ToDictionary(kind => kind.Name);

    private static GradeMaskKind Window(string name, Dictionary<string, FinishParameter> values) => new(name, true, SequenceFinishing.Parameters(values));

    internal static bool IsWindow(GradeMaskPart part) => Kinds[part.Type].IsWindow;
    public static double Number(GradeMaskPart part, string name) => part.Values is { } values && values.TryGetValue(name, out var value) ? value : Kinds[part.Type].Values[name].Default;

    /// <summary>True when the mask is a function of the colour alone, with nothing cleaned or softened: the table of the layer carries it, and no image is made.
    /// A part with no strength does not count, whatever its type, so that the picture is the one it would be without it.</summary>
    public static bool IsColour(GradeMask mask) => mask.Parts.All(part => part.Strength == 0 || part.Type == Range && Number(part, "clean") == 0 && Number(part, "blur") == 0);

    /// <summary>True when somebody has to cut the person out of the recording before this is drawn.</summary>
    public static bool NeedsPerson(GradeDocument? grade) => grade?.Layers.Any(layer => layer.Mask is { } mask && UsesPerson(mask) && Grading.Acts(layer, grade.MathVersion)) == true;
    public static bool UsesPerson(GradeMask mask) => mask.Parts.Any(part => part.Type == Person && part.Strength != 0);

    private static readonly FinishParameter PartStrength = new(1, 0, 1, "factor");

    /// <exception cref="ArgumentException">With the reason in Portuguese. Nothing is corrected.</exception>
    internal static void Validate(GradeMask mask, long extent, long first = 0)
    {
        if (mask.Parts is not { Count: >= 1 and <= MaxParts } parts) throw EditRefusal.Of(EditRefusal.MaskParts, $"máscara: use de 1 a {MaxParts} partes, ou tire o campo mask.", ("max", MaxParts));
        var ids = new HashSet<string>(StringComparer.Ordinal);
        for (var index = 0; index < parts.Count; index++)
        {
            var part = parts[index];
            if (part?.Id is null || !Grading.IsId(part.Id) || !ids.Add(part.Id))
                throw new ArgumentException("máscara: cada parte precisa de um id só dela, de 1 a 64 letras, números, hífen ou sublinhado.");
            try { Validate(part, index, extent, first); }
            catch (ArgumentException problem) { throw EditRefusal.Carry(new ArgumentException($"máscara, parte {part.Id}: {problem.Message}", problem), problem, part: part.Id); }
        }
    }

    private static void Validate(GradeMaskPart part, int index, long extent, long first)
    {
        if (part.Type is null || !Kinds.TryGetValue(part.Type, out var kind)) throw new ArgumentException($"tipo desconhecido ({part.Type}). Use {string.Join(", ", Kinds.Keys)}.");
        if (!Combinations.Contains(part.Combine)) throw new ArgumentException($"combine: use {string.Join(", ", Combinations)}.");
        if (index == 0 && part.Combine != Add) throw EditRefusal.Of(EditRefusal.MaskStarts, $"a primeira parte começa a máscara e só pode somar ({Add}). Para o contrário dela, use invert.");
        SequenceFinishing.Range(part.Strength, PartStrength, Grading.Strength);
        foreach (var (name, value) in part.Values ?? new Dictionary<string, double>())
        {
            if (!kind.Values.TryGetValue(name, out var parameter)) throw new ArgumentException($"controle que não existe ({name}). Use {string.Join(", ", kind.Values.Keys)}.");
            SequenceFinishing.Range(value, parameter, name);
        }
        if (part.Keys is { } keys)
        {
            if (!kind.IsWindow) throw new ArgumentException("só as janelas aceitam quadros-chave.");
            foreach (var name in keys.Keys)
                if (part.Values?.ContainsKey(name) == true) throw EditRefusal.Of(EditRefusal.StillAndMoving, $"{name} está parado e animado ao mesmo tempo. Deixe em um lugar só.", ("control", name));
            SequenceFinishing.Validate(keys, kind.Values, extent, _ => null, MaxKeys, first);
        }
        if (part.Type == Polygon)
        {
            if (part.Points is not { Length: >= MinPoints and <= MaxPoints } points || points.Contains(null!)) throw EditRefusal.Of(EditRefusal.MaskPoints, $"informe de {MinPoints} a {MaxPoints} pontos em points.", ("min", MinPoints), ("max", MaxPoints));
            foreach (var point in points)
            {
                SequenceFinishing.Range(point.X, -1, 2, "points", axis: "x");
                SequenceFinishing.Range(point.Y, -1, 2, "points", axis: "y");
            }
        }
        else if (part.Points is not null) throw new ArgumentException($"só {Polygon} tem points.");
        if (part.Type == Range)
        {
            foreach (var name in new[] { "saturation", "luma" })
                if (Number(part, name + "Start") > Number(part, name + "End")) throw EditRefusal.Of(EditRefusal.MaskOrder, $"{name}Start precisa ser menor ou igual a {name}End.", ("from", name + "Start"), ("to", name + "End"));
            // 0 and 360 are one hue. Only the way from 0 to 360 goes round and takes them all.
            if (Number(part, "hueEnd") - Number(part, "hueStart") is 0 or -360) throw EditRefusal.Of(EditRefusal.MaskHue, "hueStart e hueEnd são o mesmo matiz. Abra a faixa, ou use de 0 a 360 para aceitar todos.");
        }
        if (part.Unseen is not { } gaps) return;
        if (!kind.IsWindow || gaps.Length > MaxKeys) throw new ArgumentException($"unseen é só das janelas que seguem um rosto, com até {MaxKeys} trechos.");
        var before = first;
        foreach (var gap in gaps)
        {
            if (gap is null || gap.StartFrame < before || gap.EndFrame <= gap.StartFrame || gap.Reason is not { Length: >= 1 and <= 60 })
                throw new ArgumentException("unseen: os trechos vão em ordem, cada um com começo, fim e motivo.");
            before = gap.EndFrame;
        }
    }

    /// <summary>The mask of one frame of the clock of the keys, with no keys.</summary>
    public static GradeMask At(GradeMask mask, double frame) => mask.Parts.All(part => part.Keys is null) ? mask
        : mask with { Parts = [.. mask.Parts.Select(part => part.Keys is { } keys ? At(part, keys, frame) : part)] };

    private static GradeMaskPart At(GradeMaskPart part, IReadOnlyDictionary<string, FinishKey[]> keys, double frame)
    {
        var values = new Dictionary<string, double>(part.Values ?? new Dictionary<string, double>());
        foreach (var (name, points) in keys) values[name] = SequenceFinishing.Sample(points, frame, 0);
        return part with { Keys = null, Values = values };
    }

    /// <summary>True when a window moves.</summary>
    public static bool Moves(GradeMask mask) => mask.Parts.Any(part => part.Strength != 0 && part.Keys?.Values.Any(points => points.Any(point => point.Value != points[0].Value)) == true);

    /// <summary>What a part does to the value before it. The smaller and the larger of two values, and not a product: two windows that overlap
    /// keep the edge of each one, and 16 bits give the same answer as these numbers.</summary>
    /// <param name="value">Of the part, already inverted when it asks.</param>
    public static double Join(double before, double value, string combine, double strength) => combine switch
    {
        Subtract => Math.Min(before, 1 - strength * value),
        Intersect => Math.Min(before, 1 - strength * (1 - value)),
        _ => Math.Max(before, strength * value)
    };

    /// <summary>The exact mask, given what each part is worth at this place. A part with no strength is not asked for.</summary>
    public static double Value(GradeMask mask, Func<GradeMaskPart, double> value)
    {
        var made = 0d;
        foreach (var part in mask.Parts) if (part.Strength != 0) made = Join(made, part.Invert ? 1 - value(part) : value(part), part.Combine, part.Strength);
        return mask.Invert ? 1 - made : made;
    }

    /// <summary>The names, limits and defaults, for a screen or an agent.</summary>
    internal static object Capabilities => new
    {
        MaxParts, combine = Combinations, strength = PartStrength, MaxKeys, MaxMovingFrames,
        types = Kinds.Values.ToDictionary(kind => kind.Name, kind => new
        {
            values = kind.Values, keys = kind.IsWindow, points = kind.Name == Polygon ? new { min = MinPoints, max = MaxPoints } : null
        })
    };
}
