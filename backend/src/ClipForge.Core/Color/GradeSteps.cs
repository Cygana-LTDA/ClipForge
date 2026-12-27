using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>One thing done to the picture. Without a mask, <paramref name="Part"/> takes its place. With one, the two are mixed: 0 keeps the picture and 1 is the part.</summary>
/// <param name="Part">Layers with no mask that is not a colour, so <see cref="GradeStages.Of"/> says which tables draw them.</param>
/// <param name="FromBase">The part reads the picture after the last conversion before it (<see cref="GradePlan.Base"/>), and not the one of the step before.</param>
/// <param name="Mask">Its ranges are read from the same picture as the part.</param>
/// <param name="Strength">Multiplies the mask, or the whole picture without one. It is 1 whenever the part already carries the strength of its layer.</param>
/// <param name="LayerId">The layer the mask belongs to.</param>
public sealed record GradeStep(GradeDocument Part, bool FromBase = false, GradeMask? Mask = null, double Strength = 1, string? LayerId = null)
{
    /// <summary>The part is mixed with the picture instead of taking its place.</summary>
    public bool Mixes => Mask is not null || Strength != 1;
}

/// <param name="Base">How many of the first steps make the picture that <c>input: base</c> reads: 1 when the conversions are a step of their own, 0 when no step reads it or the
/// base is what arrives, and more when a technical table comes after a mask.</param>
public sealed record GradePlan(IReadOnlyList<GradeStep> Steps, int Base);

/// <summary>
/// The order in which a grade with masks is drawn (docs/index.html#cor-mascaras). A table of colours knows no place in the picture, so the list is divided at
/// each masked layer: what comes before is one part, the layer is another, and the mask mixes them. A grade without masks is one step, as it always was.
/// </summary>
/// <remarks>Between two steps the values are cut to 0–1, which is all a table covers.</remarks>
public static class GradeSteps
{
    internal const string NotDrawn = "esta máscara precisa de uma imagem própria, e uma tabela de cor não a leva.";

    /// <summary>True when the layer needs a picture of its mask.</summary>
    public static bool IsPlaced(GradeLayer layer) => layer.Mask is { } mask && !GradeMasks.IsColour(mask);

    /// <summary>True when drawing the grade needs the picture of some mask.</summary>
    public static bool HasPlaces(GradeDocument? grade, GradeLayerTypes? types = null) => grade is not null && Placed(grade, types).Any();

    /// <summary>The layers whose masks are drawn.</summary>
    public static IEnumerable<GradeLayer> Placed(GradeDocument grade, GradeLayerTypes? types = null) => grade.Layers.Where(layer => IsPlaced(layer) && Grading.Acts(layer, grade.MathVersion, types));

    /// <summary>Every layer on the whole picture: what a file that knows no place, as a <c>.cube</c>, can carry.</summary>
    internal static GradeDocument Everywhere(GradeDocument grade) => HasPlaces(grade)
        ? grade with { Layers = [.. grade.Layers.Select(layer => IsPlaced(layer) ? layer with { Mask = null } : layer)] } : grade;

    /// <summary>What a mask before a layer makes impossible: after it, the picture is no longer a function of the base, and a table has only one colour to read.</summary>
    internal static void Validate(GradeDocument grade, GradeLayerTypes? types = null)
    {
        var placed = false;
        foreach (var layer in grade.Layers.Where(layer => Grading.Acts(layer, grade.MathVersion, types)))
        {
            if (placed && layer.Input == GradeBlend.Base)
            {
                if (GradeBlend.Of(layer.Blend) is not null)
                    throw EditRefusal.OfLayer(EditRefusal.BaseAfterMask, layer.Id, "depois de uma camada com máscara, input base só aceita blend normal. Ponha esta camada antes da que tem máscara, ou use input previous.");
                if (layer.Keys?.ContainsKey(Grading.Strength) == true)
                    throw EditRefusal.OfLayer(EditRefusal.BaseAfterMask, layer.Id, "depois de uma camada com máscara, input base não aceita força animada. Ponha esta camada antes da que tem máscara, ou use input previous.");
            }
            placed |= IsPlaced(layer);
            // The picture that a technical table makes is a new base, and no mask divided what comes after it.
            if (GradeStages.Converts(layer, types)) placed = false;
        }
        if (HasPlaces(grade, types)) Of(grade, types);
    }

    /// <param name="grade">Valid. Its keys stay in the parts and in the masks.</param>
    public static GradePlan Of(GradeDocument grade, GradeLayerTypes? types = null)
    {
        types ??= GradeLayerTypes.Default;
        var acting = grade.Layers.Where(layer => Grading.Acts(layer, grade.MathVersion, types)).ToArray();
        return acting.Any(IsPlaced) ? Divide(grade, acting, types) : new([new(grade)], 0);
    }

