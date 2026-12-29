using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>What is done with a <c>clipforge.grade</c> (docs/index.html#cor): read, check, take one frame, turn into colours and identify.</summary>
public static partial class Grading
{
    public const string Contract = "clipforge.grade";
    public const int Version = 1;
    /// <summary>The formulas of today. Whoever changes the result of one adds a version and keeps the ones before answering as they did. 2: a hue turned by <c>hueHue</c> fits
    /// the picture (<see cref="GradeGamut.Turn"/>); in 1 it could leave it.</summary>
    public const int MathVersion = 2;
    public const int MaxLayers = 16;
    public const int MaxCurvePoints = 16;
    public const int MaxLayerName = 60;
    /// <summary>The name of a layer's strength among its keys.</summary>
    public const string Strength = "strength";
    private static readonly FinishParameter StrengthRange = new(1, 0, 1, "factor");

    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        PropertyNameCaseInsensitive = false, NumberHandling = JsonNumberHandling.Strict, AllowDuplicateProperties = false,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow
    };

    /// <summary>A document that arrives alone, outside a sequence. It is read, not checked: call <see cref="Validate"/> with its duration.</summary>
    /// <exception cref="ArgumentException">The text is not a <c>clipforge.grade</c>.</exception>
    public static GradeDocument Read(string json)
    {
        try { return JsonSerializer.Deserialize<GradeDocument>(json, Json) ?? throw new ArgumentException("O ajuste de cor está vazio."); }
        catch (JsonException problem)
        {
            throw new ArgumentException($"O ajuste de cor não segue o contrato {Contract}, perto de {problem.Path ?? "$"}.", problem);
        }
    }

    public static string Write(GradeDocument grade) => JsonSerializer.Serialize(grade, Json);

    /// <param name="extent">Frames of the clock of the keys. Whoever keeps the clock of a trimmed segment passes the longer, original one.</param>
    /// <param name="first">The first frame of that clock: below 0 in a segment stretched at the start.</param>
    /// <exception cref="ArgumentException">With the reason in Portuguese. Nothing is corrected.</exception>
    public static void Validate(GradeDocument grade, long extent = long.MaxValue, GradeLayerTypes? types = null, long first = 0)
    {
        types ??= GradeLayerTypes.Default;
        if (grade.Version != Version) throw new ArgumentException($"Cor: este programa lê a versão {Version} do ajuste, e este é da versão {grade.Version}.");
        if (grade.MathVersion is < 1 or > MathVersion) throw new ArgumentException($"Cor: {Unknown(grade.MathVersion)}");
        if (grade.Layers is null || grade.Layers.Count > MaxLayers) throw EditRefusal.Of(EditRefusal.TooManyLayers, $"Cor: informe até {MaxLayers} camadas.", ("max", MaxLayers));
        var ids = new HashSet<string>(StringComparer.Ordinal);
        var converted = true;
        foreach (var layer in grade.Layers)
        {
            if (layer?.Id is null || !LayerId().IsMatch(layer.Id) || !ids.Add(layer.Id))
                throw new ArgumentException("Cor: cada camada precisa de um id só dela, de 1 a 64 letras, números, hífen ou sublinhado.");
            try
            {
                if (!types.TryGet(layer.Type, out var type))
                    throw new ArgumentException($"tipo desconhecido ({layer.Type}). Use {string.Join(", ", types.Select(known => known.Name))}.");
                if (type.First && !converted) throw EditRefusal.Of(EditRefusal.ConversionLate, $"{type.Name} converte a gravação e precisa vir antes das outras camadas.");
                converted = type.First;
                Validate(layer, type, extent, first);
            }
            // By the name the person sees, when it is one.
            catch (ArgumentException problem) { throw EditRefusal.Carry(new ArgumentException($"Cor, camada {(Named(layer) ? layer.Name : layer.Id)}: {problem.Message}", problem), problem, layer.Id); }
        }
        GradeSteps.Validate(grade, types);
        GradeEffects.Validate(grade);
    }

    private static void Validate(GradeLayer layer, GradeLayerType type, long extent, long first)
    {
        // The type of an imported table is one, and only its role says that it converts.
        var (converts, called) = GradeStages.IsTechnical(layer) ? (true, "LUT técnica") : (type.First || !type.TakesStrength, type.Name);
        if (layer.Mask is { } mask)
        {
            if (converts) throw EditRefusal.Of(EditRefusal.ConversionTakes, $"{called} é uma conversão e vale para a imagem inteira. Tire mask.", ("what", "mask"));
            GradeMasks.Validate(mask, extent, first);
        }
        if (layer.MathVersion is < 1 or > MathVersion) throw new ArgumentException($"mathVersion: {Unknown(layer.MathVersion.Value)}");
        if (layer.Name is not null && !Named(layer))
            throw new ArgumentException($"name: use de 1 a {MaxLayerName} letras numa linha só, sem espaço nas pontas, ou deixe o campo de fora.");
        Choice(layer.Blend, GradeBlend.Modes, "blend");
        Choice(layer.Input, GradeBlend.Inputs, "input");
        if (converts && (Chosen(layer.Blend, GradeBlend.Normal) ?? Chosen(layer.Input, GradeBlend.Previous)) is not null)
            throw EditRefusal.Of(EditRefusal.ConversionTakes, $"{called} é uma conversão e não aceita blend nem input. Tire os dois, ou deixe blend normal e input previous.", ("what", "blend"));
        SequenceFinishing.Range(layer.Strength, StrengthRange, Strength);
        if (!type.TakesStrength && (layer.Strength != 1 || layer.Keys?.ContainsKey(Strength) == true))
            throw EditRefusal.Of(EditRefusal.ConversionTakes, $"{type.Name} é uma conversão e não tem força. Tire strength ou desligue a camada.", ("what", Strength));

        foreach (var (name, value) in layer.Values ?? new Dictionary<string, double>())
        {
            var parameter = Known(type.Parameters, name, "controle");
            SequenceFinishing.Range(value, parameter, name);
        }
        foreach (var (name, points) in layer.Curves ?? new Dictionary<string, GradePoint[]>()) Validate(name, points, Known(type.Curves, name, "curva"));
        foreach (var (name, text) in layer.Options ?? new Dictionary<string, string>())
            if (Known(type.Options, name, "opção").Choices is { } choices ? !choices.Contains(text) : text is not { Length: >= 1 and <= 200 })
                throw new ArgumentException($"{name}: use {(type.Options[name].Choices is { } named ? string.Join(", ", named) : "um texto de 1 a 200 letras")}.");
        foreach (var (name, rows) in layer.Grids ?? new Dictionary<string, double[][]>())
        {
            var grid = Known(type.Grids, name, "malha");
            if (rows is null || rows.Length != grid.Rows || rows.Any(row => row is null || row.Length != grid.Columns))
                throw new ArgumentException($"{name}: a malha tem {grid.Rows} linhas de {grid.Columns} números.");
            foreach (var value in rows.SelectMany(row => row)) SequenceFinishing.Range(value, grid.Min, grid.Max, name);
        }
        if (layer.Keys is { } keys)
        {
            foreach (var name in keys.Keys)
                if (layer.Values?.ContainsKey(name) == true || name == Strength && layer.Strength != 1)
                    throw EditRefusal.Of(EditRefusal.StillAndMoving, $"{name} está parado e animado ao mesmo tempo. Deixe em um lugar só.", ("control", name));
            var animated = new Dictionary<string, FinishParameter>(type.Parameters) { [Strength] = StrengthRange };
            SequenceFinishing.Validate(keys, animated, extent, _ => null, first: first);
        }
        type.Validate(layer);
    }

    private static string Unknown(int asked) => $"este programa conhece a conta de cor até a versão {MathVersion}, e o ajuste pede a versão {asked}.";

    private static bool Named(GradeLayer layer) => layer.Name is { Length: >= 1 and <= MaxLayerName } name && name == name.Trim() && !name.Any(char.IsControl);

    private static void Choice(string? word, IReadOnlyList<string> known, string name)
    {
        if (word is not null && !known.Contains(word)) throw new ArgumentException($"{name}: use {string.Join(", ", known)}.");
    }

    /// <summary>Null when the word says what its absence already says.</summary>
    private static string? Chosen(string? word, string standard) => word == standard ? null : word;

    private static void Validate(string name, GradePoint[]? points, GradeCurveSpec spec)
    {
        // One point is a level all over the curve; between two ends that go on, a line needs two.
        var least = spec.Ends == GradeCurveEnds.Extend ? 2 : 1;
        if (points is null || points.Length < least || points.Length > MaxCurvePoints || points.Contains(null!))
            throw EditRefusal.Of(EditRefusal.CurvePoints, $"{name}: use de {least} a {MaxCurvePoints} pontos.", ("control", name), ("min", least), ("max", MaxCurvePoints));
        var around = spec.Ends == GradeCurveEnds.Around;
        for (var i = 0; i < points.Length; i++)
        {
            SequenceFinishing.Range(points[i].X, spec.MinX, spec.MaxX, name, axis: "x");
            SequenceFinishing.Range(points[i].Y, spec.MinY, spec.MaxY, name, axis: "y");
            if (around && points[i].X == spec.MaxX)
                throw EditRefusal.Of(EditRefusal.CurveEnds, EditRefusal.Say($"{name}: {spec.MaxX} e {spec.MinX} são o mesmo lugar. Use {spec.MinX}."), ("control", name), ("min", spec.MinX), ("max", spec.MaxX));
            var gap = i > 0 ? points[i].X - points[i - 1].X : around && points.Length > 1 ? points[0].X + spec.MaxX - spec.MinX - points[^1].X : double.MaxValue;
            // The subtraction of two written numbers may miss the gap by a rounding.
            if (gap < spec.MinGap - 1e-9)
                throw EditRefusal.Of(EditRefusal.CurveGap, EditRefusal.Say($"{name}: os pontos devem ir da esquerda para a direita, com pelo menos {spec.MinGap} entre um e outro{(around ? ", também na volta do círculo" : "")}."),
                    ("control", name), ("gap", spec.MinGap), ("around", around));
        }
    }

    private static T Known<T>(IReadOnlyDictionary<string, T> known, string name, string kind) => known.TryGetValue(name, out var found) ? found
        : throw new ArgumentException(known.Count == 0 ? $"este tipo não tem {kind}, e veio {name}."
            : $"{kind} que não existe ({name}). Use {string.Join(", ", known.Keys)}.");

    /// <summary>One frame past the last key, on the clock of the keys; 0 without keys.</summary>
    public static long KeyExtent(GradeDocument? grade) => grade?.Layers.SelectMany(layer => (layer.Keys?.Values ?? []).Concat(layer.Mask?.Parts.SelectMany(part => part.Keys?.Values ?? []) ?? []))
        .Select(points => points[^1].Frame + 1).DefaultIfEmpty().Max() ?? 0;

    /// <summary>The first frame of the clock that the keys and the gaps of the windows use, when it is below 0; 0 otherwise.</summary>
    internal static long FirstFrame(GradeDocument? grade) => grade?.Layers.Select(layer => Math.Min(SequenceFinishing.FirstFrame(layer.Keys),
        layer.Mask?.Parts.Select(part => Math.Min(SequenceFinishing.FirstFrame(part.Keys), part.Unseen is { Length: > 0 } gaps ? gaps[0].StartFrame : 0)).DefaultIfEmpty().Min() ?? 0))
        .DefaultIfEmpty().Min() ?? 0;

    /// <summary>True when two frames may need different tables. A window that moves is not one: the colours stay, and only the place changes.</summary>
    public static bool IsAnimated(GradeDocument grade) =>
        grade.Layers.Any(layer => layer.Enabled && layer.Keys?.Values.Any(points => points.Any(point => point.Value != points[0].Value)) == true);

    /// <summary>The grade of one frame of the clock of the keys, with no keys: the controls are interpolated, never the tables.</summary>
    public static GradeDocument At(GradeDocument grade, double frame) => grade.Layers.All(layer => layer.Keys is null && layer.Mask?.Parts.All(part => part.Keys is null) != false) ? grade
        : grade with { Layers = [.. grade.Layers.Select(layer => layer.Keys is { } keys ? At(layer, keys, frame) : layer).Select(layer => layer.Mask is { } mask ? layer with { Mask = GradeMasks.At(mask, frame) } : layer)] };

    private static GradeLayer At(GradeLayer layer, IReadOnlyDictionary<string, FinishKey[]> keys, double frame)
    {
        var values = new Dictionary<string, double>(layer.Values ?? new Dictionary<string, double>());
        foreach (var (name, points) in keys.Where(pair => pair.Key != Strength)) values[name] = SequenceFinishing.Sample(points, frame, 0);
        return layer with { Keys = null, Values = values, Strength = SequenceFinishing.Sample(keys.GetValueOrDefault(Strength), frame, layer.Strength) };
    }

    /// <summary>The exact colour of a valid grade without keys. <see cref="GradeTable"/> is this function sampled. Halation and grain are not colours of one point and
    /// are left out (<see cref="GradeEffects"/>).</summary>
    /// <exception cref="ArgumentException">A mask depends on more than the colour: <see cref="GradeSteps"/> divides the grade around it.</exception>
    public static GradePixel Compile(GradeDocument grade, GradeContext? context = null, GradeLayerTypes? types = null)
    {
        types ??= GradeLayerTypes.Default;
        context ??= new();
        var conversions = new List<GradePixel>();
        var steps = new List<(Func<Rgb, Rgb, Rgb> Draw, bool Converts)>();
        foreach (var layer in grade.Layers.Where(On))
        {
            if (layer.Keys is not null) throw new ArgumentException("The grade has keys: take one frame with Grading.At before compiling.", nameof(grade));
            if (!types.TryGet(layer.Type, out var type)) throw new ArgumentException($"Unknown layer type {layer.Type}: validate the grade first.", nameof(grade));
            var (whole, blend, fromBase, strength) = (type.Compile(layer, context with { MathVersion = layer.MathVersion ?? grade.MathVersion }), GradeBlend.Of(layer.Blend), layer.Input == GradeBlend.Base, layer.Strength);
            // Nothing to draw needs no picture of its mask: a new layer, or one whose keys pass by the neutral value at this frame.
            if (whole is null && blend is null && !fromBase) continue;
            if (layer.Mask is { } placed && !GradeMasks.IsColour(placed)) throw new ArgumentException($"Cor, camada {layer.Id}: {GradeSteps.NotDrawn}");
            if (type.First)
            {
                if (whole is not null) conversions.Add(strength == 1 ? whole : colour => colour.Mix(whole(colour), strength));
                continue;
            }
            var keys = layer.Mask?.Parts.Where(part => part.Strength != 0).ToDictionary(part => part.Id, MaskRange.Key);
            // With nothing to change, the layer is here because it is multiplied by the picture or brings the original back.
            steps.Add(((original, below) =>
            {
                var drawn = fromBase ? original : below;
                // The range is read from the same picture that the layer draws.
                var part = keys is null ? strength : strength * GradeMasks.Value(layer.Mask!, one => keys[one.Id](drawn));
                if (whole is not null) drawn = whole(drawn);
                if (blend is not null) drawn = blend(below, drawn);
                return part == 1 ? drawn : below.Mix(drawn, part);
            }, GradeStages.Converts(layer, types)));
        }
        var (first, then) = (conversions.ToArray(), steps.ToArray());
        return colour =>
        {
            foreach (var convert in first) colour = Bounded(convert(colour));
            var original = colour;
            foreach (var (draw, converts) in then)
            {
                colour = Bounded(draw(original, colour));
                // From here on, the base is the converted picture (GradeStages.Base).
                if (converts) original = colour;
            }
            return colour;
        };

        // Past 0 and 1 a value goes on, for a later layer to bring back, but strong layers one after the other multiply it without end: at the fifth the table
        // had an infinite number, which no interpolation survives. A thousand million is far past anything a layer can bring back.
        static Rgb Bounded(Rgb colour)
        {
            const double far = 1e9;
            return new(Math.Clamp(colour.R, -far, far), Math.Clamp(colour.G, -far, far), Math.Clamp(colour.B, -far, far));
        }
    }

    /// <summary>Switched on, with some strength at some frame.</summary>
    internal static bool On(GradeLayer layer) => layer.Enabled && (layer.Strength != 0 || layer.Keys?.ContainsKey(Strength) == true);

    /// <summary>The one answer to «does this change any colour?». False when the picture is the same without the grade: no filter, no table and no
    /// conversion of the picture are needed. In doubt it is true, and the table gives the colours back.</summary>
    public static bool Acts(GradeDocument? grade, GradeLayerTypes? types = null) => grade?.Layers.Any(layer => Acts(layer, grade.MathVersion, types)) == true;

    /// <summary>The same for one layer. A layer with nothing to change still draws when its blend or its input are not the usual ones, as in <see cref="Compile"/>.
    /// An imported table acts without being opened: nobody has to find the file to answer this.</summary>
    internal static bool Acts(GradeLayer layer, int mathVersion = MathVersion, GradeLayerTypes? types = null) => On(layer) &&
        (layer.Keys is { Count: > 0 } || GradeBlend.Of(layer.Blend) is not null || layer.Input == GradeBlend.Base || GradeStages.IsLut(layer) ||
            !(types ?? GradeLayerTypes.Default).TryGet(layer.Type, out var type) || type.Compile(layer, new(layer.MathVersion ?? mathVersion)) is not null);

    /// <summary>
    /// The identity of what the grade draws, for a cache: SHA-256 in lower case. It changes with any number, curve, key or
    /// <c>mathVersion</c> that acts, and not with the order of the names, the ids, a control, curve, mesh or option written as its absence means, a part of a mask with no strength, or a layer that is off.
    /// The size of the table is not in it. For an animated grade, ask it of each <see cref="At"/>.
    /// </summary>
    public static string Signature(GradeDocument grade, GradeLayerTypes? types = null)
    {
        types ??= GradeLayerTypes.Default;
        var text = new StringBuilder();
        // Every text carries its length, so that no name or option can imitate a separator.
        void Word(string word) => text.Append(word.Length).Append(':').Append(word);
        void Number(double number) => text.Append((number + 0d).ToString("R", CultureInfo.InvariantCulture)).Append(';');
        void Group<T>(char mark, IEnumerable<KeyValuePair<string, T>>? group, Action<T> write)
        {
            foreach (var (name, content) in (group ?? []).OrderBy(pair => pair.Key, StringComparer.Ordinal))
            {
                text.Append(mark);
                Word(name);
                write(content);
            }
        }

        void Keys(FinishKey[] points) { foreach (var point in points) { Number(point.Frame); Number(point.Value); Word(point.Curve); } }
        void Effect(char mark, GradeEffect effect, IReadOnlyDictionary<string, FinishParameter> known)
        {
            text.Append(mark);
            Group('v', effect.Values?.Where(pair => known[pair.Key].Default != pair.Value), Number);
        }

        Word(Contract);
        Number(grade.MathVersion);
        foreach (var layer in grade.Layers.Where(On))
        {
            text.Append('L');
            Word(layer.Type);
            Number(layer.Strength);
            if (layer.MathVersion is { } own && own != grade.MathVersion) { text.Append('m'); Number(own); }
            // Only when they change the picture, so that the signatures from before they existed stay.
            if (Chosen(layer.Blend, GradeBlend.Normal) is { } blend) { text.Append('b'); Word(blend); }
            if (Chosen(layer.Input, GradeBlend.Previous) is { } input) { text.Append('i'); Word(input); }
            types.TryGet(layer.Type, out var type);
            Group('v', layer.Values?.Where(pair => type?.Parameters.GetValueOrDefault(pair.Key)?.Default != pair.Value), Number);
            Group('c', layer.Curves?.Where(pair => type?.Curves.GetValueOrDefault(pair.Key) is not { } spec || GradeLayerType.Bends(pair.Value, spec)), points => { foreach (var point in points) { Number(point.X); Number(point.Y); } });
            Group('o', layer.Options?.Where(pair => type?.Options.GetValueOrDefault(pair.Key)?.Default != pair.Value), Word);
            Group('g', layer.Grids?.Where(pair => type?.Grids.GetValueOrDefault(pair.Key) is not { } spec || pair.Value.Any(row => row.Any(value => value != spec.Default))), rows => { foreach (var row in rows) foreach (var value in row) Number(value); });
            Group('k', layer.Keys, Keys);
            if (layer.Mask is not { } mask) continue;
            text.Append(mask.Invert ? 'N' : 'M');
            foreach (var part in mask.Parts.Where(part => part.Strength != 0))
            {
                text.Append(part.Invert ? 'n' : 'p');
                Word(part.Type);
                Word(part.Combine);
                Number(part.Strength);
                Group('v', part.Values?.Where(pair => GradeMasks.Kinds[part.Type].Values[pair.Key].Default != pair.Value), Number);
                Group('k', part.Keys, Keys);
                foreach (var point in part.Points ?? []) { text.Append('c'); Number(point.X); Number(point.Y); }
            }
        }
        // The same rule as blend and input: a grade without them keeps the signature it had.
        if (GradeEffects.Halates(grade)) Effect('H', grade.Halation!, GradeHalation.Parameters);
        if (GradeEffects.Grains(grade)) Effect('G', grade.Grain!, GradeGrain.Parameters);
        return Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(text.ToString())));
    }

    /// <summary>What a screen or an agent needs to offer every control: names, defaults, limits and units of each kind of layer.</summary>
    public static object Capabilities(GradeLayerTypes? types = null) => new
    {
        contract = Contract, version = Version, mathVersion = MathVersion, maxLayers = MaxLayers, maxLayerName = MaxLayerName, maxCurvePoints = MaxCurvePoints,
        SequenceFinishing.MaxKeys, strength = StrengthRange, blends = GradeBlend.Modes, inputs = GradeBlend.Inputs, masks = GradeMasks.Capabilities,
        halation = new { values = GradeHalation.Parameters }, grain = new { values = GradeGrain.Parameters },
        types = (types ?? GradeLayerTypes.Default).ToDictionary(type => type.Name, type => new
        {
            values = type.Parameters, curves = type.Curves.ToDictionary(pair => pair.Key, pair => new
            {
                pair.Value.MinX, pair.Value.MaxX, pair.Value.MinY, pair.Value.MaxY, pair.Value.Neutral, ends = pair.Value.Ends.ToString().ToLowerInvariant(),
                pair.Value.MinGap, pair.Value.UnitX, pair.Value.UnitY, pair.Value.MathVersion
            }),
            options = type.Options, grids = type.Grids, type.First, type.TakesStrength
        })
    };

    internal static bool IsId(string text) => LayerId().IsMatch(text);
    [GeneratedRegex(@"\A[A-Za-z0-9_-]{1,64}\z")] private static partial Regex LayerId();
}