    /// <exception cref="ArgumentException">Two layers would read two different bases, and whoever draws the steps keeps one.</exception>
    private static GradePlan Divide(GradeDocument grade, GradeLayer[] acting, GradeLayerTypes types)
    {
        var first = Array.FindIndex(acting, IsPlaced);
        if (first < 0) return new([new(grade with { Layers = acting })], 0);

        // A technical table after a mask makes another base. What comes after it is divided as a list of its own, over the picture that the table made.
        var reader = Array.FindLastIndex(acting, layer => layer.Input == GradeBlend.Base);
        var made = reader < 0 ? 0 : GradeStages.Base(acting[..reader], types);
        if (made > first)
        {
            var (older, newer) = (Divide(grade, acting[..made], types), Divide(grade, acting[made..], types));
            var reads = newer.Steps.FirstOrDefault(step => step.FromBase);
            if (reads is not null && older.Steps.Any(step => step.FromBase))
                throw EditRefusal.OfLayer(EditRefusal.TwoBases, reads.LayerId!, $"com máscara, só cabe uma imagem de base, e a LUT técnica {acting[made - 1].Id} faz outra depois de uma camada que já leu a primeira. " +
                    "Ponha a LUT técnica antes dessas camadas, ou use input previous em uma delas.", ("table", acting[made - 1].Id));
            return new([.. older.Steps, .. newer.Steps], reads is null ? older.Base : older.Steps.Count + newer.Base);
        }

        var conversions = GradeStages.Base(acting[..first], types);
        var before = acting[conversions..first];
        // The first masked layer that reads the base still has a function of it below, so one table draws both, with its blend and its strength.
        // With nothing between them, the base is the picture that arrives.
        var whole = acting[first].Input == GradeBlend.Base && before.Length > 0;
        var apart = whole || acting[(first + 1)..].Any(layer => layer.Input == GradeBlend.Base);

        var steps = new List<GradeStep>();
        void Draw(IReadOnlyList<GradeLayer> layers) { if (layers.Count > 0) steps.Add(new(grade with { Layers = layers })); }
        if (apart) Draw(acting[..conversions]);
        var kept = steps.Count;
        Draw(apart ? before : acting[..first]);
        var bare = acting[first] with { Mask = null };
        steps.Add(new(grade with { Layers = whole ? [.. before, bare] : [bare] }, whole, acting[first].Mask, 1, bare.Id));

        var together = new List<GradeLayer>();
        void Close() { Draw([.. together]); together.Clear(); }
        foreach (var layer in acting[(first + 1)..])
        {
            var alone = layer with { Mask = null, Input = null };
            if (layer.Input == GradeBlend.Base)
            {
                Close();
                // Below is another picture now: the strength mixes with it, and cannot be in the table.
                steps.Add(new(grade with { Layers = [alone with { Strength = 1 }] }, true, layer.Mask, layer.Strength, layer.Id));
            }
            else if (IsPlaced(layer))
            {
                Close();
                steps.Add(new(grade with { Layers = [alone] }, false, layer.Mask, 1, layer.Id));
            }
            else together.Add(layer);
        }
        Close();
        return new(steps, apart ? kept : 0);
    }

    /// <summary>What makes the picture that enters a layer: the ones before it, or only up to the last conversion when it reads the base. It is where the ranges of its mask are read.
    /// It keeps the halation when the light spreads before the layer, and never the grain, which comes after every colour.</summary>
    public static GradeDocument Before(GradeDocument grade, string layerId, GradeLayerTypes? types = null)
    {
        types ??= GradeLayerTypes.Default;
        var place = grade.Layers.TakeWhile(layer => layer.Id != layerId).Count();
        var fromBase = place < grade.Layers.Count && grade.Layers[place].Input == GradeBlend.Base;
        // The layer may be off, and its mask is asked for all the same: the halo is where it would be with the layer on.
        var spread = GradeEffects.Halates(grade) && place < grade.Layers.Count && GradeEffects.Split(grade with
            { Layers = [.. grade.Layers.Take(place), grade.Layers[place] with { Enabled = true, Strength = 1, Keys = null }] }).After.Layers.Count > 0;
        var before = grade.Layers.Take(place).ToArray();
        return GradeEffects.Colours(grade) with { Halation = spread ? grade.Halation : null, Layers = fromBase ? before[..GradeStages.Base(before, types)] : before };
    }

    /// <summary>The exact colour of one point of a grade without keys, given what each part of a mask that is not a range is worth there. What the render has to match.</summary>
    /// <param name="placed">Of a window or of the person, at the point. A cleaned or softened range depends on its neighbours and is not answered here.</param>
    public static GradePixel Compile(GradeDocument grade, Func<GradeMaskPart, double> placed, GradeContext? context = null, GradeLayerTypes? types = null)
    {
        var made = CompileAt(grade, part => (_, _) => placed(part), context, types);
        return colour => made(colour, 0, 0);
    }

    /// <summary>The same for every point of a picture: a colour and where it is.</summary>
    /// <param name="placed">Of a part that is not a range, what it is worth at a place, in the units that whoever asks chooses (<see cref="MaskWindows.Shape"/>).</param>
    public static Func<Rgb, double, double, Rgb> CompileAt(GradeDocument grade, Func<GradeMaskPart, Func<double, double, double>> placed, GradeContext? context = null, GradeLayerTypes? types = null)
    {
        var plan = Of(grade, types);
        var parts = plan.Steps.Select(step => (Step: step, Pixel: Grading.Compile(step.Part, context, types),
            Keys: step.Mask?.Parts.Where(part => part.Type == GradeMasks.Range).ToDictionary(part => part.Id, MaskRange.Key),
            Places: step.Mask?.Parts.Where(part => part.Type != GradeMasks.Range).ToDictionary(part => part.Id, placed))).ToArray();
        return (colour, x, y) =>
        {
            var (now, start) = (colour, colour);
            for (var index = 0; index < parts.Length; index++)
            {
                if (index == plan.Base) start = now;
                var (step, pixel, keys, places) = parts[index];
                if (parts.Length > 1) now = now.Clip();
                var read = step.FromBase ? start.Clip() : now;
                var made = pixel(read);
                var part = step.Strength * (step.Mask is { } mask ? GradeMasks.Value(mask, one => keys!.TryGetValue(one.Id, out var key) ? key(read) : places![one.Id](x, y)) : 1);
                now = step.Mixes ? now.Mix(made.Clip(), part) : made;
            }
            return now;
        };
    }
}
